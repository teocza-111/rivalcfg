import json
import threading
import urllib.error
import urllib.request

import pytest

from rivalcfg import lighting, lighting_editor

WIRED = 0x1892
RECEIVER = 0x1890


class FakeHid:
    """Simulates the hidraw module with an Aerox 3 Wireless Gen 2."""

    def __init__(self, *plugged):
        self.plugged = list(plugged)
        self.linked = True
        self.fail = False
        self.packets = []
        self.opened = []

    def enumerate(self, vendor_id, product_id):
        if product_id not in self.plugged:
            return []
        return [
            {"interface_number": i, "path": b"%x:%i" % (product_id, i)}
            for i in range(5)
        ]

    def device(self):
        return FakeHidDevice(self)

    def pop_colors(self):
        colors = [tuple(p[3:7]) for p in self.packets if p[1] == 0x61]
        self.packets.clear()
        return colors


class FakeHidDevice:
    def __init__(self, hid):
        self.hid = hid
        self.responses = []

    def open_path(self, path):
        self.hid.opened.append(path)

    def write(self, data):
        if self.hid.fail:
            return -1
        assert len(data) == 65
        self.hid.packets.append(data)
        self.responses.append([0x40, 0x01])  # unrelated report
        self.responses.append([data[1], int(self.hid.linked) if data[1] == 0xBC else 0])
        return len(data)

    def read(self, length, timeout_ms=0):
        return self.responses.pop(0) if self.responses else []

    def close(self):
        pass


def make_engine(hid, **config):
    config = {"wireless": "animate", **config}
    return lighting.LightingEngine(lighting.normalize_config(config), hid=hid)


RGB = [(0, 255, 0, 0), (1, 0, 255, 0), (2, 0, 0, 255)]


@pytest.mark.parametrize(
    "config",
    [
        [],
        {"effect": "nope"},
        {"effect": []},
        {"colors": ["red"]},
        {"colors": ["red", "blue", "notacolor"]},
        {"colors": ["red", "blue", 3]},
        {"speed": 0},
        {"speed": 101},
        {"speed": True},
        {"brightness": 1.5},
        {"reverse": 1},
        {"wireless": "nope"},
    ],
)
def test_invalid_config(config):
    with pytest.raises(ValueError):
        lighting.normalize_config(config)


@pytest.mark.parametrize("effect", lighting.EFFECTS)
@pytest.mark.parametrize("reverse", [False, True])
def test_effects_give_valid_colors(effect, reverse):
    config = lighting.normalize_config({"effect": effect, "reverse": reverse})
    frames = [lighting.compute_frame(config, i / 15) for i in range(300)]
    for frame in frames:
        assert len(frame) == 3
        assert all(type(c) is int and 0 <= c <= 255 for color in frame for c in color)
    is_animated = any(frame != frames[0] for frame in frames)
    assert is_animated == (effect not in ("static", "off"))


def test_brightness():
    config = lighting.normalize_config({"effect": "static", "brightness": 50})
    assert lighting.compute_frame(config, 0)[0] == (128, 0, 0)


def test_static_colors_are_not_sent_continuously():
    hid = FakeHid(RECEIVER)
    engine = make_engine(hid, effect="static")
    engine.step(100)
    assert hid.opened == [b"1890:3"]
    assert engine.status == "connected"
    assert hid.pop_colors() == RGB
    engine.step(100.25)
    assert hid.pop_colors() == []
    engine.step(103)
    engine.step(103.25)
    hid.pop_colors()
    for i in range(20):
        engine.step(104 + i)
    assert hid.pop_colors() == []


def test_colors_are_restored_when_the_mouse_is_turned_on_again():
    hid = FakeHid(RECEIVER)
    engine = make_engine(hid, effect="static")
    for i in range(10):
        engine.step(100 + i)
    hid.pop_colors()
    hid.linked = False
    engine.step(120)
    assert engine.status == "asleep"
    assert hid.pop_colors() == []
    hid.linked = True
    engine.step(126)
    assert hid.pop_colors() == RGB


def test_nothing_is_sent_to_animate_an_unreachable_mouse():
    hid = FakeHid(RECEIVER)
    hid.linked = False
    engine = make_engine(hid)
    for i in range(30):
        engine.step(100 + i / 15)
    assert hid.pop_colors() == []


