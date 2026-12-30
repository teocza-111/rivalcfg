import pytest

from rivalcfg import mouse, mouse_settings, usbhid
from rivalcfg.devices import aerox3_wireless_gen2_wired, aerox3_wireless_gen2_wireless


@pytest.mark.parametrize(
    "profile",
    [aerox3_wireless_gen2_wired.profile, aerox3_wireless_gen2_wireless.profile],
)
@pytest.mark.parametrize(
    "response,expected",
    [
        ([0x92, 0x00, 0x14], {"is_charging": False, "level": 20}),
        ([0x92, 0x01, 0x64], {"is_charging": True, "level": 100}),
        ([0x92, 0x00, 0xFF], {"is_charging": None, "level": None}),
        ([], {"is_charging": None, "level": None}),
    ],
)
def test_battery_response(profile, response, expected):
    device = usbhid.FakeDevice()
    device.read = lambda max_length, timeout_ms=0: response[:max_length]
    settings = mouse_settings.FakeMouseSettings(0x1038, 0xBAAD, profile)
    assert mouse.Mouse(device, profile, settings).battery == expected
