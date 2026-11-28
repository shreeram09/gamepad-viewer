"""Gamepad picture drawn on a Tk canvas, plus the log-line formatter."""
import tkinter as tk

BUTTONS = {0x1: "UP", 0x2: "DOWN", 0x4: "LEFT", 0x8: "RIGHT", 0x10: "START",
           0x20: "BACK", 0x40: "LS", 0x80: "RS", 0x100: "LB", 0x200: "RB",
           0x400: "HOME", 0x1000: "A", 0x2000: "B", 0x4000: "X", 0x8000: "Y"}

IDLE, HOT, BODY, OUTLINE, DISABLED = "#3a3f4b", "#ffb300", "#20232a", "#8a93a6", "#2b2e35"
ABXY_COLORS = {"A": "#3fb950", "B": "#f85149", "X": "#58a6ff", "Y": "#e3b341"}


def format_button_line(s):
    b = "+".join(n for bit, n in sorted(BUTTONS.items()) if s.btn & bit)
    return f"btn=[{b}] L=({s.lx},{s.ly}) R=({s.rx},{s.ry}) LT={s.lt} RT={s.rt}"


class PadCanvas(tk.Canvas):
    """Controller layout (front view + shoulders) drawn on a canvas."""
    STICK_R, KNOB_R, TRAVEL = 36, 15, 20

    def __init__(self, master, fonts):
        super().__init__(master, width=640, height=380, bg="#14161a", highlightthickness=0)
        self.ui_font = fonts.ui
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
        self.create_text(320, 345, text="Turbo / Vib / ML / MR are not reported to the OS "
                         "(ML/MR show as their mapped button)", fill="#6b7280", font=(self.ui_font, 8))

    def _rect(self, name, x1, y1, x2, y2, text="", font=8, fill=IDLE):
        self.items[name] = self.create_rectangle(x1, y1, x2, y2, fill=fill, outline=OUTLINE)
        self.idle[name] = fill
        if text:
            self.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=text, fill="white",
                             font=(self.ui_font, font, "bold"))

    def _oval(self, name, x, y, r, text="", text_fill="white"):
        self.items[name] = self.create_oval(x - r, y - r, x + r, y + r, fill=IDLE, outline=OUTLINE)
        self.idle[name] = IDLE
        if text:
            self.create_text(x, y, text=text, fill=text_fill, font=(self.ui_font, 10, "bold"))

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
