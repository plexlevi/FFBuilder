import json
import time

from app.templates import template_repository as tr


def _make_manager(tmp_path, monkeypatch):
    user_dir = tmp_path / "Templates"
    default_dir = tmp_path / "default_templates"
    cat = default_dir / "Basic"
    cat.mkdir(parents=True)
    (cat / "a.json").write_text(
        json.dumps({"name": "A", "desc": "", "cmd": "ffmpeg", "order": 0}),
        encoding="utf-8",
    )
    monkeypatch.setattr(tr, "_USER_DIR", user_dir)
    monkeypatch.setattr(tr, "_DEFAULT_DIR", default_dir)
    return user_dir, default_dir


def test_load_does_not_rewrite_unchanged_templates(tmp_path, monkeypatch):
    user_dir, _ = _make_manager(tmp_path, monkeypatch)
    first = tr.TemplateManager()
    files = sorted(user_dir.rglob("*.json"))
    assert len(files) == 1
    mtime = files[0].stat().st_mtime_ns

    time.sleep(0.02)
    second = tr.TemplateManager()
    assert files[0].stat().st_mtime_ns == mtime
    assert first.categories() == second.categories() == ["Basic"]


def test_categories_cache_invalidation(tmp_path, monkeypatch):
    _make_manager(tmp_path, monkeypatch)
    manager = tr.TemplateManager()
    assert manager.categories() == ["Basic"]

    assert manager.add_category("Extra") is True
    assert "Extra" in manager.categories()

    idx = manager.add("B", "desc", "ffmpeg -i {input} {output}", category="Basic")
    assert idx == 1
    manager.delete([idx])
    assert len(manager.templates) == 1
