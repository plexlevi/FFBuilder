"""Template and output-path related helpers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterable

from PySide6.QtWidgets import QLineEdit

from app.domain import cmd_macros

# Zero-padded numbering suffix like _001, _012, _0001 (not natural numbers
# such as timestamps/IDs: _817, _2026).
_NUMBERED_STEM_RE = re.compile(r"^(.*)_(0\d{2,})$")


def split_numbered_stem(stem: str) -> tuple[str, int]:
    """Split ``clip_001`` into ``("clip", 2)``; otherwise ``(stem, 1)``."""
    match = _NUMBERED_STEM_RE.match(str(stem or ""))
    if match:
        return match.group(1), int(match.group(2)) + 1
    return str(stem or ""), 1


def resolve_template_by_index(templates: list[dict[str, Any]], idx: int | None) -> dict[str, Any] | None:
    if idx is None or idx < 0 or idx >= len(templates):
        return None
    return templates[idx]


def template_output_suffix(template: dict[str, Any]) -> str:
    return str(template.get("output_suffix", "") or "")


def template_output_extension(template: dict[str, Any]) -> str:
    return str(template.get("output_extension", "") or "").strip().lstrip(".").lower()


def expand_template_command(
    template: dict[str, Any],
    input_path: str,
    output_path: str,
    fallback_fmt: str,
    ffprobe_bin: str,
    ffmpeg_bin: str = "",
) -> str:
    return cmd_macros.expand_all(
        str(template.get("cmd", "") or ""),
        input_path=input_path,
        output_path=output_path,
        fallback_fmt=fallback_fmt,
        ffprobe_bin=ffprobe_bin,
        ffmpeg_bin=ffmpeg_bin,
    )


def format_output_description(desc: Any) -> str:
    if isinstance(desc, str) and "—" in desc:
        return desc.split("—", 1)[1].strip()
    return str(desc or "")


def normalized_output_format(value: str | None, fallback: str = "mp4") -> str:
    cleaned = (value or "").strip()
    return cleaned or fallback


def update_output_path_extension(current_output: str, fmt: str) -> str:
    cleaned = (current_output or "").strip()
    if not cleaned:
        return ""
    current_path = Path(cleaned)
    return str(current_path.with_suffix(f".{fmt}"))


def set_line_edit_text_at_start(line_edit: QLineEdit, text: str) -> None:
    line_edit.blockSignals(True)
    line_edit.setText(text)
    line_edit.setCursorPosition(0)
    line_edit.blockSignals(False)


def compute_output_path_with_suffix(input_path: str, fmt: str, suffix: str | None) -> str:
    p = Path(input_path)

    if suffix is None:
        candidate = p.parent / f"{p.stem}.{fmt}"
        if not candidate.exists():
            return str(candidate)
        base_stem, idx = split_numbered_stem(p.stem)
        while True:
            numbered = p.parent / f"{base_stem}_{idx:03d}.{fmt}"
            if not numbered.exists():
                return str(numbered)
            idx += 1

    result = p.parent / f"{p.stem}{suffix}.{fmt}"
    # Never let an empty template suffix resolve to the input file itself
    # (would silently overwrite the source on conversion).
    if not suffix and str(result).lower() == str(p).lower():
        result = p.parent / f"{p.stem}_converted.{fmt}"
    return str(result)


def _path_key(path: str | Path) -> str:
    try:
        return str(Path(path).resolve()).lower()
    except Exception:
        return str(path).lower()


def find_available_output_path(path: str, reserved: Iterable[str] = ()) -> str:
    """Return *path*, or the first free ``stem_001.ext`` style variant.

    Existing files and paths listed in *reserved* are treated as taken.
    """
    cleaned = str(path or "").strip()
    if not cleaned:
        return cleaned

    p = Path(cleaned)
    reserved_keys = {_path_key(item) for item in reserved if item}
    if not p.exists() and _path_key(p) not in reserved_keys:
        return str(p)

    base_stem, index = split_numbered_stem(p.stem)
    suffix = p.suffix
    while True:
        candidate = p.with_name(f"{base_stem}_{index:03d}{suffix}")
        if not candidate.exists() and _path_key(candidate) not in reserved_keys:
            return str(candidate)
        index += 1
