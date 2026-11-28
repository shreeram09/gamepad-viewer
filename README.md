# Gamepad Viewer

A dependency-free Windows desktop utility for viewing live XInput gamepad state, controller hardware details, and activity logs.

## Features

- Live gamepad visualization
- Xbox-style controller layout
- Left and right stick position tracking
- Trigger pressure indicators
- Real-time button highlighting
- D-pad and face-button monitoring
- XInput battery and connection status
- Windows USB hardware details
- Timestamped activity logs
- Support for up to four XInput slots
- Automatic polling and controller refresh

## Requirements

- Windows
- Python 3.10 or newer
- An XInput-compatible controller
- PowerShell
- The `xinput1_4` system library

No third-party Python packages are required.

## Running with uv

```powershell
uv run gamepad_viewer.py
```

## Running with Python

```powershell
python gamepad_viewer.py
```

## Usage

1. Connect an XInput-compatible gamepad.
2. Start the application.
3. Select a gamepad from the **Gamepad** dropdown.
4. Move the sticks, press buttons, or operate the triggers to view live input.
5. Use **Refresh** after connecting or disconnecting a controller.

The application polls controller state every 15 milliseconds. Hardware details are retrieved in a background thread through PowerShell.

## Displayed Information

- Reported hardware model
- Windows device name
- Vendor and product IDs
- USB revision
- Serial number
- USB port
- Driver name and date
- XInput slot
- Battery or connection state
- Live button, stick, and trigger values

## Activity Logs

Each application run creates a timestamped log file under:

```text
logs/gamepad_YYYY-MM-DD_HH-MM-SS.txt
```

Logs include controller discovery, selection changes, connection messages, input state, and hardware-query results.

## Limitations

- Windows/XInput only
- Turbo, vibration, and other controller-internal features may not be reported to Windows
- Windows cannot always associate a USB device with a specific XInput slot
- Hardware details are collected from PowerShell PnP APIs
- Emulated controllers may report Microsoft Xbox 360 IDs instead of their actual model IDs

## Project Structure

```text
.
├── gamepad_viewer.py
└── LICENSE
```

## License

This project is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE) for details.
