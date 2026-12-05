"""Windows' own programs by their full path, and owner-only files on Windows.

`system_tool("powershell")` is the full path of Windows PowerShell in System32 (and "explorer" the one in the Windows
folder). A bare name is looked up by Windows in the folder of the running program and then in the *current folder* of
the process before System32 (CreateProcess search order), so a file called powershell.exe in whatever folder Legacy Player
was started from (Downloads, a game folder, a terminal's folder) would run instead of Windows' own, with the app's
rights; the update helper even runs it with -ExecutionPolicy Bypass. (Audit 2026-12-05.) Elsewhere the name is returned
as it is: Linux and macOS do not search the current folder.

`restrict_private(path)` makes a secret file (or a folder, with inheritance for what is made in it later) readable only
by the current user on Windows, where chmod does nothing; elsewhere it is chmod 600/700.
"""
from __future__ import annotations

import ntpath
import os
import shutil
import subprocess
import sys
from pathlib import Path

# name -> path under %SystemRoot%
_TOOLS = {
    "powershell": ("System32", "WindowsPowerShell", "v1.0", "powershell.exe"),
    "netsh": ("System32", "netsh.exe"),
    "icacls": ("System32", "icacls.exe"),
    "taskkill": ("System32", "taskkill.exe"),
    "tasklist": ("System32", "tasklist.exe"),
    "cmd": ("System32", "cmd.exe"),
    "clip": ("System32", "clip.exe"),
    "tar": ("System32", "tar.exe"),
    "explorer": ("explorer.exe",),
}


def system_root() -> str:
    root = os.environ.get("SystemRoot") or os.environ.get("windir") or r"C:\Windows"
    # an environment that names a relative folder (or nothing usable) must not turn back into a current-folder lookup
    return root if ntpath.isabs(root) and not root.startswith("\\\\") else r"C:\Windows"


def system_tool(name: str, platform: str | None = None) -> str:
    """The full path of one of Windows' own programs on Windows; the bare name anywhere else."""
    if (platform or sys.platform) != "win32":
        return name
    parts = _TOOLS.get(name)
    if parts is None:
        raise KeyError(f"not a known Windows program: {name}")
    return ntpath.join(system_root(), *parts)


def which_absolute(name: str) -> str | None:
    """`name` on PATH as an absolute path, never from the current folder. On Windows shutil.which puts the current
    folder first (and a '.' or relative PATH entry means the same), so a 7z.exe or tar.exe planted in whatever folder
    the app was started from would run; each absolute PATH folder is asked on its own instead, and only an answer that
    really lies in that folder counts."""
    try:
        here = os.path.normcase(os.path.abspath(os.getcwd()))
    except OSError:
        here = ""
    for folder in (os.environ.get("PATH") or "").split(os.pathsep):
        folder = folder.strip().strip('"')
        if not folder or not os.path.isabs(folder):
            continue
        norm = os.path.normcase(os.path.abspath(folder))
        if norm == here:
            continue
        found = shutil.which(name, path=folder)
        if found and os.path.isabs(found) and os.path.normcase(os.path.dirname(os.path.abspath(found))) == norm:
            return os.path.abspath(found)
    return None


def restrict_private(path: Path, folder: bool = False) -> None:
    """Owner-only: chmod everywhere, and on Windows an ACL with only the current user (inherited ACLs removed). For a
    folder the grant is inherited by every file made in it afterwards. Never raises."""
    try:
        os.chmod(path, 0o700 if folder else 0o600)
    except OSError:
        pass
    if sys.platform != "win32":
        return
    user = os.environ.get("USERNAME")
    if not user:
        return
    grant = f"{user}:(OI)(CI)F" if folder else f"{user}:F"
    try:
        subprocess.run([system_tool("icacls"), str(path), "/inheritance:r", "/grant:r", grant], capture_output=True,
                       timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        pass
