#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
template_repository.py — FFmpeg sablon-kezelő (logika, GUI-mentes)
===================================================================
Sablonok kategóriánként (alkönyvtáranként) tárolva.

Könyvtárszerkezet:
    ~/Documents/FFBuilder/Templates/
        Videó/
            basic_mp4.json
            ...
        Audió/
            mp3.json
            ...
        DAW/
            daw.json
        Általános/        ← régebbi lapos sablonok migrációs célhelye

Publikus API:
    mgr = TemplateManager()
    mgr.templates                           → list[dict]  (lapos, globális)
    mgr.categories()                        → list[str]
    mgr.templates_in_category(cat)          → list[tuple[int, dict]]
    mgr.add(name, desc, cmd, ..., category) → int  (globális index)
    mgr.update(idx, name, desc, cmd)        → None
    mgr.delete(indices)                     → None
    mgr.move(from_idx, to_idx)              → None
    mgr.add_category(name)                  → bool
    mgr.rename_category(old, new)           → bool
    mgr.delete_category(name)               → bool
    mgr.move_to_category(idx, cat)          → None
    mgr.export_xml(indices, filepath)       → None
    mgr.suggested_export_name(indices)      → str
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

# ---------------------------------------------------------------------------
# Útvonalak
# ---------------------------------------------------------------------------

_USER_DIR    = Path.home() / "Documents" / "FFBuilder" / "Templates"
_DEFAULT_DIR = Path(__file__).parent / "default_templates"
_GENERAL_CAT = "Általános"

# ---------------------------------------------------------------------------
# Belső segédfüggvények
# ---------------------------------------------------------------------------

