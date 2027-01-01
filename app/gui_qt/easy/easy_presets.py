# -*- coding: utf-8 -*-
"""Presets, format tiles, hardware-aware command builder and size estimator
for Easy mode.

Presets are self-contained: they do not depend on the user's template
repository. Each preset is converted to a normal template dict at runtime and
fed through the same command expansion / queue engine as regular templates.
Video presets pick the best available hardware encoder (or fall back to CPU
encoding) based on the hardware profile detected once at application start.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EasyPreset:
    id: str
    label: str
    description: str
    kind: str  # h264 | hevc | prores | vp9 | mp3 | wav | flac | jpg | png | gif | bmp | tiff
    output_extension: str = "mp4"
    output_suffix: str = "_converted"

    @property
    def is_video(self) -> bool:
        return self.kind in ("h264", "hevc", "prores", "vp9")

    @property
    def is_image(self) -> bool:
        return self.kind in ("jpg", "png", "gif", "bmp", "tiff")

    @property
    def supports_gpu(self) -> bool:
        return self.kind in ("h264", "hevc")

    @property
    def supports_quality(self) -> bool:
        return self.kind in ("h264", "hevc", "vp9", "jpg")

    @property
    def supports_bitrate(self) -> bool:
        return self.kind in ("h264", "hevc", "vp9")


@dataclass(frozen=True)
class EasyEncodingTarget:
    """Encoding capabilities of the current machine."""

    os: str = "linux"
    gpu_label: str = ""
    h264_encoder: str = ""
    hevc_encoder: str = ""
    aac_encoder: str = "aac"
    gpu_available: bool = False


@dataclass(frozen=True)
class EasyEncodeOptions:
    """User-adjustable options from the Easy inspector."""

    resolution: str = "original"
    quality: int = 60
    fps: str = "original"
    target_bitrate: str = "auto"
    speed: str = "auto"
    profile: str = "auto"
    pixel_format: str = "yuv420p"
    color_depth: str = "8"
    gop: str = "auto"
    audio_codec: str = ""
    audio_bitrate: str = "auto"
    audio_channels: str = "original"
    sample_rate: str = "original"
    loudnorm: bool = False
    audio_tracks: str = "all"
    trim_start: str = ""
    trim_end: str = ""
    faststart: bool = True
    image_scale_percent: int = 100


# (id, label, subtitle, preset id) - visible format tiles
EASY_FORMAT_TILES: tuple[tuple[str, str, str, str], ...] = (
    ("mp4_h264", "MP4", "H.264", "mp4_h264"),
    ("mp4_hevc", "MP4", "H.265", "mp4_hevc"),
    ("mov_prores", "MOV", "ProRes", "mov_prores"),
    ("mkv", "MKV", "H.264", "mkv_h264"),
    ("webm", "WebM", "VP9", "webm_vp9"),
    ("mp3", "MP3", "Audio", "mp3"),
    ("wav", "WAV", "PCM", "wav"),
    ("flac", "FLAC", "Lossless", "flac"),
    ("image", "Image", "JPG/PNG/GIF", "jpg"),
)

# Image output formats selectable via the Codec combo in Easy mode.
EASY_IMAGE_FORMATS: tuple[str, ...] = ("jpg", "png", "gif", "bmp", "tiff")

# (id, label, height cap in pixels; 0 = keep original resolution)
EASY_RESOLUTIONS: tuple[tuple[str, str, int], ...] = (
    ("original", "Original", 0),
    ("2160p", "2160p (4K)", 2160),
    ("1080p", "1080p", 1080),
    ("720p", "720p", 720),
    ("480p", "480p", 480),
    ("360p", "360p", 360),
)

# (label, id) pairs for the Easy page comboboxes.
EASY_FPS_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Original", "original"),
    ("23.976", "23.976"),
    ("24", "24"),
    ("25", "25"),
    ("30", "30"),
    ("50", "50"),
    ("60", "60"),
)

EASY_VIDEO_BITRATE_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Auto", "auto"),
    ("1000 kbps", "1000"),
    ("2000 kbps", "2000"),
    ("3000 kbps", "3000"),
    ("4000 kbps", "4000"),
    ("6000 kbps", "6000"),
    ("8000 kbps", "8000"),
    ("12000 kbps", "12000"),
    ("16000 kbps", "16000"),
    ("24000 kbps", "24000"),
)

EASY_SPEED_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Auto", "auto"),
    ("Gyors", "fast"),
    ("Kiegyensúlyozott", "balanced"),
    ("Lassú", "slow"),
)

EASY_GOP_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Auto", "auto"),
    ("12", "12"),
    ("24", "24"),
    ("30", "30"),
    ("48", "48"),
    ("60", "60"),
    ("120", "120"),
    ("240", "240"),
)

EASY_AUDIO_BITRATE_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Auto", "auto"),
    ("128 kbps", "128"),
    ("160 kbps", "160"),
    ("192 kbps", "192"),
    ("256 kbps", "256"),
    ("320 kbps", "320"),
)

EASY_AUDIO_CHANNEL_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Original", "original"),
    ("Stereo", "stereo"),
    ("Mono", "mono"),
)

EASY_SAMPLE_RATE_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Original", "original"),
    ("48 kHz", "48000"),
    ("44.1 kHz", "44100"),
)

EASY_AUDIO_TRACK_OPTIONS: tuple[tuple[str, str], ...] = (
    ("All", "all"),
    ("First track", "first"),
)

_LOSSLESS_AUDIO_CODECS = {"pcm_s16le", "pcm_s24le", "flac"}

EASY_PRESETS: tuple[EasyPreset, ...] = (
    EasyPreset(
        id="mp4_h264",
        label="MP4 (H.264)",
        description="Widely compatible video file.",
        kind="h264",
        output_extension="mp4",
    ),
    EasyPreset(
        id="mp4_hevc",
        label="MP4 (H.265 / HEVC)",
        description="Smaller file, good quality on newer devices.",
        kind="hevc",
        output_extension="mp4",
    ),
    EasyPreset(
        id="mov_prores",
        label="MOV (ProRes)",
        description="Professional editing master. Large files.",
        kind="prores",
        output_extension="mov",
        output_suffix="_prores",
    ),
    EasyPreset(
        id="mov_h264",
        label="MOV (H.264)",
        description="QuickTime movie with H.264 video.",
        kind="h264",
        output_extension="mov",
    ),
    EasyPreset(
        id="mov_hevc",
        label="MOV (H.265 / HEVC)",
        description="QuickTime movie with H.265 video.",
        kind="hevc",
        output_extension="mov",
    ),
    EasyPreset(
        id="mkv_h264",
        label="MKV (H.264)",
        description="Matroska container with H.264 video.",
        kind="h264",
        output_extension="mkv",
    ),
    EasyPreset(
        id="mkv_hevc",
        label="MKV (H.265 / HEVC)",
        description="Matroska container with H.265 video.",
        kind="hevc",
        output_extension="mkv",
    ),
    EasyPreset(
        id="webm_vp9",
        label="WebM (VP9)",
        description="Web-friendly WebM with VP9 video.",
        kind="vp9",
        output_extension="webm",
    ),
    EasyPreset(
        id="mp3",
        label="MP3 (audio)",
        description="MP3 audio file.",
        kind="mp3",
        output_extension="mp3",
    ),
    EasyPreset(
        id="wav",
        label="WAV (audio)",
        description="Uncompressed PCM audio, 24-bit.",
        kind="wav",
        output_extension="wav",
    ),
    EasyPreset(
        id="flac",
        label="FLAC (audio, lossless)",
        description="Lossless compressed audio.",
        kind="flac",
        output_extension="flac",
    ),
    EasyPreset(
        id="jpg",
        label="JPG (image)",
        description="JPEG image. Quality is set with the Quality slider.",
        kind="jpg",
        output_extension="jpg",
        output_suffix="_jpg",
    ),
    EasyPreset(
        id="png",
        label="PNG (image, lossless)",
        description="Lossless PNG image.",
        kind="png",
        output_extension="png",
        output_suffix="_png",
    ),
    EasyPreset(
        id="gif",
        label="GIF (image)",
        description="GIF image.",
        kind="gif",
        output_extension="gif",
        output_suffix="_gif",
    ),
    EasyPreset(
        id="bmp",
        label="BMP (image)",
        description="Uncompressed BMP image.",
        kind="bmp",
        output_extension="bmp",
        output_suffix="_bmp",
    ),
    EasyPreset(
        id="tiff",
        label="TIFF (image, lossless)",
        description="Lossless TIFF image.",
        kind="tiff",
        output_extension="tiff",
        output_suffix="_tiff",
    ),
)

# Old preset ids mapped to current presets.
_PRESET_ALIASES = {
    "mp4": "mp4_h264",
    "mp4_balanced": "mp4_h264",
    "mp4_small": "mp4_h264",
    "mp4_high": "mp4_h264",
    "mkv": "mkv_h264",
    "webm": "webm_vp9",
    "mp3_audio": "mp3",
    "m4a": "mp3",
    "m4a_audio": "mp3",
    "wav_audio": "wav",
    "flac_audio": "flac",
    "image": "jpg",
    "img": "jpg",
}

_PRESET_BY_ID = {preset.id: preset for preset in EASY_PRESETS}

_CODEC_CHOICES_BY_EXT = {
    "mp4": ("h264", "hevc"),
    "mov": ("prores", "h264", "hevc"),
    "mkv": ("h264", "hevc"),
    "webm": ("vp9",),
}

_CODEC_TO_PRESET = {
    ("mp4", "h264"): "mp4_h264",
    ("mp4", "hevc"): "mp4_hevc",
    ("mov", "prores"): "mov_prores",
    ("mov", "h264"): "mov_h264",
    ("mov", "hevc"): "mov_hevc",
    ("mkv", "h264"): "mkv_h264",
    ("mkv", "hevc"): "mkv_hevc",
    ("webm", "vp9"): "webm_vp9",
}


def preset_by_id(preset_id: str | None) -> EasyPreset:
    """Return the preset for *preset_id*, falling back to the first preset."""
    wanted = str(preset_id or "").strip()
    wanted = _PRESET_ALIASES.get(wanted, wanted)
    return _PRESET_BY_ID.get(wanted, EASY_PRESETS[0])


def tile_id_for_preset(preset_id: str) -> str:
    """Return the visible format tile id for a (possibly hidden) preset id."""
    wanted = _PRESET_ALIASES.get(str(preset_id or ""), str(preset_id or ""))
    if wanted in ("jpg", "png", "gif", "bmp", "tiff"):
        return "image"
    if wanted in ("mp4_h264", "mp4_hevc", "mov_prores", "mp3", "wav", "flac"):
        return wanted
    if wanted.startswith("mov_"):
        return "mov_prores"
    if wanted.startswith("mkv_"):
        return "mkv"
    if wanted.startswith("webm_"):
        return "webm"
    return "mp4_h264"


def tile_preset_id(tile_id: str) -> str:
    for tid, _t1, _t2, preset_id in EASY_FORMAT_TILES:
        if tid == tile_id:
            return preset_id
    return "mp4_h264"


def video_codecs_for_preset(preset: EasyPreset) -> tuple[str, ...]:
    if preset.is_image:
        return EASY_IMAGE_FORMATS
    if not preset.is_video:
        return ()
    return _CODEC_CHOICES_BY_EXT.get(preset.output_extension, ())


def preset_for_codec(preset: EasyPreset, codec_id: str) -> EasyPreset:
    if preset.is_image:
        candidate = preset_by_id(codec_id)
        return candidate if candidate.is_image else preset
    preset_id = _CODEC_TO_PRESET.get((preset.output_extension, codec_id))
    if preset_id:
        return preset_by_id(preset_id)
    return preset


def resolution_height(resolution_id: str | None) -> int:
    """Return the height cap for a resolution id (0 = original)."""
    wanted = str(resolution_id or "").strip()
    for res_id, _label, height in EASY_RESOLUTIONS:
        if res_id == wanted:
            return height
    return 0


def audio_codec_options(preset: EasyPreset) -> tuple[tuple[str, str], ...]:
    """Return (label, id) choices for the audio codec combo of *preset*."""
    if preset.kind in ("h264", "hevc"):
        return (
            ("AAC", "aac"),
            ("AC3", "ac3"),
            ("MP3", "mp3"),
            ("No audio", "no_audio"),
        )
    if preset.kind == "prores":
        return (
            ("PCM (uncompressed)", "pcm_s16le"),
            ("AAC", "aac"),
            ("AC3", "ac3"),
            ("No audio", "no_audio"),
        )
    if preset.kind == "vp9":
        return (
            ("Opus", "opus"),
            ("No audio", "no_audio"),
        )
    if preset.kind == "mp3":
        return (("MP3", "mp3"),)
    if preset.kind == "wav":
        return (("PCM (uncompressed)", "pcm_s24le"),)
    if preset.kind == "flac":
        return (("FLAC (lossless)", "flac"),)
    if preset.is_image:
        return (("No audio", "no_audio"),)
    return (("AAC", "aac"),)


def default_audio_codec(preset: EasyPreset) -> str:
    options = audio_codec_options(preset)
    return options[0][1] if options else "aac"


def profile_options(preset: EasyPreset) -> tuple[tuple[str, str], ...]:
    if preset.kind == "h264":
        return (
            ("Auto", "auto"),
            ("High", "high"),
            ("Main", "main"),
            ("Baseline", "baseline"),
        )
    if preset.kind == "hevc":
        return (
            ("Auto", "auto"),
            ("Main", "main"),
        )
    if preset.kind == "prores":
        return (("ProRes 422", "auto"),)
    if preset.kind == "vp9":
        return (("Auto", "auto"),)
    return (("—", "auto"),)


def pixel_format_options(preset: EasyPreset) -> tuple[tuple[str, str], ...]:
    if preset.kind == "hevc":
        return (("yuv420p", "yuv420p"), ("yuv420p10le", "yuv420p10le"))
    if preset.kind == "prores":
        return (("yuv422p10le", "yuv422p10le"),)
    if preset.kind in ("h264", "vp9"):
        return (("yuv420p", "yuv420p"),)
    return (("—", "yuv420p"),)


def depth_options(preset: EasyPreset) -> tuple[tuple[str, str], ...]:
    if preset.kind == "hevc":
        return (("8 bit", "8"), ("10 bit", "10"))
    if preset.kind == "prores":
        return (("10 bit", "10"),)
    if preset.kind in ("h264", "vp9"):
        return (("8 bit", "8"),)
    return (("—", "8"),)


def preset_to_template(preset: EasyPreset, display_name: str | None, command: str) -> dict:
    """Build a template-like dict understood by the existing command engine."""
    return {
        "name": display_name or preset.label,
        "desc": preset.description,
        "cmd": command,
        "output_suffix": preset.output_suffix,
        "output_extension": preset.output_extension,
        "_category": "Easy",
        "_easy_preset_id": preset.id,
    }


# ---------------------------------------------------------------------------
# Hardware-aware command building
# ---------------------------------------------------------------------------

def _clamp_quality(quality: float) -> int:
    try:
        value = int(round(float(quality)))
    except (TypeError, ValueError):
        value = 60
    return max(0, min(100, value))


def image_quality_scale(quality: float) -> int:
    """Map the 0-100 Easy quality slider to FFmpeg's JPEG ``-q:v`` scale."""
    q = _clamp_quality(quality) / 100.0
    return max(2, min(31, int(round(2 + ((1.0 - q) ** 2) * 29))))


