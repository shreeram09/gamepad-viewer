"""Image-backed controller views and the log-line formatter."""
from pathlib import Path
import tkinter as tk

BUTTONS = {0x1: "UP", 0x2: "DOWN", 0x4: "LEFT", 0x8: "RIGHT", 0x10: "START",
           0x20: "BACK", 0x40: "LS", 0x80: "RS", 0x100: "LB", 0x200: "RB",
           0x400: "HOME", 0x1000: "A", 0x2000: "B", 0x4000: "X", 0x8000: "Y"}

HOT, DISABLED = "#ffb300", "#8a93a6"


def format_button_line(s):
    b = "+".join(n for bit, n in sorted(BUTTONS.items()) if s.btn & bit)
    return f"btn=[{b}] L=({s.lx},{s.ly}) R=({s.rx},{s.ry}) LT={s.lt} RT={s.rt}"


class PadCanvas(tk.Canvas):
    """Fixed Controller artwork with overlays for OS-reported inputs."""
    KNOB_R, TRAVEL = 13, 13

    def __init__(self, master, fonts, view="front"):
        if view not in ("front", "top", "rear"):
            raise ValueError(f"Unknown controller view: {view}")
        super().__init__(master, bg="white", highlightthickness=0)
        self.ui_font = fonts.ui
        self.items, self.stick_centres, self.trigger_bars = {}, {}, {}
        self.image = tk.PhotoImage(master=self, file=Path(__file__).with_name("images") / f"{view}.png")
        self.configure(width=self.image.width(), height=self.image.height())
        if view == "front":
            self._front_view()
        elif view == "top":
            self._top_view()
        else:
            self._rear_view()
        self.background = self.create_image(0, 0, image=self.image, anchor="nw")
        self.tag_lower(self.background)

    def _front_view(self):
        self._stick("L", 218, 149)
        self._stick("R", 386, 217)
        for name, x, y in (("Y", 437, 126), ("A", 437, 181), ("X", 410, 154), ("B", 465, 154)):
            self.items[name] = self.create_oval(x - 12, y - 12, x + 12, y + 12,
                                                fill=HOT, stipple="gray50", outline="", state="hidden")
            self.create_text(x, y, text=name, font=(self.ui_font, 9, "bold"))
        for name, box in (("UP", (259, 189, 278, 206)), ("DOWN", (259, 226, 278, 243)),
                          ("LEFT", (241, 207, 258, 225)), ("RIGHT", (279, 207, 296, 225)),
                          ("HOME", (318, 108, 335, 124)), ("BACK", (286, 141, 303, 151)),
                          ("START", (349, 141, 367, 151))):
            self._region(name, box)
        self.create_text(320, 385, text="Front - Turbo/Vib are not separate OS inputs",
                         fill="#555555", font=(self.ui_font, 8))

    def _top_view(self):
        # Viewed from the rear: right shoulders appear on the left.
        for side, x in (("R", 113), ("L", 306)):
            self._region(side + "B", (x, 61, x + 62, 82))
            self._region(side + "T", (x, 99, x + 62, 132))
            self.items[side + "T_bar"] = self.create_rectangle(x, 137, x, 141, fill=HOT, width=0)
            self.trigger_bars[side] = (x, 137, 62)
        self.create_text(240, 185, text="Top", fill="#555555", font=(self.ui_font, 9))

    def _rear_view(self):
        for name, box in (("MR", (166, 137, 202, 157)), ("ML", (282, 137, 318, 157))):
            self.items[name] = self.create_rectangle(*box, fill=DISABLED, stipple="gray25", outline="")
        self.create_text(240, 267, text="Rear - ML/MR: mapped inputs only",
                         fill="#555555", font=(self.ui_font, 8))

    def _region(self, name, box):
        self.items[name] = self.create_rectangle(*box, fill=HOT, stipple="gray50",
                                                  outline="", state="hidden")

    def _stick(self, side, x, y):
        name, k = side + "S", self.KNOB_R
        self.items[name] = self.create_oval(x - k, y - k, x + k, y + k,
                                            fill=HOT, outline="", state="hidden")
        self.stick_centres[side] = (x, y)
        self.items[name + "_position"] = self.create_oval(x - 3, y - 3, x + 3, y + 3,
                                                          fill="#0078d4", outline="")

    def update_state(self, s):
        pressed = {n for bit, n in BUTTONS.items() if s.btn & bit}
        for name, item in self.items.items():
            if name in BUTTONS.values():
                self.itemconfigure(item, state="normal" if name in pressed else "hidden")
        for side, vx, vy in (("L", s.lx, s.ly), ("R", s.rx, s.ry)):
            if side not in self.stick_centres:
                continue
            x, y = self.stick_centres[side]
            x += vx / 32768 * self.TRAVEL
            y -= vy / 32768 * self.TRAVEL
            for suffix, radius in (("", self.KNOB_R), ("_position", 3)):
                self.coords(self.items[side + "S" + suffix],
                            x - radius, y - radius, x + radius, y + radius)
        for side, value in (("L", s.lt), ("R", s.rt)):
            if side not in self.trigger_bars:
                continue
            x, y, width = self.trigger_bars[side]
            self.coords(self.items[side + "T_bar"],
                        x, y, x + width * value / 255, y + 4)
            self.itemconfigure(self.items[side + "T"], state="normal" if value else "hidden")
