# gamepad-viewer

A small desktop tool that shows what a game controller is sending to the PC. It lists connected pads, shows their hardware details, draws a controller layout that lights up as you press buttons and moves the sticks and triggers, and writes every input change to a timestamped activity log.

Works with any controller SDL knows: Xbox/XInput, DirectInput, PlayStation, Switch Pro and generic HID pads.

## Features

- Lists every connected gamepad and hot-plugs as pads come and go.
- Hardware details panel: name, layout, connection type, vendor/product IDs, device version, input counts, power level, SDL GUID.
- Image-backed controller layout with front, top and rear views: pressed buttons highlight, stick markers move, trigger bars fill.
- Activity log with one line per input change.
- One new log file per run, appended line by line, so nothing is lost on a crash.
- Pads SDL does not map are still logged as raw axis, button and hat values.

## Requirements

- Python 3.10 or newer
- [uv](https://docs.astral.sh/uv/) (recommended)
- A graphical desktop session
- Dependencies (installed automatically): `pygame-ce` (SDL2) and `platformdirs`

## Install and run

Run from the project directory:

```bash
# Run from source
uv run gamepad-viewer

# Install as a tool, then run from anywhere
uv tool install .
gamepad-viewer

# One-off run without installing
uvx --from . gamepad-viewer

# Alternative entry point
python -m gamepad_viewer
```

Command-line options:

| Option | Description |
|---|---|
| `--log-dir PATH` | Write log files to `PATH` |
| `--version` | Print the version and exit |

## Usage

1. **Gamepad dropdown** selects the pad to watch. The list updates when a pad is connected or removed.
2. **Hardware details** shows what the OS and SDL report for the selected pad. Fields the hardware does not expose show as "not exposed" or "not reported".
3. **Controller layout** shows cropped controller images with the original control labels: the front beside stacked top and rear views, all visible together. Other models may look different. Button overlays appear only while pressed, blue stick markers move with the sticks, and trigger bars fill with pressure. Shoulders and triggers highlight on the top view, seen from the rear. ML/MR remain grey because they report their mapped face buttons (normally B/A); the viewer cannot distinguish them from physical face-button presses. Trigger-lock and mode-switch states are unavailable. SDL's normalized button labels are used, regardless of the controller's connection mode.
4. **Activity log** shows one line per input change:

   ```text
   19:15:11.482  btn=[] L=(-1888,-11361) R=(0,0) LT=0 RT=0
   ```

   Fields: `btn` lists the pressed buttons, `L` and `R` are the left and right stick values, and `LT` and `RT` are the trigger values (0 to 255). Pads that SDL does not map are logged as:

   ```text
   raw axes=[...] buttons=[...] hats=[...]
   ```

Turbo, Vib, ML and MR are not reported to the OS, so the layout shows them greyed out. ML and MR appear as the button they are mapped to.

### Log files

Each run creates one file named `gamepad_v2_YYYY-MM-DD_HH-MM-SS.txt`. The log directory is chosen in this order:

1. `--log-dir PATH`
2. The `GAMEPAD_VIEWER_LOG_DIR` environment variable
3. The per-user log directory for `gamepad-viewer`:

| OS | Default location |
|---|---|
| Windows | `%LOCALAPPDATA%\gamepad-viewer\Logs` |
| macOS | `~/Library/Logs/gamepad-viewer` |
| Linux | `~/.local/state/gamepad-viewer/log` |

Point `--log-dir` or `GAMEPAD_VIEWER_LOG_DIR` only at a directory that other users cannot write to (the default per-user directory is fine).

If the log directory cannot be written, the app keeps running and shows `File logging disabled: <reason>` in its log area.

## Platform support

| Platform | Status |
|---|---|
| Windows | Verified on Windows 11 |
| Linux | Best-effort, **untested** |
| macOS | Best-effort, **untested** |

### Linux notes

- **Install tkinter** from your distribution's packages, because it is not installed with uv:
  - Debian/Ubuntu: `sudo apt install python3-tk`
  - Fedora: `sudo dnf install python3-tkinter`
- **Device permissions.** The app reads `/dev/input/event*`. Your user may need to be in the `input` group or have a udev rule that grants access. Some pads also need access to `hidraw` devices.
- **Graphical session required.** Without `DISPLAY` or `WAYLAND_DISPLAY` set, the app exits with a short message.

### macOS notes (unverified)

SDL and Tk both expect Cocoa's main thread. On macOS the app still initialises SDL's video subsystem (SDL needs it to deliver input events), but wraps it in try/except. If it fails, the window still opens and shows `SDL could not start on this macOS setup (...)` instead of crashing, and no controller input is read. This area is still unverified. If controller input does not appear, or you see that message, please report it.

## Known limitations

- Turbo, Vib and macro (back paddle) buttons are handled inside many controllers and never reach the OS.
- Firmware version and serial number are not exposed to the PC.
- Many third-party pads present themselves as a Microsoft Xbox 360 controller (`045E:028E`). The vendor and product IDs shown are then the emulated ones, and the panel says so.
- Hot-plug detection can behave differently depending on the OS and driver.
- `SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS` is set, so input keeps updating while the app window does not have SDL focus. The viewer window is a Tk window, not an SDL window, so it does not receive SDL focus.
- Some non-XInput pads may report `-1` instead of `0` on the Y axis at rest.

## Troubleshooting

| Symptom | What to check |
|---|---|
| No gamepad listed | Confirm the pad is connected and recognised by the OS. Try another USB port or cable. On Linux, check `/dev/input/event*` permissions. |
| Wrong buttons or sticks swapped | Check the controller's mode switch. Many pads also have a key combination that swaps the D-pad and left stick. See the controller's manual. |
| Pad listed but no layout response | The pad is not in SDL's mapping database. Read the raw values in the log instead. |
| No log file | Check the log directory path shown in the log area. Check that the directory exists and is writable, or set `--log-dir` or `GAMEPAD_VIEWER_LOG_DIR`. |
| App exits on Linux at start | Start it from a graphical session, with `DISPLAY` or `WAYLAND_DISPLAY` set. |

## Development

```bash
uv sync          # create the environment and install dependencies
uv run pytest    # run the tests
uv build         # build the sdist and wheel
```

Project layout:

```text
gamepad-viewer/
├── src/
│   └── gamepad_viewer/
│       ├── __init__.py
│       ├── __main__.py
│       ├── app.py
│       ├── backend.py
│       ├── layout.py
│       ├── fonts.py
│       └── logfile.py
├── tests/
├── pyproject.toml
├── README.md
└── LICENSE
```

## License

MIT. See [LICENSE](LICENSE).