def image_scale_percent(value: object) -> int:
    """Clamp the image scale percentage to the supported 10-400% range."""
    try:
        pct = int(round(float(value)))
    except (TypeError, ValueError):
        pct = 100
    return max(10, min(400, pct))


def parse_time_seconds(text: object) -> float | None:
    """Parse 'HH:MM:SS', 'MM:SS' or plain seconds; return None if empty."""
    raw = str(text or "").strip().replace(",", ".")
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


def _trim_args(options: EasyEncodeOptions) -> tuple[str, str]:
    """Return (-ss value, -t value) CLI args (with leading spaces)."""
    start = parse_time_seconds(options.trim_start)
    end = parse_time_seconds(options.trim_end)
    if start is not None and start < 0:
        start = None
    if end is not None and end <= 0:
        end = None
    seek_arg = ""
    duration_arg = ""
    if start is not None and start > 0:
        seek_arg = f" -ss {start:.3f}"
    if end is not None:
        base = start or 0.0
        if end > base:
            duration_arg = f" -t {end - base:.3f}"
    return seek_arg, duration_arg


def _trimmed_duration(options: EasyEncodeOptions, duration: float) -> float:
    start = parse_time_seconds(options.trim_start)
    end = parse_time_seconds(options.trim_end)
    base = max(0.0, float(duration or 0.0))
    if base <= 0.0:
        return 0.0
    if start is not None and start < 0:
        start = None
    if end is not None and end <= 0:
        end = None
    start_val = min(base, start or 0.0)
    end_val = base if end is None else min(base, end)
    return max(0.0, end_val - start_val)


