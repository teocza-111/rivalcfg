"""
This module animates the LEDs of the mice that accept colors sent continuously.

Effects are computed on the computer, then each frame is sent to the mouse. The
colors are never saved in the mouse, so this must keep running to display an
animation or to restore the colors after the mouse is turned off and on.

Mice that support this have a ``live_lighting`` section in their profile::

    "live_lighting": {
        # The color settings of each zone, from the first one to the last one
        "zones": ["z1_color", "z2_color", "z3_color"],
        # Command that tells whether the mouse is reachable (optional). Expected
        # response: <command> <0|1>. Only for wireless modes: profiles with this
        # command follow the "wireless" option of the lighting config.
        "link_command": [0xBC],
    },
"""

import colorsys
import json
import math
import os
import threading
import time

from . import devices
from . import helpers
from . import usbhid
from .color_helpers import is_color, parse_color_string
from .mouse_settings import get_xdg_config_home

#: Available effects and the number of colors they use
EFFECTS = {
    "static": 3,
    "breathing": 3,
    "blink": 3,
    "color-wave": 3,
    "rainbow-wave": 0,
    "rainbow-cycle": 0,
    "off": 0,
}

#: What to do in wireless mode, as sending frames continuously and keeping the
#: LEDs on drain the battery
#: ("built-in" lets the mouse play its own effect)
WIRELESS_MODES = ("off", "built-in", "static", "animate")

DEFAULT_CONFIG = {
    "effect": "rainbow-wave",
    "colors": ["#ff0000", "#00ff00", "#0000ff"],
    "speed": 40,
    "brightness": 100,
    "reverse": False,
    "wireless": "off",
}

FRAME_DURATION = 1 / 15
_ACK_TIMEOUT_MS = 50
_LINK_CHECK_INTERVAL = 5
_DEVICE_CHECK_INTERVAL = 2


def get_config_path():
    """Returns the path of the lighting config file.

    :rtype: str
    """
    return os.path.join(get_xdg_config_home(), "rivalcfg", "lighting.json")


def normalize_config(config):
    """Checks a lighting config and fills the missing values.

    :param dict config: The config to check.
    :raise ValueError: The config is not valid.
    :rtype: dict

    >>> normalize_config({"effect": "static", "colors": ["red", "#0f0", "00f"]})
    {'effect': 'static', 'colors': ['#ff0000', '#00ff00', '#0000ff'], ...}
    >>> normalize_config({"effect": "disco"})
    Traceback (most recent call last):
        ...
    ValueError: unknown effect
    """
    if not isinstance(config, dict):
        raise ValueError("the config must be an object")
    config = {**DEFAULT_CONFIG, **config}

    if not isinstance(config["effect"], str) or config["effect"] not in EFFECTS:
        raise ValueError("unknown effect")

    colors = config["colors"]
    if (
        not isinstance(colors, list)
        or len(colors) != 3
        or not all(isinstance(color, str) and is_color(color) for color in colors)
    ):
        raise ValueError("three valid colors are required")

    for name, minimum in (("speed", 1), ("brightness", 0)):
        value = config[name]
        if type(value) is not int or not minimum <= value <= 100:
            raise ValueError("%s must be between %i and 100" % (name, minimum))

    if type(config["reverse"]) is not bool:
        raise ValueError("reverse must be a boolean")

    if config["wireless"] not in WIRELESS_MODES:
        raise ValueError("unknown wireless mode")

    return {
        "effect": config["effect"],
        "colors": ["#%02x%02x%02x" % parse_color_string(color) for color in colors],
        "speed": config["speed"],
        "brightness": config["brightness"],
        "reverse": config["reverse"],
        "wireless": config["wireless"],
    }


def load_config():
    """Loads the config from the disk (default config if missing or invalid).

    :rtype: dict
    """
    try:
        with open(get_config_path(), "r") as file_:
            return normalize_config(json.load(file_))
    except (OSError, ValueError):
        return normalize_config({})


