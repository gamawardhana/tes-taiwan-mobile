import asyncio
import threading
from datetime import datetime, timedelta

import pytest

from task_system.actions import Action, default_registry
from task_system.executor import TaskExecutor
from task_system.models import Task, TaskStatus
from task_system.scheduler import Scheduler
from task_system.users import UserManager


class TrackAction(Action):
    """Mencatat jumlah terbanyak aksi yang berjalan bersamaan."""

    name = "track"

    def __init__(self):
        self.active = self.peak = 0

    def run(self, params):
        raise NotImplementedError

    async def run_async(self, params):
        self.active += 1
        self.peak = max(self.peak, self.active)
        await asyncio.sleep(0.02)
        self.active -= 1


@pytest.fixture
def users():
    m = UserManager()
    m.add_user("u1", max_active_tasks=5)
    return m


@pytest.fixture
def track():
    return TrackAction()


@pytest.fixture
def scheduler(users, track):
    registry = default_registry()
    registry.register(track)
    return Scheduler(users, TaskExecutor(registry))


@pytest.mark.parametrize("batas, puncak", [(10, 5), (2, 2), (1, 1)])
def test_task_berjalan_bersamaan_sesuai_batas(scheduler, users, track, batas, puncak):
    for _ in range(5):
        scheduler.submit(Task("u1", "track"))
    done = asyncio.run(scheduler.run_until_empty_async(max_concurrent=batas))
    assert [t.status for t in done] == [TaskStatus.SUCCESS] * 5
    assert track.peak == puncak
    assert users.get_user("u1").remaining_quota == 5


def test_aksi_biasa_juga_berjalan_bersamaan(users):
    barrier = threading.Barrier(2, timeout=5)

    class Bertemu(Action):
        name = "bertemu"

        def run(self, params):
            barrier.wait()  # Hanya lolos jika dua task berjalan bersamaan.

    registry = default_registry()
    registry.register(Bertemu())
    scheduler = Scheduler(users, TaskExecutor(registry))
    for _ in range(2):
        scheduler.submit(Task("u1", "bertemu"))
    done = asyncio.run(scheduler.run_until_empty_async())
    assert [t.status for t in done] == [TaskStatus.SUCCESS] * 2


def test_task_gagal_tidak_menghentikan_task_lain(scheduler, users):
    bad = scheduler.submit(Task("u1", "wait", {"seconds": -1}))
    good = scheduler.submit(Task("u1", "wait", {"seconds": 0.02}))
    assert asyncio.run(scheduler.run_until_empty_async()) == [bad, good]
    assert bad.status is TaskStatus.FAILED
    assert bad.error.startswith("ActionError")
    assert good.result == 0.02
    assert users.get_user("u1").remaining_quota == 5


def test_jadwal_tetap_dipatuhi_saat_task_lain_berjalan(scheduler):
    run_at = datetime.now().astimezone() + timedelta(seconds=0.1)
    slow = scheduler.submit(Task("u1", "wait", {"seconds": 0.4}))
    late = scheduler.submit(Task("u1", "print", {"message": "x"}, run_at=run_at))
    finished_at = {}

    async def main():
        runner = asyncio.create_task(scheduler.run_until_empty_async())
        while not late.is_finished:
            await asyncio.sleep(0.005)
        finished_at["late"] = datetime.now().astimezone()
        assert slow.status is TaskStatus.RUNNING
        return await runner

    assert asyncio.run(main()) == [late, slow]
    assert finished_at["late"] >= run_at


def test_pembatalan_menghentikan_task_dan_mengembalikan_kuota(scheduler, users):
    task = scheduler.submit(Task("u1", "wait", {"seconds": 60}))

    async def main():
        runner = asyncio.create_task(scheduler.run_until_empty_async())
        await asyncio.sleep(0.02)
        runner.cancel()
        with pytest.raises(asyncio.CancelledError):
            await runner

    asyncio.run(main())
    assert (task.status, task.error) == (TaskStatus.FAILED, "Dibatalkan")
    assert users.get_user("u1").remaining_quota == 5


def test_antrean_kosong_dan_batas_tidak_valid(scheduler):
    assert asyncio.run(scheduler.run_until_empty_async()) == []
    with pytest.raises(ValueError):
        asyncio.run(scheduler.run_until_empty_async(max_concurrent=0))