def _quality_bitrate_mbps(codec: str, q: float) -> float:
    if codec == "hevc":
        return 0.5 + (q ** 1.4) * 7.0
    if codec == "vp9":
        return 0.6 + (q ** 1.4) * 8.0
    return 0.8 + (q ** 1.4) * 11.2


def _bitrate_model_parts(codec: str) -> tuple[float, float]:
    if codec == "hevc":
        return 0.5, 7.0
    if codec == "vp9":
        return 0.6, 8.0
    return 0.8, 11.2


def _fps_factor(reference_fps: float) -> float:
    try:
        fps = float(reference_fps or 30.0)
    except (TypeError, ValueError):
        fps = 30.0
    if fps <= 0:
        fps = 30.0
    return max(0.4, min(2.5, fps / 30.0))


def estimate_video_bitrate_bps(
    codec: str,
    quality: float,
    reference_height: float,
    reference_fps: float = 30.0,
) -> int:
    """Target video bitrate for quality-slider driven encoding."""
    q = _clamp_quality(quality) / 100.0
    height = float(reference_height or 1080.0)
    pixel_ratio = max(0.18, (height / 1080.0) ** 2)
    fps_ratio = _fps_factor(reference_fps)
    return int(_quality_bitrate_mbps(codec, q) * 1_000_000 * pixel_ratio * fps_ratio)


