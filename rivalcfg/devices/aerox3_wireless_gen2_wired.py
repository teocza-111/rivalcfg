from .. import usbhid

# NOTE: Despite its name, this mouse does not use the same protocol as the first
# generation of the Aerox 3 Wireless:
#
# * DPIs are sent as raw values (no sensor-specific lookup table), with a
#   lift-off distance for each preset,
# * the polling rate command takes two values: 2.4 GHz mode and wired mode.
#
# Protocol information comes from the documentation of the OpenMouse project,
# based on the SteelSeries GG device specifications:
# https://github.com/OpenMouse-Project/mouse-protocol
#
# The illumination commands are known to exist but the format of their payload is
# not documented, so they are intentionally not implemented.

_DPI_RANGE = [100, 26000, 100]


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
            "command": [0x2D],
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
            "preset_suffix": [0x00],  # Lift-off distance (0 = factory default)
            "pad_presets": True,
            "default": "400, 800, 1600, 2400, 3200",
        },
        "polling_rate": {
            "label": "Polling rate",
            "description": "Set polling rate (Hz, limited to 1000 Hz in wired mode)",
            "cli": ["-p", "--polling-rate"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x2B],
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
        "buttons_mapping": {
            "label": "Buttons mapping",
            "description": "Set the mapping of the buttons",
            "cli": ["-b", "--buttons"],
            "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
            "command": [0x2A],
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
    # The first byte is a status with an unknown format, so the charging state is
    # not reported.
    "battery_level": {
        "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
        "command": [0x92],
        "response_length": 2,
        "level": lambda data: int(data[1]),
    },
    "save_command": {
        "report_type": usbhid.HID_REPORT_TYPE_OUTPUT,
        "command": [0x11, 0x00],
    },
}
