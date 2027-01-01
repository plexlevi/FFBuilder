"""Template/category UI and data-flow behavior extracted from MainWindow."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMenu, QMessageBox

from app.domain.ffmpeg_params import CONTAINER_FORMATS
from app.shared import settings as settings_manager
from app.shared.i18n import trs


class TemplateCategoryMixin:
    def _populate_output_formats(self) -> None:
        self.output_format_combo.clear()
        for ext, desc in CONTAINER_FORMATS:
            self.output_format_combo.addItem(ext, desc)
        self.output_format_combo.setCurrentText("mp4")
        self._on_output_format_changed()

    def _current_category(self) -> str | None:
        """Az aktuálisan kiválasztott kategória neve, vagy None."""
        row = self.categories_list.currentRow()
        cats = self._template_manager.categories()
        if 0 <= row < len(cats):
            return cats[row]
        return None

    def _load_templates(self) -> None:
        cats = self._template_manager.categories()

        self.categories_list.blockSignals(True)
        self.categories_list.clear()
        for cat in cats:
            self.categories_list.addItem(cat)
        self.categories_list.blockSignals(False)

        if not cats:
            self.templates_list.clear()
            self._current_template_idx = None
            self._update_template_description("Válassz egy sablont.")
            self._populate_preset_menu()
            return

        settings = settings_manager.get_settings()
        last_name = ""
        if settings.get("auto_apply_last_preset", True):
            last_name = (settings.get("last_used_preset_name", "") or "").strip()

        target_cat_row = 0
        target_tmpl_row = 0
        last_matched = False
        if last_name:
            for g_idx, t in enumerate(self._template_manager.templates):
                if t.get("name") == last_name:
                    found_cat = t.get("_category", "Általános")
                    if found_cat in cats:
                        target_cat_row = cats.index(found_cat)
                        for local_row, (gi, _) in enumerate(
                            self._template_manager.templates_in_category(found_cat)
                        ):
                            if gi == g_idx:
                                target_tmpl_row = local_row
                                last_matched = True
                                break
                    break

        self.categories_list.setCurrentRow(target_cat_row)
        if self.templates_list.count() > target_tmpl_row:
            self.templates_list.setCurrentRow(target_tmpl_row)
        elif self.templates_list.count() > 0:
            self.templates_list.setCurrentRow(0)
        # Only auto-apply when the remembered preset actually exists; on a
        # fresh install keep no active preset so the default command builder
        # (with the real input/output paths) is used instead of a random one.
        if settings.get("auto_apply_last_preset", True) and last_matched:
            self._apply_template()
        self._populate_preset_menu()

    def _reload_templates(self, select_cat: str | None = None, select_tmpl_row: int | None = None) -> None:
        """Lista újratöltése szerkesztés / törlés / áthelyezés után."""
        cats = self._template_manager.categories()
        prev_cat = select_cat or self._current_category()

        self.categories_list.blockSignals(True)
        self.categories_list.clear()
        for cat in cats:
            self.categories_list.addItem(cat)
        self.categories_list.blockSignals(False)

        if not cats:
            self.templates_list.clear()
            self._current_template_idx = None
            self._update_template_description("Válassz egy sablont.")
            self._populate_preset_menu()
            return

        cat_row = 0
        if prev_cat and prev_cat in cats:
            cat_row = cats.index(prev_cat)
        self.categories_list.setCurrentRow(cat_row)

        if select_tmpl_row is not None and select_tmpl_row < self.templates_list.count():
            self.templates_list.setCurrentRow(select_tmpl_row)

        self._populate_preset_menu()

    def _on_category_selected(self, row: int) -> None:
        cats = self._template_manager.categories()
        if row < 0 or row >= len(cats):
            self.templates_list.blockSignals(True)
            self.templates_list.clear()
            self.templates_list.blockSignals(False)
            self._current_template_idx = None
            self._update_template_description("Válassz egy sablont.")
            return
        cat = cats[row]
        cat_templates = self._template_manager.templates_in_category(cat)
        self.templates_list.blockSignals(True)
        self.templates_list.clear()
        for _, t in cat_templates:
            self.templates_list.addItem(t["name"])
        self.templates_list.blockSignals(False)
        if self.templates_list.count() > 0:
            self.templates_list.setCurrentRow(0)
        else:
            self._current_template_idx = None
            self._update_template_description("Válassz egy sablont.")

    def _on_template_selected(self, local_row: int) -> None:
        cat = self._current_category()
        if local_row < 0 or cat is None:
            self._current_template_idx = None
            self._update_template_description("Válassz egy sablont.")
            return
        cat_templates = self._template_manager.templates_in_category(cat)
        if local_row >= len(cat_templates):
            return
        global_idx, template = cat_templates[local_row]
        self._current_template_idx = global_idx
        self._update_template_description(
            template.get("desc", ""), template.get("cmd", "")
        )

    def _update_template_description(self, text: str, command: str = "") -> None:
        self.template_desc_label.setText(text)
        self._update_template_command(command)

    def _update_template_command(self, command: str) -> None:
        preview = getattr(self, "template_command_preview", None)
        if preview is None:
            return
        preview.setPlainText(str(command or ""))

    def _fill_preset_menu(self, menu) -> None:
        if menu is None:
            return
        menu.clear()
        for category in self._template_manager.categories():
            cat_templates = self._template_manager.templates_in_category(category)
            if not cat_templates:
                continue
            submenu = menu.addMenu(category)
            for global_idx, template in cat_templates:
                action = submenu.addAction(str(template.get("name", "")))
                action.setData(global_idx)

        if not menu.actions():
            empty = menu.addAction(trs("No templates"))
            empty.setEnabled(False)

    def _populate_preset_menu(self) -> None:
        self._fill_preset_menu(getattr(self, "preset_menu", None))
        easy_page = getattr(self, "easy_page", None)
        if easy_page is not None:
            self._fill_preset_menu(getattr(easy_page, "preset_menu", None))
        self._update_preset_button_text()

    def _update_preset_button_text(self) -> None:
        active = self._active_preset
        name = str(active.get("name", "")) if active else trs("Preset")
        tooltip = name if active else trs("Choose a preset")
        for button in (
            getattr(self, "preset_button", None),
            getattr(getattr(self, "easy_page", None), "preset_button", None),
        ):
            if button is None:
                continue
            elided = button.fontMetrics().elidedText(
                name, Qt.TextElideMode.ElideMiddle, 280
            )
            button.setText(elided)
            button.setToolTip(tooltip)

    def _recalculate_easy_bitrate_for_selected(self, preset) -> None:
        """Recompute the quality-derived bitrate using the selected video."""
        if not (
            getattr(preset, "supports_quality", False)
            and getattr(preset, "supports_bitrate", False)
            and self._easy_is_derived_bitrate()
        ):
            return
        from app.gui_qt.easy import estimate_quality_bitrate_kbps, resolution_height

        info = self.current_file_info or {}
        _w, source_h = self._parse_resolution(info.get("resolution", ""))
        if source_h <= 0:
            source_h = int(self._easy_effective_height() or 0)
        res_h = resolution_height(self.easy_page.current_resolution())
        if res_h > 0 and source_h > 0:
            effective_h = min(source_h, res_h)
        else:
            effective_h = res_h or source_h or 1080
        fps_opt = str(self.easy_page.current_fps() or "original")
        fps = 0.0
        if fps_opt != "original":
            try:
                fps = float(fps_opt)
            except (TypeError, ValueError):
                fps = 0.0
        if fps <= 0:
            raw_fps = str(info.get("fps", "") or "").strip()
            fps = self._parse_fps(raw_fps) if raw_fps else self._easy_reference_fps()
        kbps = estimate_quality_bitrate_kbps(
            preset,
            self.easy_page.current_quality(),
            float(effective_h),
            fps,
        )
        if kbps > 0:
            self.easy_page.set_bitrate_kbps(kbps)
            self._easy_bitrate_derived = True
            settings_manager.save_settings({"easy_video_bitrate": str(kbps)})

    def _recalculate_preset_for_current_video(self) -> None:
        """Re-evaluate the active preset/command values for the selected video."""
        from app.domain import cmd_macros

        current_path = str(
            (getattr(self, "current_file_info", None) or {}).get("path", "") or ""
        )
        if not current_path:
            self._set_status(trs("Select a video first."), 2500)
            return

        # Force a fresh {bitrate} probe even if an older value is cached.
        cmd_macros.invalidate_bitrate_cache(current_path)

        active = getattr(self, "_active_preset", None) or {}
        easy_preset_id = str(active.get("_easy_preset_id", "") or "")
        if easy_preset_id:
            from app.gui_qt.easy import preset_by_id

            preset = preset_by_id(easy_preset_id)
            self._command_manual = False
            self._recalculate_easy_bitrate_for_selected(preset)
            self._easy_apply_preset(preset)
            if getattr(self, "_ui_mode", "normal") == "easy" and hasattr(self, "_sync_easy_state"):
                self._sync_easy_state()
            self._set_status(
                trs("Preset values recalculated for the selected video."), 2500
            )
            return

        if getattr(self, "_ui_mode", "normal") == "easy":
            if getattr(self, "_easy_custom_template", None) is not None:
                self._command_manual = False
                self._refresh_easy_custom_template()
                if hasattr(self, "_sync_easy_state"):
                    self._sync_easy_state()
                self._set_status(
                    trs("Preset values recalculated for the selected video."), 2500
                )
                return
            from app.gui_qt.easy import preset_by_id

            preset = preset_by_id(self.easy_page.current_preset_id())
            self._command_manual = False
            self._recalculate_easy_bitrate_for_selected(preset)
            self._easy_apply_preset(preset)
            if hasattr(self, "_sync_easy_state"):
                self._sync_easy_state()
            self._set_status(
                trs("Preset values recalculated for the selected video."), 2500
            )
            return

        # Normal mode: re-apply the selected preset (fresh template expansion)
        # or resolve placeholders in the current manual/default command.
        template = self._active_template()
        if template is not None:
            self._command_manual = False
            idx = getattr(self, "_current_template_idx", None)
            templates = getattr(self._template_manager, "templates", [])
            if idx is not None and 0 <= int(idx) < len(templates):
                self._current_template_idx = int(idx)
                self._apply_template()
            else:
                if getattr(self, "current_file_info", None):
                    from app.gui_qt.main_window_parts import (
                        set_line_edit_text_at_start,
                        template_output_suffix,
                    )

                    set_line_edit_text_at_start(
                        self.output_path_line,
                        self._compute_output_path(
                            current_path, template_output_suffix(template)
                        ),
                    )
                self._refresh_command()
                self._update_command_mode_visual()
                self._update_preset_button_text()
        elif getattr(self, "_command_manual", False):
            command = self.command_preview.toPlainText().strip()
            if command:
                output_path = self.output_path_line.text().strip()
                fallback_fmt = (
                    str(self.output_format_combo.currentText()).strip() or "mp4"
                )
                resolved = cmd_macros.expand_all(
                    command,
                    input_path=current_path,
                    output_path=output_path,
                    fallback_fmt=fallback_fmt,
                    ffprobe_bin=self._ffprobe_bin or "",
                    ffmpeg_bin=self._ffmpeg_bin or "",
                )
                self._set_command_text(cmd_macros.ensure_overwrite_flag(resolved))
                self._command_input_snapshot = current_path
                self._command_output_snapshot = output_path
                self._update_command_mode_visual()
        else:
            self._refresh_command()

        self._set_status(
            trs("Preset values recalculated for the selected video."), 2500
        )

    def _on_preset_menu_triggered(self, action) -> None:
        global_idx = action.data()
        if global_idx is None:
            return
        try:
            global_idx = int(global_idx)
        except (TypeError, ValueError):
            return
        self._current_template_idx = global_idx
        self._sync_template_list_to_index(global_idx)
        self._apply_template()

    def _sync_template_list_to_index(self, global_idx: int) -> None:
        templates = self._template_manager.templates
        if not (0 <= global_idx < len(templates)):
            return
        category = templates[global_idx].get("_category", "Általános")
        cats = self._template_manager.categories()
        if category not in cats:
            return
        cat_row = cats.index(category)
        if self.categories_list.currentRow() != cat_row:
            self.categories_list.setCurrentRow(cat_row)
        cat_templates = self._template_manager.templates_in_category(category)
        local_row = next(
            (row for row, (idx, _) in enumerate(cat_templates) if idx == global_idx),
            -1,
        )
        if local_row >= 0 and self.templates_list.currentRow() != local_row:
            self.templates_list.setCurrentRow(local_row)

    def _on_template_double_clicked(self, item) -> None:
        """Dupla klikk: a kijelölt preset betöltése a parancsmezőbe."""
        row = self.templates_list.row(item)
        if row < 0:
            return
        self._on_template_selected(row)
        self._apply_template()

    def _new_template(self) -> None:
        from app.gui_qt.dialogs.template_editor_dialog import TemplateEditorDialog

        cat = self._current_category() or "Általános"
        dlg = TemplateEditorDialog(parent=self)
        if not dlg.exec():
            return
        data = dlg.values()
        idx = self._template_manager.add(
            data["name"], data["desc"], data["cmd"],
            data.get("output_suffix", ""), data.get("output_extension", ""),
            category=cat,
        )
        cat_templates = self._template_manager.templates_in_category(cat)
        local_row = next((r for r, (gi, _) in enumerate(cat_templates) if gi == idx), 0)
        self._reload_templates(select_cat=cat, select_tmpl_row=local_row)

    def _on_template_rows_moved(self, _parent, start: int, end: int, _dest_parent, dest_row: int) -> None:
        if self._applying_template_move:
            return
        if start != end:
            return
        if dest_row == start or dest_row == start + 1:
            return

        cat = self._current_category()
        if cat is None:
            return
        cat_templates = self._template_manager.templates_in_category(cat)
        if start >= len(cat_templates):
            return

        global_from = cat_templates[start][0]
        to_local = dest_row if dest_row < start else dest_row - 1
        if to_local < 0 or to_local >= len(cat_templates):
            return
        global_to = cat_templates[to_local][0]

        self._template_manager.move(global_from, global_to)
        self._applying_template_move = True
        try:
            self._reload_templates(select_cat=cat, select_tmpl_row=to_local)
        finally:
            self._applying_template_move = False

    def _show_template_context_menu(self, pos) -> None:
        row = self.templates_list.indexAt(pos).row()
        if row >= 0 and not self.templates_list.item(row).isSelected():
            self.templates_list.clearSelection()
            self.templates_list.setCurrentRow(row)
            self.templates_list.item(row).setSelected(True)

        menu = QMenu(self.templates_list)
        selected_rows = sorted({idx.row() for idx in self.templates_list.selectedIndexes()})

        add_action = menu.addAction(trs("New template"))
        menu.addSeparator()

        edit_action = menu.addAction(trs("Edit"))
        edit_action.setEnabled(len(selected_rows) == 1)

        duplicate_action = menu.addAction(trs("Duplicate"))
        duplicate_action.setEnabled(len(selected_rows) == 1)

        move_menu = menu.addMenu(trs("Move to folder..."))
        cats = self._template_manager.categories()
        current_cat = self._current_category()
        move_actions: dict = {}
        for cat in cats:
            if cat != current_cat:
                a = move_menu.addAction(cat)
                move_actions[a] = cat
        move_menu.setEnabled(bool(move_actions) and len(selected_rows) == 1)

        export_action = menu.addAction(trs("Export"))
        menu.addSeparator()
        delete_action = menu.addAction(trs("Delete"))
        action = menu.exec(self.templates_list.mapToGlobal(pos))
        if action == edit_action:
            self._edit_template()
        elif action == duplicate_action:
            self._duplicate_template()
        elif action == delete_action:
            self._delete_template()
        elif action == export_action:
            self._export_template()
        elif action == add_action:
            self._new_template()
        elif action in move_actions:
            self._move_template_to_category(move_actions[action])

    def _duplicate_template(self) -> None:
        selected_rows = sorted({idx.row() for idx in self.templates_list.selectedIndexes()})
        if len(selected_rows) != 1:
            return

        local_row = selected_rows[0]
        cat = self._current_category()
        if cat is None:
            return

        cat_templates = self._template_manager.templates_in_category(cat)
        if local_row >= len(cat_templates):
            return

        _global_idx, current = cat_templates[local_row]
        base_name = str(current.get("name", "")).strip() or trs("New template")
        copy_name = f"{base_name} ({trs('copy')})"

        new_idx = self._template_manager.add(
            copy_name,
            str(current.get("desc", "")),
            str(current.get("cmd", "")),
            str(current.get("output_suffix", "")),
            str(current.get("output_extension", "")),
            category=cat,
        )

        cat_templates = self._template_manager.templates_in_category(cat)
        new_local_row = next((r for r, (gi, _) in enumerate(cat_templates) if gi == new_idx), local_row)
        self._reload_templates(select_cat=cat, select_tmpl_row=new_local_row)
        self._set_status(trs("Template duplicated: {var}").replace("{var}", copy_name, 1), 2500)

    def _edit_template(self) -> None:
        selected_rows = sorted({idx.row() for idx in self.templates_list.selectedIndexes()})
        if len(selected_rows) != 1:
            return
        local_row = selected_rows[0]
        cat = self._current_category()
        if cat is None:
            return
        cat_templates = self._template_manager.templates_in_category(cat)
        if local_row >= len(cat_templates):
            return
        global_idx, current = cat_templates[local_row]
        was_active = self._active_preset is current
        from app.gui_qt.dialogs.template_editor_dialog import TemplateEditorDialog

        dlg = TemplateEditorDialog(template=current, parent=self)
        if not dlg.exec():
            return
        data = dlg.values()
        new_idx = self._template_manager.update(
            global_idx, data["name"], data["desc"], data["cmd"],
            data.get("output_suffix", ""), data.get("output_extension", ""),
        )
        if was_active and new_idx < len(self._template_manager.templates):
            self._active_preset = self._template_manager.templates[new_idx]
            if getattr(self, "_easy_custom_template", None) is current:
                self._easy_custom_template = self._active_preset
        cat_templates = self._template_manager.templates_in_category(cat)
        new_local_row = next(
            (r for r, (gi, _) in enumerate(cat_templates) if gi == new_idx),
            local_row,
        )
        self._reload_templates(select_cat=cat, select_tmpl_row=new_local_row)
        if was_active and not self._command_manual:
            if getattr(self, "_easy_custom_template", None) is not None:
                self._refresh_easy_custom_template()
            else:
                self._apply_template()

    def _delete_template(self) -> None:
        selected_rows = sorted({idx.row() for idx in self.templates_list.selectedIndexes()})
        if not selected_rows:
            return
        cat = self._current_category()
        if cat is None:
            return
        cat_templates = self._template_manager.templates_in_category(cat)
        global_indices = [cat_templates[r][0] for r in selected_rows if r < len(cat_templates)]
        if not global_indices:
            return
        names = [self._template_manager.templates[gi].get("name", "") for gi in global_indices]
        if len(names) == 1:
            prompt = trs("Are you sure you want to delete this template?\n\n{var}").replace("{var}", names[0], 1)
        else:
            prompt = trs("Are you sure you want to delete {var} selected templates?").replace("{var}", str(len(names)), 1)
        ok = QMessageBox.question(self, trs("Delete"), prompt)
        if ok != QMessageBox.Yes:
            return
        active_deleted = any(
            self._template_manager.templates[gi] is self._active_preset
            for gi in global_indices
            if 0 <= gi < len(self._template_manager.templates)
        )
        custom_deleted = getattr(self, "_easy_custom_template", None) is not None and any(
            self._template_manager.templates[gi] is self._easy_custom_template
            for gi in global_indices
            if 0 <= gi < len(self._template_manager.templates)
        )
        self._template_manager.delete(global_indices)
        if custom_deleted:
            self._easy_custom_template = None
            self._easy_custom_template_idx = None
        if active_deleted:
            self._active_preset = None
            self._command_manual = True
            self._update_preset_button_text()
            self._update_command_mode_visual()
            if custom_deleted and getattr(self, "_ui_mode", "normal") == "easy":
                from app.gui_qt.easy.easy_presets import preset_by_id

                self._easy_apply_preset(
                    preset_by_id(self.easy_page.current_preset_id())
                )
        last_used = (settings_manager.get_settings().get("last_used_preset_name", "") or "").strip()
        if last_used and last_used in names:
            settings_manager.save_settings({"last_used_preset_name": ""})
        self._reload_templates(select_cat=cat)

    def _export_template(self) -> None:
        selected_rows = sorted({idx.row() for idx in self.templates_list.selectedIndexes()})
        if not selected_rows:
            return
        cat = self._current_category()
        if cat is None:
            return
        cat_templates = self._template_manager.templates_in_category(cat)
        global_indices = [cat_templates[r][0] for r in selected_rows if r < len(cat_templates)]
        if not global_indices:
            return
        initial = self._template_manager.suggested_export_name(global_indices) + ".xml"
        path, _ = QFileDialog.getSaveFileName(self, trs("Template export"), initial, "XML files (*.xml)")
        if not path:
            return
        self._template_manager.export_xml(global_indices, path)

    def _import_template(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            trs("Import presets"),
            "",
            "XML files (*.xml);;All files (*.*)",
        )
        if not path:
            return
        cat = self._current_category() or "Általános"
        try:
            names = self._template_manager.import_xml(path, category=cat)
        except Exception as exc:
            QMessageBox.warning(self, trs("Import error"), str(exc))
            return
        self._reload_templates(select_cat=cat)
        self._set_status(
            trs("Imported presets: {var}").replace("{var}", str(len(names)), 1),
            3000,
        )

    def _move_template_to_category(self, target_cat: str) -> None:
        selected_rows = sorted({idx.row() for idx in self.templates_list.selectedIndexes()})
        if len(selected_rows) != 1:
            return
        local_row = selected_rows[0]
        cat = self._current_category()
        if cat is None:
            return
        cat_templates = self._template_manager.templates_in_category(cat)
        if local_row >= len(cat_templates):
            return
        global_idx = cat_templates[local_row][0]
        self._template_manager.move_to_category(global_idx, target_cat)
        self._reload_templates(select_cat=cat)

    def _on_template_dropped_on_category(self, local_row: int, target_cat: str, copy: bool) -> None:
        """Callback: sablon húzva a kategórialistára (move vagy Alt=copy)."""
        cat = self._current_category()
        if cat is None:
            return
        if target_cat == cat and not copy:
            return
        cat_templates = self._template_manager.templates_in_category(cat)
        if local_row < 0 or local_row >= len(cat_templates):
            return
        global_idx = cat_templates[local_row][0]
        if copy:
            self._template_manager.copy_to_category(global_idx, target_cat)
            self._reload_templates(select_cat=cat)
        else:
            self._template_manager.move_to_category(global_idx, target_cat)
            self._reload_templates(select_cat=cat)

    def _show_category_context_menu(self, pos) -> None:
        row = self.categories_list.indexAt(pos).row()
        if row >= 0:
            self.categories_list.setCurrentRow(row)
        cats = self._template_manager.categories()

        menu = QMenu(self.categories_list)
        new_action = menu.addAction(trs("New folder"))
        rename_action = menu.addAction(trs("Rename"))
        rename_action.setEnabled(row >= 0)
        delete_action = menu.addAction(trs("Delete"))
        delete_action.setEnabled(row >= 0)
        action = menu.exec(self.categories_list.mapToGlobal(pos))

        if action == new_action:
            self._new_category()
        elif action == rename_action and row >= 0:
            self._rename_category(cats[row])
        elif action == delete_action and row >= 0:
            self._delete_category(cats[row])

    def _new_category(self) -> None:
        name, ok = QInputDialog.getText(self, trs("New folder"), trs("Folder name:"))
        if not ok or not name.strip():
            return
        if not self._template_manager.add_category(name.strip()):
            QMessageBox.warning(self, trs("Error"), trs("This folder already exists."))
            return
        self._reload_templates(select_cat=name.strip())

    def _rename_category(self, old_name: str) -> None:
        new_name, ok = QInputDialog.getText(self, trs("Rename"), trs("New name:"), text=old_name)
        if not ok or not new_name.strip() or new_name.strip() == old_name:
            return
        if not self._template_manager.rename_category(old_name, new_name.strip()):
            QMessageBox.warning(self, trs("Error"), trs("Átnevezés sikertelen (esetleg már létezik ilyen nevű folder)."))
            return
        self._reload_templates(select_cat=new_name.strip())

    def _delete_category(self, name: str) -> None:
        cat_templates = self._template_manager.templates_in_category(name)
        if cat_templates:
            QMessageBox.warning(
                self,
                trs("Non-empty folder"),
                trs("A '{var}' folder contains {var} templates.\nElőbb helyezd át vagy töröld a sablonokat.")
                .replace("{var}", name, 1)
                .replace("{var}", str(len(cat_templates)), 1),
            )
            return
        reply = QMessageBox.question(
            self,
            trs("Mappa törlése"),
            trs("Are you sure you want to delete \"{var}\" folder?").replace("{var}", name, 1),
        )
        if reply != QMessageBox.Yes:
            return
        if not self._template_manager.delete_category(name):
            QMessageBox.warning(self, trs("Error"), trs("Delete failed."))
            return
        self._reload_templates()