def estimate_quality_bitrate_kbps(
    preset: EasyPreset,
    quality: float,
    reference_height: float,
    reference_fps: float = 30.0,
) -> int:
    """Approximate target bitrate (kbps) for the quality slider position."""
    if not preset.supports_bitrate:
        return 0
    codec = preset.kind if preset.kind in ("h264", "hevc", "vp9") else "h264"
    return max(
        100,
        int(
            round(
                estimate_video_bitrate_bps(
                    codec, quality, reference_height, reference_fps
                )
                / 1000
            )
        ),
    )


def quality_for_bitrate_kbps(
    preset: EasyPreset,
    kbps: float,
    reference_height: float,
    reference_fps: float = 30.0,
) -> int:
    """Inverse of estimate_quality_bitrate_kbps: slider position for a bitrate."""
    if not preset.supports_bitrate:
        return 60
    codec = preset.kind if preset.kind in ("h264", "hevc", "vp9") else "h264"
    height = float(reference_height or 1080.0)
    pixel_ratio = max(0.18, (height / 1080.0) ** 2)
    fps_ratio = _fps_factor(reference_fps)
    try:
        mbps = max(0.0, float(kbps)) / 1000.0 / (pixel_ratio * fps_ratio)
    except (TypeError, ValueError):
        return 60
    base, span = _bitrate_model_parts(codec)
    q = ((mbps - base) / span) ** (1.0 / 1.4) if mbps > base else 0.0
    return _clamp_quality(q * 100.0)


