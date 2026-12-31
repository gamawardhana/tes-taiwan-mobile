"""Aksi yang bisa dijalankan task.

Untuk menambah aksi: buat subclass Action, isi `name`, tulis `run`, lalu
daftarkan ke ActionRegistry. Executor tidak perlu diubah.
"""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from typing import Any


class ActionError(Exception):
    """Aksi gagal, misalnya karena parameternya salah."""


class ActionNotFoundError(LookupError):
    """Nama aksi belum terdaftar."""


class Action(ABC):
    name: str = ""

    @abstractmethod
    def run(self, params: Mapping[str, Any]) -> Any:
        """Jalankan aksi dan kembalikan hasilnya. Lempar exception jika gagal."""

    async def run_async(self, params: Mapping[str, Any]) -> Any:
        """Versi async dari `run`, bawaannya menjalankan `run` di thread terpisah.

        Timpa method ini jika aksi punya cara async sendiri. Jika tidak,
        `run` harus aman dijalankan bersamaan dari beberapa thread.
        """
        return await asyncio.to_thread(self.run, params)


class PrintAction(Action):
    """Cetak `message` ke layar."""

    name = "print"

    def run(self, params: Mapping[str, Any]) -> str:
        if "message" not in params:
            raise ActionError("Parameter 'message' wajib diisi")
        message = str(params["message"])
        print(message)
        return message


class WaitAction(Action):
    """Tunggu selama `seconds` detik."""

    name = "wait"

    def run(self, params: Mapping[str, Any]) -> float:
        seconds = self._seconds(params)
        time.sleep(seconds)
        return seconds

    async def run_async(self, params: Mapping[str, Any]) -> float:
        seconds = self._seconds(params)
        await asyncio.sleep(seconds)
        return seconds

    @staticmethod
    def _seconds(params: Mapping[str, Any]) -> float:
        seconds = params.get("seconds")
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds < 0:
            raise ActionError("Parameter 'seconds' harus berupa angka minimal 0")
        return seconds


class ActionRegistry:
    """Memetakan nama aksi ke objek Action."""

    def __init__(self, actions: Iterable[Action] = ()) -> None:
        self._actions: dict[str, Action] = {}
        for action in actions:
            self.register(action)

    def register(self, action: Action) -> None:
        if not action.name:
            raise ValueError(f"{type(action).__name__} belum punya 'name'")
        if action.name in self._actions:
            raise ValueError(f"Aksi '{action.name}' sudah terdaftar")
        self._actions[action.name] = action

    def get(self, name: str) -> Action:
        try:
            return self._actions[name]
        except KeyError:
            raise ActionNotFoundError(f"Aksi '{name}' tidak terdaftar") from None


def default_registry() -> ActionRegistry:
    return ActionRegistry([PrintAction(), WaitAction()])