def _sanitize(name: str) -> str:
    """Fájlnév-biztos szöveg a sablon nevéből (max 40 kar)."""
    s = name.lower()
    s = re.sub(r"[^\w]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s[:40] or "template"


def _sanitize_dir(name: str) -> str:
    """Könyvtárnév-biztos szöveg (macOS + Windows kompatibilis)."""
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()
    return s or "Kategória"


def _file_sha256(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _template_content_hash(path: Path) -> str:
    """Hash template content ignoring the runtime-managed ``order`` field."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            normalized = {
                str(k): v
                for k, v in data.items()
                if str(k) != "order" and not str(k).startswith("_")
            }
            raw = json.dumps(
                normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            return hashlib.sha256(raw.encode("utf-8")).hexdigest()
    except Exception:
        pass
    return _file_sha256(path)


def _next_filepath(directory: Path, name: str, exclude: Path | None = None) -> Path:
    """Ütközésmentes fájlnév számozott suffix-szel."""
    base = _sanitize(name)
    candidate = directory / f"{base}.json"
    i = 2
    while candidate.exists() and candidate != exclude:
        candidate = directory / f"{base}_{i}.json"
        i += 1
    return candidate


# ---------------------------------------------------------------------------
# TemplateManager
# ---------------------------------------------------------------------------

class TemplateManager:
    """
    Sablonok kezelése kategóriánként (alkönyvtáranként).

    Minden template dict tartalmaz egy belső `_category` mezőt (nem kerül
    a JSON fájlba), amely az alkönyvtár nevével egyezik meg.
    """

    def __init__(self):
        _USER_DIR.mkdir(parents=True, exist_ok=True)
        self._user_dir    = _USER_DIR
        self._default_dir = _DEFAULT_DIR
        self._files:     list[Path] = []
        self._templates: list[dict] = []
        self._categories_cache: list[str] | None = None
        self._load()

    # ------------------------------------------------------------------ properties

    @property
    def templates(self) -> list[dict]:
        """Lapos lista az összes sablonról (globális indexelés)."""
        return list(self._templates)

    # ------------------------------------------------------------------ category API

    def _invalidate_categories_cache(self) -> None:
        self._categories_cache = None

    def _sort_alphabetically(self) -> None:
        """Sort templates by category, then by display name (case-insensitive)."""
        pairs = sorted(
            zip(self._files, self._templates),
            key=lambda pair: (
                str(pair[1].get("_category", "")).casefold(),
                str(pair[1].get("name", "")).casefold(),
            ),
        )
        self._files = [pair[0] for pair in pairs]
        self._templates = [pair[1] for pair in pairs]

    def categories(self) -> list[str]:
        """Kategórianevek ábécé sorrendben (csak amelyekben van sablon, + üres mappák)."""
        if self._categories_cache is not None:
            return list(self._categories_cache)
        seen: set[str] = set()
        for t in self._templates:
            seen.add(t.get("_category", _GENERAL_CAT))
        try:
            for d in self._user_dir.iterdir():
                if d.is_dir():
                    seen.add(d.name)
        except OSError:
            pass
        self._categories_cache = sorted(seen)
        return list(self._categories_cache)

    def templates_in_category(self, category: str) -> list[tuple[int, dict]]:
        """Adott kategória sablonjai: [(globális_index, template_dict), ...]."""
        return [
            (i, t) for i, t in enumerate(self._templates)
            if t.get("_category", _GENERAL_CAT) == category
        ]

    def add_category(self, name: str) -> bool:
        """Új üres kategória (alkönyvtár) létrehozása. True ha sikeres."""
        cat_dir = self._user_dir / _sanitize_dir(name)
        if cat_dir.exists():
            return False
        try:
            cat_dir.mkdir(parents=True, exist_ok=True)
            self._invalidate_categories_cache()
            return True
        except Exception:
            return False

    def rename_category(self, old_name: str, new_name: str) -> bool:
        """Kategória átnevezése. True ha sikeres."""
        old_dir = self._user_dir / _sanitize_dir(old_name)
        new_dir = self._user_dir / _sanitize_dir(new_name)
        if not old_dir.exists() or new_dir.exists():
            return False
        try:
            old_dir.rename(new_dir)
        except Exception:
            return False
        # Memória frissítése
        for t in self._templates:
            if t.get("_category") == old_name:
                t["_category"] = new_name
        for i, f in enumerate(self._files):
            if f.parent == old_dir:
                self._files[i] = new_dir / f.name
        self._invalidate_categories_cache()
        return True

    def delete_category(self, name: str) -> bool:
        """Üres kategória törlése. True ha sikeres."""
        cat_dir = self._user_dir / _sanitize_dir(name)
        if not cat_dir.exists():
            return False
        if list(cat_dir.glob("*.json")):
            return False  # nem üres
        try:
            cat_dir.rmdir()
            self._invalidate_categories_cache()
            return True
        except Exception:
            return False

    def copy_to_category(self, idx: int, new_category: str) -> int:
        """Sablon másolása más kategóriába. Visszaadja az új globális indexet."""
        src = self._templates[idx]
        return self.add(
            src["name"],
            src.get("desc", ""),
            src.get("cmd", ""),
            src.get("output_suffix", ""),
            src.get("output_extension", ""),
            category=new_category,
        )

    def move_to_category(self, idx: int, new_category: str) -> None:
        """Sablon áthelyezése más kategóriába (fájl mozgatás + memória frissítés)."""
        new_cat_dir = self._user_dir / _sanitize_dir(new_category)
        new_cat_dir.mkdir(exist_ok=True)
        old_path = self._files[idx]
        new_path = _next_filepath(new_cat_dir, self._templates[idx]["name"])
        try:
            old_path.rename(new_path)
        except Exception:
            return
        self._files[idx] = new_path
        self._templates[idx]["_category"] = new_category
        self._invalidate_categories_cache()

    # ------------------------------------------------------------------ CRUD

    def add(
        self,
        name: str,
        desc: str,
        cmd: str,
        output_suffix: str = "",
        output_extension: str = "",
        category: str = _GENERAL_CAT,
    ) -> int:
        """Új sablon hozzáadása. Visszaadja a globális indexet."""
        cat_dir = self._user_dir / _sanitize_dir(category)
        cat_dir.mkdir(exist_ok=True)
        path = _next_filepath(cat_dir, name)
        data = {
            "name": name,
            "desc": desc,
            "cmd": cmd,
            "output_suffix": output_suffix,
            "output_extension": output_extension,
            "order": len(self._templates),
        }
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        data["_category"] = category
        self._files.append(path)
        self._templates.append(data)
        self._invalidate_categories_cache()
        self._sort_alphabetically()
        return self._files.index(path)

    def update(
        self,
        idx: int,
        name: str,
        desc: str,
        cmd: str,
        output_suffix: str = "",
        output_extension: str = "",
    ) -> int:
        """Sablon módosítása; visszaadja a sablon új globális indexét."""
        current_order = int(self._templates[idx].get("order", idx))
        cat = self._templates[idx].get("_category", _GENERAL_CAT)
        file_path = self._files[idx]
        data = {
            "name": name,
            "desc": desc,
            "cmd": cmd,
            "output_suffix": output_suffix,
            "output_extension": output_extension,
            "order": current_order,
        }
        file_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        data["_category"] = cat
        self._templates[idx] = data
        self._sort_alphabetically()
        return self._files.index(file_path)

    def delete(self, indices: list[int]) -> None:
        """Sablonok törlése (fájl törlés + lista frissítés)."""
        for i in sorted(indices, reverse=True):
            try:
                self._files[i].unlink(missing_ok=True)
            except Exception:
                pass
            del self._files[i]
            del self._templates[i]
        self._invalidate_categories_cache()
        self._persist_order()

    def move(self, from_idx: int, to_idx: int) -> None:
        """Sablon átrendezése (drag-and-drop)."""
        if from_idx == to_idx:
            return
        if not (0 <= from_idx < len(self._templates) and 0 <= to_idx < len(self._templates)):
            return
        file_item = self._files.pop(from_idx)
        tmpl_item = self._templates.pop(from_idx)
        self._files.insert(to_idx, file_item)
        self._templates.insert(to_idx, tmpl_item)
        self._persist_order()

    # ------------------------------------------------------------------ export

    def export_xml(self, indices: list[int], filepath: str) -> None:
        """Kijelölt sablonok exportálása XML fájlba."""
        root_el = ET.Element("ffmpeg_templates")
        for el in indices:
            t = self._templates[el]
            te = ET.SubElement(root_el, "template")
            ET.SubElement(te, "name").text = t["name"]
            ET.SubElement(te, "desc").text = t["desc"]
            ET.SubElement(te, "cmd").text  = t["cmd"]
            if t.get("output_suffix"):
                ET.SubElement(te, "output_suffix").text = t["output_suffix"]
            if t.get("output_extension"):
                ET.SubElement(te, "output_extension").text = t["output_extension"]
        tree = ET.ElementTree(root_el)
        ET.indent(tree, space="  ")
        tree.write(filepath, encoding="utf-8", xml_declaration=True)

    def import_xml(self, filepath: str, category: str = _GENERAL_CAT) -> list[str]:
        """Import templates from an FFBuilder XML export.

        Returns the list of imported template names. Raises ValueError when the
        file cannot be parsed or contains no valid templates.
        """
        try:
            root = ET.parse(filepath).getroot()
        except Exception as exc:
            raise ValueError(str(exc)) from exc

        nodes = root.findall(".//template")
        if root.tag == "template":
            nodes = [root]

        def _text(node: ET.Element, tag: str) -> str:
            child = node.find(tag)
            return str(child.text or "").strip() if child is not None else ""

        imported: list[str] = []
        target_category = str(category or _GENERAL_CAT).strip() or _GENERAL_CAT
        for node in nodes:
            name = _text(node, "name")
            cmd = _text(node, "cmd")
            if not name or not cmd:
                continue
            self.add(
                name,
                _text(node, "desc"),
                cmd,
                _text(node, "output_suffix"),
                _text(node, "output_extension"),
                category=target_category,
            )
            imported.append(name)
        if not imported:
            raise ValueError("No valid templates found in the XML file.")
        self._invalidate_categories_cache()
        return imported

    def suggested_export_name(self, indices: list[int]) -> str:
        """Javasolt fájlnév az exporthoz (kiterjesztés nélkül)."""
        if len(indices) == 1:
            return _sanitize(self._templates[indices[0]]["name"])
        return "ffmpeg_templates"

    # ------------------------------------------------------------------ load / seed / migrate

    def _load(self) -> None:
        # 1. Migráció: régi lapos .json fájlok → Általános/
        flat_files = [f for f in self._user_dir.iterdir()
                      if f.is_file() and f.suffix == ".json"]
        if flat_files:
            gen_dir = self._user_dir / _sanitize_dir(_GENERAL_CAT)
            gen_dir.mkdir(exist_ok=True)
            for f in flat_files:
                dest = gen_dir / f.name
                if dest.exists():
                    dest = _next_filepath(gen_dir, f.stem)
                try:
                    f.rename(dest)
                except Exception:
                    pass

        # 2. Alapértelmezett sablonok szinkronizálása (új alapértelmezett
        #    fájlok másolása meglévő telepítésekbe is, törölt sablonok
        #    visszahozása nélkül).
        self._sync_default_templates()
        all_json = list(self._user_dir.rglob("*.json"))

        # 3. Betöltés alkönyvtárakból
        entries: list[tuple[Path, dict, str, int, int, dict]] = []
        for idx, f in enumerate(sorted(all_json)):
            try:
                rel_parts = f.relative_to(self._user_dir).parts
            except ValueError:
                continue
            if len(rel_parts) < 2:
                continue  # root szintű fájl (nem kellene előfordulni a migráció után)
            category = rel_parts[0]  # alkönyvtár neve = kategória neve

            try:
                raw_data = json.loads(f.read_text(encoding="utf-8"))
                if not (isinstance(raw_data, dict) and "name" in raw_data):
                    continue
                raw_order = raw_data.get("order")
                if isinstance(raw_order, int):
                    order = raw_order
                elif isinstance(raw_order, str) and raw_order.isdigit():
                    order = int(raw_order)
                else:
                    order = 100_000 + idx
                normalized = {
                    "name":             raw_data["name"],
                    "desc":             raw_data.get("desc", ""),
                    "cmd":              raw_data.get("cmd", ""),
                    "output_suffix":    raw_data.get("output_suffix", ""),
                    "output_extension": raw_data.get("output_extension", ""),
                    "order":            order,
                    "_category":        category,
                }
                entries.append((f, normalized, category, order, idx, raw_data))
            except Exception:
                pass

        # Rendezés: kategória ábécé sorrendben, azon belül név szerint (ABC)
        entries.sort(
            key=lambda e: (
                str(e[2]).casefold(),
                str(e[1].get("name", "")).casefold(),
                e[4],
            )
        )

        self._files = []
        self._templates = []
        for new_order, (f, data, _cat, _order, _idx, raw_data) in enumerate(entries):
            data["order"] = new_order
            to_save = {k: v for k, v in data.items() if not k.startswith("_")}
            # Avoid rewriting every template file on each startup when the
            # normalized content is already identical.
            if raw_data != to_save:
                try:
                    f.write_text(json.dumps(to_save, ensure_ascii=False, indent=2), encoding="utf-8")
                except Exception:
                    pass
            self._files.append(f)
            self._templates.append(data)
        self._invalidate_categories_cache()

    def _persist_order(self) -> None:
        """Az aktuális listasorrend alapján frissíti az order mezőket."""
        for idx, f in enumerate(self._files):
            t = self._templates[idx]
            if t.get("order") == idx:
                continue
            t["order"] = idx
            to_save = {k: v for k, v in t.items() if not k.startswith("_")}
            try:
                f.write_text(json.dumps(to_save, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass

    def _sync_default_templates(self) -> None:
        """Sync built-in default templates into the user's template folder.

        A hash marker tracks seeded default files:
        - new default files are copied;
        - an unmodified built-in preset is updated when its default changes;
        - user-modified or deleted presets are never overwritten/resurrected.
        """
        if not self._default_dir.exists():
            return
        marker = self._user_dir / ".seeded_default_templates"
        marker_data = None
        have_marker = marker.exists()
        legacy_seeded: set[str] = set()
        marker_changed = False
        if have_marker:
            try:
                marker_data = json.loads(marker.read_text(encoding="utf-8"))
            except Exception:
                marker_data = None
        if isinstance(marker_data, list):
            # Old format: plain list of seeded relative paths. Migrate once,
            # updating existing built-in presets to the current defaults.
            legacy_seeded = {str(item) for item in marker_data}
        hashes: dict[str, str] = {}
        if isinstance(marker_data, dict):
            hashes = {str(k): str(v) for k, v in marker_data.items()}

        default_files: dict[str, Path] = {}
        for src in sorted(self._default_dir.rglob("*.json")):
            try:
                rel = src.relative_to(self._default_dir).as_posix()
            except ValueError:
                continue
            default_files[rel] = src

        changed = False
        for rel, src in default_files.items():
            dst = self._user_dir / src.relative_to(self._default_dir)
            default_hash = _template_content_hash(src)
            try:
                if rel in hashes:
                    stored = hashes[rel]
                    if stored in ("__user__", "__deleted__"):
                        continue
                    if not dst.exists():
                        continue
                    current_hash = _template_content_hash(dst)
                    if current_hash == stored and current_hash != default_hash:
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src, dst)
                        hashes[rel] = default_hash
                        changed = True
                        marker_changed = True
                    elif current_hash != stored:
                        # The user edited this preset: keep it forever.
                        hashes[rel] = "__user__"
                        marker_changed = True
                    continue

                if rel in legacy_seeded:
                    if not dst.exists():
                        hashes[rel] = "__deleted__"
                        marker_changed = True
                        continue
                    current_hash = _template_content_hash(dst)
                    if current_hash != default_hash:
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src, dst)
                        changed = True
                    hashes[rel] = default_hash
                    marker_changed = True
                    continue

                # Brand new default file for this installation.
                if dst.exists():
                    if _template_content_hash(dst) == default_hash:
                        hashes[rel] = default_hash
                    else:
                        hashes[rel] = "__user__"
                    marker_changed = True
                else:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    hashes[rel] = default_hash
                    changed = True
                    marker_changed = True
            except Exception:
                pass

        # On legacy migration, remove built-in defaults that no longer ship
        # (e.g. a renamed/removed preset) instead of leaving stale entries.
        if legacy_seeded:
            for rel in sorted(legacy_seeded - set(default_files)):
                if rel in ("__user__", "__deleted__"):
                    continue
                target = self._user_dir / rel
                try:
                    if target.is_file():
                        target.unlink()
                except OSError:
                    pass
                marker_changed = True

        if changed or marker_changed or not have_marker:
            try:
                marker.write_text(
                    json.dumps(hashes, ensure_ascii=False, indent=2, sort_keys=True),
                    encoding="utf-8",
                )
            except Exception:
                pass

    def _seed_from_defaults(self) -> None:
        """Backward-compatible alias for the default-template sync."""
        self._sync_default_templates()

    def _seed_new_default_categories(self) -> None:
        """Backward-compatible alias for the default-template sync."""
        self._sync_default_templates()