def _target_bitrate_kbps(options: EasyEncodeOptions) -> int | None:
    raw = str(options.target_bitrate or "auto").strip()
    if raw in ("", "auto"):
        return None
    try:
        value = int(raw)
    except ValueError:
        return None
    return value if value > 0 else None


def _speed_choice(options: EasyEncodeOptions, quality: float) -> str:
    if options.speed in ("fast", "balanced", "slow"):
        return options.speed
    q = _clamp_quality(quality) / 100.0
    if q < 0.35:
        return "fast"
    if q < 0.7:
        return "balanced"
    return "slow"


def _cpu_video_args(codec: str, options: EasyEncodeOptions, reference_height: float) -> str:
    q = _clamp_quality(options.quality) / 100.0
    speed = _speed_choice(options, options.quality)
    kbps = _target_bitrate_kbps(options)
    if codec == "vp9":
        cpu_used = {"fast": 4, "balanced": 2, "slow": 0}[speed]
        parts = ["-c:v libvpx-vp9", "-row-mt 1", "-deadline good", f"-cpu-used {cpu_used}", "-pix_fmt yuv420p"]
        if kbps is not None:
            parts.append(f"-b:v {kbps}k -maxrate {int(kbps * 1.5)}k -bufsize {kbps * 2}k")
        else:
            crf = int(round(40 - q * 22))
            parts.append(f"-crf {crf} -b:v 0")
        if options.gop != "auto" and str(options.gop).isdigit():
            parts.append(f"-g {int(options.gop)}")
        return " ".join(parts)

    if codec == "hevc":
        preset = {"fast": "veryfast", "balanced": "medium", "slow": "slow"}[speed]
        parts = [f"-c:v libx265 -preset {preset}", "-pix_fmt yuv420p10le" if options.color_depth == "10" else "-pix_fmt yuv420p", "-tag:v hvc1", "-x265-params log-level=error"]
        if kbps is not None:
            parts.append(f"-b:v {kbps}k -maxrate {int(kbps * 1.5)}k -bufsize {kbps * 2}k")
        else:
            crf = int(round(32 - q * 14))
            parts.append(f"-crf {crf}")
    else:
        preset = {"fast": "veryfast", "balanced": "medium", "slow": "slow"}[speed]
        parts = [f"-c:v libx264 -preset {preset}", "-pix_fmt yuv420p"]
        if kbps is not None:
            parts.append(f"-b:v {kbps}k -maxrate {int(kbps * 1.5)}k -bufsize {kbps * 2}k")
        else:
            crf = int(round(30 - q * 14))
            parts.append(f"-crf {crf}")

    if options.profile != "auto":
        if codec == "hevc" and options.profile in ("main", "main10"):
            parts.append(f"-profile:v {options.profile}")
        elif codec == "h264" and options.profile in ("high", "main", "baseline"):
            parts.append(f"-profile:v {options.profile}")
    if options.gop != "auto" and str(options.gop).isdigit():
        parts.append(f"-g {int(options.gop)}")
    return " ".join(parts)


