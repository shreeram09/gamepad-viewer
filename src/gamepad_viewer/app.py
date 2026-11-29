"""Main window: device picker, hardware details, live layout and activity log."""
import tkinter as tk
from datetime import datetime
from tkinter import ttk

from .backend import Pad, PadState, init_sdl, shutdown_sdl  # sets pygame env vars; must precede any pygame import

import pygame  # noqa: E402
from .fonts import resolve_fonts
from .layout import PadCanvas, format_button_line
from .logfile import open_log, resolve_log_dir


class App(tk.Tk):
    POLL_MS, MAX_LOG_LINES = 15, 2000
    INFO_FIELDS = ("Name", "Layout", "Connection", "Vendor : Product", "Device version",
                   "Firmware version", "Serial number", "Inputs", "Power", "SDL GUID", "Note")

    def __init__(self, log_dir=None):
        super().__init__()
        self.title("Gamepad Viewer v2")
        self.configure(bg="#14161a")
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        fonts = resolve_fonts(self)
        self.sdl_error = init_sdl()
        self.pads, self.current, self.last_line = [], None, None
        # one new log file per run, appended to (line-buffered so nothing is lost on a crash)
        self.log_path, self.log_file, log_error = open_log(
            log_dir if log_dir else resolve_log_dir())

        bar = ttk.Frame(self, padding=6)
        bar.pack(fill="x")
        ttk.Label(bar, text="Gamepad:").pack(side="left")
        self.choice = ttk.Combobox(bar, state="readonly", width=40)
        self.choice.pack(side="left", padx=4)
        self.choice.bind("<<ComboboxSelected>>", self.on_select)
        ttk.Button(bar, text="Close", command=self.destroy).pack(side="right")

        middle = tk.Frame(self, bg="#14161a")
        middle.pack(padx=6, fill="x")
        info = tk.Frame(middle, bg="#1b1e24", padx=10, pady=8)
        info.pack(side="left", fill="y")
        tk.Label(info, text="Hardware details", bg="#1b1e24", fg="white",
                 font=(fonts.ui, 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.info_vars = {}
        for row, field in enumerate(self.INFO_FIELDS, start=1):
            tk.Label(info, text=field, bg="#1b1e24", fg="#8a93a6",
                     font=(fonts.ui, 8)).grid(row=row, column=0, sticky="nw", padx=(0, 8))
            self.info_vars[field] = tk.StringVar(value="—")
            tk.Label(info, textvariable=self.info_vars[field], bg="#1b1e24", fg="#c9d1d9", wraplength=170,
                     justify="left", font=(fonts.ui, 8)).grid(row=row, column=1, sticky="nw")

        views = tk.Frame(middle, bg="#14161a")
        views.pack(side="left")
        self.pad_views = []
        for view in ("front", "top", "rear"):
            pad_view = PadCanvas(views, fonts, view=view)
            if view == "front":
                pad_view.grid(row=0, column=0, rowspan=2)
            else:
                pad_view.grid(row=0 if view == "top" else 1, column=1)
            self.pad_views.append(pad_view)

        frame = ttk.Frame(self, padding=(6, 0, 6, 6))
        frame.pack(fill="both", expand=True)
        self.log = tk.Text(frame, height=12, bg="#0d0f12", fg="#c9d1d9", font=(fonts.mono, 9),
                           state="disabled", wrap="none")
        scroll = ttk.Scrollbar(frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

        if log_error:
            self.write(f"File logging disabled: {log_error}")
        else:
            self.write(f"Logging to {self.log_path}")
        if self.sdl_error:
            # event polling would raise without SDL's video subsystem, so don't start it
            self.write(self.sdl_error)
            self.info_vars["Note"].set(self.sdl_error)
            return
        self.refresh()
        self.after(self.POLL_MS, self.poll)

    def destroy(self):
        if self.log_file:
            self.log_file.close()
            self.log_file = None
        shutdown_sdl()
        super().destroy()

    def refresh(self):
        """Rebuild the device list; keeps the current selection if it's still connected."""
        old_ids = [p.id for p in self.pads]
        self.pads = [Pad(i) for i in range(pygame.joystick.get_count())]
        ids = [p.id for p in self.pads]
        if ids == old_ids and self.current:
            return
        self.choice["values"] = [f"{p.name}  (#{p.id})" for p in self.pads] or ["No gamepad found"]
        current_id = self.current.id if self.current else None
        self.current = next((p for p in self.pads if p.id == current_id), self.pads[0] if self.pads else None)
        self.choice.current(self.pads.index(self.current) if self.current else 0)
        self.write(f"Found {len(self.pads)} gamepad(s): " + ", ".join(p.name for p in self.pads)
                   if self.pads else "No gamepad found - waiting for one to be connected")
        self.select(self.current)

    def select(self, pad):
        self.current, self.last_line = pad, None
        for view in self.pad_views:
            view.update_state(PadState())  # clear highlights from the previous pad
        details = pad.info() if pad else {"Note": "No gamepad connected"}
        if pad and not pad.ctrl:
            details["Note"] = (details["Note"] + " Unknown layout: the picture can't follow this pad; "
                               "raw button/axis numbers are shown in the log.").strip()
        for field in self.INFO_FIELDS:
            self.info_vars[field].set(details.get(field) or "—")
        if pad:
            self.write(f"Watching {pad.name}")

    def on_select(self, _event):
        if self.pads:
            self.select(self.pads[self.choice.current()])

    def poll(self):
        # get() drains the whole queue (and updates readings); only plug/unplug events matter here
        events = [e for e in pygame.event.get() if e.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED)]
        if events:
            self.refresh()  # logs the new device list only if it actually changed
        if self.current:
            s = self.current.read()
            if s:
                for view in self.pad_views:
                    view.update_state(s)
                line = format_button_line(s)
            else:
                line = self.current.read_raw()
            if line != self.last_line:
                self.write(line)
                self.last_line = line
        self.after(self.POLL_MS, self.poll)

    def write(self, msg):
        self.log.configure(state="normal")
        line = f"{datetime.now():%H:%M:%S.%f}"[:-3] + f"  {msg}\n"
        if self.log_file:
            self.log_file.write(line)
        self.log.insert("end", line)
        lines = int(self.log.index("end-1c").split(".")[0])
        if lines > self.MAX_LOG_LINES:
            self.log.delete("1.0", f"{lines - self.MAX_LOG_LINES}.0")
        self.log.see("end")
        self.log.configure(state="disabled")
