"""December 2026 launcher changes: where the app window opens, the storage breakdown, the audio and controller settings
that reach RetroArch, and the switch that lets Legacy Player set up each emulator's controls when a game starts."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from launcher import catalog, pads, shell, winplace
from launcher.app import LauncherApp

MONS = [{"index": 1, "x": 0, "y": 0, "w": 1920, "h": 1080, "primary": True, "work": {"x": 0, "y": 0, "w": 1920, "h": 1040}},
        {"index": 2, "x": 1920, "y": 0, "w": 2560, "h": 1440, "primary": False, "work": {"x": 1920, "y": 0, "w": 2560, "h": 1400}}]


def make_app():
    base = Path(tempfile.mkdtemp())
    (base / "games" / "SNES").mkdir(parents=True)
    (base / "games" / "SNES" / "Big Game (USA).sfc").write_bytes(b"\0" * 4096)
    (base / "games" / "SNES" / "Small Game (USA).sfc").write_bytes(b"\0" * 512)
    app = LauncherApp(base / "data")
    app.api_roots({"roots": [str(base / "games")]})
    app.rescan()
    return app, base


class AppWindowPlacementTests(unittest.TestCase):
    def test_chosen_monitor_wins(self):
        x, y, w, h = winplace.app_start_rect(MONS, chosen="2", cursor=(10, 10))
        self.assertGreaterEqual(x, 1920)
        self.assertEqual((1680, 1050), (w, h))                       # 80% of 2560x1400, capped at 1680x1050

    def test_monitor_under_the_mouse_next_then_the_main_one(self):
        self.assertGreaterEqual(winplace.app_start_rect(MONS, cursor=(2500, 300))[0], 1920)
        x, y, w, h = winplace.app_start_rect(MONS)
        self.assertEqual((1536, 832), (w, h))                        # 80% of the main monitor's work area
        self.assertEqual((192, 104), (x, y))                         # centred
        self.assertIsNone(winplace.app_start_rect([]))

    def test_small_screen_never_gets_a_window_bigger_than_its_work_area(self):
        small = [{"index": 1, "x": 0, "y": 0, "w": 1024, "h": 600, "primary": True}]
        x, y, w, h = winplace.app_start_rect(small)
        self.assertLessEqual(w, 1024)
        self.assertLessEqual(h, 600)

    def test_window_command_uses_the_rect(self):
        cmd = shell.app_window_command("chrome", "http://127.0.0.1:1/", Path(tempfile.mkdtemp()), rect=(100, 50, 1400, 900))
        self.assertIn("--window-size=1400,900", cmd)
        self.assertIn("--window-position=100,50", cmd)
        plain = shell.app_window_command("chrome", "http://127.0.0.1:1/", Path(tempfile.mkdtemp()))
        self.assertIn("--window-size=1280,860", plain)
        self.assertFalse(any(a.startswith("--window-position") for a in plain))


class NewSettingsTests(unittest.TestCase):
    def test_new_settings_are_in_the_schema_with_safe_defaults(self):
        s = catalog.SETTINGS_SCHEMA
        self.assertTrue(s["auto_input_setup"]["default"])
        self.assertEqual("auto", s["stick_dpad"]["default"])
        self.assertEqual("ask", s["tv_esc"]["default"])
        self.assertEqual(8, len(s["martin_collar_color"]["choices"]))
        self.assertEqual((0, 100), (s["app_volume"]["min"], s["app_volume"]["max"]))
        self.assertTrue(s["ui_folds"].get("hidden"))


class RetroArchLinesTests(unittest.TestCase):
    def setUp(self):
        self.app, self.base = make_app()
        key = pads.pad_key("Xbox pad (STANDARD GAMEPAD Vendor: 045e Product: 02ea)")
        self.app.api_pad_assign({"player": 1, "id": key, "name": "Xbox pad", "standard": True, "index": 0})

    def lines(self, console="snes"):
        return self.app._retroarch_extra(console, "/usr/bin/retroarch")

    def text(self, console="snes"):
        args = self.lines(console)
        return Path(args[args.index("--appendconfig") + 1]).read_text(encoding="utf-8")

    def test_pad_lines_and_stick_mode_follow_the_console(self):
        self.assertIn('input_player1_up_btn = "h0up"', self.text("snes"))
        self.assertIn('input_player1_analog_dpad_mode = "1"', self.text("snes"))
        self.assertIn('input_player1_analog_dpad_mode = "0"', self.text("n64"))
        self.app.api_settings({"key": "stick_dpad", "value": "never"})
        self.assertIn('input_player1_analog_dpad_mode = "0"', self.text("snes"))

    def test_switching_off_auto_setup_leaves_the_controls_alone(self):
        self.app.api_settings({"key": "auto_input_setup", "value": False})
        text = self.text("snes")
        self.assertNotIn("input_player1_", text)

    def test_volume_and_unfocused_mute_reach_retroarch(self):
        self.app.api_settings({"key": "game_volume", "value": 50})
        self.app.api_settings({"key": "game_mute_unfocused", "value": True})
        text = self.text()
        self.assertIn('audio_volume = "-6.0', text)                  # 20*log10(0.5) dB
        self.assertIn('pause_nonactive = "true"', text)
        self.app.api_settings({"key": "game_volume", "value": 0})
        self.assertIn('audio_mute_enable = "true"', self.text())


class StorageBreakdownTests(unittest.TestCase):
    def test_storage_lists_drives_and_games_biggest_first(self):
        app, base = make_app()
        r = app.api_storage({})
        self.assertTrue(r["drives"])
        drive = r["drives"][0]
        for k in ("count", "bytes", "consoles"):
            self.assertIn(k, drive)
        sizes = [g["bytes"] for g in r["games"]]
        self.assertEqual(sorted(sizes, reverse=True), sizes)
        self.assertIn("Big Game", r["games"][0]["title"])


if __name__ == "__main__":
    unittest.main()
