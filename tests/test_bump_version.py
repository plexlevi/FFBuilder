import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import bump_version  # noqa: E402


def ver(current_major, current_minor, current_patch, channel, part, target):
    return bump_version.next_version(
        current_major=current_major,
        current_minor=current_minor,
        current_patch=current_patch,
        current_channel=channel,
        part=part,
        target_channel=target,
    )


def test_prerelease_has_no_numeric_suffix():
    assert ver(1, 7, 0, "beta", "patch", "beta") == "1.7.1-beta"
    assert ver(1, 7, 0, "alpha", "patch", "alpha") == "1.7.1-alpha"


def test_minor_and_major_bumps_from_prerelease():
    assert ver(1, 7, 0, "beta", "minor", "beta") == "1.8.0-beta"
    assert ver(1, 7, 0, "beta", "major", "beta") == "2.0.0-beta"


def test_channel_switch_bumps_core_and_has_no_suffix():
    assert ver(1, 7, 0, "alpha", "patch", "beta") == "1.7.1-beta"


def test_stable_release_from_prerelease_promotes_same_core():
    assert ver(1, 8, 0, "beta", "patch", "stable") == "1.8.0"
    assert ver(1, 8, 0, "beta", "minor", "stable") == "1.9.0"


def test_stable_to_prerelease_and_stable_bumps():
    assert ver(1, 5, 15, None, "patch", "beta") == "1.5.16-beta"
    assert ver(1, 5, 15, None, "patch", "stable") == "1.5.16"
    assert ver(1, 5, 15, None, "minor", "stable") == "1.6.0"
    assert ver(1, 5, 15, None, "major", "stable") == "2.0.0"


def test_legacy_numeric_prerelease_is_readable_and_normalized():
    assert bump_version.SEMVER_RE.match("1.8.0-beta.1") is not None
    sem = bump_version.SEMVER_RE.match("1.8.0-beta.1")
    assert sem is not None and sem.group(4) == "beta"
    assert ver(1, 8, 0, "beta", "patch", "beta") == "1.8.1-beta"


def test_rc_is_not_supported():
    assert bump_version.SEMVER_RE.match("1.7.0-rc.1") is None
    assert bump_version.SEMVER_RE.match("1.7.0-rc") is None
