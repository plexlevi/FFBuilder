"""Detect the visible content area (real aspect ratio) of videos with bars.

Supports black pillarbox/letterbox bars and blurred/extended side backgrounds.
The detector samples several frames, converts them to small grayscale frames
and analyses luminance and horizontal/vertical detail energy per column/row.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from app.services.ffmpeg.manager import find_binaries

ANALYSIS_WIDTH = 320
SAMPLE_COUNT = 5
_BLACK_LUMA_THRESHOLD = 12.0
_ACTIVITY_THRESHOLD_MIN = 0.35

_COMMON_RATIOS: tuple[tuple[int, int], ...] = (
    (16, 9),
    (9, 16),
    (4, 3),
    (3, 4),
    (3, 2),
    (2, 3),
    (1, 1),
    (4, 5),
    (5, 4),
    (21, 9),
    (9, 21),
    (5, 3),
    (3, 5),
    (8, 5),
    (5, 8),
    (2, 1),
    (1, 2),
)


def _probe_video(video_path: str, ffprobe_bin: str) -> dict:
    cmd = [
        ffprobe_bin,
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries",
        "stream=width,height,duration:stream_tags=rotate:stream_side_data=rotation:format=duration",
        "-of", "json",
        video_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=12)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or "ffprobe failed").strip())
    payload = json.loads(result.stdout or "{}")
    streams = payload.get("streams") or []
    if not streams:
        raise RuntimeError("No video stream found.")
    stream = streams[0]
    width = int(stream.get("width") or 0)
    height = int(stream.get("height") or 0)
    if width <= 0 or height <= 0:
        raise RuntimeError("Could not determine video dimensions.")

    rotation = 0
    try:
        rotation = int(stream.get("tags", {}).get("rotate") or 0)
    except (TypeError, ValueError):
        rotation = 0
    for side in stream.get("side_data_list") or []:
        if isinstance(side, dict) and "rotation" in side:
            try:
                rotation = int(side["rotation"])
            except (TypeError, ValueError):
                pass
            break
    if abs(rotation) % 180 == 90:
        width, height = height, width

    duration = 0.0
    for raw in (stream.get("duration"), (payload.get("format") or {}).get("duration")):
        try:
            value = float(raw)
            if value > 0:
                duration = value
                break
        except (TypeError, ValueError):
            continue
    return {"width": width, "height": height, "duration": duration}


def _sample_frames(video_path: str, ffmpeg_bin: str, width: int, height: int, duration: float) -> list[bytes]:
    analysis_height = max(2, int(round(height * ANALYSIS_WIDTH / float(width))))
    if duration > 0.2:
        times = [
            duration * fraction
            for fraction in (0.1, 0.3, 0.5, 0.7, 0.9)
        ][:SAMPLE_COUNT]
    else:
        times = [0.0]

    frames: list[bytes] = []
    for timestamp in times:
        cmd = [
            ffmpeg_bin,
            "-nostdin",
            "-hide_banner",
            "-loglevel", "error",
            "-ss", f"{timestamp:.3f}",
            "-i", video_path,
            "-map", "0:v:0",
            "-an", "-sn", "-dn",
            "-frames:v", "1",
            "-vf", f"scale={ANALYSIS_WIDTH}:{analysis_height}:flags=area,format=gray",
            "-f", "rawvideo",
            "-",
        ]
        try:
            result = subprocess.run(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False, timeout=10
            )
        except Exception:
            continue
        expected = ANALYSIS_WIDTH * analysis_height
        if result.returncode == 0 and len(result.stdout) >= expected:
            frames.append(bytes(result.stdout[:expected]))
    if not frames:
        # Fallback: try the very first frame without seeking.
        cmd = [
            ffmpeg_bin, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-i", video_path, "-map", "0:v:0", "-an", "-sn", "-dn",
            "-frames:v", "1",
            "-vf", f"scale={ANALYSIS_WIDTH}:{analysis_height}:flags=area,format=gray",
            "-f", "rawvideo", "-",
        ]
        result = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False, timeout=10
        )
        expected = ANALYSIS_WIDTH * analysis_height
        if result.returncode == 0 and len(result.stdout) >= expected:
            frames.append(bytes(result.stdout[:expected]))
    if not frames:
        raise RuntimeError("Could not read video frames for analysis.")
    return frames


def _activity_profiles(frames: list[bytes], width: int, height: int) -> dict:
    """Return per-column/per-row luminance and detail activity averages."""
    col_luma = [0.0] * width
    row_luma = [0.0] * height
    col_hgrad = [0.0] * width
    row_vgrad = [0.0] * height
    frame_count = len(frames)
    for frame in frames:
        for y in range(height):
            base = y * width
            row = frame[base:base + width]
            prev = row[0]
            row_sum = 0.0
            vgrad_sum = 0.0
            # vertical gradient vs previous row
            if y > 0:
                prev_row = frame[(y - 1) * width:y * width]
            for x in range(width):
                value = row[x]
                row_sum += value
                col_luma[x] += value
                if x > 0:
                    hgrad = abs(value - prev)
                    col_hgrad[x] += hgrad
                    prev = value
                if y > 0:
                    vgrad_sum += abs(value - prev_row[x])
            row_luma[y] += row_sum / width
            row_vgrad[y] += vgrad_sum / width
    inv_frames = 1.0 / frame_count
    inv_rows = 1.0 / max(1, height)
    col_luma = [v * inv_frames * inv_rows for v in col_luma]
    row_luma = [v * inv_frames for v in row_luma]
    col_activity = [v * inv_frames * inv_rows for v in col_hgrad]
    row_activity = [v * inv_frames for v in row_vgrad]
    return {
        "col_luma": col_luma,
        "row_luma": row_luma,
        "col_activity": col_activity,
        "row_activity": row_activity,
    }


def _smooth(values: list[float], window: int = 7) -> list[float]:
    if not values or window <= 1:
        return list(values)
    half = window // 2
    out: list[float] = []
    n = len(values)
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        out.append(sum(values[lo:hi]) / (hi - lo))
    return out


def _find_black_bounds(values: list[float], threshold: float = _BLACK_LUMA_THRESHOLD) -> tuple[int, int] | None:
    n = len(values)
    if n < 8:
        return None
    left = 0
    while left < n and values[left] < threshold:
        left += 1
    right = n
    while right > left and values[right - 1] < threshold:
        right -= 1
    if left >= right:
        return None
    # Only treat as bars if a real border was found on both sides or one side
    # with a meaningful width; otherwise the frame may just be dark.
    if left == 0 and right == n:
        return None
    if (right - left) < int(n * 0.12):
        return None
    return left, right


def _find_detail_bounds(activity: list[float]) -> tuple[int, int] | None:
    """Locate sharp content edges against blurred/extended bars.

    Blurred pillarbox/letterbox backgrounds have low detail energy, while the
    boundary between the sharp content and the blurred background creates a
    strong straight edge line. We look for a symmetric-ish left/right (or
    top/bottom) pair of strong edge peaks around the frame center.
    """
    n = len(activity)
    if n < 8:
        return None
    smooth = _smooth(activity, 5)
    ordered = sorted(smooth)
    median = ordered[len(ordered) // 2]
    peak_threshold = max(8.0, median * 4.0)
    if max(smooth) < peak_threshold:
        return None

    # Group adjacent active columns into local peaks.
    peaks: list[tuple[float, int]] = []
    i = 0
    while i < n:
        if smooth[i] < peak_threshold:
            i += 1
            continue
        j = i
        best_idx = i
        best_val = smooth[i]
        while j + 1 < n and smooth[j + 1] >= peak_threshold:
            j += 1
            if smooth[j] > best_val:
                best_val = smooth[j]
                best_idx = j
        peaks.append((best_val, best_idx))
        i = j + 1
    if len(peaks) < 2:
        return None

    center_pos = (n - 1) / 2.0
    best_pair: tuple[int, int] | None = None
    best_score = 0.0
    for li in range(len(peaks)):
        lval, lpos = peaks[li]
        if lpos >= n // 2:
            continue
        for ri in range(li + 1, len(peaks)):
            rval, rpos = peaks[ri]
            if rpos <= n // 2:
                continue
            width = rpos - lpos
            frac = width / float(n)
            if frac < 0.12 or frac > 0.98:
                continue
            mid = (lpos + rpos) / 2.0
            symmetry = 1.0 / (1.0 + abs(mid - center_pos) / max(1.0, n * 0.10))
            score = min(lval, rval) * symmetry
            if score > best_score:
                best_score = score
                best_pair = (lpos, rpos)
    if best_pair is None:
        return None
    left, right = best_pair

    def _refine(pos: int) -> int:
        lo = max(0, pos - 4)
        hi = min(n, pos + 5)
        return max(range(lo, hi), key=lambda idx: activity[idx])

    left = _refine(left)
    right = _refine(right)
    if (right - left) < int(n * 0.10):
        return None
    return left, right


def _ratio_label(aspect: float) -> str:
    best_label = ""
    best_diff = 999.0
    for a, b in _COMMON_RATIOS:
        target = a / float(b)
        diff = abs(aspect - target) / target
        if diff < best_diff:
            best_diff = diff
            best_label = f"{a}:{b}"
    if best_diff <= 0.015:
        return best_label
    # Reduced exact ratio from integer pixel dimensions is computed by caller.
    return ""


def analyze_frames(frames: list[bytes], width: int, height: int, *, source_width: int, source_height: int) -> dict:
    """Analyze raw grayscale frames and return content rectangle/aspect info."""
    profiles = _activity_profiles(frames, width, height)

    black_x = _find_black_bounds(profiles["col_luma"])
    detail_x = _find_detail_bounds(profiles["col_activity"]) if black_x is None else None
    black_y = _find_black_bounds(profiles["row_luma"])
    detail_y = _find_detail_bounds(profiles["row_activity"]) if black_y is None else None
    x_bounds = black_x or detail_x or (0, width)
    y_bounds = black_y or detail_y or (0, height)
    if black_x is not None or black_y is not None:
        method = "black-bars"
    elif detail_x is not None or detail_y is not None:
        method = "detail-bars"
    else:
        method = "full-frame"

    ax0, ax1 = x_bounds
    ay0, ay1 = y_bounds
    scale_x = source_width / float(width)
    scale_y = source_height / float(height)
    x0 = int(round(ax0 * scale_x))
    y0 = int(round(ay0 * scale_y))
    x1 = int(round(ax1 * scale_x))
    y1 = int(round(ay1 * scale_y))
    x0 = max(0, min(source_width, x0))
    y0 = max(0, min(source_height, y0))
    x1 = max(x0 + 1, min(source_width, x1))
    y1 = max(y0 + 1, min(source_height, y1))
    content_width = x1 - x0
    content_height = y1 - y0
    aspect = content_width / float(content_height)
    g = math.gcd(content_width, content_height)
    exact_ratio = f"{content_width // g}:{content_height // g}"
    label = _ratio_label(aspect) or exact_ratio
    use_exact = not _ratio_label(aspect)
    return {
        "source_width": source_width,
        "source_height": source_height,
        "content_x": x0,
        "content_y": y0,
        "content_width": content_width,
        "content_height": content_height,
        "aspect": aspect,
        "ratio": exact_ratio if use_exact else label,
        "ratio_exact": exact_ratio,
        "bars": {
            "left": x0,
            "right": source_width - x1,
            "top": y0,
            "bottom": source_height - y1,
        },
        "method": method,
        "crop_filter": f"crop={content_width}:{content_height}:{x0}:{y0}",
    }


def detect_content_aspect(video_path: str, *, ffmpeg_bin: str = "", ffprobe_bin: str = "") -> dict:
    """Detect the visible content rectangle and real aspect ratio of a video."""
    path = str(video_path or "")
    if not path or not Path(path).is_file():
        raise FileNotFoundError(f"Video not found: {path}")
    if not ffmpeg_bin or not ffprobe_bin:
        found_ffmpeg, found_ffprobe = find_binaries()
        ffmpeg_bin = ffmpeg_bin or found_ffmpeg or ""
        ffprobe_bin = ffprobe_bin or found_ffprobe or ""
    if not ffmpeg_bin:
        raise RuntimeError("FFmpeg not found.")
    if not ffprobe_bin:
        raise RuntimeError("FFprobe not found.")
    meta = _probe_video(path, ffprobe_bin)
    frames = _sample_frames(
        path, ffmpeg_bin, meta["width"], meta["height"], meta["duration"]
    )
    analysis_height = max(2, int(round(meta["height"] * ANALYSIS_WIDTH / float(meta["width"]))))
    result = analyze_frames(
        frames,
        ANALYSIS_WIDTH,
        analysis_height,
        source_width=meta["width"],
        source_height=meta["height"],
    )
    result["path"] = path
    result["filename"] = Path(path).name
    return result
