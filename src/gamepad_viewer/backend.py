"""SDL/pygame access: device state, GUID parsing and subsystem init/shutdown."""
import os
import sys
from dataclasses import dataclass

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
# Lets SDL keep delivering joystick input while another window (the Tk window) has focus.
os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
import pygame  # noqa: E402
from pygame._sdl2 import controller as sdl_controller  # noqa: E402


@dataclass
class PadState:
    """Normalised to XInput conventions so the layout code is shared with v1."""
    btn: int = 0
    lt: int = 0
    rt: int = 0
    lx: int = 0
    ly: int = 0
    rx: int = 0
    ry: int = 0


SDL_TO_BIT = {pygame.CONTROLLER_BUTTON_DPAD_UP: 0x1, pygame.CONTROLLER_BUTTON_DPAD_DOWN: 0x2,
              pygame.CONTROLLER_BUTTON_DPAD_LEFT: 0x4, pygame.CONTROLLER_BUTTON_DPAD_RIGHT: 0x8,
              pygame.CONTROLLER_BUTTON_START: 0x10, pygame.CONTROLLER_BUTTON_BACK: 0x20,
              pygame.CONTROLLER_BUTTON_LEFTSTICK: 0x40, pygame.CONTROLLER_BUTTON_RIGHTSTICK: 0x80,
              pygame.CONTROLLER_BUTTON_LEFTSHOULDER: 0x100, pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: 0x200,
              pygame.CONTROLLER_BUTTON_GUIDE: 0x400, pygame.CONTROLLER_BUTTON_A: 0x1000,
              pygame.CONTROLLER_BUTTON_B: 0x2000, pygame.CONTROLLER_BUTTON_X: 0x4000,
              pygame.CONTROLLER_BUTTON_Y: 0x8000}
BUS_TYPES = {0x03: "USB", 0x05: "Bluetooth", 0x06: "Virtual"}


def state_from_sdl(get_button, get_axis):
    """Build a PadState from SDL-style accessors (callable per button / per axis)."""
    s = PadState(btn=sum(bit for b, bit in SDL_TO_BIT.items() if get_button(b)))
    ax = get_axis
    s.lx, s.rx = ax(pygame.CONTROLLER_AXIS_LEFTX), ax(pygame.CONTROLLER_AXIS_RIGHTX)
    # SDL: +Y is down; XInput (and v1's logs): +Y is up. SDL flips XInput's Y with ~y, so undo with ~y.
    s.ly = ~ax(pygame.CONTROLLER_AXIS_LEFTY)
    s.ry = ~ax(pygame.CONTROLLER_AXIS_RIGHTY)
    s.lt = ax(pygame.CONTROLLER_AXIS_TRIGGERLEFT) * 255 // 32767
    s.rt = ax(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) * 255 // 32767
    return s


def parse_guid(guid_hex):
    """(bus, vid, pid, ver) from an SDL GUID hex string (little-endian 16-bit words at 0/4/8/12)."""
    g = bytes.fromhex(guid_hex)
    word = lambda i: int.from_bytes(g[i:i + 2], "little")  # noqa: E731
    return word(0), word(4), word(8), word(12)


class Pad:
    """One connected device. `ctrl` is set when SDL's database knows its layout."""

    def __init__(self, index):
        self.joy = pygame.joystick.Joystick(index)
        self.ctrl = sdl_controller.Controller(index) if sdl_controller.is_controller(index) else None
        self.id = self.joy.get_instance_id()
        # device names come from the hardware; strip control chars so they can't inject into the UI/log
        self.name = "".join(ch if ch.isprintable() else "?" for ch in self.joy.get_name())

    def read(self):
        """PadState for mapped pads, None for unmapped ones (use read_raw)."""
        if not self.ctrl:
            return None
        return state_from_sdl(self.ctrl.get_button, self.ctrl.get_axis)

    def read_raw(self):
        j = self.joy
        axes = [round(j.get_axis(i) * 32767) for i in range(j.get_numaxes())]
        pressed = [i for i in range(j.get_numbuttons()) if j.get_button(i)]
        hats = [j.get_hat(i) for i in range(j.get_numhats())]
        return f"raw axes={axes} buttons={pressed} hats={hats}"

    def info(self):
        bus, vid, pid, ver = parse_guid(self.joy.get_guid())
        j = self.joy
        return {
            "Name": self.name,
            "Layout": self.ctrl.name if self.ctrl else "not in SDL database (raw input only)",
            "Connection": BUS_TYPES.get(bus, f"bus 0x{bus:02x}"),
            "Vendor : Product": f"{vid:04X} : {pid:04X}" if vid else "not reported",
            "Device version": f"{ver:04X}" if ver else "not reported",
            "Firmware version": "not exposed",
            "Serial number": "not exposed",
            "Inputs": f"{j.get_numaxes()} axes, {j.get_numbuttons()} buttons, {j.get_numhats()} hats",
            "Power": j.get_power_level(),
            "SDL GUID": j.get_guid(),
            "Note": ("Pad presents itself as a Microsoft Xbox 360 controller, so the IDs are the "
                     "emulated ones, not the real model." if (vid, pid) == (0x045E, 0x028E) else ""),
        }


def init_sdl():
    """Start the SDL subsystems. Returns None on success, or an error string if SDL could not start.

    pygame.event.get()/pump() raise "video system not initialized" without display.init()
    (verified on Windows), so the event loop needs it everywhere. On macOS the display init is
    guarded because it can conflict with Tk's Cocoa main-thread handling; a failure is reported
    rather than crashing. On other platforms it is called unguarded, as before.
    """
    if sys.platform == "darwin":
        try:
            pygame.display.init()
        except pygame.error as e:
            return f"SDL could not start on this macOS setup ({e})"
    else:
        pygame.display.init()  # SDL needs the video subsystem for device events; no window is opened
    pygame.joystick.init()
    sdl_controller.init()
    return None


def shutdown_sdl():
    pygame.quit()
