import re
import sysconfig
from pathlib import Path

import platformdirs

from gamepad_viewer.logfile import ENV_VAR, open_log, resolve_log_dir


def test_cli_beats_env(tmp_path):
    assert resolve_log_dir(str(tmp_path / "cli"), {ENV_VAR: str(tmp_path / "env")}) == tmp_path / "cli"


def test_env_beats_default(tmp_path):
    assert resolve_log_dir(None, {ENV_VAR: str(tmp_path / "env")}) == tmp_path / "env"


def test_default_used(isolated_log_dir):
    assert resolve_log_dir(None, {}) == Path(isolated_log_dir)


def test_default_passes_expected_args(monkeypatch):
    calls = []

    def fake(*a, **k):
        calls.append((a, k))
        return "x"

    monkeypatch.setattr(platformdirs, "user_log_dir", fake)
    resolve_log_dir(None, {})
    assert calls == [(("gamepad-viewer",), {"appauthor": False})]


def test_resolve_does_not_create(tmp_path):
    target = tmp_path / "nope" / "deeper"
    resolve_log_dir(str(target), {})
    resolve_log_dir(None, {ENV_VAR: str(target)})
    assert not (tmp_path / "nope").exists()


def test_default_dir_not_in_package_or_site_packages():
    import gamepad_viewer
    d = resolve_log_dir(None, {}).resolve()
    pkg = Path(gamepad_viewer.__file__).resolve().parent
    assert pkg not in d.parents and d != pkg


def test_real_default_not_in_site_packages(monkeypatch):
    # Use the real platformdirs (undo the autouse isolation); only inspects the path.
    monkeypatch.undo()
    d = resolve_log_dir(None, {}).resolve()
    assert "site-packages" not in d.parts
    for key in ("purelib", "platlib"):
        assert Path(sysconfig.get_paths()[key]).resolve() not in d.parents


def test_open_log_creates_nested_dir_lazily(tmp_path):
    target = tmp_path / "a" / "b"
    assert not target.exists()
    path, f, err = open_log(target)
    try:
        assert err is None and target.is_dir()
        assert re.fullmatch(r"gamepad_v2_\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d\.txt", path.name)
        assert path.parent == target
    finally:
        f.close()


def test_open_log_line_buffered(tmp_path):
    path, f, _ = open_log(tmp_path)
    try:
        f.write("hello\n")  # no flush/close
        assert path.read_text(encoding="utf-8") == "hello\n"
        f.write("second\n")
        assert path.read_text(encoding="utf-8") == "hello\nsecond\n"
    finally:
        f.close()


def test_open_log_unwritable_returns_error(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    path, f, err = open_log(blocker / "sub")
    assert path is None and f is None
    assert isinstance(err, str) and err


def test_empty_cli_value_falls_back(isolated_log_dir):
    assert resolve_log_dir("", {}) == Path(isolated_log_dir)
    assert resolve_log_dir("", {ENV_VAR: "/x/env"}) == Path("/x/env")
