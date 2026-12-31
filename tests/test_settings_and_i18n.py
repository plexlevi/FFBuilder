import json

from app.shared import i18n
from app.shared import settings as settings_manager


def test_settings_cache_save_and_skip_unchanged(tmp_path, monkeypatch):
    path = tmp_path / "ffbuilder_settings.json"
    monkeypatch.setattr(settings_manager, "_SETTINGS_PATH", path)
    settings_manager.invalidate_settings_cache()

    defaults = settings_manager.get_settings()
    assert defaults["easy_quality"] == 60
    assert path.exists()

    settings_manager.save_settings({"easy_quality": 77})
    assert settings_manager.get_settings()["easy_quality"] == 77
    assert json.loads(path.read_text(encoding="utf-8"))["easy_quality"] == 77

    mtime = path.stat().st_mtime_ns
    settings_manager.save_settings({"easy_quality": 77})
    assert path.stat().st_mtime_ns == mtime


def test_language_translation_and_cache(tmp_path, monkeypatch):
    path = tmp_path / "ffbuilder_settings.json"
    monkeypatch.setattr(settings_manager, "_SETTINGS_PATH", path)
    settings_manager.invalidate_settings_cache()
    i18n._CURRENT_LANGUAGE = None
    try:
        assert i18n.normalize_language("hu_HU") == "hu"
        assert i18n.trs("Settings", lang="en") == "Settings"
        assert i18n.trs("Settings", lang="hu") == "Beállítások"

        i18n.set_language("hu")
        assert i18n.get_language() == "hu"
        assert i18n.trs("Settings") == "Beállítások"

        i18n.set_language("en")
        assert i18n.get_language() == "en"
        assert i18n.trs("Settings") == "Settings"
    finally:
        i18n._CURRENT_LANGUAGE = None