def _gpu_video_args(
    encoder: str,
    codec: str,
    options: EasyEncodeOptions,
    reference_height: float,
    reference_fps: float = 30.0,
) -> str:
    speed = _speed_choice(options, options.quality)
    kbps = _target_bitrate_kbps(options)
    if kbps is None:
        bps = estimate_video_bitrate_bps(
            codec, options.quality, reference_height, reference_fps
        )
        kbps = max(200, int(round(bps / 1000)))
    maxrate = int(kbps * 1.5)
    bufsize = kbps * 2
    pix = "yuv420p10le" if (codec == "hevc" and options.color_depth == "10") else "yuv420p"
    tag = " -tag:v hvc1" if codec == "hevc" else ""
    parts = [f"-c:v {encoder}"]
    if encoder.endswith("_nvenc"):
        parts.append({"fast": "-preset p3", "balanced": "-preset p5", "slow": "-preset p7"}[speed])
    elif encoder.endswith("_qsv"):
        parts.append({"fast": "-preset fast", "balanced": "-preset medium", "slow": "-preset slow"}[speed])
    elif encoder.endswith("_amf"):
        parts.append({"fast": "-quality speed", "balanced": "-quality balanced", "slow": "-quality quality"}[speed])
    parts.append(f"-b:v {kbps}k -maxrate {maxrate}k -bufsize {bufsize}k")
    parts.append(f"-pix_fmt {pix}")
    if options.profile != "auto":
        if codec == "hevc" and options.profile in ("main", "main10"):
            parts.append(f"-profile:v {options.profile}")
        elif codec == "h264" and options.profile in ("high", "main", "baseline"):
            parts.append(f"-profile:v {options.profile}")
    if options.gop != "auto" and str(options.gop).isdigit():
        parts.append(f"-g {int(options.gop)}")
    return " ".join(parts) + tag


def active_gpu_encoder(
    preset: EasyPreset,
    target: EasyEncodingTarget,
    prefer_gpu: bool = True,
) -> str:
    """Return the GPU encoder name if it will actually be used, else ''."""
    if not (prefer_gpu and preset.supports_gpu and target.gpu_available):
        return ""
    encoder = target.h264_encoder if preset.kind == "h264" else target.hevc_encoder
    return encoder or ""


def _video_encoder_args(
    codec: str,
    options: EasyEncodeOptions,
    target: EasyEncodingTarget,
    prefer_gpu: bool,
    reference_height: float,
    reference_fps: float = 30.0,
) -> str:
    if prefer_gpu and target.gpu_available and codec in ("h264", "hevc"):
        encoder = target.h264_encoder if codec == "h264" else target.hevc_encoder
        if encoder:
            return _gpu_video_args(
                encoder, codec, options, reference_height, reference_fps
            )
    return _cpu_video_args(codec, options, reference_height)


def _resolve_audio(
    preset: EasyPreset,
    target: EasyEncodingTarget,
    options: EasyEncodeOptions,
) -> dict:
    """Resolve the effective audio encoder and parameters for *preset*."""
    allowed = [codec_id for _label, codec_id in audio_codec_options(preset)]
    codec_id = options.audio_codec if options.audio_codec in allowed else (
        allowed[0] if allowed else "aac"
    )

    if codec_id == "no_audio":
        return {
            "enabled": False,
            "codec_id": codec_id,
            "encoder": None,
            "bitrate_kbps": None,
            "lossless": False,
            "channels": None,
            "sample_rate": None,
        }

    if codec_id == "aac":
        encoder = target.aac_encoder or "aac"
    elif codec_id == "mp3":
        encoder = "libmp3lame"
    elif codec_id == "ac3":
        encoder = "ac3"
    elif codec_id == "opus":
        encoder = "libopus"
    elif codec_id in ("pcm_s16le", "pcm_s24le", "flac"):
        encoder = codec_id
    else:
        encoder = target.aac_encoder or "aac"

    lossless = codec_id in _LOSSLESS_AUDIO_CODECS
    if lossless or codec_id == "no_audio":
        bitrate_kbps = None
    else:
        raw = str(options.audio_bitrate or "auto").strip()
        if raw in ("auto", "", "0"):
            bitrate_kbps = 256 if not preset.is_video else (128 if codec_id == "opus" else 192)
        else:
            try:
                bitrate_kbps = max(32, int(raw))
            except ValueError:
                bitrate_kbps = 192

    channels = {"stereo": 2, "mono": 1}.get(options.audio_channels)
    try:
        sample_rate = int(options.sample_rate) if str(options.sample_rate).isdigit() else None
    except (TypeError, ValueError):
        sample_rate = None

    return {
        "enabled": True,
        "codec_id": codec_id,
        "encoder": encoder,
        "bitrate_kbps": bitrate_kbps,
        "lossless": lossless,
        "channels": channels,
        "sample_rate": sample_rate,
    }


