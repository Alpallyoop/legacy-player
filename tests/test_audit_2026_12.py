"""Security audit of 5 December 2026: one test class per finding (docs/audits/AUDIT_2026-12-05.md).

1 report receiver: admin-token guessing, one sender filling the report budget, the proxy's address, page headers;
2 Windows programs by full path, never found in the current folder; 3 the launcher page's cookie scoped to the window's
own address; 4 a room's invite codes are capped; 5 server secrets owner-only on Windows; 6 IPv4-mapped addresses;
7 report text printed to a terminal."""
import http.client
import json
import os
import re
import stat
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from server import report_receiver
from server import systools
from server.lobby import LobbyError, LobbyService
from server.lobby.invites import MAX_INVITES_PER_SESSION
from server.lobby.throttle import FailureThrottle, key_for
from tests.test_community_lobby import PROFILE

ROOT = Path(__file__).resolve().parents[1]


def _report(i: int) -> bytes:
    return json.dumps({"schema": report_receiver.SCHEMA, "id": f"{i:012x}", "fingerprint": f"{i % 7:012x}",
                       "kind": "internal-error", "error": {"type": "ValueError", "message": "x"}}).encode()


class _Receiver:
    def __init__(self, test, token=None, admin_token=None, trusted_proxy=False):
        self.folder = Path(tempfile.mkdtemp())
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), report_receiver.make_handler(
            report_receiver.Store(self.folder), token, admin_token, trusted_proxy=trusted_proxy))
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        test.addCleanup(self.httpd.server_close)
        test.addCleanup(self.httpd.shutdown)

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=5)
        c.request(method, path, body=body, headers={"Content-Type": "application/json", **(headers or {})})
        r = c.getresponse()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
        c.close()
        return out


class ReportReceiverTests(unittest.TestCase):
    """Finding 1 (medium): the receiver is on the internet (compose: behind Caddy). The admin token could be guessed
    without any limit, one sender could use the whole minute's budget, and behind the proxy every request had the
    proxy's address."""

    ADMIN = "an-admin-token-long-enough"

    def test_wrong_admin_tokens_are_limited_per_address_even_the_right_one_waits(self):
        rx = _Receiver(self, admin_token=self.ADMIN, trusted_proxy=True)
        guesser = {"X-Forwarded-For": "203.0.113.9"}
        for i in range(report_receiver.ADMIN_FAILURES_PER_10_MIN):
            self.assertEqual(401, rx.req("GET", "/admin/list", headers={**guesser, "X-Admin-Token": f"guess-{i}"})[0])
        self.assertEqual(401, rx.req("GET", "/admin/list", headers={**guesser, "X-Admin-Token": self.ADMIN})[0])
        self.assertEqual(401, rx.req("POST", "/admin/triage", b"{}", {**guesser, "X-Admin-Token": self.ADMIN})[0])
        # another address is not affected
        self.assertEqual(200, rx.req("GET", "/admin/list", headers={"X-Forwarded-For": "198.51.100.4",
                                                                    "X-Admin-Token": self.ADMIN})[0])

    def test_one_sender_can_not_use_up_the_minute(self):
        rx = _Receiver(self, trusted_proxy=True)
        flood = {"X-Forwarded-For": "203.0.113.20"}
        codes = [rx.req("POST", "/", _report(i), flood)[0] for i in range(report_receiver.REPORTS_PER_ADDRESS_PER_MINUTE + 3)]
        self.assertEqual([202] * report_receiver.REPORTS_PER_ADDRESS_PER_MINUTE + [429] * 3, codes)
        self.assertEqual(202, rx.req("POST", "/", _report(999), {"X-Forwarded-For": "198.51.100.30"})[0])

    def test_the_forwarded_address_counts_only_with_trusted_proxy(self):
        rx = _Receiver(self, trusted_proxy=False)           # loopback without the option: this computer, not limited
        for i in range(report_receiver.REPORTS_PER_ADDRESS_PER_MINUTE + 2):
            self.assertEqual(202, rx.req("POST", "/", _report(i), {"X-Forwarded-For": "203.0.113.20"})[0])
        self.assertTrue(report_receiver._private_peer("10.0.0.5"))          # the compose network's Caddy
        self.assertTrue(report_receiver._private_peer("::ffff:127.0.0.1"))
        self.assertFalse(report_receiver._private_peer("8.8.4.4"))      # a stranger's header is never believed

    def test_admin_page_and_answers_carry_protective_headers(self):
        rx = _Receiver(self, admin_token=self.ADMIN)
        status, headers, _ = rx.req("GET", "/admin")
        self.assertEqual(200, status)
        self.assertIn("frame-ancestors 'none'", headers["content-security-policy"])
        self.assertEqual("DENY", headers["x-frame-options"])
        self.assertEqual("nosniff", headers["x-content-type-options"])
        self.assertEqual("no-referrer", headers["referrer-policy"])
        self.assertEqual("nosniff", rx.req("GET", "/admin/list", headers={"X-Admin-Token": self.ADMIN})[1]["x-content-type-options"])

    def test_a_short_admin_token_is_refused_at_start(self):
        with mock.patch.object(sys, "argv", ["report_receiver", "--dir", tempfile.mkdtemp(), "--admin-token", "short"]), \
                mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            report_receiver.main()

    def test_compose_passes_trusted_proxy(self):
        self.assertIn('"--trusted-proxy"', (ROOT / "deploy" / "docker-compose.yml").read_text(encoding="utf-8"))


