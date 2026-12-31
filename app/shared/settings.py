#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
settings_manager.py — Alkalmazás-beállítások kezelése (FFBuilder core)
====================================================================
Beállítások mentése / betöltése JSON fájlba.

Publikus API:
    get_settings()  → dict
    save_settings(data: dict) → None
    get_output_suffix(template_suffix: str = "") → str | None
        None = számozás mód (a hívó fél kezeli)
"""

import json
from pathlib import Path


_SETTINGS_PATH = (
    Path.home() / "Documents" / "FFBuilder" / "ffbuilder_settings.json"
)

_DEFAULTS: dict = {
    "output_naming_mode": "template",
    "custom_suffix": "_converted",
    "sound_on_success": True,
    "sound_on_error": True,
    "save_pane_sizes": True,
    "window_size": "961x766",
    "splitter_main_horizontal": "331,606",
    "splitter_main_vertical": "529,147",
    "splitter_conversion_vertical": "400,300",
    "splitter_files_metadata": "133,349",
    "splitter_templates_details": "253,72",
    "auto_apply_last_preset": True,
    "last_used_preset_name": "",
    "last_open_dir": "",
    "auto_check_updates": True,
    "skip_update_version": "",
    "auto_delete_log": True,
    "log_retention_days": 30,
    "conversion_queue_items": [],
    "auto_ebu_analysis": False,
    "show_ffmpeg_console": False,
    "auto_start_queue_after_conversion": True,
    "ui_mode": "normal",
    "easy_last_preset": "",
    "easy_resolution": "original",
    "easy_quality": 60,
    "easy_fps": "original",
    "easy_video_bitrate": "auto",
    "easy_speed": "auto",
    "easy_profile": "auto",
    "easy_pix_fmt": "yuv420p",
    "easy_depth": "8",
    "easy_gop": "auto",
    "easy_audio_codec": "",
    "easy_audio_bitrate": "auto",
    "easy_channels": "original",
    "easy_sample_rate": "original",
    "easy_loudnorm": False,
    "easy_audio_tracks": "all",
    "easy_full_length": True,
    "easy_trim_start": "00:00:00",
    "easy_trim_end": "00:00:00",
    "easy_faststart": True
}

# In-memory cache: get_settings() is called very frequently (including from
# trs() for every translated label), so avoid re-reading/parsing the JSON file
# on each call. save_settings() updates the cache immediately and only writes
# when something actually changed.
_SETTINGS_CACHE: dict | None = None


def invalidate_settings_cache() -> None:
    """Drop the in-memory settings cache (e.g. after external file changes)."""
    global _SETTINGS_CACHE
    _SETTINGS_CACHE = None


def _ensure_settings_file() -> None:
    """Create the Documents settings file from defaults if it does not exist yet."""
    if _SETTINGS_PATH.exists():
        return
    _SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    _SETTINGS_PATH.write_text(
        json.dumps(_DEFAULTS, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _load_settings_file() -> dict:
    try:
        if _SETTINGS_PATH.exists():
            data = json.loads(_SETTINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {**_DEFAULTS, **data}
        else:
            _ensure_settings_file()
    except Exception:
        pass
    return dict(_DEFAULTS)


def get_settings() -> dict:
    """Betölti a beállításokat; hiányzó kulcsokhoz visszaadja az alapértéket."""
    global _SETTINGS_CACHE
    if _SETTINGS_CACHE is None:
        _SETTINGS_CACHE = _load_settings_file()
    return dict(_SETTINGS_CACHE)


def save_settings(data: dict) -> None:
    """Elmenti a beállításokat JSON fájlba (merge az aktuális értékekkel)."""
    global _SETTINGS_CACHE
    current = get_settings()
    merged = {**current, **data}
    if _SETTINGS_CACHE == merged:
        return
    _SETTINGS_CACHE = merged
    _SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = _SETTINGS_PATH.with_name(_SETTINGS_PATH.name + ".tmp")
    tmp_path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp_path.replace(_SETTINGS_PATH)


def get_output_suffix(template_suffix: str = "") -> str | None:
    """
    Visszaadja a kimeneti fájlnévhez hozzáfűzendő utótagot.

    Visszatérési érték:
        str  — a suffix (pl. "_h264", "_converted")
        None — számozás mód; a hívó fél felelős a számozás kezeléséért
    """
    settings = get_settings()
    mode = settings.get("output_naming_mode", "template")
    if mode == "template":
        return template_suffix
    if mode == "custom":
        return settings.get("custom_suffix", "_converted")
    return None
