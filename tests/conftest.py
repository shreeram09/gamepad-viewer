import os

# Must be set before pygame/SDL is imported anywhere.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import platformdirs  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_log_dir(tmp_path, monkeypatch):
    """No test may touch the real user log dir or inherit the env override."""
    safe = tmp_path / "default-user-logs"
    monkeypatch.setattr(platformdirs, "user_log_dir", lambda *a, **k: str(safe))
    monkeypatch.delenv("GAMEPAD_VIEWER_LOG_DIR", raising=False)
    return safe