class WindowsProgramsByFullPathTests(unittest.TestCase):
    """Finding 2 (medium): Windows looks for a bare program name in the current folder of the process before System32,
    so a powershell.exe (netsh, taskkill, cmd, ...) in the folder the app was started from would run instead, with the
    app's rights; the update helper runs PowerShell with -ExecutionPolicy Bypass. shutil.which has the same problem."""

    def test_full_paths_on_windows_bare_names_elsewhere(self):
        with mock.patch.dict(os.environ, {"SystemRoot": r"D:\Win"}):
            self.assertEqual(r"D:\Win\System32\WindowsPowerShell\v1.0\powershell.exe", systools.system_tool("powershell", "win32"))
            self.assertEqual(r"D:\Win\explorer.exe", systools.system_tool("explorer", "win32"))
        with mock.patch.dict(os.environ, {"SystemRoot": r"relative\folder", "windir": ""}):
            self.assertEqual(r"C:\Windows\System32\netsh.exe", systools.system_tool("netsh", "win32"))
        self.assertEqual("netsh", systools.system_tool("netsh", "linux"))
        with self.assertRaises(KeyError):
            systools.system_tool("notepad-from-anywhere", "win32")

    def test_no_bare_windows_program_names_are_started(self):
        bare = re.compile(r"""\[\s*["'](powershell|netsh|icacls|cmd|taskkill|tasklist|explorer|clip|git)["']\s*[,\]]""")
        found = []
        for folder in ("launcher", "server", "adapters", "runtime"):
            for path in (ROOT / folder).rglob("*.py"):
                for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                    if bare.search(line):
                        found.append(f"{path.relative_to(ROOT)}:{n}")
        self.assertEqual([], found)

    def test_uninstall_cleanup_script_runs_ping_by_full_path(self):
        from launcher.selfuninstall import cleanup_lines
        lines = cleanup_lines(Path("C:/LP/LegacyPlayer.exe"), [], None)
        self.assertIn('"%SystemRoot%\\System32\\PING.EXE" -n 3 127.0.0.1 >nul', lines)
        self.assertFalse(any(line.startswith("ping ") for line in lines))

    def test_taskkill_and_tasklist_go_by_full_path_on_windows(self):
        from launcher import emulators
        seen = []
        with mock.patch.object(emulators.sys, "platform", "win32"), mock.patch.dict(os.environ, {"SystemRoot": r"C:\Windows"}), \
                mock.patch.object(emulators.subprocess, "run", side_effect=lambda cmd, **kw: seen.append(cmd) or mock.Mock(stdout="")):
            emulators.close_pid(4242, grace=0.3)
        self.assertEqual([r"C:\Windows\System32\taskkill.exe", r"C:\Windows\System32\tasklist.exe"],
                         sorted({cmd[0] for cmd in seen}))

    def test_which_never_answers_from_the_current_folder(self):
        from launcher import privatelink
        here = Path(tempfile.mkdtemp())
        planted = here / "tailscale"
        planted.write_text("#!/bin/sh\necho planted\n")
        planted.chmod(planted.stat().st_mode | stat.S_IEXEC)
        old = os.getcwd()
        os.chdir(here)
        self.addCleanup(os.chdir, old)
        with mock.patch.dict(os.environ, {"PATH": os.pathsep.join([".", "", str(here)])}), \
                mock.patch.object(privatelink.sys, "platform", "linux"):
            self.assertIsNone(systools.which_absolute("tailscale"))        # '.', '' and the current folder are skipped
            self.assertNotEqual(str(planted), privatelink.find_tailscale())

    def test_owner_only_uses_icacls_by_full_path(self):
        seen = []
        with mock.patch.object(systools.sys, "platform", "win32"), \
                mock.patch.dict(os.environ, {"SystemRoot": r"C:\Windows", "USERNAME": "al"}), \
                mock.patch.object(systools.subprocess, "run", side_effect=lambda cmd, **kw: seen.append(cmd)), \
                mock.patch.object(systools.os, "chmod"):
            systools.restrict_private(Path("x"), folder=True)
            systools.restrict_private(Path("y"))
        self.assertEqual(r"C:\Windows\System32\icacls.exe", seen[0][0])
        self.assertEqual(["/inheritance:r", "/grant:r", "al:(OI)(CI)F"], seen[0][2:])
        self.assertEqual(["/inheritance:r", "/grant:r", "al:F"], seen[1][2:])


