import pygame
import pytest

from gamepad_viewer import backend
from gamepad_viewer.backend import Pad, parse_guid, state_from_sdl

AX = {
    "lx": pygame.CONTROLLER_AXIS_LEFTX, "ly": pygame.CONTROLLER_AXIS_LEFTY,
    "rx": pygame.CONTROLLER_AXIS_RIGHTX, "ry": pygame.CONTROLLER_AXIS_RIGHTY,
    "lt": pygame.CONTROLLER_AXIS_TRIGGERLEFT, "rt": pygame.CONTROLLER_AXIS_TRIGGERRIGHT,
}


def make_state(pressed=(), **axes):
    vals = {AX[k]: v for k, v in axes.items()}
    return state_from_sdl(lambda b: b in pressed, lambda a: vals.get(a, 0))


@pytest.mark.parametrize("sdl,expected", [(0, -1), (-1, 0), (-32768, 32767), (32767, -32768)])
def test_y_axes_inverted(sdl, expected):
    s = make_state(ly=sdl, ry=sdl)
    assert s.ly == expected
    assert s.ry == expected


def test_x_axes_passthrough():
    s = make_state(lx=1234, rx=-4321)
    assert (s.lx, s.rx) == (1234, -4321)


@pytest.mark.parametrize("sdl,expected", [(0, 0), (16384, 127), (32767, 255)])
def test_triggers_scaled(sdl, expected):
    s = make_state(lt=sdl, rt=sdl)
    assert s.lt == expected
    assert s.rt == expected


def test_button_bitmask():
    s = make_state(pressed={pygame.CONTROLLER_BUTTON_A, pygame.CONTROLLER_BUTTON_DPAD_UP,
                            pygame.CONTROLLER_BUTTON_GUIDE})
    assert s.btn == 0x1 | 0x1000 | 0x400


def test_no_buttons():
    assert make_state().btn == 0


def test_all_buttons_distinct_bits():
    assert len(set(backend.SDL_TO_BIT.values())) == len(backend.SDL_TO_BIT)


def test_parse_guid_xbox360():
    assert parse_guid("0300b9695e0400008e02000000007200") == (3, 0x045E, 0x028E, 0)


class StubJoy:
    def __init__(self, guid_hex, axes=2, buttons=4, hats=1, power="wired"):
        self._guid, self._n = guid_hex, (axes, buttons, hats)
        self._power = power
        self.axis_vals, self.pressed, self.hat_vals = [], [], []

    def get_guid(self): return self._guid
    def get_numaxes(self): return self._n[0]
    def get_numbuttons(self): return self._n[1]
    def get_numhats(self): return self._n[2]
    def get_power_level(self): return self._power
    def get_axis(self, i): return self.axis_vals[i]
    def get_button(self, i): return i in self.pressed
    def get_hat(self, i): return self.hat_vals[i]


class StubCtrl:
    name = "Xbox 360 Controller"


def guid(bus, vid, pid, ver=0):
    parts = (bus, 0, vid, 0, pid, 0, ver, 0)
    return b"".join(p.to_bytes(2, "little") for p in parts).hex()


def make_pad(joy, ctrl=None, name="Test Pad"):
    p = Pad.__new__(Pad)
    p.joy, p.ctrl, p.name, p.id = joy, ctrl, name, 0
    return p


def test_info_xbox360_emulation_note():
    info = make_pad(StubJoy(guid(3, 0x045E, 0x028E)), StubCtrl()).info()
    assert "Xbox 360" in info["Note"]
    assert info["Vendor : Product"] == "045E : 028E"
    assert info["Connection"] == "USB"
    assert info["Layout"] == "Xbox 360 Controller"
    assert info["Firmware version"] == "not exposed"
    assert info["Serial number"] == "not exposed"
    assert info["Inputs"] == "2 axes, 4 buttons, 1 hats"
    assert info["Power"] == "wired"
    assert info["Device version"] == "not reported"


def test_info_other_device_no_note():
    info = make_pad(StubJoy(guid(3, 0x054C, 0x09CC, 0x0100)), StubCtrl()).info()
    assert info["Note"] == ""
    assert info["Device version"] == "0100"


def test_info_vid_zero_not_reported():
    info = make_pad(StubJoy(guid(3, 0, 0)), StubCtrl()).info()
    assert info["Vendor : Product"] == "not reported"


def test_info_unknown_bus():
    assert make_pad(StubJoy(guid(0x11, 1, 2))).info()["Connection"] == "bus 0x11"


def test_info_bluetooth_bus():
    assert make_pad(StubJoy(guid(5, 1, 2))).info()["Connection"] == "Bluetooth"


def test_info_layout_without_ctrl():
    info = make_pad(StubJoy(guid(3, 1, 2)), ctrl=None).info()
    assert info["Layout"] == "not in SDL database (raw input only)"


def test_read_none_without_ctrl():
    assert make_pad(StubJoy(guid(3, 1, 2))).read() is None


def test_read_raw_format():
    j = StubJoy(guid(3, 1, 2), axes=2, buttons=4, hats=1)
    j.axis_vals, j.pressed, j.hat_vals = [0.5, -1.0], [1, 3], [(0, 1)]
    assert make_pad(j).read_raw() == "raw axes=[16384, -32767] buttons=[1, 3] hats=[(0, 1)]"


def test_init_sdl_and_shutdown():
    # SDL_VIDEODRIVER=dummy from conftest, so this works headless with no gamepad.
    assert backend.init_sdl() is None
    backend.shutdown_sdl()


def test_pad_name_control_chars_sanitised(monkeypatch):
    class NamedJoy:
        def get_name(self):
            return "Evil\nPad\x1b[31m"

        def get_instance_id(self):
            return 7

    monkeypatch.setattr(pygame.joystick, "Joystick", lambda i: NamedJoy())
    monkeypatch.setattr(backend.sdl_controller, "is_controller", lambda i: False)
    p = Pad(0)
    assert p.name == "Evil?Pad?[31m"
    assert p.name.isprintable() and "\n" not in p.name
