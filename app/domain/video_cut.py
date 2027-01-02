"""Data model and FFmpeg command builders for the simple video cutter."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from app.domain import cmd_macros

MIN_SEGMENT_DURATION = 0.05
_CUT_LIST_DIR = Path.home() / "Documents" / "FFBuilder" / "concat_lists"


@dataclass
class CutSegment:
    start: float
    end: float


def format_timecode(seconds: float) -> str:
    """Format seconds as HH:MM:SS.mmm for the cutter UI."""
    try:
        value = max(0.0, float(seconds or 0.0))
    except (TypeError, ValueError):
        value = 0.0
    total_ms = int(round(value * 1000.0))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def total_duration(segments: list[CutSegment]) -> float:
    return sum(max(0.0, float(seg.end) - float(seg.start)) for seg in segments)


def find_segment_at_time(
    segments: list[CutSegment],
    source_time: float,
    selected_index: int | None = None,
) -> int | None:
    t = float(source_time)
    if (
        selected_index is not None
        and 0 <= selected_index < len(segments)
        and segments[selected_index].start <= t <= segments[selected_index].end
    ):
        return selected_index
    for idx in range(len(segments) - 1, -1, -1):
        seg = segments[idx]
        if seg.start <= t <= seg.end:
            return idx
    return None


def split_at_source_time(
    segments: list[CutSegment],
    source_time: float,
    *,
    selected_index: int | None = None,
    min_duration: float = MIN_SEGMENT_DURATION,
) -> tuple[list[CutSegment], int | None]:
    """Split the segment containing *source_time* into two adjacent segments.

    Returns ``(new_segments, selected_index)`` where ``selected_index`` is the
    newly created right-hand segment, or ``None`` if no split happened.
    """
    t = float(source_time)
    idx = find_segment_at_time(segments, t, selected_index)
    if idx is None:
        return list(segments), None
    seg = segments[idx]
    if (t - seg.start) < min_duration or (seg.end - t) < min_duration:
        return list(segments), None
    left = CutSegment(float(seg.start), t)
    right = CutSegment(t, float(seg.end))
    result = list(segments[:idx]) + [left, right] + list(segments[idx + 1 :])
    return result, idx + 1


def trim_segment(
    segments: list[CutSegment],
    index: int,
    start: float,
    end: float,
    source_duration: float,
    *,
    min_duration: float = MIN_SEGMENT_DURATION,
) -> list[CutSegment]:
    if index < 0 or index >= len(segments):
        return list(segments)
    duration = max(float(source_duration or 0.0), 0.0)
    if duration <= 0:
        return list(segments)
    effective_min = min(float(min_duration), duration)
    s = max(0.0, min(float(start), duration))
    e = max(0.0, min(float(end), duration))
    if e < s:
        s, e = e, s
    if (e - s) < effective_min:
        if float(end) >= float(start):
            e = min(duration, s + effective_min)
            if (e - s) < effective_min:
                s = max(0.0, e - effective_min)
        else:
            s = max(0.0, e - effective_min)
    result = list(segments)
    result[index] = CutSegment(float(s), float(e))
    return result


def move_segment(
    segments: list[CutSegment], index: int, delta: int
) -> list[CutSegment]:
    if index < 0 or index >= len(segments):
        return list(segments)
    target = index + int(delta)
    if target < 0 or target >= len(segments) or target == index:
        return list(segments)
    result = list(segments)
    item = result.pop(index)
    result.insert(target, item)
    return result


def delete_segment(segments: list[CutSegment], index: int) -> list[CutSegment]:
    if index < 0 or index >= len(segments):
        return list(segments)
    return list(segments[:index]) + list(segments[index + 1 :])


def _escaped_list_path(path: str | Path) -> str:
    normalized = Path(path).resolve().as_posix()
    escaped = normalized.replace("'", "'\\''")
    return f"file '{escaped}'"


def build_cut_list_content(
    input_path: str | Path, segments: list[CutSegment]
) -> str:
    lines: list[str] = []
    for seg in segments:
        lines.append(_escaped_list_path(input_path))
        lines.append(f"inpoint {float(seg.start):.3f}")
        lines.append(f"outpoint {float(seg.end):.3f}")
    return "\n".join(lines) + ("\n" if lines else "")


def write_cut_list_file(
    input_path: str | Path,
    segments: list[CutSegment],
    directory: str | Path | None = None,
) -> Path:
    if not segments:
        raise ValueError("At least one segment is required.")
    target_dir = Path(directory) if directory is not None else _CUT_LIST_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    content = build_cut_list_content(input_path, segments)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=target_dir,
        prefix="cut_",
        suffix=".txt",
        delete=False,
    ) as handle:
        handle.write(content)
        return Path(handle.name)


def build_fast_cut_command(
    list_path: str | Path, output_path: str | Path
) -> str:
    return (
        "ffmpeg -y -f concat -safe 0 -i "
        f"{cmd_macros.quote_if_needed(str(list_path))} "
        "-c copy "
        f"{cmd_macros.quote_if_needed(str(output_path))}"
    )


def build_precise_cut_command(
    input_path: str | Path,
    segments: list[CutSegment],
    output_path: str | Path,
    *,
    has_audio: bool = True,
    video_encoder: str = "libx264",
    crf: int = 18,
    preset: str = "medium",
    audio_bitrate: str = "192k",
) -> str:
    if not segments:
        raise ValueError("At least one segment is required.")
    filter_parts: list[str] = []
    concat_inputs: list[str] = []
    for idx, seg in enumerate(segments):
        start = float(seg.start)
        end = float(seg.end)
        filter_parts.append(
            f"[0:v]trim=start={start:.3f}:end={end:.3f},"
            f"setpts=PTS-STARTPTS[v{idx}]"
        )
        concat_inputs.append(f"[v{idx}]")
        if has_audio:
            filter_parts.append(
                f"[0:a]atrim=start={start:.3f}:end={end:.3f},"
                f"asetpts=PTS-STARTPTS[a{idx}]"
            )
            concat_inputs.append(f"[a{idx}]")
    count = len(segments)
    if has_audio:
        filter_parts.append(
            f"{''.join(concat_inputs)}concat=n={count}:v=1:a=1[outv][outa]"
        )
        map_args = '-map "[outv]" -map "[outa]"'
        audio_args = f"-c:a aac -b:a {audio_bitrate}"
    else:
        filter_parts.append(
            f"{''.join(concat_inputs)}concat=n={count}:v=1:a=0[outv]"
        )
        map_args = '-map "[outv]"'
        audio_args = "-an"
    filter_complex = '"' + ";".join(filter_parts) + '"'
    parts = [
        "ffmpeg",
        "-y",
        "-i",
        cmd_macros.quote_if_needed(str(input_path)),
        "-filter_complex",
        filter_complex,
        map_args,
        "-c:v",
        str(video_encoder),
        "-preset",
        str(preset),
        "-crf",
        str(int(crf)),
        "-pix_fmt",
        "yuv420p",
        audio_args,
    ]
    ext = Path(str(output_path)).suffix.lower()
    if ext in {".mp4", ".m4v", ".mov"}:
        parts.append("-movflags +faststart")
    parts.append(cmd_macros.quote_if_needed(str(output_path)))
    return " ".join(parts)