class PageCookieScopeTests(unittest.TestCase):
    """Finding 3 (low; open item 4 of 2026-11-06): cookies are not kept apart by port, so another web service on
    127.0.0.1 that the browser visited was sent the page's cookie and could replay it to read the API token."""

    def setUp(self):
        from launcher.app import LauncherApp
        from launcher.web import Launch, make_handler
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = LauncherApp(Path(self.tmp.name))
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
        self.port = self.httpd.server_address[1]
        self.launch = Launch()
        self.httpd.RequestHandlerClass = make_handler(self.app, "tok", lambda: self.port, self.launch)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def get(self, path, cookie=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request("GET", path, headers={"Cookie": cookie} if cookie else {})
        r = c.getresponse()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
        c.close()
        return out

    def open_window(self, overlay=False):
        status, headers, _ = self.get("/?k=" + self.launch.new_secret() + ("&overlay=1" if overlay else ""))
        self.assertEqual(302, status)
        return headers["location"], headers["set-cookie"]

    def test_the_cookie_is_scoped_to_the_windows_own_unguessable_address(self):
        where, set_cookie = self.open_window()
        self.assertRegex(where, r"^/w/[A-Za-z0-9_-]{20,}/$")
        self.assertIn(f"Path={where};", set_cookie)
        self.assertNotIn("Path=/;", set_cookie)
        cookie = set_cookie.split(";")[0]
        status, _, body = self.get(where, cookie)
        self.assertEqual(200, status)
        self.assertIn(b"tok", body)
        self.assertEqual(403, self.get("/", cookie)[0])
        other, _ = self.open_window()
        self.assertEqual(403, self.get(other, cookie)[0])                 # one window's cookie does not open another's page
        self.assertEqual(403, self.get("/w/made-up/", cookie)[0])

    def test_overlay_and_an_older_root_cookie_sent_alongside(self):
        where, set_cookie = self.open_window(overlay=True)
        self.assertTrue(where.endswith("/#overlay"))
        page = where.split("#")[0]
        name, value = set_cookie.split(";")[0].split("=", 1)
        # the browser sends the more specific cookie first and an old Path=/ one after it: either order still works
        self.assertEqual(200, self.get(page, f"{name}={value}; {name}=stale")[0])
        self.assertEqual(200, self.get(page, f"{name}=stale; {name}={value}")[0])

    def test_open_windows_are_bounded(self):
        from launcher import web
        for _ in range(web.MAX_SESSIONS + 5):
            self.open_window()
        self.assertEqual(web.MAX_SESSIONS, len(self.launch.sessions))


class InviteCapTests(unittest.TestCase):
    """Finding 4 (medium): a room's host could ask for invite codes in a loop (each lives up to a day) and fill the
    server's memory and its saved state."""

    def test_a_room_holds_at_most_so_many_live_codes(self):
        service = LobbyService(max_participants=4)
        made = service.dispatch({"operation": "create", "participant_id": "host", "profile": PROFILE,
                                 "adapter_id": "dolphin", "game_pack_id": "generic", "max_players": 4})
        auth = {"session_id": made["session"]["session_id"], "participant_id": "host", "credential": made["credential"]}
        for _ in range(MAX_INVITES_PER_SESSION - 1):                    # the room's first code came with it
            service.dispatch({"operation": "invite", **auth, "ttl_seconds": 86400})
        with self.assertRaises(LobbyError):
            service.dispatch({"operation": "invite", **auth})
        self.assertLessEqual(len(service.invites._records), MAX_INVITES_PER_SESSION)
        service.dispatch({"operation": "revoke_invites", **auth})
        service.dispatch({"operation": "invite", **auth})                 # revoking makes room again


class OwnerOnlyServerSecretsTests(unittest.TestCase):
    """Finding 5 (low): the server's admin token, access key and meeting-point secret were only chmod'ed, which does
    nothing on Windows; a data folder on another drive inherits that drive's ACL."""

    def test_state_folder_and_secrets_are_restricted(self):
        from server import state_store
        calls = []
        with mock.patch.object(state_store, "restrict_private", side_effect=lambda p, folder=False: calls.append((Path(p).name, folder))):
            store = state_store.StateStore(Path(tempfile.mkdtemp()) / "state")
            store.admin_token()
            store.access_key()
        self.assertEqual(("state", True), calls[0])
        self.assertIn(("admin_token.bin", False), calls)
        self.assertIn(("access_key.bin", False), calls)


class ReportReaderTerminalTests(unittest.TestCase):
    """Finding 7 (low): tools/read_reports.py printed a stranger's report text straight to the maintainer's terminal,
    escape sequences included."""

    def test_control_characters_are_not_printed(self):
        import contextlib
        import io
        from tools import read_reports
        folder = Path(tempfile.mkdtemp())
        line = {"day": "2026-12-05", "fingerprint": "abcdefabcdef", "id": "abcdefabcdef", "kind": "crash\x1b]0;owned\x07",
                "version": "1\x1b[2J", "error": "E\u202e", "message": "hi\x1b]52;c;ZXZpbA==\x07there"}
        (folder / "index.jsonl").write_text(json.dumps(line) + "\n", encoding="utf-8")
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["read_reports", str(folder)]), contextlib.redirect_stdout(out):
            read_reports.main()
        text = out.getvalue()
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\x07", text)
        self.assertNotIn("\u202e", text)
        self.assertIn("hi?]52;c;ZXZpbA==?there", text)


class MappedAddressTests(unittest.TestCase):
    """Finding 6 (low): ::ffff:a.b.c.d was counted as an IPv6 /56 that holds every IPv4 address, so one stranger's wrong
    guesses would lock all IPv4 players out."""

    def test_mapped_addresses_count_as_their_ipv4_address(self):
        self.assertEqual("198.51.100.7", key_for("::ffff:198.51.100.7"))
        self.assertIsNone(key_for("::ffff:127.0.0.1"))
        throttle = FailureThrottle(max_failures=2)
        for _ in range(2):
            throttle.fail("::ffff:203.0.113.5")
        self.assertTrue(throttle.blocked("203.0.113.5"))
        self.assertFalse(throttle.blocked("::ffff:198.51.100.7"))


if __name__ == "__main__":
    unittest.main()
