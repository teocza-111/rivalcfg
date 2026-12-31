import pytest

from rivalcfg import mouse, mouse_settings, usbhid
from rivalcfg.devices import aerox3_wireless_gen2_wireless

PROFILE = aerox3_wireless_gen2_wireless.profile


class FakeAerox(usbhid.FakeDevice):
    """Behaves like the real mouse for the lighting settings commands."""

    def __init__(self, answers=True):
        super().__init__()
        self.answers = answers
        self.values = bytes.fromhex("0f 08 00 00 30 75 00 00")
        self.written = []
        self.responses = [[0x61, 0x00]]  # Unrelated report

    def write(self, data):
        self.written.append(data[1])
        if data[1] == 0x63:
            self.values = bytes(data[2:10])
        if self.answers:
            self.responses.append([data[1], *self.values])

    def read(self, max_length, timeout_ms=0):
        return self.responses.pop(0) if self.responses else []


def make_mouse(device):
    settings = mouse_settings.FakeMouseSettings(0x1038, 0xBAAD, PROFILE)
    return mouse.Mouse(device, PROFILE, settings)


def test_other_lighting_settings_are_kept():
    device = FakeAerox()
    aerox = make_mouse(device)
    aerox.set_led_brightness(3)
    aerox.set_smart_lighting("on")
    aerox.set_idle_brightness(0)
    aerox.set_dim_timer(5)
    assert device.values == bytes.fromhex("03 00 01 00 88 13 00 00")


def test_nothing_is_written_when_current_settings_are_unknown(monkeypatch):
    monkeypatch.delenv("RIVALCFG_DRY", raising=False)
    device = FakeAerox(answers=False)
    with pytest.raises(IOError):
        make_mouse(device).set_led_brightness(3)
    assert 0x63 not in device.written
