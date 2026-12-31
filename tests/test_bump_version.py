import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import bump_version  # noqa: E402


def ver(current_major, current_minor, current_patch, channel, pre, part, target):
    return bump_version.next_version(
        current_major=current_major,
        current_minor=current_minor,
        current_patch=current_patch,
        current_channel=channel,
        current_pre_num=pre,
        part=part,
        target_channel=target,
    )


def test_patch_bump_from_prerelease_bumps_core_patch():
    assert ver(1, 7, 0, "beta", 1, "patch", "beta") == "1.7.1-beta.1"
    assert ver(1, 7, 0, "alpha", 2, "patch", "alpha") == "1.7.1-alpha.1"
    assert ver(1, 7, 0, "rc", 3, "patch", "rc") == "1.7.1-rc.1"


def test_minor_and_major_bumps_from_prerelease():
    assert ver(1, 7, 0, "beta", 1, "minor", "beta") == "1.8.0-beta.1"
    assert ver(1, 7, 0, "beta", 1, "major", "beta") == "2.0.0-beta.1"


def test_channel_switch_bumps_core_and_resets_prerelease_counter():
    assert ver(1, 7, 0, "alpha", 2, "patch", "beta") == "1.7.1-beta.1"
    assert ver(1, 7, 0, "beta", 2, "patch", "rc") == "1.7.1-rc.1"


def test_stable_release_from_prerelease_promotes_same_core():
    assert ver(1, 8, 0, "beta", 1, "patch", "stable") == "1.8.0"
    assert ver(1, 8, 0, "beta", 1, "minor", "stable") == "1.9.0"


def test_stable_to_prerelease_and_stable_bumps():
    assert ver(1, 5, 15, None, 0, "patch", "beta") == "1.5.16-beta.1"
    assert ver(1, 5, 15, None, 0, "patch", "stable") == "1.5.16"
    assert ver(1, 5, 15, None, 0, "minor", "stable") == "1.6.0"
    assert ver(1, 5, 15, None, 0, "major", "stable") == "2.0.0"
