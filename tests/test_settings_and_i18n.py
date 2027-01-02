import json

from app.shared import i18n
from app.shared import settings as settings_manager


def test_settings_cache_save_and_skip_unchanged(tmp_path, monkeypatch):
    path = tmp_path / "ffbuilder_settings.json"
    monkeypatch.setattr(settings_manager, "_SETTINGS_PATH", path)
    settings_manager.invalidate_settings_cache()

    defaults = settings_manager.get_settings()
    assert defaults["easy_quality"] == 60
    assert defaults["ui_mode"] == "easy"
    assert defaults["window_size"] == "1107x866"
    assert defaults["delete_original_after_conversion"] is False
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


def test_legacy_settings_migrate_to_easy_and_new_layout(tmp_path, monkeypatch):
    path = tmp_path / "ffbuilder_settings.json"
    path.write_text(
        json.dumps(
            {
                "ui_mode": "normal",
                "window_size": "961x766",
                "splitter_conversion_vertical": "400,300",
                "splitter_files_metadata": "133,349",
                "custom_suffix": "_mine",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(settings_manager, "_SETTINGS_PATH", path)
    settings_manager.invalidate_settings_cache()
    try:
        data = settings_manager.get_settings()
        assert data["ui_mode"] == "easy"
        assert data["window_size"] == "1107x866"
        assert data["splitter_conversion_vertical"] == "520,320"
        assert data["splitter_files_metadata"] == "260,260"
        assert data["custom_suffix"] == "_mine"
        assert data["settings_schema"] == 2
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["ui_mode"] == "easy"
        assert saved["settings_schema"] == 2

        # After migration an explicit Normal choice must persist.
        settings_manager.save_settings({"ui_mode": "normal"})
        settings_manager.invalidate_settings_cache()
        assert settings_manager.get_settings()["ui_mode"] == "normal"
    finally:
        settings_manager.invalidate_settings_cache()


def test_default_layout_settings_are_new_defaults():
    layout = settings_manager.default_layout_settings()
    assert layout["window_size"] == "1107x866"
    assert layout["splitter_conversion_vertical"] == "520,320"
    assert layout["splitter_files_metadata"] == "260,260"


def test_delete_original_setting_persists(tmp_path, monkeypatch):
    path = tmp_path / "ffbuilder_settings.json"
    monkeypatch.setattr(settings_manager, "_SETTINGS_PATH", path)
    settings_manager.invalidate_settings_cache()
    assert settings_manager.get_settings()["delete_original_after_conversion"] is False
    settings_manager.save_settings({"delete_original_after_conversion": True})
    settings_manager.invalidate_settings_cache()
    assert settings_manager.get_settings()["delete_original_after_conversion"] is True
