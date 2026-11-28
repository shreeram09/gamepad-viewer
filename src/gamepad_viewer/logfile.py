"""Log file location and creation. Never writes inside the package or the current directory by default."""
import os
from datetime import datetime
from pathlib import Path

import platformdirs

ENV_VAR = "GAMEPAD_VIEWER_LOG_DIR"


def resolve_log_dir(cli_value=None, env=None):
    """Precedence: cli_value, then $GAMEPAD_VIEWER_LOG_DIR, then the platform user log dir.
    Does not create the directory."""
    env = os.environ if env is None else env
    if cli_value:
        return Path(cli_value)
    if env.get(ENV_VAR):
        return Path(env[ENV_VAR])
    return Path(platformdirs.user_log_dir("gamepad-viewer", appauthor=False))


def open_log(log_dir):
    """Create log_dir lazily and open a new timestamped log file.

    Returns (path, fileobj, error). On success error is None; on OSError returns
    (None, None, "<reason>") instead of raising.
    """
    try:
        log_dir = Path(log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)
        path = log_dir / f"gamepad_v2_{datetime.now():%Y-%m-%d_%H-%M-%S}.txt"
        return path, open(path, "a", encoding="utf-8", buffering=1), None
    except OSError as e:
        return None, None, str(e)
