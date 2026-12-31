from app.services.update.checker import is_newer_version


def test_new_prerelease_format_comparison():
    assert is_newer_version("1.8.0-beta", "1.8.0") is True
    assert is_newer_version("1.8.0-alpha", "1.8.0-beta") is True
    assert is_newer_version("1.8.0-beta", "1.8.1-beta") is True
    assert is_newer_version("1.8.0-beta", "1.8.0-beta") is False


def test_legacy_numeric_prerelease_tags_are_still_comparable():
    assert is_newer_version("1.8.0-beta.1", "1.8.1-beta") is True
    assert is_newer_version("1.8.0-beta.1", "1.8.0-beta") is False
    assert is_newer_version("1.7.0-alpha.2", "1.8.0-beta") is True


def test_rc_versions_are_not_supported():
    assert is_newer_version("1.8.0-beta", "1.8.0-rc") is False
