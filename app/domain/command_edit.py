"""Helpers for editing an existing FFmpeg command string."""

from __future__ import annotations

import re


def _scan_tokens(command: str) -> list[tuple[int, int, str]]:
    """Return (start, end, raw) spans of shell-like tokens, preserving quotes."""
    tokens: list[tuple[int, int, str]] = []
    i = 0
    n = len(command)
    while i < n:
        while i < n and command[i].isspace():
            i += 1
        if i >= n:
            break
        start = i
        quote: str | None = None
        while i < n:
            ch = command[i]
            if quote:
                if ch == quote:
                    quote = None
                elif ch == "\\" and quote == '"' and i + 1 < n:
                    i += 1
            else:
                if ch in ('"', "'"):
                    quote = ch
                elif ch == "\\" and i + 1 < n:
                    i += 1
                elif ch.isspace():
                    break
            i += 1
        tokens.append((start, i, command[start:i]))
    return tokens


def _unquote(raw: str) -> str:
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ('"', "'"):
        return raw[1:-1]
    return raw


def _quote_filter(value: str) -> str:
    return '"' + value.replace('"', '\\"') + '"'


def _normalize_crop(crop_filter: str) -> str:
    crop = str(crop_filter or "").strip()
    if not crop:
        raise ValueError("Empty crop filter.")
    if not crop.startswith("crop="):
        crop = "crop=" + crop
    return crop


def _replace_span(command: str, start: int, end: int, replacement: str) -> str:
    return command[:start] + replacement + command[end:]


def _replace_copy_codec(command: str, encoder: str) -> str:
    updated = re.sub(r"(-c:v\s+)copy\b", lambda m: m.group(1) + encoder, command)
    if updated == command:
        updated = re.sub(
            r"(?<!:)(-c\s+)copy\b",
            lambda m: f"-c:v {encoder} -c:a copy",
            command,
        )
    return updated


def insert_crop_filter(command: str, crop_filter: str, encoder: str = "libx264") -> str:
    """Insert a crop filter into an FFmpeg command string.

    Handles commands with no video filter, an existing ``-vf`` / ``-filter:v``
    chain, a common ``-filter_complex`` chain starting with ``[0:v]``, and
    ``-c:v copy`` / ``-c copy`` (replaced by *encoder* / audio copy).
    """
    cmd = str(command or "").strip()
    if not cmd:
        raise ValueError("The command field is empty.")
    crop = _normalize_crop(crop_filter)

    tokens = _scan_tokens(cmd)
    if len(tokens) < 2:
        raise ValueError("The command is too short to edit.")

    lowered = [(idx, _unquote(raw).lower()) for idx, (_s, _e, raw) in enumerate(tokens)]

    def _find_option(names: tuple[str, ...]) -> int:
        for idx, value in lowered:
            if value in names:
                return idx
        return -1

    vf_idx = _find_option(("-vf", "-filter:v"))
    fc_idx = _find_option(("-filter_complex", "-filter_complex:v", "-lavfi"))

    if fc_idx >= 0:
        if vf_idx >= 0:
            raise ValueError(
                "The command already uses both -filter_complex and -vf; "
                "insert crop manually."
            )
        if fc_idx + 1 >= len(tokens):
            raise ValueError("The -filter_complex option has no value.")
        s, e, raw = tokens[fc_idx + 1]
        value = _unquote(raw)
        new_value, count = re.subn(
            r"(\[0:v(?::0)?\])",
            lambda m: m.group(1) + crop + ",",
            value,
            count=1,
        )
        if count == 0:
            raise ValueError(
                "Cannot automatically insert crop into this -filter_complex "
                "command (no [0:v] input label). Insert crop manually."
            )
        cmd = _replace_span(cmd, s, e, _quote_filter(new_value))
    elif vf_idx >= 0:
        if vf_idx + 1 >= len(tokens):
            raise ValueError("The -vf option has no value.")
        s, e, raw = tokens[vf_idx + 1]
        value = _unquote(raw)
        if re.search(r"(?:^|,)crop=[^,]*", value):
            new_value = re.sub(r"(?<=^)crop=[^,]*|(?<=,)crop=[^,]*", crop, value, count=1)
        else:
            new_value = f"{crop},{value}" if value else crop
        cmd = _replace_span(cmd, s, e, _quote_filter(new_value))
    else:
        # Insert before the output path (last token).
        insert_at = tokens[-1][0]
        cmd = (
            cmd[:insert_at]
            + f"-vf {_quote_filter(crop)} "
            + cmd[insert_at:]
        )

    return _replace_copy_codec(cmd, encoder)
