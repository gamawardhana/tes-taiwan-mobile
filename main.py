"""Jalankan task dari file JSON.

Pemakaian: .venv/bin/python main.py [--async] [file.json]   (bawaan: input.json)
"""

import argparse
import asyncio
import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from task_system.actions import Action, ActionError, default_registry
from task_system.executor import TaskExecutor
from task_system.loader import InputError, build_task, load_input
from task_system.models import TaskValidationError
from task_system.scheduler import Scheduler
from task_system.users import QuotaExceededError, UserNotFoundError

DEFAULT_INPUT = Path(__file__).with_name("input.json")


class SumAction(Action):
    """Contoh aksi tambahan: jumlahkan `numbers`."""

    name = "sum"

    def run(self, params: Mapping[str, Any]) -> float:
        if "numbers" not in params:
            raise ActionError("Parameter 'numbers' wajib diisi")
        return sum(params["numbers"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Jalankan task dari file JSON.")
    parser.add_argument("file", nargs="?", default=DEFAULT_INPUT, help="bawaan: input.json")
    parser.add_argument(
        "--async", dest="use_async", action="store_true", help="jalankan task bersamaan"
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s"
    )

    try:
        users, task_data = load_input(args.file)
    except InputError as exc:
        parser.error(str(exc))

    registry = default_registry()
    registry.register(SumAction())
    scheduler = Scheduler(users, TaskExecutor(registry))

    rejected = []
    for number, data in enumerate(task_data, start=1):
        try:
            scheduler.submit(build_task(data))
        except (TaskValidationError, UserNotFoundError, QuotaExceededError) as exc:
            rejected.append(f"Task ke-{number}: {exc}")

    if args.use_async:
        done = asyncio.run(scheduler.run_until_empty_async())
    else:
        done = scheduler.run_until_empty()

    print("\nRingkasan:")
    for task in done:
        print(f"  {task.user_id:<5} {task.action:<6} {task.status.value:<8} "
              f"{task.error or task.result}")
    print(f"Ditolak: {len(rejected)}")
    for reason in rejected:
        print(f"  {reason}")


if __name__ == "__main__":
    main()
