"""Extract a single preview frame from a video/image for UI dialogs."""

from __future__ import annotations

import subprocess


def preview_timestamp(duration_seconds: float) -> float:
    """Choose a useful preview timestamp (avoids a black fade-in frame)."""
    try:
        duration = float(duration_seconds or 0.0)
    except (TypeError, ValueError):
        duration = 0.0
    if duration <= 0.0:
        return 0.0
    return max(0.0, min(2.0, duration * 0.1))


def extract_preview_frame(
    input_path: str,
    ffmpeg_bin: str = "",
    *,
    duration_seconds: float = 0.0,
    timeout: int = 15,
) -> bytes:
    """Return PNG bytes for one frame of *input_path*.

    FFmpeg autorotation is applied by default, so the returned frame matches
    the coordinate space of the user's `-vf crop=...` filter.
    """
    path = str(input_path or "").strip()
    if not path:
        raise RuntimeError("No input file.")
    ffmpeg = str(ffmpeg_bin or "").strip() or "ffmpeg"
    timestamp = preview_timestamp(duration_seconds)

    def _run(seek: float) -> subprocess.CompletedProcess:
        cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
        if seek > 0:
            cmd += ["-ss", f"{seek:.3f}"]
        cmd += [
            "-i", path,
            "-map", "0:v:0",
            "-an", "-sn", "-dn",
            "-frames:v", "1",
            "-f", "image2pipe",
            "-vcodec", "png",
            "-",
        ]
        return subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=timeout,
        )

    attempts = [timestamp] if timestamp > 0 else [0.0]
    if timestamp > 0:
        attempts.append(0.0)
    last_error = ""
    for seek in attempts:
        try:
            result = _run(seek)
        except Exception as exc:
            last_error = str(exc)
            continue
        if result.returncode == 0 and result.stdout:
            return bytes(result.stdout)
        stderr = (result.stderr or b"").decode("utf-8", errors="replace").strip()
        last_error = stderr.splitlines()[-1] if stderr else "ffmpeg failed to extract a frame"
    raise RuntimeError(last_error or "Could not extract a preview frame.")
