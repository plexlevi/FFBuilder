#!/usr/bin/env python3
"""Tiny micro-benchmark for FFBuilder hot paths.

Usage:
    python tools/benchmark.py

Uses a temporary settings file and never touches the user's Documents folder.
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _bench(label: str, func, iterations: int) -> None:
    func()  # warm-up
    start = time.perf_counter()
    for _ in range(iterations):
        func()
    elapsed = time.perf_counter() - start
    per_call_us = (elapsed / iterations) * 1_000_000
    print(f"{label:<38} {iterations:>7} calls  {elapsed:8.4f} s  {per_call_us:8.2f} us/call")


def main() -> int:
    from app.shared import i18n
    from app.shared import settings as settings_manager
    from app.domain.default_command import build_default_visual_command
    from app.gui_qt.easy.easy_presets import (
        EASY_PRESETS,
        EasyEncodingTarget,
        EasyEncodeOptions,
        build_preset_command,
        estimate_output_bytes,
    )

    with tempfile.TemporaryDirectory(prefix="ffbuilder-bench-") as tmp:
        settings_manager._SETTINGS_PATH = Path(tmp) / "ffbuilder_settings.json"
        settings_manager.invalidate_settings_cache()
        i18n._CURRENT_LANGUAGE = None

        preset = EASY_PRESETS[0]
        target = EasyEncodingTarget(
            os="macos", gpu_label="Apple VideoToolbox",
            h264_encoder="h264_videotoolbox", hevc_encoder="hevc_videotoolbox",
            aac_encoder="aac", gpu_available=True,
        )
        options = EasyEncodeOptions(resolution="1080p", quality=65)

        _bench("settings.get_settings()", settings_manager.get_settings, 20000)
        _bench("i18n.trs()", lambda: i18n.trs("Settings"), 20000)
        _bench(
            "default visual command",
            lambda: build_default_visual_command("/tmp/a.mp4", "/tmp/b.mp4", "mp4"),
            5000,
        )
        _bench(
            "easy build_preset_command",
            lambda: build_preset_command(preset, target, options=options, reference_height=1080),
            5000,
        )
        _bench(
            "easy estimate_output_bytes",
            lambda: estimate_output_bytes(
                preset, target, options=options, duration_seconds=60.0,
                source_width=1920, source_height=1080, source_fps=30.0,
            ),
            5000,
        )
        _bench("i18n.get_language()", i18n.get_language, 20000)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
