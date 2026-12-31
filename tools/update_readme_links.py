#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Update the direct download links in README.md to a release tag."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_README = ROOT / "README.md"
DEFAULT_REPO = "plexlevi/FFBuilder"
VERSION_FILE = ROOT / "app" / "shared" / "version.py"

_WIN_RE = re.compile(
    r"https://github\.com/[^/\s)]+/[^/\s)]+/releases/download/"
    r"[^/\s)]+/FFBuilder-[^/\s)]+-windows-setup\.exe"
)
_MAC_RE = re.compile(
    r"https://github\.com/[^/\s)]+/[^/\s)]+/releases/download/"
    r"[^/\s)]+/FFBuilder-[^/\s)]+-macos\.dmg"
)


def _read_app_version() -> str:
    if VERSION_FILE.exists():
        text = VERSION_FILE.read_text(encoding="utf-8")
        match = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', text, re.MULTILINE)
        if match:
            return match.group(1).strip()
    return ""


def normalize_tag(tag: str) -> str:
    cleaned = str(tag or "").strip()
    if not cleaned:
        cleaned = _read_app_version()
    if not cleaned:
        raise ValueError("Release tag is required (pass --tag).")
    return cleaned if cleaned.lower().startswith("v") else f"v{cleaned}"


def update_readme_links(
    tag: str,
    repo: str = DEFAULT_REPO,
    readme_path: str | Path = DEFAULT_README,
) -> bool:
    """Rewrite Windows/macOS download URLs in README to *tag*. Return True if changed."""
    resolved_tag = normalize_tag(tag)
    version = resolved_tag[1:]
    repo_clean = str(repo or DEFAULT_REPO).strip().strip("/")
    readme = Path(readme_path)
    text = readme.read_text(encoding="utf-8")

    win_url = (
        f"https://github.com/{repo_clean}/releases/download/{resolved_tag}/"
        f"FFBuilder-{version}-windows-setup.exe"
    )
    mac_url = (
        f"https://github.com/{repo_clean}/releases/download/{resolved_tag}/"
        f"FFBuilder-{version}-macos.dmg"
    )
    updated = _WIN_RE.sub(win_url, text)
    updated = _MAC_RE.sub(mac_url, updated)
    if updated == text:
        return False
    readme.write_text(updated, encoding="utf-8")
    return True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Update README release download links")
    parser.add_argument(
        "--tag",
        default="",
        help="Release tag, e.g. v1.8.4 (default: APP_VERSION from app/shared/version.py)",
    )
    parser.add_argument(
        "--repo",
        default=DEFAULT_REPO,
        help=f"GitHub repository (default: {DEFAULT_REPO})",
    )
    parser.add_argument(
        "--readme",
        default=str(DEFAULT_README),
        help="Path to README.md",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        changed = update_readme_links(args.tag, args.repo, args.readme)
    except Exception as exc:
        print(f"Failed to update README links: {exc}", file=sys.stderr)
        return 1
    tag = normalize_tag(args.tag)
    if changed:
        print(f"README download links updated to {tag}")
    else:
        print(f"README download links already point to {tag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
