"""install.ps1 checks the maintainers' Ed25519 update signature before installing (docs/RELEASE.md, "Update signing").

The PowerShell check itself runs on Windows (the release build runs these tests there); everywhere the installer's key
list must match the app's, and the installer must refuse an unsigned release from the first signed version on."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from launcher import ed25519
from launcher.selfupdate import signed_message
from launcher.version import UPDATE_SIGNING_KEYS

ROOT = Path(__file__).resolve().parents[1]
INSTALL = (ROOT / "install.ps1").read_text(encoding="utf-8")


def _powershell():
    if sys.platform != "win32":
        return None
    return shutil.which("powershell") or shutil.which("pwsh")


class InstallerKeyListTests(unittest.TestCase):
    def test_the_installer_trusts_exactly_the_apps_keys(self):
        block = INSTALL[INSTALL.index("$LpUpdateSigningKeys = @("):]
        block = block[:block.index(")")]
        self.assertEqual(sorted(UPDATE_SIGNING_KEYS), sorted(re.findall(r"'([0-9a-f]{64})'", block)))

    def test_an_unsigned_new_release_is_refused_and_the_check_runs_before_unpacking(self):
        self.assertIn("$LpFirstSignedVersion = [version]'0.7.51'", INSTALL)
        self.assertIn("has no update signature, but every release from", INSTALL)
        self.assertLess(INSTALL.index("Test-LpUpdateSignature $release.tag_name"), INSTALL.index("Expand-Archive"))
        self.assertIn('legacy-player-update-v1`n$Tag`n$Name`n', INSTALL)        # the same words the app signs
        self.assertEqual(b"legacy-player-update-v1\nv1\nz.zip\nab\n", signed_message("v1", "z.zip", "AB"))


@unittest.skipUnless(_powershell(), "the installer's PowerShell check runs on Windows")
class InstallerSignatureCheckTests(unittest.TestCase):
    """Runs the installer's own functions (everything before Install-LegacyPlayer) in Windows PowerShell."""

    def run_ps(self, body: str) -> str:
        head = INSTALL[INSTALL.index("# Update signing"):INSTALL.index("function Install-LegacyPlayer {")]
        script = Path(tempfile.mkdtemp()) / "check.ps1"
        script.write_text("$ErrorActionPreference = 'Stop'\n#" + head + "\n" + body, encoding="utf-8-sig")
        out = subprocess.run([_powershell(), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                             capture_output=True, text=True, timeout=300)
        self.assertEqual(0, out.returncode, out.stderr + out.stdout)
        return out.stdout.strip()

    def test_good_signatures_pass_and_changed_ones_fail(self):
        secret = bytes(range(32))
        pub = ed25519.public_key(secret)
        msg = signed_message("v0.7.51", "LegacyPlayer-0.7.51-win64.zip", "aa" * 32)
        sig = ed25519.sign(secret, msg)
        bad = bytearray(sig)
        bad[40] ^= 1
        body = f"""
$LpUpdateSigningKeys = @('{pub.hex()}')
$msg = [Text.Encoding]::UTF8.GetBytes("legacy-player-update-v1`nv0.7.51`nLegacyPlayer-0.7.51-win64.zip`n{'aa' * 32}`n")
Write-Output ("A " + (Test-LpEd25519 (LpHex '{pub.hex()}') $msg (LpHex '{sig.hex()}')))
Write-Output ("B " + (Test-LpEd25519 (LpHex '{pub.hex()}') $msg (LpHex '{bytes(bad).hex()}')))
Write-Output ("C " + (Test-LpUpdateSignature 'v0.7.51' 'LegacyPlayer-0.7.51-win64.zip' '{'AA' * 32}' '{sig.hex()}  LegacyPlayer-0.7.51-win64.zip'))
Write-Output ("D " + (Test-LpUpdateSignature 'v0.7.52' 'LegacyPlayer-0.7.51-win64.zip' '{'aa' * 32}' '{sig.hex()}'))
Write-Output ("E " + (Test-LpUpdateSignature 'v0.7.51' 'LegacyPlayer-0.7.51-win64.zip' '{'aa' * 32}' 'not hex'))
"""
        lines = dict(line.split(" ", 1) for line in self.run_ps(body).splitlines() if " " in line)
        self.assertEqual({"A": "True", "B": "False", "C": "True", "D": "False", "E": "False"},
                         {k: lines.get(k) for k in "ABCDE"})

    def test_rfc8032_vector(self):
        # RFC 8032 section 7.1, TEST 2 (one-byte message 0x72)
        pub = "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c"
        sig = ("92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
               "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")
        out = self.run_ps(f"Write-Output (Test-LpEd25519 (LpHex '{pub}') ([byte[]](0x72)) (LpHex '{sig}'))")
        self.assertEqual("True", out.splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
