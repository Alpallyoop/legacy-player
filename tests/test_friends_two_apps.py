"""Two real Legacy Player apps in a headless browser and a real meeting point: the host starts their server for friends,
which parks at the meeting point; the second player connects with the LP3 server code (it holds no address of the host);
through the Friends page (no friends link, nothing else set up) they become friends and exchange a message, which
travels through the meeting point to the host's game server. Skipped when Playwright is not installed."""
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:      # pragma: no cover
    sync_playwright = None

ROOT = Path(__file__).resolve().parent.parent


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_app(base: Path, name: str):
    games = base / name / "games" / "NES"
    games.mkdir(parents=True)
    (games / "Alpha Quest (USA).nes").write_bytes(b"NES\x1a" + b"\0" * 64)
    keep = ("PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "TEMP", "TMP", "LANG", "PYTHONPATH", "LOCALAPPDATA", "APPDATA")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env["LEGACY_PLAYER_NO_BACKGROUND"] = "1"
    proc = subprocess.Popen([sys.executable, "-m", "launcher", "--data-dir", str(base / name / "data"), "--games", str(base / name / "games"),
                             "--port", str(free_port()), "--no-browser"], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    line, deadline = "", time.time() + 30
    while time.time() < deadline and "http://" not in line:
        line = proc.stdout.readline()
    found = re.search(r"http://\S+", line)
    if not found:
        proc.kill()
        raise RuntimeError("the app did not start: " + line)
    return proc, found.group(0)


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class TwoAppsBecomeFriendsThroughTheHostsServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        from tests.test_rendezvous import ServeThread
        from launcher import servercode
        self.meet = ServeThread(base / "meet", meeting_point=True).start()
        self.meet_code = servercode.encode("127.0.0.1", self.meet.port, self.meet.fp)
        self.host_proc, self.host_url = start_app(base, "al")
        self.guest_proc, self.guest_url = start_app(base, "bro")

    def tearDown(self):
        for proc in (self.host_proc, self.guest_proc):
            proc.kill()
            proc.wait(5)
        self.meet.stop()
        self.tmp.cleanup()

    def test_friends_and_a_message_over_the_server_code(self):
        def api(page, name, body=None):
            return page.evaluate("([n,b])=>api(n,b)", [name, body or {}])

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                host = browser.new_page(viewport={"width": 1280, "height": 860})
                guest = browser.new_page(viewport={"width": 1280, "height": 860})
                for page, url in ((host, self.host_url), (guest, self.guest_url)):
                    page.goto(url)
                    page.wait_for_selector("#nav button")
                api(host, "settings", {"key": "display_name", "value": "Al"})
                api(guest, "settings", {"key": "display_name", "value": "Bro"})
                # the host allows the meeting point (the player's yes, as in the dialog), starts their server for friends
                # and shares the code
                api(host, "settings", {"key": "fallback_server_code", "value": self.meet_code})
                api(host, "consent", {"action": "decide", "item": "fallback", "decision": "allow"})
                api(host, "settings", {"key": "server_use_fallback", "value": True})
                api(host, "settings", {"key": "server_port", "value": free_port()})
                started = api(host, "server_control", {"action": "start", "share": True})
                self.assertTrue(started["running"], started)
                self.assertEqual("meeting_point", started["reach"]["state"], started)
                try:
                    shared = api(host, "server_code", {})
                    code = shared["code"]
                    self.assertTrue(code.startswith("LP3-"), shared)
                    from launcher import servercode
                    found = servercode.decode(code)
                    self.assertNotIn("host", found)                  # no address of the host's computer in the code
                    self.assertEqual(self.meet.port, found["meet"]["port"])
                    api(guest, "consent", {"action": "decide", "item": "fallback", "decision": "allow"})        # connecting to a meeting point is a yes of its own
                    joined = api(guest, "server_connect", {"code": code})
                    self.assertTrue(joined["connected"], joined)
                    # both open Friends: no link was ever set, the page offers the server's friends list
                    for page in (host, guest):
                        page.evaluate("nav('friends')")
                        page.get_by_role("button", name="Get my friend code").click()
                        page.wait_for_selector(".consentmodal")      # Legacy Player asks first (the friends permission)
                        page.locator(".consentmodal").get_by_role("button", name="Allow").click()
                        page.wait_for_selector(".fhead .fcode")       # the code sits hidden behind an eye in the header
                        page.click(".fhead .fcode [aria-label='Unhide friend code']")
                        page.wait_for_selector(".fhead .fcode .code")
                    self.assertIn("your own server", host.inner_text("#main"))
                    self.assertIn("the server you joined with a server code", guest.inner_text("#main"))
                    host_code = host.inner_text(".fhead .fcode .code").strip()
                    guest.fill("input[aria-label=\"Friend's code\"]", host_code)
                    guest.get_by_role("button", name="Add friend").click()
                    guest.wait_for_timeout(500)
                    host.evaluate("S.friendTab='incoming';go()")
                    host.get_by_role("button", name="Accept").click()
                    host.wait_for_timeout(500)
                    host.evaluate("S.friendTab='friends';go()")
                    host.get_by_role("button", name="Message").first.click()
                    host.wait_for_selector("text=Say hi!")                       # the conversation has loaded (no redraw under the typing)
                    host.wait_for_timeout(300)
                    host.fill("input[aria-label=Message]", "hi brother, see you in the castle")
                    host.get_by_role("button", name="Send").click()
                    host.wait_for_selector("text=hi brother, see you in the castle")
                    guest.evaluate("S.friendTab='inbox';S.friendSel=null;go()")
                    guest.wait_for_selector("text=hi brother, see you in the castle", timeout=15000)
                    guest.screenshot(path=str(Path(self.tmp.name) / "guest_friends.png"))
                finally:
                    api(host, "server_control", {"action": "stop"})
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
