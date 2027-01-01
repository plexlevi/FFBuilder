import json
import shutil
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


def test_new_default_category_seeded_only_once(tmp_path, monkeypatch):
    user_dir = tmp_path / "Templates"
    default_dir = tmp_path / "default_templates"
    (user_dir / "Basic").mkdir(parents=True)
    (user_dir / "Basic" / "a.json").write_text(
        json.dumps({"name": "A", "desc": "", "cmd": "ffmpeg", "order": 0}),
        encoding="utf-8",
    )
    (default_dir / "Basic").mkdir(parents=True)
    (default_dir / "Basic" / "a.json").write_text(
        json.dumps({"name": "A default", "desc": "", "cmd": "ffmpeg", "order": 0}),
        encoding="utf-8",
    )
    (default_dir / "Images").mkdir(parents=True)
    (default_dir / "Images" / "jpg.json").write_text(
        json.dumps({"name": "JPG", "desc": "", "cmd": "ffmpeg -i {input} {output}", "order": 0}),
        encoding="utf-8",
    )
    monkeypatch.setattr(tr, "_USER_DIR", user_dir)
    monkeypatch.setattr(tr, "_DEFAULT_DIR", default_dir)

    manager = tr.TemplateManager()
    assert "Images" in manager.categories()
    names = [t["name"] for t in manager.templates]
    assert "JPG" in names and "A" in names  # existing user template preserved

    # Deleting the new category must stay deleted (no resurrection next start).
    shutil.rmtree(user_dir / "Images")
    manager2 = tr.TemplateManager()
    assert "Images" not in manager2.categories()


def test_new_default_file_in_existing_category_seeded_once(tmp_path, monkeypatch):
    user_dir = tmp_path / "Templates"
    default_dir = tmp_path / "default_templates"
    (user_dir / "Basic").mkdir(parents=True)
    (user_dir / "Basic" / "a.json").write_text(
        json.dumps({"name": "A", "desc": "", "cmd": "ffmpeg", "order": 0}),
        encoding="utf-8",
    )
    (default_dir / "Basic").mkdir(parents=True)
    (default_dir / "Basic" / "a.json").write_text(
        json.dumps({"name": "A default", "desc": "", "cmd": "ffmpeg", "order": 0}),
        encoding="utf-8",
    )
    (default_dir / "Basic" / "b.json").write_text(
        json.dumps({"name": "B new", "desc": "", "cmd": "ffmpeg", "order": 1}),
        encoding="utf-8",
    )
    monkeypatch.setattr(tr, "_USER_DIR", user_dir)
    monkeypatch.setattr(tr, "_DEFAULT_DIR", default_dir)

    manager = tr.TemplateManager()
    names = [t["name"] for t in manager.templates]
    assert "A" in names and "B new" in names

    (user_dir / "Basic" / "b.json").unlink()
    manager2 = tr.TemplateManager()
    names2 = [t["name"] for t in manager2.templates]
    assert "B new" not in names2


def test_export_and_import_xml_roundtrip(tmp_path, monkeypatch):
    _make_manager(tmp_path, monkeypatch)
    manager = tr.TemplateManager()
    manager.add(
        "My preset", "desc", "ffmpeg -i {input} -c:v copy {output}",
        "_copy", "mp4", category="Basic",
    )
    xml_path = tmp_path / "export.xml"
    manager.export_xml([1], str(xml_path))
    assert xml_path.exists()

    imported = manager.import_xml(str(xml_path), category="Imported")
    assert imported == ["My preset"]
    assert "Imported" in manager.categories()
    items = manager.templates_in_category("Imported")
    assert len(items) == 1
    assert items[0][1]["cmd"] == "ffmpeg -i {input} -c:v copy {output}"
    assert items[0][1]["output_extension"] == "mp4"

    bad = tmp_path / "bad.xml"
    bad.write_text("<not-xml", encoding="utf-8")
    try:
        manager.import_xml(str(bad))
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_unmodified_default_is_updated_but_user_edit_is_kept(tmp_path, monkeypatch):
    user_dir = tmp_path / "Templates"
    default_dir = tmp_path / "default_templates"
    (user_dir / "Basic").mkdir(parents=True)
    (default_dir / "Basic").mkdir(parents=True)

    def write_both(name, desc):
        data = {"name": name, "desc": desc, "cmd": "ffmpeg", "order": 0}
        (user_dir / "Basic" / "a.json").write_text(json.dumps(data), encoding="utf-8")
        (default_dir / "Basic" / "a.json").write_text(json.dumps(data), encoding="utf-8")

    write_both("Old default", "old")
    # Simulate legacy list marker from previous version.
    (user_dir / ".seeded_default_templates").write_text(
        json.dumps(["Basic/a.json"]), encoding="utf-8"
    )
    monkeypatch.setattr(tr, "_USER_DIR", user_dir)
    monkeypatch.setattr(tr, "_DEFAULT_DIR", default_dir)

    # New default version must replace the unmodified old built-in.
    new_data = {"name": "New default", "desc": "new", "cmd": "ffmpeg", "order": 0}
    (default_dir / "Basic" / "a.json").write_text(json.dumps(new_data), encoding="utf-8")
    manager = tr.TemplateManager()
    assert manager.templates[0]["name"] == "New default"

    # User edit must survive later default changes.
    user_data = {"name": "My edited", "desc": "mine", "cmd": "ffmpeg", "order": 0}
    (user_dir / "Basic" / "a.json").write_text(json.dumps(user_data), encoding="utf-8")
    later_data = {"name": "Later default", "desc": "later", "cmd": "ffmpeg", "order": 0}
    (default_dir / "Basic" / "a.json").write_text(json.dumps(later_data), encoding="utf-8")
    manager2 = tr.TemplateManager()
    assert manager2.templates[0]["name"] == "My edited"


def test_templates_sorted_alphabetically_within_category(tmp_path, monkeypatch):
    user_dir = tmp_path / "Templates"
    default_dir = tmp_path / "default_templates"
    (user_dir / "Basic").mkdir(parents=True)
    (default_dir / "Basic").mkdir(parents=True)
    for i, name in enumerate(["Zeta", "alpha", "Beta"]):
        data = {"name": name, "desc": "", "cmd": "ffmpeg", "order": i}
        (user_dir / "Basic" / f"{i}.json").write_text(json.dumps(data), encoding="utf-8")
        (default_dir / "Basic" / f"{i}.json").write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(tr, "_USER_DIR", user_dir)
    monkeypatch.setattr(tr, "_DEFAULT_DIR", default_dir)

    manager = tr.TemplateManager()
    assert [t["name"] for t in manager.templates] == ["alpha", "Beta", "Zeta"]

    new_idx = manager.add("Charlie", "desc", "ffmpeg", category="Basic")
    names = [t["name"] for t in manager.templates]
    assert names == ["alpha", "Beta", "Charlie", "Zeta"]
    assert manager.templates[new_idx]["name"] == "Charlie"
