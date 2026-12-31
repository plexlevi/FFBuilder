"""Helpers for concatenating videos without re-encoding (FFmpeg concat demuxer)."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Iterable

from app.domain import cmd_macros

VIDEO_EXTENSIONS = {
    ".mp4", ".m4v", ".mov", ".mkv", ".avi", ".webm", ".flv", ".wmv",
    ".mpg", ".mpeg", ".mpe", ".mts", ".m2ts", ".ts", ".vob", ".3gp",
    ".mxf", ".ogv",
}


def is_video_path(path: str | Path) -> bool:
    return Path(path).suffix.lower() in VIDEO_EXTENSIONS


def _concat_file_line(path: str | Path) -> str:
    # FFmpeg's concat demuxer expects forward slashes and ``'`` escaped as
    # ``'\''`` inside single-quoted paths.
    normalized = Path(path).resolve().as_posix()
    escaped = normalized.replace("'", "'\\''")
    return f"file '{escaped}'"


def build_concat_list_content(paths: Iterable[str | Path]) -> str:
    lines = [_concat_file_line(path) for path in paths]
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def write_concat_list_file(
    paths: Iterable[str | Path],
    directory: str | Path | None = None,
) -> Path:
    """Write a persistent concat list file (referenced later by the queue job)."""
    path_list = list(paths)
    if len(path_list) < 2:
        raise ValueError("At least two input files are required for concatenation.")
    if directory is None:
        target_dir = Path.home() / "Documents" / "FFBuilder" / "concat_lists"
    else:
        target_dir = Path(directory)
    target_dir.mkdir(parents=True, exist_ok=True)
    content = build_concat_list_content(path_list)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=target_dir,
        prefix="concat_",
        suffix=".txt",
        delete=False,
    ) as handle:
        handle.write(content)
        name = handle.name
    return Path(name)


def build_concat_command(list_path: str | Path, output_path: str | Path) -> str:
    """FFmpeg command that concatenates the list entries with stream copy."""
    return (
        "ffmpeg -y -f concat -safe 0 -i "
        f"{cmd_macros.quote_if_needed(str(list_path))} "
        "-c copy "
        f"{cmd_macros.quote_if_needed(str(output_path))}"
    )
