import json
from datetime import datetime, timedelta

import pytest

from task_system.loader import InputError, build_task, load_input
from task_system.models import TaskValidationError

TASK = {"user_id": "u1", "action": "print"}


def write(tmp_path, data):
    path = tmp_path / "input.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def test_load_input(tmp_path):
    path = write(
        tmp_path, {"users": [{"id": "u1", "max_active_tasks": 2}, {"id": "u2"}], "tasks": [TASK]}
    )
    users, tasks = load_input(path)
    assert users.get_user("u1").max_active_tasks == 2
    assert users.get_user("u2").max_active_tasks == 5
    assert tasks == [TASK]


@pytest.mark.parametrize(
    "data",
    [
        "{bukan json",
        [],
        {"users": []},
        {"users": {}, "tasks": []},
        {"users": ["u1"], "tasks": []},
        {"users": [{"max_active_tasks": 1}], "tasks": []},
        {"users": [{"id": "u1", "max_active_tasks": "3"}], "tasks": []},
        {"users": [{"id": "u1", "max_active_tasks": 0}], "tasks": []},
        {"users": [{"id": "u1", "kuota": 3}], "tasks": []},
        {"users": [{"id": "u1"}, {"id": "u1"}], "tasks": []},
    ],
)
def test_input_tidak_valid_ditolak(tmp_path, data):
    with pytest.raises(InputError):
        load_input(write(tmp_path, data))


def test_file_tidak_ada(tmp_path):
    with pytest.raises(InputError):
        load_input(tmp_path / "tidak-ada.json")


def test_delay_seconds():
    before = datetime.now().astimezone()
    task = build_task({**TASK, "delay_seconds": 60})
    after = datetime.now().astimezone()
    assert before <= task.run_at - timedelta(seconds=60) <= after


@pytest.mark.parametrize(
    "extra",
    [
        {"delay_seconds": -1},
        {"delay_seconds": "2"},
        {"delay_seconds": float("inf")},
        {"delay_seconds": float("nan")},
        {"delay_seconds": 1, "run_at": "2030-01-01T00:00:00"},
    ],
)
def test_delay_seconds_tidak_valid_ditolak(extra):
    with pytest.raises(TaskValidationError):
        build_task({**TASK, **extra})
