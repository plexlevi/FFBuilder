"""Helpers for concatenating videos without re-encoding (FFmpeg concat demuxer)."""

from __future__ import annotations

import shlex
import tempfile
from pathlib import Path
from typing import Iterable

from app.domain import cmd_macros

VIDEO_EXTENSIONS = {
    ".mp4", ".m4v", ".mov", ".mkv", ".avi", ".webm", ".flv", ".wmv",
    ".mpg", ".mpeg", ".mpe", ".mts", ".m2ts", ".ts", ".vob", ".3gp",
    ".mxf", ".ogv",
}

_CONCAT_DIR = Path.home() / "Documents" / "FFBuilder" / "concat_lists"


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
        target_dir = _CONCAT_DIR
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


def extract_concat_list_path(command: str) -> str:
    """Return the concat list path if *command* is one of our concat jobs."""
    try:
        args = shlex.split(str(command or ""))
    except ValueError:
        return ""
    if "-f" not in args or "concat" not in args or "-i" not in args:
        return ""
    try:
        list_path = args[args.index("-i") + 1]
    except IndexError:
        return ""
    try:
        resolved_list = Path(list_path).resolve()
        resolved_dir = _CONCAT_DIR.resolve()
        resolved_list.relative_to(resolved_dir)
    except Exception:
        return ""
    if resolved_list.suffix.lower() != ".txt":
        return ""
    return str(resolved_list)


def remove_concat_list_file(list_path: str | Path) -> bool:
    """Delete a concat list file that lives in our concat_lists directory."""
    try:
        target = Path(list_path).resolve()
        target.relative_to(_CONCAT_DIR.resolve())
    except Exception:
        return False
    if target.suffix.lower() != ".txt":
        return False
    try:
        target.unlink()
        return True
    except OSError:
        return False


def delete_originals(paths: Iterable[str | Path], output_path: str | Path) -> dict:
    """Delete original inputs only when the concatenated output is present.

    Returns ``{"deleted": [...], "failed": [...], "output_ok": bool}``.
    """
    output = Path(str(output_path or ""))
    try:
        output_ok = output.is_file() and output.stat().st_size > 0
    except OSError:
        output_ok = False
    result: dict = {"deleted": [], "failed": [], "output_ok": output_ok}
    if not output_ok:
        return result
    try:
        output_key = str(output.resolve()).lower()
    except OSError:
        output_key = str(output).lower()

    seen: set[str] = set()
    for raw in paths:
        raw_text = str(raw or "").strip()
        if not raw_text:
            continue
        path = Path(raw_text)
        try:
            if not path.is_file():
                continue
            key = str(path.resolve()).lower()
        except OSError:
            continue
        if key in seen or key == output_key:
            continue
        seen.add(key)
        try:
            path.unlink()
            result["deleted"].append(str(path))
        except OSError:
            result["failed"].append(str(path))
    return result
