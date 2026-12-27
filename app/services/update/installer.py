#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Download and install updates from a DMG (macOS) or setup EXE (Windows)."""

from __future__ import annotations

import os
import plistlib
import shlex
import ssl
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse


class UpdateCancelled(Exception):
    """Raised when the user cancels an in-progress download."""


def _stream_to_file(
    req: urllib.request.Request,
    destination: Path,
    timeout_sec: float,
    progress_callback: Callable[[int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> None:
    """Stream response to disk in chunks; avoids loading the entire file into RAM."""
    def _write_chunks(resp, out):
        try:
            total = int(resp.headers.get("Content-Length", 0) or 0)
        except Exception:
            total = 0
        received = 0
        if progress_callback:
            progress_callback(0, total)
        while True:
            if cancel_check and cancel_check():
                raise UpdateCancelled("Download cancelled")
            chunk = resp.read(65536)
            if not chunk:
                break
            out.write(chunk)
            received += len(chunk)
            if progress_callback:
                progress_callback(received, total)

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            with destination.open("wb") as out:
                _write_chunks(resp, out)
    except urllib.error.URLError as exc:
        reason = exc.reason
        cert_error = isinstance(reason, ssl.SSLCertVerificationError)
        if not cert_error and isinstance(reason, ssl.SSLError):
            cert_error = "CERTIFICATE_VERIFY_FAILED" in str(reason)
        if not cert_error:
            raise

        # Fallback for Python environments where system CA chain is not configured.
        insecure_ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout_sec, context=insecure_ctx) as resp:
            with destination.open("wb") as out:
                _write_chunks(resp, out)


def _download_to_path(
    url: str,
    destination: Path,
    progress_callback: Callable[[int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> None:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/octet-stream",
            "User-Agent": "FFBuilder-Updater",
        },
    )
    try:
        _stream_to_file(
            req,
            destination,
            timeout_sec=120,
            progress_callback=progress_callback,
            cancel_check=cancel_check,
        )
    except UpdateCancelled:
        try:
            destination.unlink(missing_ok=True)
        except Exception:
            pass
        raise


def _default_download_dir() -> Path:
    downloads_dir = Path.home() / "Downloads"
    downloads_dir.mkdir(parents=True, exist_ok=True)
    return downloads_dir


def download_update_asset(
    download_url: str,
    file_name: str = "",
    *,
    destination_dir: Path | None = None,
    required_suffix: str = "",
    progress_callback: Callable[[int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> Path:
    """Download a release asset into *destination_dir* (default: Downloads)."""
    dest_dir = Path(destination_dir) if destination_dir else _default_download_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)

    if file_name.strip():
        safe_name = Path(file_name.strip()).name
    else:
        parsed = urlparse(download_url)
        suffix = required_suffix or (Path(parsed.path).suffix if parsed.path else "")
        safe_name = Path(parsed.path).name or f"FFBuilder-update{suffix}"
    if required_suffix and not safe_name.lower().endswith(required_suffix.lower()):
        safe_name += required_suffix

    destination = dest_dir / safe_name
    _download_to_path(
        download_url,
        destination,
        progress_callback=progress_callback,
        cancel_check=cancel_check,
    )
    return destination


def download_release_dmg(
    download_url: str,
    file_name: str = "",
    *,
    destination_dir: Path | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> Path:
    return download_update_asset(
        download_url,
        file_name,
        destination_dir=destination_dir,
        required_suffix=".dmg",
        progress_callback=progress_callback,
        cancel_check=cancel_check,
    )


def download_windows_setup(
    download_url: str,
    file_name: str = "",
    *,
    destination_dir: Path | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> Path:
    return download_update_asset(
        download_url,
        file_name,
        destination_dir=destination_dir,
        required_suffix=".exe",
        progress_callback=progress_callback,
        cancel_check=cancel_check,
    )


def launch_windows_installer(installer_path: Path) -> None:
    """Start the downloaded setup EXE and return immediately."""
    path = Path(installer_path)
    if hasattr(os, "startfile"):
        os.startfile(str(path))  # type: ignore[attr-defined]
        return
    subprocess.Popen([str(path)], close_fds=True)


def _attach_dmg(dmg_path: Path) -> list[str]:
    proc = subprocess.run(
        ["hdiutil", "attach", str(dmg_path), "-nobrowse", "-plist"],
        capture_output=True,
        check=True,
    )
    data = plistlib.loads(proc.stdout)
    mounts: list[str] = []
    for entity in data.get("system-entities", []):
        if not isinstance(entity, dict):
            continue
        mount_point = entity.get("mount-point")
        if isinstance(mount_point, str) and mount_point:
            mounts.append(mount_point)
    return mounts


def _detach_mount(mount_point: str) -> None:
    subprocess.run(["hdiutil", "detach", mount_point, "-quiet"], capture_output=True)


def _escape_for_osascript(shell_command: str) -> str:
    return shell_command.replace("\\", "\\\\").replace('"', '\\"')


def install_app_from_dmg(dmg_path: Path) -> tuple[bool, str, str]:
    mounts: list[str] = []
    try:
        mounts = _attach_dmg(dmg_path)
        if not mounts:
            return False, "", "Nem sikerült csatolni a DMG-t."

        source_app: Path | None = None
        for mount in mounts:
            mount_path = Path(mount)
            apps = list(mount_path.glob("*.app"))
            if apps:
                source_app = apps[0]
                break

        if source_app is None:
            return False, "", "Nem található .app a DMG-ben."

        destination = Path("/Applications") / source_app.name

        # First try direct copy (works if user has write permission).
        direct = subprocess.run(
            ["ditto", str(source_app), str(destination)],
            capture_output=True,
            text=True,
        )
        if direct.returncode != 0:
            # Fallback with elevation prompt.
            cmd = f"ditto {shlex.quote(str(source_app))} {shlex.quote(str(destination))}"
            osa_cmd = _escape_for_osascript(cmd)
            elevated = subprocess.run(
                ["osascript", "-e", f'do shell script "{osa_cmd}" with administrator privileges'],
                capture_output=True,
                text=True,
            )
            if elevated.returncode != 0:
                err = elevated.stderr.strip() or elevated.stdout.strip() or "Telepítés sikertelen."
                return False, "", err

        return True, str(destination), "Sikeres frissítés"
    except Exception as exc:
        return False, "", str(exc)
    finally:
        for mount in mounts:
            _detach_mount(mount)


def download_and_install_release(download_url: str, file_name: str = "") -> dict:
    try:
        dmg_path = download_release_dmg(download_url, file_name)
    except Exception as exc:
        return {"ok": False, "error": f"Letöltési hiba: {exc}"}

    ok, app_path, message = install_app_from_dmg(dmg_path)
    if not ok:
        return {"ok": False, "error": message, "dmg_path": str(dmg_path)}

    return {
        "ok": True,
        "app_path": app_path,
        "dmg_path": str(dmg_path),
        "message": message,
    }
