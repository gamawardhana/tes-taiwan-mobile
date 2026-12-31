import logging

import pytest

from task_system.actions import Action, ActionRegistry, default_registry
from task_system.executor import TaskExecutor
from task_system.models import InvalidTransitionError, Task, TaskStatus


@pytest.fixture
def executor():
    return TaskExecutor(default_registry())


def test_task_sukses(executor, caplog):
    caplog.set_level(logging.INFO)
    task = executor.execute(Task("u1", "print", {"message": "rahasia"}))
    assert task.status is TaskStatus.SUCCESS
    assert task.result == "rahasia"
    assert task.error is None
    assert [r.levelname for r in caplog.records] == ["INFO", "INFO"]
    assert all(task.id in r.getMessage() for r in caplog.records)
    assert "rahasia" not in caplog.text


@pytest.mark.parametrize(
    "action, error", [("print", "ActionError"), ("tidak-ada", "ActionNotFoundError")]
)
def test_task_gagal_dicatat_tanpa_melempar_error(executor, caplog, action, error):
    task = executor.execute(Task("u1", action))
    assert task.status is TaskStatus.FAILED
    assert task.result is None
    assert task.error.startswith(error)
    assert caplog.records[-1].levelname == "ERROR"
    assert caplog.records[-1].exc_info


def test_task_gagal_tidak_menghentikan_task_berikutnya(executor):
    tasks = [Task("u1", "print"), Task("u1", "print", {"message": "ok"})]
    for task in tasks:
        executor.execute(task)
    assert [t.status for t in tasks] == [TaskStatus.FAILED, TaskStatus.SUCCESS]


def test_task_tidak_bisa_dijalankan_dua_kali(executor):
    task = executor.execute(Task("u1", "print", {"message": "ok"}))
    with pytest.raises(InvalidTransitionError):
        executor.execute(task)
    assert task.status is TaskStatus.SUCCESS


def test_aksi_baru_tanpa_mengubah_executor():
    class Kali(Action):
        name = "kali"

        def run(self, params):
            return params["a"] * params["b"]

    task = TaskExecutor(ActionRegistry([Kali()])).execute(Task("u1", "kali", {"a": 3, "b": 4}))
    assert task.result == 12
