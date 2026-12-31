"""Membaca user dan task dari file JSON."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .models import Task, TaskValidationError
from .users import UserManager


class InputError(ValueError):
    """Isi file input tidak valid."""


def load_input(path: str | Path) -> tuple[UserManager, list[Any]]:
    """Baca file dan kembalikan user yang terdaftar serta data task mentah.

    Data task belum divalidasi, agar satu task yang salah tidak menggagalkan
    yang lain. Ubah tiap data menjadi Task dengan `build_task`.
    """
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise InputError(f"File '{path}' tidak bisa dibaca: {exc.strerror}") from exc
    except ValueError as exc:
        raise InputError(f"File '{path}' bukan JSON yang valid: {exc}") from exc

    if not isinstance(data, dict):
        raise InputError("Isi file harus berupa object dengan 'users' dan 'tasks'")
    for key in ("users", "tasks"):
        if not isinstance(data.get(key), list):
            raise InputError(f"'{key}' wajib ada dan berupa list")

    users = UserManager()
    for number, entry in enumerate(data["users"], start=1):
        try:
            _add_user(users, entry)
        except ValueError as exc:
            raise InputError(f"User ke-{number}: {exc}") from exc
    return users, data["tasks"]


def _add_user(users: UserManager, entry: Any) -> None:
    if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
        raise ValueError("harus berupa object dengan 'id' berupa string")
    if unknown := entry.keys() - {"id", "max_active_tasks"}:
        raise ValueError(f"field tidak dikenal: {sorted(unknown)}")
    if "max_active_tasks" in entry and type(entry["max_active_tasks"]) is not int:
        raise ValueError("'max_active_tasks' harus berupa bilangan bulat")
    options = {k: v for k, v in entry.items() if k != "id"}
    users.add_user(entry["id"], **options)


def build_task(data: Any) -> Task:
    """Seperti Task.from_dict, tetapi juga menerima `delay_seconds`.

    `delay_seconds` adalah jeda dari sekarang, sebagai pengganti `run_at`.
    """
    if not isinstance(data, Mapping) or "delay_seconds" not in data:
        return Task.from_dict(data)
    if "run_at" in data:
        raise TaskValidationError("Pilih salah satu: 'run_at' atau 'delay_seconds'")
    values = dict(data)
    delay = values.pop("delay_seconds")
    if isinstance(delay, bool) or not isinstance(delay, (int, float)) or delay < 0:
        raise TaskValidationError("'delay_seconds' harus berupa angka minimal 0")
    try:
        values["run_at"] = datetime.now().astimezone() + timedelta(seconds=delay)
    except (OverflowError, ValueError) as exc:
        raise TaskValidationError(f"'delay_seconds' tidak valid: {delay}") from exc
    return Task.from_dict(values)
