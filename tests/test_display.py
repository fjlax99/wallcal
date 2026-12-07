from wallcal import display_control as dc

WLR = """HDMI-A-1 "Acer Technologies SA243Y (HDMI-A-1)"
  Make: Acer Technologies
  Model: SA243Y
  Enabled: {enabled}
  Modes:
    1920x1080 px, 60.000000 Hz (preferred, current)
  Position: 0,0
  Transform: {transform}
  Scale: 1.000000
"""


class FakeTools:
    def __init__(self, wlopm_works=True):
        self.state = {"enabled": "yes", "transform": "normal", "power": "on"}
        self.calls = []
        self.wlopm_works = wlopm_works

    def run(self, args, timeout=10):
        self.calls.append(args)
        if args == ["wlr-randr"]:
            return 0, WLR.format(**self.state)
        if args[0] == "wlr-randr" and "--transform" in args:
            self.state["transform"] = args[-1]
            return 0, ""
        if args[0] == "wlr-randr" and args[-1] in ("--off", "--on"):
            self.state["enabled"] = "no" if args[-1] == "--off" else "yes"
            return 0, ""
        if args == ["wlopm"]:
            return 0, f"HDMI-A-1 {self.state['power']}\n"
        if args[0] == "wlopm":
            if not self.wlopm_works:
                return 1, ""
            self.state["power"] = "off" if args[1] == "--off" else "on"
            return 0, ""
        return 1, ""


def make(monkeypatch, **kw):
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    fake = FakeTools(**kw)
    monkeypatch.setattr(dc, "_run", fake.run)
    monkeypatch.setattr(dc.shutil, "which", lambda name: "/usr/bin/" + name)
    return dc.DisplayControl(), fake


def test_rotation(monkeypatch):
    d, fake = make(monkeypatch)
    assert d.output_name() == "HDMI-A-1"
    d.apply_rotation("clockwise")
    assert fake.state["transform"] == "90"
    d.apply_rotation("counterclockwise")
    assert fake.state["transform"] == "270"


def test_night_uses_wlopm(monkeypatch):
    d, fake = make(monkeypatch)
    assert d.power_off() == "wlopm"
    assert fake.state["power"] == "off" and fake.state["enabled"] == "yes"
    d.power_on("clockwise")
    assert fake.state["power"] == "on" and fake.state["transform"] == "90"


def test_night_falls_back_to_wlr_randr(monkeypatch):
    d, fake = make(monkeypatch, wlopm_works=False)
    assert d.power_off() == "wlr-randr"
    assert fake.state["enabled"] == "no"
    d.power_on("clockwise")
    assert fake.state["enabled"] == "yes" and fake.state["transform"] == "90"


def test_black_screen_without_display(monkeypatch):
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("DISPLAY", raising=False)
    assert dc.DisplayControl().power_off() == "black-screen"
