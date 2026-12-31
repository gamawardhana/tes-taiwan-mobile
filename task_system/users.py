"""Manajemen user dan kuota task aktif."""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import Task


class UserExistsError(ValueError):
    """User sudah terdaftar."""


class UserNotFoundError(LookupError):
    """User belum terdaftar."""


class QuotaExceededError(RuntimeError):
    """Jumlah task aktif user sudah mencapai kuota."""


@dataclass
class User:
    id: str
    max_active_tasks: int = 5
    active_task_ids: set[str] = field(default_factory=set, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("'id' user harus berupa string yang tidak kosong")
        if self.max_active_tasks < 1:
            raise ValueError("'max_active_tasks' minimal 1")

    @property
    def remaining_quota(self) -> int:
        return self.max_active_tasks - len(self.active_task_ids)


class UserManager:
    """Menyimpan user di memori dan menjaga kuota task aktif mereka."""

    def __init__(self) -> None:
        self._users: dict[str, User] = {}

    def add_user(self, user_id: str, max_active_tasks: int = 5) -> User:
        if user_id in self._users:
            raise UserExistsError(f"User '{user_id}' sudah terdaftar")
        user = User(user_id, max_active_tasks)
        self._users[user_id] = user
        return user

    def get_user(self, user_id: str) -> User:
        try:
            return self._users[user_id]
        except KeyError:
            raise UserNotFoundError(f"User '{user_id}' tidak ditemukan") from None

    def acquire(self, task: Task) -> None:
        """Pakai satu jatah kuota. Aman dipanggil ulang untuk task yang sama."""
        user = self.get_user(task.user_id)
        if task.id in user.active_task_ids:
            return
        if user.remaining_quota <= 0:
            raise QuotaExceededError(
                f"User '{user.id}' sudah mencapai kuota {user.max_active_tasks} task aktif"
            )
        user.active_task_ids.add(task.id)

    def release(self, task: Task) -> None:
        """Kembalikan jatah kuota. Aman dipanggil ulang untuk task yang sama."""
        self.get_user(task.user_id).active_task_ids.discard(task.id)