def _audio_args(preset: EasyPreset, audio: dict, options: EasyEncodeOptions) -> str:
    if not audio.get("enabled"):
        return " -an"
    parts = [f"-c:a {audio['encoder']}"]
    if audio.get("bitrate_kbps"):
        parts.append(f"-b:a {int(audio['bitrate_kbps'])}k")
    if audio.get("channels"):
        parts.append(f"-ac {int(audio['channels'])}")
    if audio.get("sample_rate"):
        parts.append(f"-ar {int(audio['sample_rate'])}")
    elif preset.kind == "mp3":
        parts.append("-ar 44100")
    elif preset.kind == "wav":
        parts.append("-ar 48000")
    if options.loudnorm:
        parts.append("-af loudnorm=I=-18:TP=-1.5:LRA=11")
        # loudnorm outputs 192 kHz; encoders like aac_at/opus need a normal rate.
        if audio.get("sample_rate") is None and preset.kind not in ("mp3", "wav"):
            parts.append("-ar 48000")
    return " " + " ".join(parts)


def build_preset_command(
    preset: EasyPreset,
    target: EasyEncodingTarget,
    *,
    options: EasyEncodeOptions | None = None,
    prefer_gpu: bool = True,
    reference_height: float = 0,
    reference_fps: float = 30.0,
) -> str:
    """Return the FFmpeg command (with {input}/{output} tokens) for *preset*."""
    opts = options or EasyEncodeOptions()
    res_h = resolution_height(opts.resolution)
    source_ref = float(reference_height or 0.0)
    if res_h > 0:
        ref_h = min(float(res_h), source_ref) if source_ref > 0 else float(res_h)
    else:
        ref_h = source_ref or 1080.0
    audio = _resolve_audio(preset, target, opts)
    audio_args = _audio_args(preset, audio, opts)
    seek_arg, duration_arg = _trim_args(opts)

    if preset.is_image:
        pct = image_scale_percent(opts.image_scale_percent)
        vf_arg = ""
        if pct != 100:
            factor = f"{pct / 100.0:g}"
            vf_arg = f" -vf \"scale=trunc(iw*{factor}/2)*2:-2\""
        if preset.kind == "jpg":
            fmt_args = f" -frames:v 1 -an -q:v {image_quality_scale(opts.quality)}"
        elif preset.kind == "png":
            fmt_args = " -frames:v 1 -an -c:v png"
        else:
            fmt_args = " -frames:v 1 -an"
        return f"ffmpeg -i {{input}}{vf_arg}{fmt_args} {{output}}"

    if preset.kind in ("h264", "hevc", "prores", "vp9"):
        video_args = (
            f"-c:v prores_ks -profile:v 2 -pix_fmt yuv422p10le"
            if preset.kind == "prores"
            else _video_encoder_args(
                preset.kind, opts, target, prefer_gpu, ref_h, reference_fps
            )
        )
        filters: list[str] = []
        if res_h > 0:
            filters.append(f"scale=-2:'min({int(res_h)},ih)'")
        if str(opts.fps or "original") != "original":
            try:
                if float(opts.fps) > 0:
                    filters.append(f"fps={opts.fps}")
            except (TypeError, ValueError):
                pass
        vf_arg = f" -vf \"{','.join(filters)}\"" if filters else ""

        maps = ["-map 0:v:0?"]
        if audio.get("enabled"):
            if opts.audio_tracks == "first":
                maps.append("-map 0:a:0?")
            else:
                maps.append("-map 0:a?")
        map_arg = " " + " ".join(maps)

        faststart_arg = ""
        if opts.faststart and preset.output_extension in ("mp4", "mov"):
            faststart_arg = " -movflags +faststart"

        return (
            f"ffmpeg{seek_arg} -i {{input}}{duration_arg}{vf_arg}{map_arg} "
            f"{video_args}{audio_args}{faststart_arg} {{output}}"
        )

    # Audio-only presets always encode a single (first) audio stream.
    maps = []
    if audio.get("enabled"):
        maps.append("-map 0:a:0?")
    else:
        maps.append("-map 0:a:0?")
    map_arg = " " + " ".join(maps)
    return f"ffmpeg{seek_arg} -i {{input}}{duration_arg}{map_arg}{audio_args} {{output}}"


# ---------------------------------------------------------------------------
# Output size estimation
# ---------------------------------------------------------------------------

def _effective_dimensions(
    source_width: int,
    source_height: int,
    resolution_height_px: int,
) -> tuple[int, int]:
    width = int(source_width or 0)
    height = int(source_height or 0)
    if width <= 0 or height <= 0:
        width, height = 1920, 1080
    if resolution_height_px > 0 and height > resolution_height_px:
        scale = resolution_height_px / float(height)
        width = max(2, int(round(width * scale / 2.0)) * 2)
        height = int(resolution_height_px)
    return width, height


