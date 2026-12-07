"""Screen rotation and HDMI power, done at the OS/compositor level.

Raspberry Pi OS (Bookworm/Trixie) runs the labwc Wayland compositor by default;
older installs may use X11. Both are supported:

  Wayland: wlr-randr (rotation, output on/off), wlopm (DPMS standby)
  X11:     xrandr (rotation, output on/off), xset (DPMS standby)
"""
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

WAYLAND_TRANSFORM = {"clockwise": "90", "counterclockwise": "270", "none": "normal"}
X11_ROTATE = {"clockwise": "right", "counterclockwise": "left", "none": "normal"}

METHOD_LABELS = {
    "wlopm": "HDMI signal off (wlopm standby), monitor sleeps",
    "wlr-randr": "HDMI output disabled (wlr-randr), monitor sleeps",
    "xset-dpms": "HDMI signal off (X11 DPMS), monitor sleeps",
    "xrandr": "HDMI output disabled (xrandr), monitor sleeps",
    "black-screen": "Black screen (turning HDMI off didn't work here)",
}


def _run(args, timeout=10):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        if p.returncode != 0:
            log.info("%s -> %s: %s", " ".join(args), p.returncode, (p.stderr or p.stdout).strip())
        return p.returncode, p.stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        log.info("%s failed: %s", " ".join(args), e)
        return -1, ""


class DisplayControl:
    def __init__(self):
        if os.environ.get("WAYLAND_DISPLAY"):
            self.session = "wayland"
        elif os.environ.get("DISPLAY"):
            self.session = "x11"
        else:
            self.session = "none"
        self.method = None  # night-mode method that worked last time
        log.info("Display session: %s", self.session)

    # ------------------------------------------------------------ outputs
    def _wayland_outputs(self):
        """{name: {"enabled": bool, "transform": str}} from wlr-randr."""
        if not shutil.which("wlr-randr"):
            return {}
        code, out = _run(["wlr-randr"])
        if code != 0:
            return {}
        outputs, current = {}, None
        for line in out.splitlines():
            if line and not line[0].isspace():
                current = line.split()[0]
                outputs[current] = {"enabled": True, "transform": "normal"}
            elif current:
                s = line.strip()
                if s.startswith("Enabled:"):
                    outputs[current]["enabled"] = s.split(":", 1)[1].strip() == "yes"
                elif s.startswith("Transform:"):
                    outputs[current]["transform"] = s.split(":", 1)[1].strip()
        return outputs

    def _x11_outputs(self):
        if not shutil.which("xrandr"):
            return {}
        code, out = _run(["xrandr", "--query"])
        outputs = {}
        for line in out.splitlines():
            m = re.match(r"^(\S+) connected (?:primary )?(?:(\d+x\d+\+\d+\+\d+) )?(\w+)?", line)
            if m:
                rot = m.group(3) if m.group(2) and m.group(3) in ("normal", "left", "right", "inverted") else "normal"
                outputs[m.group(1)] = {"enabled": bool(m.group(2)), "rotate": rot}
        return outputs

    def output_name(self):
        outs = self._wayland_outputs() if self.session == "wayland" else self._x11_outputs()
        if not outs:
            return None
        hdmi = [n for n in outs if n.upper().startswith("HDMI")]
        return (hdmi or list(outs))[0]

    # ------------------------------------------------------------ rotation
    def apply_rotation(self, direction):
        """Rotate the HDMI output. Returns a short description of what happened."""
        if self.session == "wayland":
            outs = self._wayland_outputs()
            name = self.output_name()
            if not name:
                return "no display found"
            want = WAYLAND_TRANSFORM[direction]
            if outs[name]["transform"] != want:
                code, _ = _run(["wlr-randr", "--output", name, "--transform", want])
                if code != 0:
                    return "rotation failed"
                self._update_kanshi(name, want)
            return f"{name} transform {want}"
        if self.session == "x11":
            name = self.output_name()
            if not name:
                return "no display found"
            want = X11_ROTATE[direction]
            if self._x11_outputs()[name]["rotate"] != want:
                code, _ = _run(["xrandr", "--output", name, "--rotate", want])
                if code != 0:
                    return "rotation failed"
            return f"{name} rotate {want}"
        return "no display session"

    def _update_kanshi(self, name, transform):
        """Pi OS's Screen Configuration tool stores layouts for labwc in kanshi's
        config. Keep it in step so the rotation survives a monitor re-plug."""
        cfg = Path.home() / ".config" / "kanshi" / "config"
        if not cfg.exists():
            return
        try:
            text = cfg.read_text()
            pattern = re.compile(rf'(^\s*output\s+"?{re.escape(name)}"?[^\n]*)', re.M)
            if not pattern.search(text):
                return

            def fix(m):
                line = re.sub(r"\s+transform\s+\S+", "", m.group(1))
                return f"{line} transform {transform}"

            new = pattern.sub(fix, text)
            if new != text:
                backup = cfg.with_suffix(".wallcal-backup")
                if not backup.exists():
                    backup.write_text(text)
                cfg.write_text(new)
        except OSError as e:
            log.info("kanshi update skipped: %s", e)

    # ------------------------------------------------------------ power
    def power_off(self):
        """Turn the HDMI output off. Returns the method used ('black-screen' if none worked)."""
        name = self.output_name()
        if self.session == "wayland" and name:
            if shutil.which("wlopm"):
                code, _ = _run(["wlopm", "--off", name])
                if code == 0 and self._wlopm_state(name) == "off":
                    self.method = "wlopm"
                    return self.method
            code, _ = _run(["wlr-randr", "--output", name, "--off"])
            if code == 0 and not self._wayland_outputs().get(name, {}).get("enabled", True):
                self.method = "wlr-randr"
                return self.method
        elif self.session == "x11":
            if shutil.which("xset"):
                _run(["xset", "+dpms"])
                _run(["xset", "dpms", "0", "0", "0"])
                code, _ = _run(["xset", "dpms", "force", "off"])
                if code == 0:
                    self.method = "xset-dpms"
                    return self.method
            if name:
                code, _ = _run(["xrandr", "--output", name, "--off"])
                if code == 0:
                    self.method = "xrandr"
                    return self.method
        self.method = "black-screen"
        return self.method

    def power_on(self, rotation):
        name = self.output_name()
        if self.session == "wayland" and name:
            if shutil.which("wlopm"):
                _run(["wlopm", "--on", name])
            if not self._wayland_outputs().get(name, {}).get("enabled", True):
                _run(["wlr-randr", "--output", name, "--on"])
        elif self.session == "x11":
            if shutil.which("xset"):
                _run(["xset", "dpms", "force", "on"])
                _run(["xset", "s", "off"])
                _run(["xset", "s", "noblank"])
                _run(["xset", "-dpms"])
            if name and not self._x11_outputs().get(name, {}).get("enabled", True):
                _run(["xrandr", "--output", name, "--auto"])
        self.apply_rotation(rotation)

    def keep_awake(self):
        """Daytime safety net: undo any screen blanking that slipped in."""
        if self.session == "wayland":
            name = self.output_name()
            if name and shutil.which("wlopm") and self._wlopm_state(name) == "off":
                _run(["wlopm", "--on", name])
        elif self.session == "x11" and shutil.which("xset"):
            _run(["xset", "s", "off"])
            _run(["xset", "s", "noblank"])
            _run(["xset", "-dpms"])

    def _wlopm_state(self, name):
        code, out = _run(["wlopm"])
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == name:
                return parts[1]
        return None
