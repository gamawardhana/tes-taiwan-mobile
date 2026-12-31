"""Model data task."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.PENDING: {TaskStatus.RUNNING},
    TaskStatus.RUNNING: {TaskStatus.SUCCESS, TaskStatus.FAILED},
    TaskStatus.SUCCESS: set(),
    TaskStatus.FAILED: set(),
}


class TaskValidationError(ValueError):
    """Data task tidak valid."""


class InvalidTransitionError(RuntimeError):
    """Perpindahan status task tidak diizinkan."""


def _now() -> datetime:
    return datetime.now().astimezone()


@dataclass
class Task:
    user_id: str
    action: str
    params: dict[str, Any] = field(default_factory=dict)
    run_at: datetime = field(default_factory=_now)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    status: TaskStatus = field(default=TaskStatus.PENDING, init=False)
    result: Any = field(default=None, init=False)
    error: str | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        for name in ("user_id", "action", "id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise TaskValidationError(f"'{name}' harus berupa string yang tidak kosong")
        if not isinstance(self.params, Mapping):
            raise TaskValidationError("'params' harus berupa dictionary")
        if not isinstance(self.run_at, datetime):
            raise TaskValidationError("'run_at' harus berupa datetime")
        self.params = dict(self.params)
        # Waktu tanpa zona dianggap waktu lokal, agar semua run_at bisa dibandingkan.
        self.run_at = self.run_at.astimezone()

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Task:
        """Buat task dari dictionary.

        Wajib: user_id, action. Opsional: params, run_at (datetime atau string
        ISO 8601; jika tidak ada, task siap dijalankan sekarang).
        """
        if not isinstance(data, Mapping):
            raise TaskValidationError("Data task harus berupa dictionary")
        required = {"user_id", "action"}
        if missing := required - data.keys():
            raise TaskValidationError(f"Field wajib tidak ada: {sorted(missing)}")
        if unknown := data.keys() - required - {"params", "run_at"}:
            raise TaskValidationError(f"Field tidak dikenal: {sorted(unknown, key=str)}")

        values = dict(data)
        if values.get("run_at") is None:
            values.pop("run_at", None)
        elif isinstance(values["run_at"], str):
            try:
                values["run_at"] = datetime.fromisoformat(values["run_at"])
            except ValueError as exc:
                raise TaskValidationError(
                    f"'run_at' bukan format ISO 8601: {values['run_at']!r}"
                ) from exc
        return cls(**values)

    @property
    def is_finished(self) -> bool:
        return self.status in (TaskStatus.SUCCESS, TaskStatus.FAILED)

    def transition_to(self, status: TaskStatus) -> None:
        if status not in _TRANSITIONS[self.status]:
            raise InvalidTransitionError(
                f"Task {self.id}: {self.status.value} -> {status.value} tidak diizinkan"
            )
        self.status = status
