from . import aerox3_wireless_gen2_wired

# Unlike other wireless mice, only the buttons mapping command differs between
# wired and 2.4 GHz modes.

profile = {
    "name": "SteelSeries Aerox 3 Wireless Gen 2",
    "models": [
        {
            "name": "SteelSeries Aerox 3 Wireless Gen 2 (2.4 GHz wireless mode)",
            "vendor_id": 0x1038,
            "product_id": 0x1890,
            "endpoint": 3,
        },
    ],
    "settings": {
        **aerox3_wireless_gen2_wired.profile["settings"],
        "buttons_mapping": {
            **aerox3_wireless_gen2_wired.profile["settings"]["buttons_mapping"],
            "command": [0x6A],
        },
    },
    # See rivalcfg/lighting.py
    "live_lighting": {
        "zones": ["z1_color", "z2_color", "z3_color"],
        "link_command": [0xBC],
    },
    "battery_level": aerox3_wireless_gen2_wired.profile["battery_level"],
    "save_command": aerox3_wireless_gen2_wired.profile["save_command"],
}
