"""Command-line entry point: `gamepad-viewer` or `python -m gamepad_viewer`."""
import argparse
import sys

from . import __version__


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="gamepad-viewer",
        description="Live gamepad layout viewer and activity logger.")
    parser.add_argument("--log-dir", metavar="PATH",
                        help="directory for log files (default: $GAMEPAD_VIEWER_LOG_DIR, "
                             "else the platform user log directory)")
    parser.add_argument("--version", action="version", version=f"gamepad-viewer {__version__}")
    args = parser.parse_args(argv)

    try:
        import tkinter
        from .app import App
    except ImportError as e:
        if e.name in ("tkinter", "_tkinter"):
            print(f"gamepad-viewer: could not load a required module ({e}).\n"
                  "Tkinter is missing. On Linux, install your distribution's python3-tk package, "
                  "e.g. `sudo apt install python3-tk`.", file=sys.stderr)
        else:
            print(f"gamepad-viewer: could not load a required module ({e}).", file=sys.stderr)
        sys.exit(1)

    try:
        app = App(log_dir=args.log_dir)
    except tkinter.TclError as e:
        print(f"gamepad-viewer: could not open a window ({e}).\n"
              "A graphical session is required: check that DISPLAY (X11) or WAYLAND_DISPLAY "
              "(Wayland) is set and that you are not running over a plain SSH/headless shell.",
              file=sys.stderr)
        sys.exit(1)
    app.mainloop()


if __name__ == "__main__":
    main()
