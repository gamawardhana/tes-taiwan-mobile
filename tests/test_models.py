from datetime import datetime, timezone

import pytest

from task_system.models import (
    InvalidTransitionError,
    Task,
    TaskStatus,
    TaskValidationError,
)


def test_from_dict_lengkap():
    task = Task.from_dict(
        {
            "user_id": "u1",
            "action": "print",
            "params": {"message": "halo"},
            "run_at": "2030-01-02T03:04:05+00:00",
        }
    )
    assert (task.user_id, task.action) == ("u1", "print")
    assert task.params == {"message": "halo"}
    assert task.run_at == datetime(2030, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    assert task.status is TaskStatus.PENDING


def test_nilai_default():
    data = {"user_id": "u1", "action": "print"}
    a, b = Task.from_dict(data), Task.from_dict({**data, "run_at": None})
    assert a.params == {}
    assert a.run_at <= datetime.now(timezone.utc)
    assert a.id != b.id


def test_run_at_tanpa_zona_dianggap_waktu_lokal():
    task = Task("u1", "print", run_at=datetime(2030, 1, 1))
    assert task.run_at == datetime(2030, 1, 1).astimezone()


def test_params_tidak_berbagi_dictionary_dengan_input():
    params = {"x": 1}
    task = Task.from_dict({"user_id": "u1", "action": "print", "params": params})
    params["x"] = 2
    assert task.params == {"x": 1}


@pytest.mark.parametrize(
    "data",
    [
        "bukan dictionary",
        {"action": "print"},
        {"user_id": "u1"},
        {"user_id": " ", "action": "print"},
        {"user_id": "u1", "action": 123},
        {"user_id": "u1", "action": "print", "params": [1]},
        {"user_id": "u1", "action": "print", "run_at": "besok"},
        {"user_id": "u1", "action": "print", "run_at": 123},
        {"user_id": "u1", "action": "print", "parms": {}},
    ],
)
def test_data_tidak_valid_ditolak(data):
    with pytest.raises(TaskValidationError):
        Task.from_dict(data)


@pytest.mark.parametrize("akhir", [TaskStatus.SUCCESS, TaskStatus.FAILED])
def test_alur_status(akhir):
    task = Task("u1", "print")
    task.transition_to(TaskStatus.RUNNING)
    assert not task.is_finished
    task.transition_to(akhir)
    assert task.is_finished
    with pytest.raises(InvalidTransitionError):
        task.transition_to(TaskStatus.RUNNING)


def test_status_tidak_boleh_melompat():
    task = Task("u1", "print")
    with pytest.raises(InvalidTransitionError):
        task.transition_to(TaskStatus.SUCCESS)
    assert task.status is TaskStatus.PENDING
