"""Estimate FFmpeg output size from a command line and source metadata.

The estimator is intentionally heuristic: it understands the common options
used by FFBuilder presets (stream copy, CRF, video/audio bitrate, scale/fps
filters, simple trims, audio-only commands) and provides a useful ballpark
number that updates live in the file list.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.domain.file_types import is_image_path


@dataclass(frozen=True)
class CommandSizeParams:
    invalid: bool = False
    is_concat: bool = False
    video_enabled: bool = True
    video_encoder: str = ""
    video_bitrate_kbps: float | None = None
    video_maxrate_kbps: float | None = None
    video_crf: float | None = None
    vf_filter: str = ""
    video_scale_width: int | None = None
    video_scale_height: int | None = None
    video_fps: float | None = None
    audio_enabled: bool = True
    audio_encoder: str = ""
    audio_bitrate_kbps: float | None = None
    audio_channels: int | None = None
    audio_sample_rate: int | None = None
    trim_start: float | None = None
    trim_end: float | None = None
    trim_duration: float | None = None
    output_extension: str = ""


def _parse_rate_kbps(value: str | None) -> float | None:
    raw = str(value or "").strip().replace(",", ".")
    if not raw:
        return None
    match = re.match(r"^(\d+(?:\.\d+)?)\s*([kKmMgG]?)$", raw)
    if not match:
        return None
    number = float(match.group(1))
    suffix = match.group(2).lower()
    if suffix == "k":
        kbps = number
    elif suffix == "m":
        kbps = number * 1000.0
    elif suffix == "g":
        kbps = number * 1_000_000.0
    else:
        # Bare numbers are bits per second in FFmpeg.
        kbps = number / 1000.0
    return kbps if kbps > 0 else None


def _parse_time_seconds(value: str | None) -> float | None:
    raw = str(value or "").strip().replace(",", ".")
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        pass
    parts = raw.split(":")
    if len(parts) < 2 or len(parts) > 3:
        return None
    try:
        values = [float(p) for p in parts]
    except ValueError:
        return None
    if len(values) == 2:
        return values[0] * 60.0 + values[1]
    return values[0] * 3600.0 + values[1] * 60.0 + values[2]


def _last_opt(
    args: list[str],
    names: tuple[str, ...],
    *,
    allow_suffix: bool = True,
) -> str | None:
    result: str | None = None
    for idx, arg in enumerate(args):
        matched = False
        for name in names:
            if arg == name or (allow_suffix and arg.startswith(name + ":")):
                matched = True
                break
        if not matched:
            continue
        if idx + 1 < len(args):
            result = args[idx + 1]
    return result


def _has_flag(args: list[str], names: tuple[str, ...]) -> bool:
    return any(arg in names for arg in args)


def _stream_maps(args: list[str]) -> list[str]:
    maps: list[str] = []
    for idx, arg in enumerate(args):
        if arg == "-map" and idx + 1 < len(args):
            maps.append(args[idx + 1])
    return maps


def _map_has_video(mapping: str) -> bool:
    value = mapping.strip().lower()
    if re.fullmatch(r"\d+\??", value):
        return True
    return bool(re.search(r"(^|:)v($|:|\?)", value))


def _map_has_audio(mapping: str) -> bool:
    value = mapping.strip().lower()
    if re.fullmatch(r"\d+\??", value):
        return True
    return bool(re.search(r"(^|:)a($|:|\?)", value))


def _eval_scale_dim(token: str, src_w: int, src_h: int) -> int | None:
    raw = token.strip().strip("'\"")
    if not raw:
        return None
    raw_lower = raw.lower()
    if raw_lower == "ih":
        return src_h
    if raw_lower == "iw":
        return src_w
    try:
        number = int(round(float(raw)))
    except ValueError:
        number = 0
    if number > 0:
        return number
    if number in (-1, -2):
        return None  # preserve aspect ratio
    # Common clamp form: min(1080,ih) / min(1920,iw)
    match = re.match(r"min\(\s*(\d+)\s*,\s*(ih|iw)\s*\)", raw_lower)
    if match:
        limit = int(match.group(1))
        ref = src_h if match.group(2) == "ih" else src_w
        return min(limit, ref)
    # Percentage scale form: trunc(iw*0.5/2)*2 / trunc(ih*1.5/2)*2
    match = re.match(
        r"trunc\(\s*(iw|ih)\s*\*\s*([0-9.]+)\s*/\s*2\s*\)\s*\*\s*2", raw_lower
    )
    if match:
        ref = src_w if match.group(1) == "iw" else src_h
        try:
            factor = float(match.group(2))
        except ValueError:
            return None
        return max(2, int(round(ref * factor / 2.0)) * 2)
    return None


def _parse_scale(vf: str, src_w: int, src_h: int) -> tuple[int | None, int | None, float | None]:
    width: int | None = None
    height: int | None = None
    fps_value: float | None = None
    if not vf:
        return width, height, fps_value

    fps_match = re.search(r"(?:^|,)fps=([0-9]+(?:\.[0-9]+)?)(?:/1)?", vf)
    if fps_match:
        try:
            fps_value = float(fps_match.group(1))
        except ValueError:
            pass

    # Match scale=<w>:<h>; expressions may be quoted or min(a,ih).
    token_re = r"('[^']*'|min\([^)]*\)|[^,:]+)"
    for match in re.finditer(rf"scale={token_re}(?::{token_re})?", vf):
        w_token = match.group(1)
        h_token = match.group(2)
        parsed_w = _eval_scale_dim(w_token, src_w, src_h)
        parsed_h = _eval_scale_dim(h_token, src_w, src_h) if h_token is not None else None
        if parsed_w is None and parsed_h is not None and src_h > 0:
            parsed_w = max(2, int(round(parsed_h * (src_w / float(src_h)) / 2.0)) * 2)
        elif parsed_h is None and parsed_w is not None and src_w > 0:
            parsed_h = max(2, int(round(parsed_w * (src_h / float(src_w)) / 2.0)) * 2)
        width, height = parsed_w, parsed_h

    return width, height, fps_value


def _parse_fps_token(value: str | None) -> float | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        if "/" in raw:
            num, den = raw.split("/", 1)
            val = float(num) / float(den)
        else:
            val = float(raw)
        return val if val > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def parse_command_params(command: str) -> CommandSizeParams:
    """Parse the subset of FFmpeg options needed for output-size estimation."""
    try:
        args = shlex.split(str(command or ""))
    except ValueError:
        return CommandSizeParams(invalid=True)
    if not args:
        return CommandSizeParams(invalid=True)

    inputs: list[str] = []
    for idx, arg in enumerate(args):
        if arg == "-i" and idx + 1 < len(args):
            inputs.append(args[idx + 1])
    if not inputs:
        return CommandSizeParams(invalid=True)

    container = (_last_opt(args, ("-f",), allow_suffix=False) or "").strip().lower()
    if container == "concat":
        return CommandSizeParams(is_concat=True)

    generic_codec = _last_opt(args, ("-c", "-codec"), allow_suffix=False)
    video_encoder = (_last_opt(args, ("-c:v", "-vcodec", "-codec:v")) or generic_codec or "").strip().lower()
    audio_encoder = (_last_opt(args, ("-c:a", "-acodec", "-codec:a")) or generic_codec or "").strip().lower()

    maps = _stream_maps(args)
    video_enabled = not _has_flag(args, ("-vn",))
    audio_enabled = not _has_flag(args, ("-an",))
    if maps:
        video_enabled = any(_map_has_video(mapping) for mapping in maps)
        audio_enabled = any(_map_has_audio(mapping) for mapping in maps)

    if video_encoder in ("none",):
        video_enabled = False
    if audio_encoder in ("none",):
        audio_enabled = False

    video_bitrate_kbps = _parse_rate_kbps(_last_opt(args, ("-b:v", "-vb")))
    video_crf_raw = _last_opt(args, ("-crf",))
    video_crf: float | None = None
    if video_crf_raw is not None:
        try:
            video_crf = float(video_crf_raw)
        except ValueError:
            pass
    if video_crf is None:
        q_raw = _last_opt(args, ("-q:v", "-qscale:v"))
        if q_raw is not None:
            try:
                q_val = float(q_raw)
                video_crf = max(0.0, min(51.0, q_val * 1.7))
            except ValueError:
                pass
    video_maxrate_kbps = _parse_rate_kbps(_last_opt(args, ("-maxrate",)))

    vf_filter = _last_opt(args, ("-vf", "-filter:v")) or ""
    explicit_size = _last_opt(args, ("-s", "-video_size"))
    scale_w = scale_h = None
    if explicit_size and "x" in explicit_size.lower():
        try:
            w_s, h_s = explicit_size.lower().split("x", 1)
            scale_w, scale_h = int(w_s), int(h_s)
        except ValueError:
            pass
    explicit_fps = _parse_fps_token(_last_opt(args, ("-r", "-framerate")))
    video_fps = explicit_fps

    audio_bitrate_kbps = _parse_rate_kbps(_last_opt(args, ("-b:a", "-ab")))
    channels_raw = _last_opt(args, ("-ac",))
    channels: int | None = None
    if channels_raw and channels_raw.isdigit():
        channels = max(1, int(channels_raw))
    sr_raw = _last_opt(args, ("-ar",))
    sample_rate: int | None = None
    if sr_raw and sr_raw.isdigit():
        sample_rate = int(sr_raw)

    trim_start = _parse_time_seconds(_last_opt(args, ("-ss",)))
    trim_duration = _parse_time_seconds(_last_opt(args, ("-t",)))
    trim_end = _parse_time_seconds(_last_opt(args, ("-to",)))

    output_extension = ""
    if args and not str(args[-1]).startswith("-"):
        output_extension = Path(str(args[-1])).suffix.lstrip(".").lower()

    return CommandSizeParams(
        invalid=False,
        is_concat=False,
        video_enabled=video_enabled,
        video_encoder=video_encoder,
        video_bitrate_kbps=video_bitrate_kbps,
        video_maxrate_kbps=video_maxrate_kbps,
        video_crf=video_crf,
        vf_filter=vf_filter,
        video_scale_width=scale_w,
        video_scale_height=scale_h,
        video_fps=video_fps,
        audio_enabled=audio_enabled,
        audio_encoder=audio_encoder,
        audio_bitrate_kbps=audio_bitrate_kbps,
        audio_channels=channels,
        audio_sample_rate=sample_rate,
        trim_start=trim_start,
        trim_end=trim_end,
        trim_duration=trim_duration,
        output_extension=output_extension,
    )


def _parse_number(text: Any) -> float | None:
    raw = str(text or "").strip().replace(",", ".")
    match = re.search(r"-?\d+(?:\.\d+)?", raw)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def _parse_resolution(info: dict) -> tuple[int, int]:
    raw = str(info.get("resolution", "") or "")
    match = re.search(r"(\d+)\s*[x×]\s*(\d+)", raw, flags=re.I)
    if match:
        w, h = int(match.group(1)), int(match.group(2))
        if w > 0 and h > 0:
            return w, h
    return 1920, 1080


def _parse_fps_info(info: dict) -> float:
    value = _parse_number(info.get("fps"))
    if value and value > 0:
        return value
    return 30.0


def _parse_bitrate_kbps_field(value: Any) -> float | None:
    raw = str(value or "").strip().replace(",", ".")
    if not raw or raw.lower().startswith(("unknown", "n/a", "—")):
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*([kKmMgG]?)b(?:ps|/s)?", raw, flags=re.I)
    if match:
        num = float(match.group(1))
        suffix = match.group(2).lower()
        if suffix == "m":
            return num * 1000.0
        if suffix == "g":
            return num * 1_000_000.0
        if suffix == "k":
            return num
        return num / 1000.0
    num = _parse_number(raw)
    return num if num and num > 0 else None


def _parse_size_bytes(text: Any) -> float | None:
    raw = str(text or "").strip().replace(",", ".")
    match = re.search(r"(\d+(?:\.\d+)?)\s*(B|KB|MB|GB|TB)", raw, flags=re.I)
    if not match:
        return None
    num = float(match.group(1))
    unit = match.group(2).upper()
    factor = {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3, "TB": 1024 ** 4}[unit]
    return num * factor


def _parse_channels_info(info: dict) -> int:
    raw = str(info.get("audio_channels", "") or "").strip().lower()
    if raw.isdigit():
        return max(1, int(raw))
    layout = str(info.get("audio_channel_layout", "") or "").strip().lower()
    mapping = {"mono": 1, "stereo": 2, "5.1": 6, "7.1": 8, "4.0": 4, "5.0": 5}
    if layout in mapping:
        return mapping[layout]
    if raw in mapping:
        return mapping[raw]
    return 2


def _parse_sample_rate_info(info: dict) -> int:
    raw = str(info.get("audio_sample_rate", "") or "")
    match = re.search(r"(\d{4,6})", raw)
    if match:
        value = int(match.group(1))
        if value >= 8000:
            return value
    return 48000


def _has_audio(info: dict) -> bool:
    audio = str(info.get("audio", "") or "").strip().lower()
    if not audio or audio == "no audio" or "no audio" in audio:
        return False
    return True


def _codec_kind(encoder: str) -> str:
    enc = (encoder or "").lower()
    if any(token in enc for token in ("hevc", "h265", "x265")):
        return "hevc"
    if any(token in enc for token in ("vp9", "vp8")):
        return "vp9"
    if "av1" in enc:
        return "av1"
    if "prores" in enc:
        return "prores"
    return "h264"


def _quality_from_crf(kind: str, crf: float) -> float:
    if kind == "vp9":
        q = (40.0 - crf) / 22.0
    elif kind == "hevc":
        q = (32.0 - crf) / 14.0
    else:
        q = (30.0 - crf) / 14.0
    return max(0.0, min(1.0, q))


def _model_video_bps(kind: str, quality: float, height: float, fps: float) -> float:
    q = max(0.0, min(1.0, quality))
    if kind == "hevc":
        mbps = 0.5 + (q ** 1.4) * 7.0
    elif kind == "vp9":
        mbps = 0.6 + (q ** 1.4) * 8.0
    elif kind == "av1":
        mbps = 0.5 + (q ** 1.4) * 6.5
    else:
        mbps = 0.8 + (q ** 1.4) * 11.2
    pixel_ratio = max(0.18, (max(1.0, height) / 1080.0) ** 2)
    fps_ratio = max(0.4, min(2.5, max(1.0, fps) / 30.0))
    return mbps * 1_000_000.0 * pixel_ratio * fps_ratio


def _estimate_duration(params: CommandSizeParams, info: dict) -> float:
    try:
        source = float(info.get("__duration_seconds", 0.0) or 0.0)
    except (TypeError, ValueError):
        source = 0.0
    if source <= 0:
        return 0.0
    start = params.trim_start or 0.0
    if start < 0:
        start = 0.0
    remaining = max(0.0, source - start)
    duration = remaining
    if params.trim_duration is not None and params.trim_duration > 0:
        duration = min(duration, params.trim_duration)
    if params.trim_end is not None:
        end = params.trim_end
        if end > start:
            duration = min(duration, end - start)
    return max(0.0, duration)


def _estimate_image_output_bytes(params: CommandSizeParams, info: dict) -> int:
    if params.invalid or params.is_concat:
        return 0
    src_w, src_h = _parse_resolution(info)
    filter_w, filter_h, _ = _parse_scale(params.vf_filter, src_w, src_h)
    target_w = params.video_scale_width or filter_w or src_w
    target_h = params.video_scale_height or filter_h or src_h
    if params.video_scale_width and params.video_scale_height is None:
        target_h = max(1, int(round(params.video_scale_width * (src_h / float(src_w)))))
    elif params.video_scale_height and params.video_scale_width is None:
        target_w = max(1, int(round(params.video_scale_height * (src_w / float(src_h)))))

    src_ext = Path(str(info.get("path", "") or "")).suffix.lstrip(".").lower()
    out_ext = params.output_extension or src_ext
    if out_ext == "jpeg":
        out_ext = "jpg"
    if src_ext == "jpeg":
        src_ext = "jpg"

    src_bytes = _parse_size_bytes(info.get("size"))
    src_pixels = max(1, src_w * src_h)
    scale_ratio = (max(1, target_w) * max(1, target_h)) / float(src_pixels)
    if src_bytes and out_ext == src_ext and abs(scale_ratio - 1.0) <= 0.01:
        return int(src_bytes)

    pixels = max(1, target_w * target_h)
    if out_ext in ("jpg", "jpe"):
        # `-q:v` was mapped into video_crf as q * 1.7.
        q = (params.video_crf / 1.7) if params.video_crf is not None else 3.0
        q = max(1.0, min(31.0, q))
        bytes_per_pixel = 0.30 * (((32.0 - q) / 31.0) ** 1.7) + 0.03
        estimated = pixels * bytes_per_pixel
    elif out_ext == "png":
        estimated = pixels * 1.8
    elif out_ext == "bmp":
        estimated = pixels * 3.0 + 54
    elif out_ext in ("tif", "tiff"):
        estimated = pixels * 2.5
    elif out_ext == "gif":
        estimated = pixels * 0.25
    elif out_ext == "webp":
        estimated = pixels * 0.25
    else:
        estimated = (src_bytes or pixels * 0.5) * scale_ratio
    return max(1, int(estimated))


def estimate_output_bytes(params: CommandSizeParams, info: dict) -> int:
    """Estimate the output size in bytes for one input file."""
    if params.invalid or params.is_concat:
        return 0
    if info.get("__is_image") or is_image_path(str(info.get("path", "") or "")):
        return _estimate_image_output_bytes(params, info)
    duration = _estimate_duration(params, info)
    if duration <= 0:
        return 0

    src_w, src_h = _parse_resolution(info)
    src_fps = _parse_fps_info(info)
    src_v_kbps = _parse_bitrate_kbps_field(info.get("video_bitrate"))
    total_kbps = _parse_bitrate_kbps_field(info.get("bitrate"))
    src_a_kbps = _parse_bitrate_kbps_field(info.get("audio_bitrate"))
    total_bytes = _parse_size_bytes(info.get("size"))
    has_audio = _has_audio(info)

    total_bps = 0.0
    if params.video_enabled:
        filter_w, filter_h, filter_fps = _parse_scale(params.vf_filter, src_w, src_h)
        target_w = params.video_scale_width or filter_w or src_w
        target_h = params.video_scale_height or filter_h or src_h
        if params.video_scale_width and params.video_scale_height is None:
            target_h = max(2, int(round(params.video_scale_width * (src_h / float(src_w)) / 2.0)) * 2)
        elif params.video_scale_height and params.video_scale_width is None:
            target_w = max(2, int(round(params.video_scale_height * (src_w / float(src_h)) / 2.0)) * 2)
        target_fps = params.video_fps or filter_fps or src_fps
        kind = _codec_kind(params.video_encoder)
        encoder = (params.video_encoder or "").lower()

        video_bps: float | None = None
        if encoder == "copy":
            if src_v_kbps and src_v_kbps > 0:
                video_bps = src_v_kbps * 1000.0
            elif total_bytes and duration > 0:
                source_total_bps = total_bytes * 8.0 / duration
                audio_bps = (src_a_kbps or 0.0) * 1000.0 if has_audio else 0.0
                video_bps = max(0.0, source_total_bps - audio_bps)
            elif total_kbps:
                video_bps = max(0.0, (total_kbps - (src_a_kbps or 0.0)) * 1000.0)
            else:
                video_bps = _model_video_bps(kind, 0.6, target_h, target_fps)
        elif params.video_bitrate_kbps:
            video_bps = params.video_bitrate_kbps * 1000.0
        elif kind == "prores":
            video_bps = max(1.0, target_w) * max(1.0, target_h) * max(1.0, target_fps) * 2.3
        elif params.video_crf is not None:
            quality = _quality_from_crf(kind, params.video_crf)
            video_bps = _model_video_bps(kind, quality, target_h, target_fps)
        elif params.video_maxrate_kbps:
            video_bps = params.video_maxrate_kbps * 1000.0 * 0.85
        elif src_v_kbps and src_v_kbps > 0:
            video_bps = src_v_kbps * 1000.0
        elif total_kbps:
            video_bps = max(0.0, (total_kbps - (src_a_kbps or 0.0)) * 1000.0)
        else:
            video_bps = _model_video_bps(kind, 0.6, target_h, target_fps)

        if params.video_maxrate_kbps and video_bps > params.video_maxrate_kbps * 1000.0:
            video_bps = params.video_maxrate_kbps * 1000.0
        total_bps += max(0.0, video_bps)

    if params.audio_enabled and has_audio:
        encoder = (params.audio_encoder or "").lower()
        channels = params.audio_channels or _parse_channels_info(info)
        sample_rate = params.audio_sample_rate or _parse_sample_rate_info(info)
        audio_bps = 0.0
        if encoder == "copy":
            audio_bps = (src_a_kbps or 192.0) * 1000.0
        elif encoder.startswith("pcm_"):
            bits = 16
            match = re.search(r"pcm_([su]?)(\d+)", encoder)
            if match and match.group(2).isdigit():
                bits = int(match.group(2))
            elif encoder == "pcm_u8":
                bits = 8
            elif encoder == "pcm_f32le" or encoder == "pcm_f64le":
                bits = 64 if encoder.endswith("64le") else 32
            audio_bps = float(sample_rate * bits * channels)
        elif encoder == "flac":
            audio_bps = float(sample_rate * 24 * channels) * 0.5
        else:
            kbps = params.audio_bitrate_kbps
            if kbps is None:
                if "opus" in encoder:
                    kbps = 128.0
                elif "ac3" in encoder:
                    kbps = 384.0
                elif "mp3" in encoder:
                    kbps = 192.0
                else:
                    kbps = 192.0
            audio_bps = kbps * 1000.0
        total_bps += max(0.0, audio_bps)

    if total_bps <= 0:
        return 0
    return int(total_bps * duration / 8.0)