@pytest.mark.parametrize(
    "wireless,effect,expected",
    [
        ("off", "rainbow-wave", [(0, 0, 0, 0), (1, 0, 0, 0), (2, 0, 0, 0)]),
        ("off", "static", [(0, 0, 0, 0), (1, 0, 0, 0), (2, 0, 0, 0)]),
        ("static", "breathing", RGB),
        ("static", "rainbow-cycle", RGB),
        ("static", "off", [(0, 0, 0, 0), (1, 0, 0, 0), (2, 0, 0, 0)]),
    ],
)
def test_battery_saving(wireless, effect, expected):
    hid = FakeHid(RECEIVER)
    engine = make_engine(hid, effect=effect, wireless=wireless)
    now = 100
    while now < 103:
        now += engine.step(now)
    assert hid.pop_colors()[:3] == expected
    # Only a few link checks once the colors are set
    for _ in range(60 * 15):
        now += engine.step(now)
    assert hid.pop_colors() == []


def test_built_in_effect_is_not_replaced():
    hid = FakeHid(RECEIVER)
    engine = make_engine(hid, wireless="built-in")
    now = 100
    for _ in range(100):
        now += engine.step(now)
    assert engine.status == "connected"
    assert hid.pop_colors() == []
    engine.config = {**engine.config, "wireless": "static", "effect": "static"}
    engine.step(now)
    assert hid.pop_colors() == RGB


def test_battery_saving_does_not_apply_to_wired_mode():
    hid = FakeHid(WIRED)
    engine = make_engine(hid, wireless="off")
    for i in range(30):
        engine.step(100 + i / 15)
    assert len(hid.pop_colors()) > 60


def test_battery_saving_is_enabled_by_default():
    assert lighting.normalize_config({"effect": "static"})["wireless"] == "off"


def test_save_command_is_never_sent():
    hid = FakeHid(RECEIVER)
    engine = make_engine(hid)
    for i in range(200):
        engine.step(100 + i / 15)
    assert {packet[1] for packet in hid.packets} == {0x61, 0xBC}


def test_wired_mode_is_preferred():
    hid = FakeHid(RECEIVER)
    engine = make_engine(hid, effect="static")
    engine.step(100)
    hid.pop_colors()
    hid.plugged.append(WIRED)
    engine.step(103)
    assert hid.opened[-1] == b"1892:3"
    assert hid.pop_colors() == RGB


def test_errors_are_recovered():
    hid = FakeHid(RECEIVER)
    engine = make_engine(hid, effect="static")
    engine.step(100)
    hid.fail = True
    engine.step(101.5)
    assert engine.status == "error"
    hid.fail = False
    hid.pop_colors()
    engine.step(104)
    assert engine.status == "connected"
    assert hid.pop_colors() == RGB


def test_no_mouse():
    engine = make_engine(FakeHid())
    engine.step(100)
    assert engine.status == "disconnected"


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    engine = make_engine(FakeHid())
    server = lighting_editor.create_server(engine, port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def request(server, path, data=None, **headers):
    url = "http://127.0.0.1:%i%s" % (server.server_address[1], path)
    headers = {k.replace("_", "-"): v for k, v in headers.items()}
    if data is not None:
        headers = {"Content-Type": "application/json", **headers}
        data = json.dumps(data).encode()
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def test_server_page_and_state(server):
    status, page = request(server, "/")
    assert status == 200 and b"<title>Mouse lighting</title>" in page
    status, state = request(server, "/api/state")
    assert json.loads(state)["config"]["effect"] == "rainbow-wave"
    assert request(server, "/../mouse.py")[0] == 404


def test_server_changes_and_saves_config(server):
    config = {**lighting.DEFAULT_CONFIG, "effect": "breathing", "speed": 80}
    assert request(server, "/api/config", config)[0] == 200
    assert server.engine.config == config
    assert lighting.load_config() == config


def test_server_rejects_invalid_config(server):
    assert request(server, "/api/config", {"effect": "nope"})[0] == 400
    assert server.engine.config["effect"] == "rainbow-wave"


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://example.com"},
        {"Host": "example.com:8338"},
        {"Content_Type": "text/plain"},
    ],
)
def test_server_rejects_other_websites(server, headers):
    assert request(server, "/api/config", {"effect": "off"}, **headers)[0] == 403
    assert server.engine.config["effect"] == "rainbow-wave"


def test_invalid_config_file_is_ignored(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "rivalcfg").mkdir()
    (tmp_path / "rivalcfg" / "lighting.json").write_text("{oops")
    assert lighting.load_config() == lighting.DEFAULT_CONFIG
