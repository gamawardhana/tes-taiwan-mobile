"""Menjalankan task dan mencatat prosesnya."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager

from .actions import ActionRegistry
from .models import Task, TaskStatus

logger = logging.getLogger(__name__)


class TaskExecutor:
    def __init__(self, registry: ActionRegistry) -> None:
        self._registry = registry

    def execute(self, task: Task) -> Task:
        """Jalankan task; hasilnya ada di task.status, task.result, dan task.error.

        Kegagalan aksi tidak dilempar keluar agar task lain tetap berjalan.
        InvalidTransitionError dilempar jika task sudah pernah dijalankan.
        """
        with self._track(task):
            task.result = self._registry.get(task.action).run(task.params)
        return task

    async def execute_async(self, task: Task) -> Task:
        """Seperti `execute`, tetapi tidak menahan task lain selama menunggu."""
        with self._track(task):
            task.result = await self._registry.get(task.action).run_async(task.params)
        return task

    @contextmanager
    def _track(self, task: Task) -> Iterator[None]:
        """Atur status dan log task; exception dari aksi disimpan di task.error."""
        task.transition_to(TaskStatus.RUNNING)
        # Nilai params sengaja tidak dicatat karena bisa berisi data rahasia.
        logger.info("Task %s mulai (user=%s, aksi=%s)", task.id, task.user_id, task.action)
        start = time.perf_counter()
        try:
            yield
        except asyncio.CancelledError:
            task.error = "Dibatalkan"
            task.transition_to(TaskStatus.FAILED)
            logger.warning("Task %s dibatalkan", task.id)
            raise
        except Exception as exc:
            task.error = f"{type(exc).__name__}: {exc}"
            task.transition_to(TaskStatus.FAILED)
            logger.exception("Task %s gagal (%.3f detik)", task.id, time.perf_counter() - start)
        else:
            task.transition_to(TaskStatus.SUCCESS)
            logger.info("Task %s sukses (%.3f detik)", task.id, time.perf_counter() - start)