def save_config(config):
    """Saves the config to the disk.

    :param dict config: The config to save.
    """
    path = get_config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as file_:
        json.dump(config, file_, indent=2)
    os.replace(path + ".tmp", path)


def _mix(color1, color2, ratio):
    return [a + (b - a) * ratio for a, b in zip(color1, color2)]


def compute_frame(config, elapsed, zone_count=3):
    """Computes the color of each zone at the given time.

    :param dict config: The (normalized) lighting config.
    :param float elapsed: The time since the start of the effect (seconds).
    :param int zone_count: The number of zones of the mouse.
    :rtype: list[tuple[int, int, int]]

    >>> compute_frame(normalize_config({"effect": "static"}), 0)
    [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    """
    effect = config["effect"]
    colors = [parse_color_string(color) for color in config["colors"]]
    # From 12 s (speed = 1) to 0.8 s (speed = 100) per cycle
    period = 12 * (0.8 / 12) ** ((config["speed"] - 1) / 99)
    progress = elapsed / period
    direction = 1 if config["reverse"] else -1

    frame = []
    for zone in range(zone_count):
        color = colors[zone % len(colors)]
        level = config["brightness"] / 100

        if effect == "off":
            level = 0
        elif effect == "breathing":
            level *= (1 - math.cos(2 * math.pi * progress)) / 2
        elif effect == "blink":
            level *= progress % 1 < 0.5
        elif effect == "color-wave":
            position = (zone + direction * progress * len(colors)) % len(colors)
            index = int(position) % len(colors)
            color = _mix(colors[index], colors[(index + 1) % len(colors)], position % 1)
        elif effect in ("rainbow-wave", "rainbow-cycle"):
            offset = zone / zone_count / 2 if effect == "rainbow-wave" else 0
            hue = (offset + direction * progress) % 1
            color = [channel * 255 for channel in colorsys.hsv_to_rgb(hue, 1, 1)]

        frame.append(tuple(round(channel * level) for channel in color))
    return frame


def apply_wireless_mode(config):
    """Returns the config to use in wireless mode.

    :param dict config: The (normalized) lighting config.
    :rtype: dict
    """
    if config["wireless"] == "animate":
        return config
    if config["wireless"] == "off" or config["effect"] == "off":
        return {**config, "effect": "off"}
    colors = config["colors"]
    if EFFECTS[config["effect"]] == 0:  # The effect does not use these colors
        colors = DEFAULT_CONFIG["colors"]
    return {**config, "effect": "static", "colors": colors}


def _get_hid_module():
    # The default backend of hidapi on Linux (libusb) takes the exclusive control
    # of the device, and the system sees it as unplugged and plugged again each
    # time it is used. This is not acceptable for a long-running program.
    try:
        import hidraw

        return hidraw
    except ImportError:
        return usbhid.hid


def find_device(hid):
    """Finds the first plugged mouse that supports live lighting. The wired mode
    is preferred, as a mouse does not use its receiver when it is wired.

    :param hid: The HID module to use.
    :return: ``(profile, path)`` or ``None``.
    """
    supported = [p for p in devices.PROFILES.values() if "live_lighting" in p]
    supported.sort(key=lambda p: "link_command" in p["live_lighting"])
    for profile in supported:
        for interface in hid.enumerate(profile["vendor_id"], profile["product_id"]):
            if interface["interface_number"] == profile["endpoint"]:
                return profile, interface["path"]
    return None


