"""Font selection with cross-platform fallbacks."""
import tkinter.font
from collections import namedtuple

Fonts = namedtuple("Fonts", "ui mono")

UI_CHAIN = ("Segoe UI", "Helvetica Neue", "Helvetica", "DejaVu Sans")
MONO_CHAIN = ("Consolas", "Menlo", "DejaVu Sans Mono")


def pick_font(candidates, available, default):
    """First candidate present in `available`, else `default`."""
    for name in candidates:
        if name in available:
            return name
    return default


def resolve_fonts(root):
    available = set(tkinter.font.families(root))
    return Fonts(ui=pick_font(UI_CHAIN, available, "TkDefaultFont"),
                 mono=pick_font(MONO_CHAIN, available, "TkFixedFont"))
