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


def test_controller_views_follow_input_and_reset(tmp_path):
    proc = _run("""
        import json, math, os, sys
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        from gamepad_viewer.app import App
        from gamepad_viewer.backend import PadState
        from gamepad_viewer.layout import DISABLED

        app = App(log_dir=sys.argv[1])
        app.update()
        front, top, rear = app.pad_views
        assert all(view.winfo_ismapped() for view in app.pad_views)
        assert all(view.type(view.background) == "image" for view in app.pad_views)
        assert front.image.width() == front.winfo_width()
        assert top.image.width() == top.winfo_width()
        assert rear.image.height() == rear.winfo_height()
        assert front.winfo_rootx() < top.winfo_rootx()
        assert top.winfo_rooty() < rear.winfo_rooty()
        app.withdraw()
        state = PadState(btn=0x100 | 0x200 | 0x1000, lt=128, rt=255)
        class FakePad:
            def read(self):
                return state
        app.current = FakePad()
        app.poll()
        assert front.itemcget(front.items["A"], "state") == "normal"
        assert front.itemcget(front.items["B"], "state") == "hidden"
        for side in ("L", "R"):
            assert top.itemcget(top.items[side + "B"], "state") == "normal"
            assert top.itemcget(top.items[side + "T"], "state") == "normal"
        assert math.isclose(top.coords(top.items["RT_bar"])[2] - top.coords(top.items["RT_bar"])[0],
                            62)
        assert math.isclose(top.coords(top.items["LT_bar"])[2] - top.coords(top.items["LT_bar"])[0],
                            62 * 128 / 255)
        assert rear.itemcget(rear.items["ML"], "fill") == DISABLED
        state = PadState(btn=0x2000)
        app.poll()
        assert front.itemcget(front.items["B"], "state") == "normal"
        assert front.itemcget(front.items["A"], "state") == "hidden"
        assert rear.itemcget(rear.items["MR"], "fill") == DISABLED
        app.select(None)
        assert front.itemcget(front.items["B"], "state") == "hidden"
        assert top.itemcget(top.items["LB"], "state") == "hidden"
        assert top.itemcget(top.items["LT"], "state") == "hidden"
        assert top.coords(top.items["LT_bar"])[0] == top.coords(top.items["LT_bar"])[2]
        app.destroy()
        print("RESULT" + json.dumps({"ok": True}))
    """, str(tmp_path))
    assert _result(proc)["ok"]
