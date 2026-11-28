from gamepad_viewer.backend import PadState
from gamepad_viewer.layout import BUTTONS, format_button_line


def test_empty():
    assert format_button_line(PadState()) == "btn=[] L=(0,0) R=(0,0) LT=0 RT=0"


def test_single():
    assert format_button_line(PadState(btn=0x1000)) == "btn=[A] L=(0,0) R=(0,0) LT=0 RT=0"


def test_ordering_by_bit_value():
    # UP (0x1) sorts before A (0x1000) regardless of how the mask was built.
    assert "btn=[UP+A]" in format_button_line(PadState(btn=0x1000 | 0x1))


def test_full_string():
    s = PadState(btn=0x1 | 0x400 | 0x8000, lt=255, rt=12, lx=-5, ly=300, rx=32767, ry=-32768)
    assert format_button_line(s) == "btn=[UP+HOME+Y] L=(-5,300) R=(32767,-32768) LT=255 RT=12"


def test_all_buttons():
    s = PadState(btn=sum(BUTTONS))
    assert format_button_line(s).split("]")[0] == "btn=[" + "+".join(BUTTONS[b] for b in sorted(BUTTONS))
