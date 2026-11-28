from gamepad_viewer.fonts import MONO_CHAIN, UI_CHAIN, pick_font

WINDOWS = {"Segoe UI", "Consolas", "Arial"}
MAC = {"Helvetica Neue", "Helvetica", "Menlo"}
LINUX = {"DejaVu Sans", "DejaVu Sans Mono", "Liberation Serif"}


def test_windows():
    assert pick_font(UI_CHAIN, WINDOWS, "TkDefaultFont") == "Segoe UI"
    assert pick_font(MONO_CHAIN, WINDOWS, "TkFixedFont") == "Consolas"


def test_macos():
    assert pick_font(UI_CHAIN, MAC, "TkDefaultFont") == "Helvetica Neue"
    assert pick_font(MONO_CHAIN, MAC, "TkFixedFont") == "Menlo"


def test_linux():
    assert pick_font(UI_CHAIN, LINUX, "TkDefaultFont") == "DejaVu Sans"
    assert pick_font(MONO_CHAIN, LINUX, "TkFixedFont") == "DejaVu Sans Mono"


def test_empty_gives_defaults():
    assert pick_font(UI_CHAIN, set(), "TkDefaultFont") == "TkDefaultFont"
    assert pick_font(MONO_CHAIN, [], "TkFixedFont") == "TkFixedFont"


def test_chain_priority():
    assert pick_font(("A", "B"), {"B", "A"}, "d") == "A"
