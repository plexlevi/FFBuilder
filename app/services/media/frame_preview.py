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
    timestamp: float | None = None,
    scale_width: int = 0,
    image_format: str = "png",
    timeout: int = 15,
) -> bytes:
    """Return image bytes for one frame of *input_path*.

    FFmpeg autorotation is applied by default, so the returned frame matches
    the coordinate space of the user's `-vf crop=...` filter.
    """
    path = str(input_path or "").strip()
    if not path:
        raise RuntimeError("No input file.")
    ffmpeg = str(ffmpeg_bin or "").strip() or "ffmpeg"
    seek_time = (
        preview_timestamp(duration_seconds)
        if timestamp is None
        else max(0.0, float(timestamp or 0.0))
    )

    def _run(seek: float) -> subprocess.CompletedProcess:
        cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
        if seek > 0:
            cmd += ["-ss", f"{seek:.3f}"]
        cmd += [
            "-i", path,
            "-map", "0:v:0",
            "-an", "-sn", "-dn",
            "-frames:v", "1",
        ]
        if scale_width and int(scale_width) > 0:
            cmd += ["-vf", f"scale='min({int(scale_width)},iw)':-2"]
        fmt = str(image_format or "png").lower()
        if fmt in ("jpg", "jpeg", "mjpeg"):
            cmd += ["-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "3", "-"]
        else:
            cmd += ["-f", "image2pipe", "-vcodec", "png", "-"]
        return subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=timeout,
        )

    attempts = [seek_time] if seek_time > 0 else [0.0]
    if seek_time > 0:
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


def extract_thumbnail_strip(
    input_path: str,
    ffmpeg_bin: str = "",
    *,
    duration_seconds: float = 0.0,
    count: int = 10,
    height: int = 72,
    timeout: int = 25,
) -> bytes:
    """Return a horizontal PNG thumbnail strip for the timeline (or b"")."""
    path = str(input_path or "").strip()
    if not path:
        return b""
    try:
        duration = float(duration_seconds or 0.0)
    except (TypeError, ValueError):
        duration = 0.0
    if duration <= 0.0:
        return b""
    n = max(1, min(20, int(count or 10)))
    fps = n / max(0.1, duration)
    ffmpeg = str(ffmpeg_bin or "").strip() or "ffmpeg"
    cmd = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        path,
        "-an",
        "-sn",
        "-dn",
        "-vf",
        f"fps={fps:.6f},scale=-2:{max(24, int(height))},tile={n}x1",
        "-frames:v",
        "1",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-",
    ]
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=timeout,
        )
    except Exception:
        return b""
    if result.returncode == 0 and result.stdout:
        return bytes(result.stdout)
    return b""


def extract_thumbnail_at(
    input_path: str,
    ffmpeg_bin: str = "",
    *,
    timestamp: float = 0.0,
    height: int = 72,
    timeout: int = 10,
) -> bytes:
    """Extract a small thumbnail at *timestamp* using fast input seeking."""
    path = str(input_path or "").strip()
    if not path:
        return b""
    ffmpeg = str(ffmpeg_bin or "").strip() or "ffmpeg"
    seek = max(0.0, float(timestamp or 0.0))
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
    if seek > 0:
        cmd += ["-ss", f"{seek:.3f}"]
    cmd += [
        "-i",
        path,
        "-map",
        "0:v:0",
        "-an",
        "-sn",
        "-dn",
        "-frames:v",
        "1",
        "-vf",
        f"scale=-2:{max(24, int(height))}",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-",
    ]
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=timeout,
        )
    except Exception:
        return b""
    if result.returncode == 0 and result.stdout:
        return bytes(result.stdout)
    return b""
