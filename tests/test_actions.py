import pytest

from task_system.actions import (
    Action,
    ActionError,
    ActionNotFoundError,
    ActionRegistry,
    PrintAction,
    WaitAction,
    default_registry,
)


def test_print_mencetak_pesan(capsys):
    assert PrintAction().run({"message": "halo"}) == "halo"
    assert capsys.readouterr().out == "halo\n"


def test_print_tanpa_message_ditolak():
    with pytest.raises(ActionError):
        PrintAction().run({})


def test_wait_menunggu_sesuai_parameter(monkeypatch):
    calls = []
    monkeypatch.setattr("task_system.actions.time.sleep", calls.append)
    assert WaitAction().run({"seconds": 1.5}) == 1.5
    assert calls == [1.5]


@pytest.mark.parametrize("params", [{}, {"seconds": -1}, {"seconds": "1"}, {"seconds": True}])
def test_wait_parameter_salah_ditolak(params):
    with pytest.raises(ActionError):
        WaitAction().run(params)


def test_registry_bawaan():
    registry = default_registry()
    assert isinstance(registry.get("print"), PrintAction)
    assert isinstance(registry.get("wait"), WaitAction)
    with pytest.raises(ActionNotFoundError):
        registry.get("tidak-ada")


def test_registry_menolak_nama_ganda_atau_kosong():
    class TanpaNama(Action):
        def run(self, params):
            return None

    registry = ActionRegistry([PrintAction()])
    with pytest.raises(ValueError):
        registry.register(PrintAction())
    with pytest.raises(ValueError):
        registry.register(TanpaNama())
