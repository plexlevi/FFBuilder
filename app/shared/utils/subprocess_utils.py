"""Cross-platform subprocess helpers for FFBuilder."""

import os
import platform
import subprocess

_CREATE_NO_WINDOW = 0x08000000  # Windows process creation flag


def get_subprocess_startup_info():
    startupinfo = None
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE
    return startupinfo


def _windows_creationflags(kwargs: dict) -> int:
    flags = int(kwargs.get("creationflags", 0) or 0)
    if os.name == "nt":
        flags |= _CREATE_NO_WINDOW
    return flags


def run_hidden_subprocess(command, **kwargs):
    startupinfo = get_subprocess_startup_info()
    if startupinfo:
        kwargs["startupinfo"] = startupinfo
    if os.name == "nt":
        kwargs["creationflags"] = _windows_creationflags(kwargs)
    if kwargs.get("text") and "encoding" not in kwargs:
        kwargs["encoding"] = "utf-8"
        kwargs.setdefault("errors", "replace")
    return subprocess.run(command, **kwargs)


def popen_hidden_subprocess(command, **kwargs):
    startupinfo = get_subprocess_startup_info()
    if startupinfo:
        kwargs["startupinfo"] = startupinfo
    if os.name == "nt":
        kwargs["creationflags"] = _windows_creationflags(kwargs)
    if (kwargs.get("text") or kwargs.get("universal_newlines")) and "encoding" not in kwargs:
        kwargs["encoding"] = "utf-8"
        kwargs.setdefault("errors", "replace")
        if kwargs.get("universal_newlines"):
            kwargs["text"] = True
            kwargs.pop("universal_newlines", None)
    return subprocess.Popen(command, **kwargs)


def install_windows_no_console_subprocess() -> None:
    """Force all Python subprocesses to use CREATE_NO_WINDOW on Windows.

    FFBuilder is a windowed GUI app; spawning console tools (ffprobe, ffmpeg,
    PowerShell, winget, ...) without this flag opens a visible console window
    for every call on Windows.
    """
    if os.name != "nt":
        return
    original_popen = subprocess.Popen
    if getattr(original_popen, "_ffbuilder_no_window", False):
        return

    class _NoWindowPopen(original_popen):  # type: ignore[misc, valid-type]
        _ffbuilder_no_window = True

        def __init__(self, *args, **kwargs):
            kwargs["creationflags"] = _windows_creationflags(kwargs)
            super().__init__(*args, **kwargs)

    subprocess.Popen = _NoWindowPopen  # type: ignore[assignment]
