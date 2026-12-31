from .. import usbhid

# NOTE: Despite its name, this mouse does not use the same protocol as the first
# generation of the Aerox 3 Wireless:
#
# * DPIs are sent as raw values (no sensor-specific lookup table), with a
#   lift-off distance for each preset,
# * the polling rate command takes two values: 2.4 GHz mode and wired mode.
#
# Protocol information comes from two projects:
#
# * https://github.com/3efeoyunda1/steelseries-linux (DPI, polling rate, battery
#   and save commands; it uses the same command bytes in wired and 2.4 GHz modes),
# * https://github.com/OpenMouse-Project/mouse-protocol (buttons mapping and
#   polling rate delay, from the SteelSeries GG device specifications).
#
# The format of the illumination commands was found by testing them on a real
# device (2.4 GHz mode). The effects stored in the mouse are not implemented, as
# the format of their command is unknown.

_PACKET_LENGTH = 64
_READBACK_LENGTH = 64  # The mouse acknowledges each command
# <brightness> <idle brightness> <smart lighting> <unknown> <dim timer (ms, LE32)>
_LIGHTING_SETTINGS = {
    "read_command": [0xA3],
    "packet_length": _PACKET_LENGTH,
    "default": [0x0F, 0x08, 0x01, 0x00, 0x30, 0x75, 0x00, 0x00],
}
_DPI_RANGE = [50, 26000, 50]


profile = {
    "name": "SteelSeries Aerox 3 Wireless Gen 2",
    "models": [
        {
            "name": "SteelSeries Aerox 3 Wireless Gen 2 (wired mode)",
            "vendor_id": 0x1038,
            "product_id": 0x1892,
            "endpoint": 3,
        },
    ],
    "settings": {
        "sensitivity": {
            "label": "Sensitivity presets",
            "description": "Set sensitivity presets (DPI)",
            "cli": ["-s", "--sensitivity"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x6D],
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "value_type": "multidpi_range_choice_xy",
            "input_range": _DPI_RANGE,
            "output_choices": {
                dpi: dpi
                for dpi in range(_DPI_RANGE[0], _DPI_RANGE[1] + 1, _DPI_RANGE[2])
            },
            "xy_mapping": "xyxy",
            "dpi_length_byte": 2,
            "first_preset": 0,
            "max_preset_count": 5,
            "preset_suffix": [0x00],  # Lift-off distance (0 = low, 1 = high)
            "default": "400, 800, 1600, 2400, 3200",
        },
        "polling_rate": {
            "label": "Polling rate",
            "description": "Set polling rate (Hz, limited to 1000 Hz in wired mode)",
            "cli": ["-p", "--polling-rate"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x6B],
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "command_delay": 0.3,
            "value_type": "choice",
            # [2.4 GHz mode, wired mode]
            "choices": {
                125: [0x05, 0x05],
                250: [0x04, 0x04],
                500: [0x03, 0x03],
                1000: [0x02, 0x02],
                2000: [0x01, 0x02],
                4000: [0x00, 0x02],
            },
            "default": 1000,
        },
        "z1_color": {
            "label": "Strip top LED color",
            "description": "Set the color of the top LED",
            "cli": ["--top-color", "--z1"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x61, 0x01, 0x00],
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "value_type": "rgbcolor",
            "default": "red",
        },
        "z2_color": {
            "label": "Strip middle LED color",
            "description": "Set the color of the middle LED",
            "cli": ["--middle-color", "--z2"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x61, 0x01, 0x01],
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "value_type": "rgbcolor",
            "default": "lime",
        },
        "z3_color": {
            "label": "Strip bottom LED color",
            "description": "Set the color of the bottom LED",
            "cli": ["--bottom-color", "--z3"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x61, 0x01, 0x02],
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "value_type": "rgbcolor",
            "default": "blue",
        },
        "led_brightness": {
            "label": "LED brightness",
            "description": "Set the brightness of the LEDs",
            "cli": ["-l", "--led-brightness"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x63],
            "shared_command": {**_LIGHTING_SETTINGS, "offset": 0},
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "value_type": "range",
            "input_range": [0, 15, 1],
            "output_range": [0x00, 0x0F, 1],
            "default": 15,
        },
        "idle_brightness": {
            "label": "LED idle brightness",
            "description": "Set the brightness of the LEDs when the mouse is not used (0 = off)",
            "cli": ["--idle-brightness"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x63],
            "shared_command": {**_LIGHTING_SETTINGS, "offset": 1},
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "value_type": "range",
            "input_range": [0, 15, 1],
            "output_range": [0x00, 0x0F, 1],
            "default": 8,
        },
        "smart_lighting": {
            "label": "Smart lighting",
            "description": "Turn the LEDs off while the mouse is moving",
            "cli": ["--smart-lighting"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x63],
            "shared_command": {**_LIGHTING_SETTINGS, "offset": 2},
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "value_type": "choice",
            "choices": {
                "off": 0x00,
                "on": 0x01,
            },
            "default": "on",
        },
        "dim_timer": {
            "label": "Dim timer",
            "description": "Set the IDLE time before using the idle brightness (seconds)",
            "cli": ["-T", "--dim-timer"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x63],
            "shared_command": {**_LIGHTING_SETTINGS, "offset": 4},
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "value_type": "range",
            "input_range": [1, 1200, 1],
            "output_range": [1000, 1200000, 1000],
            "range_length_byte": 4,
            "default": 30,
        },
        "buttons_mapping": {
            "label": "Buttons mapping",
            "description": "Set the mapping of the buttons",
            "cli": ["-b", "--buttons"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x2A],
            "packet_length": _PACKET_LENGTH,
            "readback_length": _READBACK_LENGTH,
            "value_type": "buttons",
            # fmt: off
            "buttons": {
                "Button1":    {"id": 0x01, "offset": 0x00, "default": "button1"},
                "Button2":    {"id": 0x02, "offset": 0x05, "default": "button2"},
                "Button3":    {"id": 0x03, "offset": 0x0A, "default": "button3"},
                "Button4":    {"id": 0x04, "offset": 0x0F, "default": "button4"},
                "Button5":    {"id": 0x05, "offset": 0x14, "default": "button5"},
                "Button6":    {"id": 0x06, "offset": 0x19, "default": "dpi"},
                "ScrollUp"  : {"id": 0x31, "offset": 0x1E, "default": "scrollup"},
                "ScrollDown": {"id": 0x32, "offset": 0x23, "default": "scrolldown"},
            },
            "button_field_length": 5,
            "button_disable":     0x00,
            "button_keyboard":    0x51,
            "button_multimedia":  0x61,
            "button_dpi_switch":  0x30,
            "button_scroll_up":   None,
            "button_scroll_down": None,
            # fmt: on
            "default": "buttons(button1=button1; button2=button2; button3=button3; button4=button4; button5=button5; button6=dpi; scrollup=scrollup; scrolldown=scrolldown; layout=qwerty)",
        },
    },
    # See rivalcfg/lighting.py
    "live_lighting": {
        "zones": ["z1_color", "z2_color", "z3_color"],
    },
    # Response: <command> <is_charging> <level>, level is 0xFF when unavailable
    "battery_level": {
        "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
        "command": [0x92],
        "packet_length": _PACKET_LENGTH,
        "response_length": 3,
        "is_charging": lambda data: bool(data[1]),
        "level": lambda data: int(data[2]),
    },
    "save_command": {
        "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
        "command": [0x11, 0x00],
        "packet_length": _PACKET_LENGTH,
        "readback_length": _READBACK_LENGTH,
    },
}