class LightingEngine:
    """Sends the frames of the current effect to the mouse, handling mice being
    plugged, unplugged, turned off and turned on.

    :param dict config: The initial (normalized) config.
    :param hid: The HID module to use (optional).
    """

    def __init__(self, config, hid=None):
        self._hid = hid or _get_hid_module()
        self._config = config
        self._wakeup = threading.Event()
        self._stopped = False
        self._start_time = None
        self._profile = None
        self._path = None
        self._device = None
        self._next_device_check = 0
        self._next_link_check = 0
        self._linked = False
        self._sent = {}
        self._resend_times = []
        #: Whether the mouse is used in wireless mode
        self.wireless = False
        #: Status that can be displayed to the user
        self.status = "disconnected"
        #: The last frame of the chosen effect (for preview)
        self.frame = []

    @property
    def config(self):
        return self._config

    @config.setter
    def config(self, config):
        self._config = config
        self._wakeup.set()

    def run(self):
        """Runs until :meth:`stop` is called."""
        while not self._stopped:
            started = time.monotonic()
            self._wakeup.clear()
            delay = self.step(started)
            self._wakeup.wait(max(0.001, delay - (time.monotonic() - started)))
        self._close()

    def stop(self):
        self._stopped = True
        self._wakeup.set()

    def step(self, now):
        """Does everything that must be done at the given time.

        :param float now: The current time (seconds).
        :return: The time to wait before the next step (seconds).
        :rtype: float
        """
        config = self._config
        if self._start_time is None:
            self._start_time = now
        elapsed = now - self._start_time
        self.frame = compute_frame(config, elapsed)

        try:
            if now >= self._next_device_check:
                self._next_device_check = now + _DEVICE_CHECK_INTERVAL
                self._check_device()
            if self._device:
                if now >= self._next_link_check:
                    self._next_link_check = now + _LINK_CHECK_INTERVAL
                    self._check_link(now)
                if self.wireless and config["wireless"] == "built-in":
                    self._sent = {}
                    return 0.25
                if self.wireless:
                    config = apply_wireless_mode(config)
                if self._linked:
                    self._send_frame(now, compute_frame(config, elapsed))
        except (OSError, ValueError):
            self._close()
            self.status = "error"

        if config["effect"] in ("static", "off"):
            return 0.25
        return FRAME_DURATION

    def _check_device(self):
        found = find_device(self._hid)
        if found is None:
            self._close()
            return
        profile, path = found
        if self._device and path == self._path:
            return
        self._close()
        device = self._hid.device()
        device.open_path(path)
        self._profile = profile
        self._path = path
        self._device = device
        self._next_link_check = 0
        self.wireless = "link_command" in profile["live_lighting"]

    def _check_link(self, now):
        command = self._profile["live_lighting"].get("link_command")
        linked = True
        if command:
            response = self._request(command)
            # No response: the state is unknown, assume that the mouse is there
            linked = not response or response[1] != 0
        if linked and not self._linked:
            # The mouse may not be ready immediately, so send the colors again later
            self._sent = {}
            self._resend_times = [now + 0.5, now + 2]
        self._linked = linked
        self.status = "connected" if linked else "asleep"

    def _send_frame(self, now, frame):
        if self._resend_times and now >= self._resend_times[0]:
            self._resend_times.pop(0)
            self._sent = {}
        zones = self._profile["live_lighting"]["zones"]
        for zone, color in zip(zones, frame):
            if self._sent.get(zone) != color:
                command = self._profile["settings"][zone]["command"]
                self._request(helpers.merge_bytes(command, list(color)))
                self._sent[zone] = color

    def _request(self, data):
        """Sends a command and returns its response (empty if none)."""
        packet = bytes([0x00, *data]).ljust(65, b"\x00")
        if self._device.write(packet) < 0:
            raise OSError("unable to write to the device")
        deadline = time.monotonic() + _ACK_TIMEOUT_MS / 1000
        while time.monotonic() < deadline:
            response = self._device.read(64, timeout_ms=_ACK_TIMEOUT_MS)
            if not response:
                break
            if response[0] == data[0]:
                return response
        return []

    def _close(self):
        if self._device:
            self._device.close()
        self._device = None
        self._path = None
        self._linked = False
        self.wireless = False
        self.status = "disconnected"
