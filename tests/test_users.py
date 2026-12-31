import pytest

from task_system.models import Task
from task_system.users import (
    QuotaExceededError,
    UserExistsError,
    UserManager,
    UserNotFoundError,
)


@pytest.fixture
def manager():
    m = UserManager()
    m.add_user("u1", max_active_tasks=2)
    return m


def test_satu_user_banyak_task_sampai_batas_kuota(manager):
    manager.acquire(Task("u1", "print"))
    manager.acquire(Task("u1", "print"))
    assert manager.get_user("u1").remaining_quota == 0
    with pytest.raises(QuotaExceededError):
        manager.acquire(Task("u1", "print"))
    assert len(manager.get_user("u1").active_task_ids) == 2


def test_release_mengembalikan_kuota(manager):
    first = Task("u1", "print")
    manager.acquire(first)
    manager.acquire(Task("u1", "print"))
    manager.release(first)
    manager.acquire(Task("u1", "print"))
    assert manager.get_user("u1").remaining_quota == 0


def test_acquire_dan_release_berulang_hanya_dihitung_sekali(manager):
    task = Task("u1", "print")
    manager.acquire(task)
    manager.acquire(task)
    assert manager.get_user("u1").remaining_quota == 1
    manager.release(task)
    manager.release(task)
    assert manager.get_user("u1").remaining_quota == 2


def test_kuota_antar_user_terpisah(manager):
    manager.add_user("u2", max_active_tasks=1)
    manager.acquire(Task("u2", "print"))
    assert manager.get_user("u1").remaining_quota == 2


def test_user_tidak_ditemukan(manager):
    with pytest.raises(UserNotFoundError):
        manager.acquire(Task("tidak-ada", "print"))


def test_user_ganda_ditolak(manager):
    with pytest.raises(UserExistsError):
        manager.add_user("u1")


@pytest.mark.parametrize("user_id, kuota", [("", 1), ("u2", 0), ("u2", -1)])
def test_user_tidak_valid_ditolak(manager, user_id, kuota):
    with pytest.raises(ValueError):
        manager.add_user(user_id, kuota)
