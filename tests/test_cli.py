import sys
import tkinter

import pytest

from gamepad_viewer import __main__ as cli


def test_version(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0
    assert capsys.readouterr().out.strip() == "gamepad-viewer 0.1.0"


def test_help(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--help"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    assert "--log-dir" in out and "--version" in out


def test_tkinter_missing(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "tkinter", None)  # `import tkinter` -> ImportError
    with pytest.raises(SystemExit) as e:
        cli.main([])
    assert e.value.code == 1
    assert "python3-tk" in capsys.readouterr().err


def test_tkinter_missing_import_error_name(monkeypatch, capsys):
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "tkinter":
            raise ImportError("No module named 'tkinter'", name="tkinter")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(SystemExit) as e:
        cli.main([])
    assert e.value.code == 1
    assert "python3-tk" in capsys.readouterr().err


def test_other_import_error_has_no_tk_hint(monkeypatch, capsys):
    # Importing the app module fails for a reason unrelated to tkinter.
    monkeypatch.setitem(sys.modules, "gamepad_viewer.app", None)
    with pytest.raises(SystemExit) as e:
        cli.main([])
    assert e.value.code == 1
    err = capsys.readouterr().err
    assert "could not load a required module" in err
    assert "python3-tk" not in err


def test_no_display(monkeypatch, capsys):
    import gamepad_viewer.app as app_mod

    def boom(*a, **k):
        raise tkinter.TclError("no display name and no $DISPLAY environment variable")

    monkeypatch.setattr(app_mod, "App", boom)
    with pytest.raises(SystemExit) as e:
        cli.main([])
    assert e.value.code == 1
    assert "DISPLAY" in capsys.readouterr().err


def test_log_dir_passed_to_app(monkeypatch):
    import gamepad_viewer.app as app_mod
    seen = {}

    class FakeApp:
        def __init__(self, log_dir=None):
            seen["log_dir"] = log_dir

        def mainloop(self):
            seen["ran"] = True

    monkeypatch.setattr(app_mod, "App", FakeApp)
    cli.main(["--log-dir", "somewhere"])
    assert seen == {"log_dir": "somewhere", "ran": True}