def estimate_output_bytes(
    preset: EasyPreset,
    target: EasyEncodingTarget,
    *,
    options: EasyEncodeOptions | None = None,
    prefer_gpu: bool = True,
    reference_height: float = 0,
    duration_seconds: float = 0.0,
    source_width: int = 0,
    source_height: int = 0,
    source_fps: float = 30.0,
    audio_channels: int = 2,
    source_sample_rate: int = 0,
) -> int:
    """Rough estimate of the output file size in bytes for one file."""
    opts = options or EasyEncodeOptions()
    res_h = resolution_height(opts.resolution)
    if preset.is_image:
        src_w = int(source_width or 0)
        src_h = int(source_height or 0)
        if src_w <= 0 or src_h <= 0:
            src_w, src_h = 1920, 1080
        pct = image_scale_percent(opts.image_scale_percent)
        if pct != 100:
            src_w = max(2, int(round(src_w * pct / 100.0 / 2.0)) * 2)
            src_h = max(2, int(round(src_h * pct / 100.0 / 2.0)) * 2)
        width, height = src_w, src_h
        pixels = max(1, width * height)
        if preset.kind == "jpg":
            qscale = image_quality_scale(opts.quality)
            bpp = 0.30 * (((32.0 - qscale) / 31.0) ** 1.7) + 0.03
            return max(1, int(pixels * bpp))
        if preset.kind == "png":
            return max(1, int(pixels * 1.8))
        if preset.kind == "gif":
            return max(1, int(pixels * 0.25))
        if preset.kind == "bmp":
            return max(1, int(pixels * 3.0 + 54))
        if preset.kind == "tiff":
            return max(1, int(pixels * 2.5))
        return max(1, int(pixels * 0.5))
    duration = _trimmed_duration(opts, float(duration_seconds or 0.0))
    if duration <= 0.0:
        return 0
    channels_default = max(1, int(audio_channels or 2))
    fps = float(source_fps) if source_fps and source_fps > 0 else 30.0
    if str(opts.fps or "original") != "original":
        try:
            chosen_fps = float(opts.fps)
            if chosen_fps > 0:
                fps = chosen_fps
        except (TypeError, ValueError):
            pass
    width, height = _effective_dimensions(source_width, source_height, res_h)
    q = _clamp_quality(opts.quality) / 100.0
    audio = _resolve_audio(preset, target, opts)
    kbps = _target_bitrate_kbps(opts)

    def _audio_bps() -> float:
        if not audio.get("enabled"):
            return 0.0
        channels = audio.get("channels") or channels_default
        sr = audio.get("sample_rate") or (source_sample_rate or 48000)
        if audio.get("codec_id") in ("pcm_s16le",):
            return float(sr * 16 * channels)
        if audio.get("codec_id") in ("pcm_s24le",):
            return float(sr * 24 * channels)
        if audio.get("codec_id") == "flac":
            return float(sr * 24 * channels * 0.5)
        return float((audio.get("bitrate_kbps") or 192) * 1000)

    if preset.kind in ("h264", "hevc"):
        if kbps is not None:
            video_bps = float(kbps * 1000)
        else:
            encoder = active_gpu_encoder(preset, target, prefer_gpu)
            if encoder:
                video_bps = estimate_video_bitrate_bps(
                    preset.kind, opts.quality, height, fps
                )
            else:
                bpp = 0.025 + (q ** 1.5) * 0.25
                if preset.kind == "hevc":
                    bpp *= 0.65
                video_bps = width * height * fps * bpp
        return int((video_bps + _audio_bps()) * duration / 8.0)

    if preset.kind == "vp9":
        if kbps is not None:
            video_bps = float(kbps * 1000)
        else:
            bpp = (0.018 + (q ** 1.5) * 0.16)
            video_bps = width * height * fps * bpp
        return int((video_bps + _audio_bps()) * duration / 8.0)

    if preset.kind == "prores":
        video_bps = width * height * fps * 2.3
        return int((video_bps + _audio_bps()) * duration / 8.0)

    # Audio-only presets.
    return int(_audio_bps() * duration / 8.0)


def format_estimated_size(num_bytes: int) -> str:
    """Format a byte count as a short human-readable size."""
    value = float(max(0, int(num_bytes or 0)))
    if value <= 0:
        return "—"
    if value >= 1024 ** 3:
        return f"{value / (1024 ** 3):.2f} GB"
    if value >= 1024 ** 2:
        return f"{value / (1024 ** 2):.1f} MB"
    if value >= 1024:
        return f"{value / 1024:.0f} KB"
    return f"{int(value)} B"
