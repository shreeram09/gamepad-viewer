"""Smoke tests for the real App window.

The window is built in a subprocess: creating Tk in-process under pytest's default
fd-level output capture fails intermittently on Windows ("Can't find a usable tk.tcl"),
and a subprocess also guarantees a hang cannot take the test run with it (timeout).
"""
import json
import os
import subprocess
import sys
import textwrap

import pytest


def _run(code, *args):
    return subprocess.run([sys.executable, "-c", textwrap.dedent(code), *args],
                          capture_output=True, text=True, timeout=60)


_probe = _run("import tkinter; tkinter.Tk().destroy()")
pytestmark = pytest.mark.skipif(
    _probe.returncode != 0,
    reason="Tk/display unavailable: " + (_probe.stderr.strip().splitlines() or ["unknown"])[-1])

SCRIPT = """
import json, os, sys
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
from gamepad_viewer.app import App
app = App(log_dir=sys.argv[1])
app.withdraw()
for _ in range(3):
    app.update()
if not app.sdl_error:
    app.poll()  # works with or without a gamepad attached
app.update()
text = app.log.get("1.0", "end")
had_file = app.log_file is not None
app.destroy()
print("RESULT" + json.dumps({"text": text, "had_file": had_file, "closed": app.log_file is None}))
"""


def _result(proc):
    assert proc.returncode == 0, proc.stderr
    line = next(l for l in proc.stdout.splitlines() if l.startswith("RESULT"))
    return json.loads(line[len("RESULT"):])


def test_creates_log_and_polls(tmp_path):
    logs = tmp_path / "logs"
    res = _result(_run(SCRIPT, str(logs)))
    assert res["had_file"] and res["closed"]
    assert "Logging to" in res["text"]
    files = list(logs.glob("gamepad_v2_*.txt"))
    assert len(files) == 1
    assert "Logging to" in files[0].read_text(encoding="utf-8").splitlines()[0]


def test_unwritable_log_dir_shows_disabled(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    res = _result(_run(SCRIPT, str(blocker / "sub")))
    assert "File logging disabled" in res["text"]
    assert not res["had_file"]



def test_empty_log_dir_falls_back_not_cwd(tmp_path):
    cwd, env_dir = tmp_path / "cwd", tmp_path / "envlogs"
    cwd.mkdir()
    env = {**os.environ, "GAMEPAD_VIEWER_LOG_DIR": str(env_dir)}
    proc = subprocess.run([sys.executable, "-c", textwrap.dedent(SCRIPT), ""], cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=60)
    _result(proc)
    assert list(cwd.iterdir()) == []
    assert len(list(env_dir.glob("gamepad_v2_*.txt"))) == 1
