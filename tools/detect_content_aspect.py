#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Detect the visible content area and real aspect ratio of videos.

Usage:
    python tools/detect_content_aspect.py video1.mp4 video2.mp4 ...
    python tools/detect_content_aspect.py --json video.mp4
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.media.content_aspect import detect_content_aspect


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="+", help="Video file(s) to analyse")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    parser.add_argument("--ffmpeg", default="", help="Explicit ffmpeg binary path")
    parser.add_argument("--ffprobe", default="", help="Explicit ffprobe binary path")
    args = parser.parse_args()

    results = []
    failed = False
    for video in args.videos:
        try:
            result = detect_content_aspect(
                video, ffmpeg_bin=args.ffmpeg, ffprobe_bin=args.ffprobe
            )
            results.append(result)
        except Exception as exc:
            failed = True
            if args.json:
                results.append({"path": str(video), "error": str(exc)})
            else:
                print(f"{video}: ERROR: {exc}", file=sys.stderr)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for result in results:
            bars = result["bars"]
            print(
                f"{result['filename']}: {result['source_width']}x{result['source_height']} "
                f"-> content {result['content_width']}x{result['content_height']} "
                f"at x={result['content_x']} y={result['content_y']} | "
                f"AR {result['aspect']:.4f} ({result['ratio']}) | "
                f"bars L{bars['left']} R{bars['right']} T{bars['top']} B{bars['bottom']} | "
                f"{result['crop_filter']} | {result['method']}"
            )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
