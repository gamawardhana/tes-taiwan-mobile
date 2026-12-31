"""Penjadwal sederhana: antrean di memori, dijalankan satu per satu atau async."""

from __future__ import annotations

import asyncio
import heapq
import itertools
import logging
import time
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from .executor import TaskExecutor
from .models import Task, TaskStatus
from .users import QuotaExceededError, UserManager

logger = logging.getLogger(__name__)


class Scheduler:
    """Tidak thread-safe; pakai dari satu thread saja."""

    def __init__(self, users: UserManager, executor: TaskExecutor) -> None:
        self._users = users
        self._executor = executor
        # Nomor urut menjaga urutan masuk untuk task dengan run_at yang sama.
        self._queue: list[tuple[datetime, int, Task]] = []
        self._counter = itertools.count()
        self._queued_ids: set[str] = set()

    @property
    def pending_count(self) -> int:
        return len(self._queue)

    def submit(self, task: Task | Mapping[str, Any]) -> Task:
        """Masukkan task (atau dictionary-nya) ke antrean dan pakai satu kuota user."""
        if not isinstance(task, Task):
            task = Task.from_dict(task)
        if task.status is not TaskStatus.PENDING or task.id in self._queued_ids:
            raise ValueError(f"Task {task.id} sudah pernah dijadwalkan atau dijalankan")
        try:
            self._users.acquire(task)
        except QuotaExceededError as exc:
            logger.warning("Task %s ditolak: %s", task.id, exc)
            raise
        heapq.heappush(self._queue, (task.run_at, next(self._counter), task))
        self._queued_ids.add(task.id)
        logger.info(
            "Task %s dijadwalkan (user=%s, aksi=%s, run_at=%s)",
            task.id, task.user_id, task.action, task.run_at.isoformat(),
        )
        return task

    def run_pending(self) -> list[Task]:
        """Jalankan semua task yang waktunya sudah tiba, lalu kembalikan task tersebut."""
        # Batas waktu ditetapkan di awal agar task yang terus menjadwalkan
        # task baru tidak membuat pemanggilan ini berjalan tanpa akhir.
        now = datetime.now().astimezone()
        done = []
        while self._queue and self._queue[0][0] <= now:
            task = self._pop()
            try:
                done.append(self._executor.execute(task))
            finally:
                self._users.release(task)
        return done

    def run_until_empty(self) -> list[Task]:
        """Jalankan task sesuai jadwal sampai antrean kosong."""
        done = []
        while self._queue:
            delay = self._seconds_until_next()
            if delay > 0:
                time.sleep(delay)
            done.extend(self.run_pending())
        return done

    async def run_until_empty_async(self, max_concurrent: int = 10) -> list[Task]:
        """Seperti `run_until_empty`, tetapi task yang sudah waktunya berjalan bersamaan.

        Hasil diurutkan berdasarkan task yang selesai lebih dulu. Task yang
        ditambahkan selama proses ini baru dilihat saat ada task lain yang
        selesai atau saat jadwal berikutnya tiba.
        """
        if max_concurrent < 1:
            raise ValueError("'max_concurrent' minimal 1")
        done: list[Task] = []
        running: set[asyncio.Task[None]] = set()
        try:
            while self._queue or running:
                while (
                    self._queue
                    and len(running) < max_concurrent
                    and self._seconds_until_next() <= 0
                ):
                    running.add(asyncio.create_task(self._run_one_async(self._pop(), done)))

                has_slot = len(running) < max_concurrent
                delay = max(0, self._seconds_until_next()) if self._queue and has_slot else None
                if not running:
                    await asyncio.sleep(delay or 0)
                    continue
                finished, running = await asyncio.wait(
                    running, timeout=delay, return_when=asyncio.FIRST_COMPLETED
                )
                for item in finished:
                    item.result()  # Munculkan error internal, jika ada.
        finally:
            for item in running:
                item.cancel()
            await asyncio.gather(*running, return_exceptions=True)
        return done

    async def _run_one_async(self, task: Task, done: list[Task]) -> None:
        try:
            done.append(await self._executor.execute_async(task))
        finally:
            self._users.release(task)

    def _pop(self) -> Task:
        _, _, task = heapq.heappop(self._queue)
        self._queued_ids.discard(task.id)
        return task

    def _seconds_until_next(self) -> float:
        return (self._queue[0][0] - datetime.now().astimezone()).total_seconds()
