"""Build the default FFmpeg command from the visual-editor defaults.

Kept in a lightweight, Qt-free module so normal-mode command previews can use
it without importing the whole visual editor dialog at startup.
"""

from __future__ import annotations

from app.domain import cmd_macros
from app.domain.ffmpeg_params import PARAM_SECTIONS

_PRE_INPUT_KEYS = {
    "-y", "-hwaccel", "-re", "-stream_loop", "-itsoffset", "-ss", "-to", "-t"
}


def _default_param_args(param: dict) -> list[str]:
    key = str(param.get("key", "")).strip()
    if not key:
        return []
    if param.get("type") == "flag":
        return [key]
    value = str(param.get("default", "")).strip()
    if not value:
        return []
    return [key, cmd_macros.quote_if_needed(value)]


def build_default_visual_command(
    input_path: str = "",
    output_path: str = "",
    output_format: str = "mp4",
) -> str:
    """Build the command produced by the visual editor's default parameters."""
    defaults = [
        param
        for section in PARAM_SECTIONS
        for param in section["params"]
        if param.get("enabled_default", False)
    ]

    parts: list[str] = ["ffmpeg", "-y"]
    default_by_key = {str(param.get("key", "")): param for param in defaults}
    for key in ("-hwaccel", "-re", "-stream_loop", "-itsoffset", "-ss", "-to", "-t"):
        param = default_by_key.get(key)
        if param is not None:
            parts += _default_param_args(param)

    parts += ["-i", cmd_macros.quote_if_needed(input_path or "{input}")]

    for param in defaults:
        key = str(param.get("key", ""))
        if key in _PRE_INPUT_KEYS:
            continue
        parts += _default_param_args(param)

    fmt = (output_format or "mp4").strip().lstrip(".") or "mp4"
    parts.append(cmd_macros.quote_if_needed(output_path or f"{{output}}.{fmt}"))
    return " ".join(parts)
