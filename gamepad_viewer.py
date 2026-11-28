# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Gamepad viewer: live controller layout + activity log (XInput, no dependencies).
Run: uv run gamepad_viewer.py
"""
import ctypes
import json
import re
import subprocess
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk


class XState(ctypes.Structure):
    _fields_ = [("pkt", ctypes.c_uint32), ("btn", ctypes.c_uint16),
                ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                ("lx", ctypes.c_short), ("ly", ctypes.c_short),
                ("rx", ctypes.c_short), ("ry", ctypes.c_short)]


_xinput = ctypes.WinDLL("xinput1_4")
try:
    _get_state = _xinput[100]  # undocumented XInputGetStateEx: like XInputGetState, plus Home
    HOME_SUPPORTED = True
except AttributeError:  # removed in some future Windows: keep working, just without Home
    _get_state = _xinput.XInputGetState
    HOME_SUPPORTED = False


def read_pad(slot):
    s = XState()
    return s if _get_state(slot, ctypes.byref(s)) == 0 else None


_battery_info = _xinput.XInputGetBatteryInformation
BATTERY_TYPES = {0: "disconnected", 1: "wired", 2: "alkaline", 3: "NiMH", 0xFF: "unknown"}
BATTERY_LEVELS = ["empty", "low", "medium", "full"]


def read_battery(slot):
    info = (ctypes.c_ubyte * 2)()  # BatteryType, BatteryLevel
    if _battery_info(slot, 0, info) != 0:
        return "n/a"
    kind = BATTERY_TYPES.get(info[0], "unknown")
    return kind if kind in ("wired", "disconnected") else f"{kind}, {BATTERY_LEVELS[info[1]]}"


# Windows can't map an XInput slot to a USB device, so this lists every XInput-class pad.
HW_QUERY = r"""
$out = foreach ($d in Get-PnpDevice -PresentOnly -Class XnaComposite,XboxComposite -ErrorAction SilentlyContinue) {
  $p = @{}; Get-PnpDeviceProperty -InstanceId $d.InstanceId | ForEach-Object { $p[$_.KeyName] = $_.Data }
  [pscustomobject]@{ Name = $d.FriendlyName; InstanceId = $d.InstanceId
    HardwareId = @($p['DEVPKEY_Device_HardwareIds'])[0]; Reported = $p['DEVPKEY_Device_BusReportedDeviceDesc']
    Driver = "$($p['DEVPKEY_Device_DriverProvider']) $($p['DEVPKEY_Device_DriverVersion'])"
    DriverDate = if ($p['DEVPKEY_Device_DriverDate']) { $p['DEVPKEY_Device_DriverDate'].ToString('yyyy-MM-dd') } else { '' }
    Location = $p['DEVPKEY_Device_LocationInfo'] } }
