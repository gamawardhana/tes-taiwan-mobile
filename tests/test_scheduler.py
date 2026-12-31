from datetime import datetime, timedelta

import pytest

from task_system.actions import Action, default_registry
from task_system.executor import TaskExecutor
from task_system.models import Task, TaskStatus, TaskValidationError
from task_system.scheduler import Scheduler
from task_system.users import QuotaExceededError, UserManager, UserNotFoundError


@pytest.fixture
def users():
    m = UserManager()
    m.add_user("u1", max_active_tasks=3)
    m.add_user("u2", max_active_tasks=1)
    return m


@pytest.fixture
def registry():
    return default_registry()


@pytest.fixture
def scheduler(users, registry):
    return Scheduler(users, TaskExecutor(registry))


def make(message="x", user="u1", delay=0.0):
    run_at = datetime.now().astimezone() + timedelta(seconds=delay)
    return Task(user, "print", {"message": message}, run_at=run_at)


def test_submit_dari_dictionary(scheduler):
    task = scheduler.submit({"user_id": "u1", "action": "print", "params": {"message": "halo"}})
    assert scheduler.run_pending() == [task]
    assert task.status is TaskStatus.SUCCESS
    assert scheduler.pending_count == 0


def test_urutan_berdasarkan_waktu_lalu_urutan_masuk(scheduler):
    same = datetime.now().astimezone() - timedelta(seconds=10)
    a = scheduler.submit(Task("u1", "print", {"message": "a"}, run_at=same))
    b = scheduler.submit(Task("u1", "print", {"message": "b"}, run_at=same))
    first = scheduler.submit(make("awal", delay=-60))
    assert [t.id for t in scheduler.run_pending()] == [first.id, a.id, b.id]


def test_task_masa_depan_belum_dijalankan(scheduler, users):
    future = scheduler.submit(make(delay=3600))
    now = scheduler.submit(make())
    assert scheduler.run_pending() == [now]
    assert future.status is TaskStatus.PENDING
    assert scheduler.pending_count == 1
    assert users.get_user("u1").active_task_ids == {future.id}


def test_banyak_task_per_user_dibatasi_kuota(scheduler, users):
    for _ in range(3):
        scheduler.submit(make())
    with pytest.raises(QuotaExceededError):
        scheduler.submit(make())
    scheduler.submit(make(user="u2"))
    assert scheduler.pending_count == 4
    assert len(scheduler.run_pending()) == 4
    assert users.get_user("u1").remaining_quota == 3
    assert users.get_user("u2").remaining_quota == 1


def test_task_gagal_mengembalikan_kuota_dan_task_lain_tetap_jalan(scheduler, users):
    bad = scheduler.submit(Task("u1", "tidak-ada"))
    good = scheduler.submit(make())
    scheduler.run_pending()
    assert (bad.status, good.status) == (TaskStatus.FAILED, TaskStatus.SUCCESS)
    assert users.get_user("u1").remaining_quota == 3


def test_submit_tidak_valid_tidak_masuk_antrean(scheduler):
    with pytest.raises(UserNotFoundError):
        scheduler.submit(make(user="tidak-ada"))
    with pytest.raises(TaskValidationError):
        scheduler.submit({"user_id": "u1"})
    assert scheduler.pending_count == 0


def test_task_yang_sama_tidak_bisa_dijadwalkan_dua_kali(scheduler):
    task = scheduler.submit(make())
    with pytest.raises(ValueError):
        scheduler.submit(task)
    assert scheduler.run_pending() == [task]
    with pytest.raises(ValueError):
        scheduler.submit(task)


def test_run_until_empty_menunggu_jadwal(scheduler):
    late = scheduler.submit(make(delay=0.1))
    early = scheduler.submit(make())
    assert scheduler.run_until_empty() == [early, late]
    assert datetime.now().astimezone() >= late.run_at


def test_task_yang_menjadwalkan_ulang_tidak_membuat_run_pending_tanpa_akhir(
    scheduler, registry
):
    class Ulang(Action):
        name = "ulang"

        def run(self, params):
            scheduler.submit(
                Task("u1", "ulang", run_at=datetime.now().astimezone() + timedelta(seconds=1))
            )

    registry.register(Ulang())
    scheduler.submit(Task("u1", "ulang"))
    assert len(scheduler.run_pending()) == 1
    assert scheduler.pending_count == 1
