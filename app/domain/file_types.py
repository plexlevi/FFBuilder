"""File-type helpers shared by the converter UI and domain logic."""

from __future__ import annotations

from pathlib import Path

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".jpe", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif",
}


def is_image_path(path: str | Path) -> bool:
    return Path(str(path or "")).suffix.lower() in IMAGE_EXTENSIONS


def format_file_size(size_bytes: int | float) -> str:
    value = float(max(0, size_bytes or 0))
    if value < 1024:
        return f"{int(value)} B"
    if value < 1024 ** 2:
        return f"{value / 1024:.1f} KB"
    if value < 1024 ** 3:
        return f"{value / (1024 ** 2):.1f} MB"
    return f"{value / (1024 ** 3):.2f} GB"