ConvertTo-Json @($out)
"""


def query_hardware():
    """Return a list of dicts describing connected XInput USB pads (takes ~1 s)."""
    run = subprocess.run(["powershell", "-NoProfile", "-Command", HW_QUERY], capture_output=True,
                         text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    devices = json.loads(run.stdout or "[]")
    for d in devices:
        ids = re.search(r"VID_(\w{4})&PID_(\w{4})(?:&REV_(\w{4}))?", d["HardwareId"] or "")
        d["Vid"], d["Pid"], rev = ids.groups() if ids else ("?", "?", None)
        d["Revision"] = f"{int(rev[:2])}.{rev[2:]}" if rev else "not reported"
        # a serial number becomes the last part of the instance ID; Windows-made IDs contain '&'
        last = d["InstanceId"].rsplit("\\", 1)[-1]
        d["Serial"] = "not reported by device" if "&" in last else last
    return devices


BUTTONS = {0x1: "UP", 0x2: "DOWN", 0x4: "LEFT", 0x8: "RIGHT", 0x10: "START",
           0x20: "BACK", 0x40: "LS", 0x80: "RS", 0x100: "LB", 0x200: "RB",
           0x400: "HOME", 0x1000: "A", 0x2000: "B", 0x4000: "X", 0x8000: "Y"}

IDLE, HOT, BODY, OUTLINE, DISABLED = "#3a3f4b", "#ffb300", "#20232a", "#8a93a6", "#2b2e35"
ABXY_COLORS = {"A": "#3fb950", "B": "#f85149", "X": "#58a6ff", "Y": "#e3b341"}


class PadCanvas(tk.Canvas):
    """Stellaris-style layout (front view + shoulders) drawn on a canvas."""
    STICK_R, KNOB_R, TRAVEL = 36, 15, 20

    def __init__(self, master):
        super().__init__(master, width=640, height=380, bg="#14161a", highlightthickness=0)
        self.items, self.idle = {}, {}
        body = [150, 80, 490, 80, 560, 115, 605, 300, 565, 370, 480, 350, 420, 305,
                220, 305, 160, 350, 75, 370, 35, 300, 80, 115]
        self.create_polygon(body, smooth=True, fill=BODY, outline=OUTLINE, width=2)
        # shoulders: triggers (with fill bar) above bumpers
        for side, x in (("L", 110), ("R", 410)):
            self._rect(side + "T", x, 10, x + 120, 34, text=side + "T")
            self.items[side + "T_bar"] = self.create_rectangle(x, 30, x, 34, fill=HOT, width=0)
            self._rect(side + "B", x, 42, x + 120, 64, text=side + "B")
        # sticks
        self._stick("L", 190, 160)
        self._stick("R", 400, 255)
        # D-pad
        cx, cy, s = 245, 255, 20
        for name, dx, dy in (("UP", 0, -1), ("DOWN", 0, 1), ("LEFT", -1, 0), ("RIGHT", 1, 0)):
            x, y = cx + dx * s, cy + dy * s
            self._rect(name, x - s / 2, y - s / 2, x + s / 2, y + s / 2)
        self.create_rectangle(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2, fill=IDLE, width=0)
        # face buttons
        cx, cy, o, r = 475, 160, 32, 15
        for name, dx, dy in (("Y", 0, -1), ("A", 0, 1), ("X", -1, 0), ("B", 1, 0)):
            x, y = cx + dx * o, cy + dy * o
            self._oval(name, x, y, r, text=name, text_fill=ABXY_COLORS[name])
        # centre buttons (Turbo/Vib are handled inside the pad and never reach the PC)
        self._oval("HOME", 320, 125, 13, text="⌂")
        self._rect("BACK", 262, 162, 292, 176, text="Back", font=6)
        self._rect("START", 348, 162, 378, 176, text="Select", font=6)
        self._rect("TURBO", 268, 112, 296, 124, text="Turbo", font=6, fill=DISABLED)
        self._rect("VIB", 344, 112, 372, 124, text="Vib", font=6, fill=DISABLED)
        self.create_text(320, 345, text="Turbo / Vib / ML / MR are not reported to Windows "
                         "(ML/MR show as their mapped button)", fill="#6b7280", font=("Segoe UI", 8))

    def _rect(self, name, x1, y1, x2, y2, text="", font=8, fill=IDLE):
        self.items[name] = self.create_rectangle(x1, y1, x2, y2, fill=fill, outline=OUTLINE)
        self.idle[name] = fill
        if text:
            self.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=text, fill="white",
                             font=("Segoe UI", font, "bold"))

    def _oval(self, name, x, y, r, text="", text_fill="white"):
        self.items[name] = self.create_oval(x - r, y - r, x + r, y + r, fill=IDLE, outline=OUTLINE)
        self.idle[name] = IDLE
        if text:
            self.create_text(x, y, text=text, fill=text_fill, font=("Segoe UI", 10, "bold"))

    def _stick(self, side, x, y):
        R, k = self.STICK_R, self.KNOB_R
        self.create_oval(x - R, y - R, x + R, y + R, fill="#16181d", outline=OUTLINE, width=2)
        name = side + "S"
        self.items[name] = self.create_oval(x - k, y - k, x + k, y + k, fill=IDLE, outline="white")
        self.idle[name] = IDLE
        self.items[name + "_c"] = (x, y)

    def update_state(self, s):
        pressed = {n for bit, n in BUTTONS.items() if s.btn & bit}
        for name, item in self.items.items():
            if name in self.idle:
                self.itemconfigure(item, fill=HOT if name in pressed else self.idle[name])
        for side, vx, vy in (("L", s.lx, s.ly), ("R", s.rx, s.ry)):
            x, y = self.items[side + "S_c"]
            x += vx / 32768 * self.TRAVEL
            y -= vy / 32768 * self.TRAVEL
            k = self.KNOB_R
            self.coords(self.items[side + "S"], x - k, y - k, x + k, y + k)
        for side, v in (("L", s.lt), ("R", s.rt)):
            x0 = 110 if side == "L" else 410
            self.coords(self.items[side + "T_bar"], x0, 30, x0 + 120 * v / 255, 34)
            if v:
                self.itemconfigure(self.items[side + "T"], fill=HOT)


class App(tk.Tk):
    POLL_MS, SCAN_EVERY, MAX_LOG_LINES = 15, 66, 2000  # scan for plugged/unplugged pads ~1x/s
    INFO_FIELDS = ("Model (reported)", "Windows name", "Vendor : Product", "USB revision",
                   "Firmware version", "Serial number", "Connection", "XInput slot", "USB port",
                   "Driver", "Driver date", "Note")

    def __init__(self):
        super().__init__()
        self.title("Gamepad Viewer")
        self.configure(bg="#14161a")
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.slot, self.last_line = None, None
        self.known_slots, self.ticks = [], 0
        # one new log file per run, appended to (line-buffered so nothing is lost on a crash)
        log_dir = Path(__file__).parent / "logs"
        log_dir.mkdir(exist_ok=True)
        self.log_path = log_dir / f"gamepad_{datetime.now():%Y-%m-%d_%H-%M-%S}.txt"
        self.log_file = open(self.log_path, "a", encoding="utf-8", buffering=1)

        bar = ttk.Frame(self, padding=6)
        bar.pack(fill="x")
        ttk.Label(bar, text="Gamepad:").pack(side="left")
        self.choice = ttk.Combobox(bar, state="readonly", width=32)
        self.choice.pack(side="left", padx=4)
        self.choice.bind("<<ComboboxSelected>>", self.on_select)
        ttk.Button(bar, text="Refresh", command=self.refresh).pack(side="left")
        ttk.Button(bar, text="Close", command=self.destroy).pack(side="right")

        middle = tk.Frame(self, bg="#14161a")
        middle.pack(padx=6, fill="x")
        info = tk.Frame(middle, bg="#1b1e24", padx=10, pady=8)
        info.pack(side="left", fill="y")
        tk.Label(info, text="Hardware details", bg="#1b1e24", fg="white",
                 font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.info_vars = {}
        for row, field in enumerate(self.INFO_FIELDS, start=1):
            tk.Label(info, text=field, bg="#1b1e24", fg="#8a93a6",
                     font=("Segoe UI", 8)).grid(row=row, column=0, sticky="nw", padx=(0, 8))
            self.info_vars[field] = tk.StringVar(value="…")
            tk.Label(info, textvariable=self.info_vars[field], bg="#1b1e24", fg="#c9d1d9", wraplength=170,
                     justify="left", font=("Segoe UI", 8)).grid(row=row, column=1, sticky="nw")
        self.hw_result = None  # filled by the background query, picked up in poll()

        self.pad = PadCanvas(middle)
        self.pad.pack(side="left")

        frame = ttk.Frame(self, padding=(6, 0, 6, 6))
        frame.pack(fill="both", expand=True)
        self.log = tk.Text(frame, height=12, bg="#0d0f12", fg="#c9d1d9", font=("Consolas", 9),
                           state="disabled", wrap="none")
        scroll = ttk.Scrollbar(frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

        self.write(f"Logging to {self.log_path}")
        if not HOME_SUPPORTED:
            self.write("Note: this Windows lacks XInputGetStateEx - the Home button can't be shown")
        self.refresh()
        self.after(self.POLL_MS, self.poll)

    def destroy(self):
        self.log_file.close()
        super().destroy()

    def refresh(self):
        slots = self.known_slots = [i for i in range(4) if read_pad(i)]
        self.choice["values"] = [f"XInput slot {i}" for i in slots] or ["No gamepad found"]
        if self.slot not in slots:
            self.slot = slots[0] if slots else None
        self.choice.current(slots.index(self.slot) if self.slot is not None else 0)
        self.write(f"Found {len(slots)} gamepad(s): {slots}" if slots else
                   "No XInput gamepad found - waiting for one to be connected")
        self.last_line = None
        for var in self.info_vars.values():
            var.set("…")
        threading.Thread(target=self.load_hardware, daemon=True).start()

    def load_hardware(self):  # runs in a background thread; never touches Tk widgets
        try:
            self.hw_result = query_hardware()
        except Exception as e:  # PowerShell missing/failed: show why instead of blank fields
            self.hw_result = e

    def show_hardware(self, devices):
        v = {f: "" for f in self.INFO_FIELDS}
        if isinstance(devices, Exception):
            v["Note"] = f"Hardware query failed: {devices}"
        elif not devices:
            v["Note"] = "No XInput USB gamepad found"
        else:
            d = devices[0]
            v.update({"Model (reported)": d["Reported"] or "not reported", "Windows name": d["Name"],
                      "Vendor : Product": f"{d['Vid']} : {d['Pid']}", "USB revision": d["Revision"],
                      "Firmware version": "not exposed over USB (see the Key Linker app)",
                      "Serial number": d["Serial"], "USB port": d["Location"] or "",
                      "Driver": d["Driver"], "Driver date": d["DriverDate"]})
            if d["Vid"] == "045E" and d["Pid"] == "028E":
                v["Note"] = ("Pad presents itself as a Microsoft Xbox 360 controller, so the IDs and "
                             "revision are the emulated ones, not the real model/firmware.")
            if len(devices) > 1:
                v["Note"] += f" {len(devices)} pads found; Windows can't tell which is which slot, showing the first."
        if self.slot is not None:
            v["XInput slot"], v["Connection"] = str(self.slot), read_battery(self.slot)
        for field, value in v.items():
            self.info_vars[field].set(value or "—")

    def on_select(self, _event):
        text = self.choice.get()
        if text.startswith("XInput slot"):
            self.slot = int(text.rsplit(" ", 1)[1])
            self.last_line = None
            self.write(f"Watching {text}")

    def poll(self):
        if self.hw_result is not None:
            result, self.hw_result = self.hw_result, None
            self.show_hardware(result)
        self.ticks += 1
        if self.ticks % self.SCAN_EVERY == 0:
            slots = [i for i in range(4) if read_pad(i)]
            if slots != self.known_slots:
                self.write(f"Gamepads changed: {self.known_slots} -> {slots}")
                self.refresh()
        if self.slot is not None:
            s = read_pad(self.slot)
            if s is None:
                self.write(f"XInput slot {self.slot} disconnected")
                self.slot = None
                self.refresh()
            else:
                self.pad.update_state(s)
                b = "+".join(n for bit, n in sorted(BUTTONS.items()) if s.btn & bit)
                line = (f"btn=[{b}] L=({s.lx},{s.ly}) R=({s.rx},{s.ry}) "
                        f"LT={s.lt} RT={s.rt}")
                if line != self.last_line:
                    self.write(line)
                    self.last_line = line
        self.after(self.POLL_MS, self.poll)

    def write(self, msg):
        self.log.configure(state="normal")
        line = f"{datetime.now():%H:%M:%S.%f}"[:-3] + f"  {msg}\n"
        self.log_file.write(line)
        self.log.insert("end", line)
        lines = int(self.log.index("end-1c").split(".")[0])
        if lines > self.MAX_LOG_LINES:
            self.log.delete("1.0", f"{lines - self.MAX_LOG_LINES}.0")
        self.log.see("end")
        self.log.configure(state="disabled")


if __name__ == "__main__":
    App().mainloop()
