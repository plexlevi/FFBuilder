"""Run/process and command/output workflow extracted from MainWindow."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QMenu,
    QMessageBox,
    QVBoxLayout,
)

from app.domain import cmd_macros
from app.domain.default_command import build_default_visual_command
from app.gui_qt.main_window_parts import (
    apply_finish_result_to_progress_bar,
    apply_queue_item_finish_state,
    append_capped_text,
    ask_ebu_conflict,
    compute_output_path_with_suffix,
    expand_template_command,
    extract_command_input_path,
    extract_command_output_path,
    format_output_description,
    init_run_progress_display,
    is_process_running,
    normalized_output_format,
    resolve_process_finish_state,
    resolve_process_launch,
    resolve_stderr_progress_update,
    resolve_template_by_index,
    schedule_next_queue_start,
    set_line_edit_text_at_start,
    show_finish_error_dialog,
    template_output_extension,
    template_output_suffix,
    update_output_path_extension,
    validate_queue_snapshot,
)
from app.shared import settings as settings_manager
from app.shared.i18n import trs
from app.shared.utils.theme import get_accent


class RunFlowMixin:
    _PROGRESS_TEXT_INTERVAL = 0.2  # seconds between status-text parses
    _FFMPEG_LOG_CAP = 200_000      # characters kept in memory / conversion log

    def _start_command(self, command: str) -> None:
        run_input = extract_command_input_path(command)
        run_output = extract_command_output_path(command)
        self._active_run_io = {
            "input_path": run_input,
            "output_path": run_output,
            "label": Path(run_input).name if run_input else "",
        }
        launch = resolve_process_launch(command, self._ffmpeg_bin)
        if launch.get("error"):
            QMessageBox.critical(self, trs("Command error"), str(launch["error"]))
            return

        program = launch.get("program")
        arguments = launch.get("arguments")
        if not program or arguments is None:
            return

        self._process = QProcess(self)
        self._process.setProgram(str(program))
        self._process.setArguments([str(arg) for arg in arguments])
        self._process.setProcessChannelMode(QProcess.SeparateChannels)
        self._process.readyReadStandardError.connect(self._on_process_stderr)
        self._process.readyReadStandardOutput.connect(self._on_process_stdout)
        self._process.finished.connect(self._on_process_finished)
        self._process.start()
        self._last_progress_text_parse = 0.0
        
        # START the periodic progress update timer
        self._progress_timer = QTimer(self)
        self._progress_timer.setInterval(500)  # Update every 500ms
        self._timer_progress_update_slot = lambda: self._timer_progress_handler()
        self._progress_timer.timeout.connect(self._timer_progress_update_slot)
        self._progress_timer.start()
        self._sync_easy_after_run_state(refresh_estimate=False)

    def _sync_easy_after_run_state(self, *, refresh_estimate: bool = True) -> None:
        if getattr(self, "_ui_mode", "normal") != "easy" or not hasattr(self, "easy_page"):
            return
        if hasattr(self, "_sync_easy_state"):
            self._sync_easy_state(refresh_estimate=refresh_estimate)

    def _timer_progress_handler(self) -> None:
        """Timer callback handler for periodic progress updates."""
        # Only update if we have duration and process is running
        if not hasattr(self, "_run_duration_seconds") or self._run_duration_seconds <= 0:
            return
        if not self._process or self._process.state() != QProcess.ProcessState.Running:
            self._progress_timer.stop()
            return
        
        # Parse FFmpeg output to calculate progress
        data = self._stderr_buffer
        progress_update = resolve_stderr_progress_update(
            data,
            self._run_duration_seconds,
            self._eta_estimator,
        )
        
        # Update progress bar from parsed FFmpeg output
        if progress_update.get("progress_percent") is not None:
            clamped_pct = max(0.0, min(100.0, float(progress_update["progress_percent"])))
            self.run_progress.setProperty("maximum", 100)
            self.run_progress.setProperty("value", int(clamped_pct))

    def _refresh_output_path_from_input(self) -> None:
        if not self.current_file_info:
            return
        input_path = self.current_file_info.get("path", "")
        if not input_path:
            return
        suffix = ""
        tmpl = self._active_template()
        if tmpl is not None:
            suffix = template_output_suffix(tmpl)

        path = self._compute_output_path(input_path, suffix)
        set_line_edit_text_at_start(self.output_path_line, path)

    def _compute_output_path(self, input_path: str, template_suffix: str = "") -> str:
        fmt = normalized_output_format(self.output_format_combo.currentText(), "mp4")
        suffix = settings_manager.get_output_suffix(template_suffix)
        return compute_output_path_with_suffix(input_path, fmt, suffix)

    def _on_output_format_changed(self) -> None:
        desc = self.output_format_combo.currentData() or ""
        self.format_desc_label.setText(format_output_description(desc))

        fmt = normalized_output_format(self.output_format_combo.currentText(), "mp4")
        current_output = self.output_path_line.text().strip()
        if current_output:
            updated_output = update_output_path_extension(current_output, fmt)
            if updated_output != current_output:
                set_line_edit_text_at_start(self.output_path_line, updated_output)
        else:
            self._refresh_output_path_from_input()
        self._refresh_command()

    def _on_browse_output(self) -> None:
        fmt = normalized_output_format(self.output_format_combo.currentText(), "mp4")
        path, _ = QFileDialog.getSaveFileName(
            self,
            trs("Output file"),
            self.output_path_line.text().strip(),
            f"*.{fmt}",
        )
        if path:
            set_line_edit_text_at_start(self.output_path_line, path)
            self._refresh_command()

    def _open_visual_editor(self) -> None:
        if self._ve_dialog is not None and self._ve_dialog.isVisible():
            self._ve_dialog.close()
            return

        input_path = str(self.current_file_info.get("path", "") or "")
        output_path = self.output_path_line.text().strip()
        output_format = self.output_format_combo.currentText().strip() or "mp4"
        initial_cmd = self.command_preview.toPlainText()

        from app.gui_qt.dialogs.visual_editor_dialog import VisualEditorWidget

        dlg = QDialog(self, Qt.WindowType.Window)
        dlg.setWindowTitle(trs("Visual editor"))
        dlg.resize(780, 680)
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(0, 0, 0, 0)
        ve = VisualEditorWidget(
            input_path=input_path,
            output_path=output_path,
            output_format=output_format,
            initial_command=initial_cmd,
            parent=dlg,
        )
        ve.command_changed.connect(self.command_preview.setPlainText)
        layout.addWidget(ve)

        parent_geo = self.frameGeometry()
        target_x = parent_geo.x() + (parent_geo.width() - dlg.width()) // 2
        target_y = parent_geo.y() + (parent_geo.height() - dlg.height()) // 2
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            max_x = avail.right() - dlg.width() + 1
            max_y = avail.bottom() - dlg.height() + 1
            target_x = max(avail.left(), min(target_x, max_x))
            target_y = max(avail.top(), min(target_y, max_y))
        dlg.move(target_x, target_y)

        dlg.finished.connect(self._on_ve_dialog_closed)
        self._ve_dialog = dlg
        self.visual_editor_button.setText(trs("◀ Close"))
        dlg.show()

    def _open_video_cut_editor(self) -> None:
        path = str(self.current_file_info.get("path", "") or "")
        if not path:
            QMessageBox.information(
                self, trs("Video cut"), trs("Select a video file first.")
            )
            return
        from app.domain import video_concat

        if not video_concat.is_video_path(path):
            QMessageBox.information(
                self, trs("Video cut"), trs("Select a video file first.")
            )
            return
        ffmpeg_bin = self._ffmpeg_bin or ""
        if not ffmpeg_bin:
            from app.services.ffmpeg.manager import find_binaries

            ffmpeg_bin = find_binaries()[0] or ""
        if not ffmpeg_bin:
            QMessageBox.warning(
                self, trs("Video cut"), trs("FFmpeg is not installed.")
            )
            return
        try:
            duration = float(
                self.current_file_info.get("__duration_seconds", 0.0) or 0.0
            )
        except (TypeError, ValueError):
            duration = 0.0
        if duration <= 0.0:
            QMessageBox.warning(
                self,
                trs("Video cut"),
                trs("Could not read video duration."),
            )
            return
        audio_raw = str(self.current_file_info.get("audio", "") or "").strip()
        has_audio = bool(audio_raw) and "no audio" not in audio_raw.lower()
        fps = 30.0
        raw_fps = str(self.current_file_info.get("fps", "") or "").strip()
        if raw_fps:
            token = raw_fps.lower().replace("fps", "").strip().split()[0]
            try:
                if "/" in token:
                    num, den = token.split("/", 1)
                    fps = float(num) / float(den)
                else:
                    fps = float(token)
            except (ValueError, ZeroDivisionError):
                fps = 30.0
            if fps <= 0:
                fps = 30.0

        from app.gui_qt.dialogs.cut_dialog import CutDialog

        existing = getattr(self, "_cut_dialog", None)
        if existing is not None and existing.isVisible():
            existing.raise_()
            existing.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
            return

        dlg = CutDialog(
            path,
            ffmpeg_bin=ffmpeg_bin,
            duration_seconds=duration,
            has_audio=has_audio,
            fps=fps,
            parent=self,
        )
        self._cut_dialog = dlg
        try:
            accepted = dlg.exec() == QDialog.DialogCode.Accepted
        finally:
            self._cut_dialog = None
        if accepted:
            request = dlg.export_request()
            if request:
                self._apply_video_cut_request(request)

    def _apply_video_cut_request(self, request: dict) -> None:
        from app.domain import video_cut

        input_path = str(request.get("input_path", "") or "")
        segments = list(request.get("segments", []) or [])
        mode = str(request.get("mode", "fast") or "fast")
        if not input_path or not segments:
            return

        if getattr(self, "_ui_mode", "normal") == "easy":
            self._apply_ui_mode("normal", save=True)
            idx = self.builder_tabs.indexOf(self.conversion_tab)
            if idx >= 0:
                self.builder_tabs.setCurrentIndex(idx)

        output_path = self.output_path_line.text().strip()
        try:
            same = bool(output_path) and (
                str(Path(output_path).resolve()).lower()
                == str(Path(input_path).resolve()).lower()
            )
        except OSError:
            same = output_path == input_path
        if not output_path or same:
            ext = Path(input_path).suffix.lstrip(".").lower() or normalized_output_format(
                self.output_format_combo.currentText(), "mp4"
            )
            try:
                output_path = compute_output_path_with_suffix(
                    input_path, ext, "_cut"
                )
            except Exception:
                output_path = str(
                    Path(input_path).with_name(f"{Path(input_path).stem}_cut.{ext}")
                )
            set_line_edit_text_at_start(self.output_path_line, output_path)

        try:
            if mode == "precise":
                command = video_cut.build_precise_cut_command(
                    input_path,
                    segments,
                    output_path,
                    has_audio=bool(request.get("has_audio", True)),
                )
            else:
                list_path = video_cut.write_cut_list_file(input_path, segments)
                command = video_cut.build_fast_cut_command(list_path, output_path)
            command = cmd_macros.ensure_overwrite_flag(command)
        except Exception as exc:
            QMessageBox.warning(self, trs("Video cut"), str(exc))
            return

        self._set_command_text(command)
        self._on_command_text_edited()
        self._update_command_mode_visual()
        if hasattr(self, "_refresh_file_list_items"):
            self._refresh_file_list_items()
        self._set_status(trs("Video cut command created"), 3000)

    def _open_crop_editor(self) -> None:
        path = str(self.current_file_info.get("path", "") or "")
        if not path:
            QMessageBox.information(
                self, trs("Crop"), trs("Select a video file first.")
            )
            return
        ffmpeg_bin = self._ffmpeg_bin or ""
        if not ffmpeg_bin:
            from app.services.ffmpeg.manager import find_binaries

            ffmpeg_bin = find_binaries()[0] or ""
        if not ffmpeg_bin:
            QMessageBox.warning(
                self, trs("Crop"), trs("FFmpeg is not installed.")
            )
            return
        try:
            duration = float(
                self.current_file_info.get("__duration_seconds", 0.0) or 0.0
            )
        except (TypeError, ValueError):
            duration = 0.0

        from app.gui_qt.dialogs.crop_dialog import CropDialog

        dlg = CropDialog(
            path,
            ffmpeg_bin=ffmpeg_bin,
            duration_seconds=duration,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            crop_filter = dlg.crop_filter()
            if crop_filter:
                self._apply_crop_filter_to_command(
                    crop_filter, dialog_title=trs("Crop")
                )

    def _apply_crop_filter_to_command(
        self, crop_filter: str, *, dialog_title: str | None = None
    ) -> None:
        """Insert/replace a crop=w:h:x:y filter in the current command preview."""
        crop = str(crop_filter or "").strip()
        title = dialog_title or trs("Insert crop")
        if not crop:
            QMessageBox.warning(self, title, trs("No crop filter available."))
            return

        if getattr(self, "_ui_mode", "normal") == "easy":
            self._apply_ui_mode("normal", save=True)
            idx = self.builder_tabs.indexOf(self.conversion_tab)
            if idx >= 0:
                self.builder_tabs.setCurrentIndex(idx)

        command = self.command_preview.toPlainText().strip()
        if not command:
            QMessageBox.information(self, title, trs("No command to edit."))
            return

        from app.domain import cmd_macros
        from app.domain.command_edit import insert_crop_filter

        encoder = cmd_macros.expand_codec("{codec}", self._ffmpeg_bin or "")
        try:
            new_command = insert_crop_filter(command, crop, encoder=encoder)
        except Exception as exc:
            QMessageBox.warning(self, title, str(exc))
            return

        self._set_command_text(new_command)
        self._on_command_text_edited()
        self._set_status(trs("Crop inserted into command"), 2500)

    def _on_ve_dialog_closed(self) -> None:
        self._ve_dialog = None
        self.visual_editor_button.setText(trs("Visual editor..."))

    def _active_template(self) -> dict | None:
        """Az aktív (betöltött) preset, vagy None, ha nincs aktív preset."""
        return self._active_preset

    def _command_is_manual(self) -> bool:
        """True, ha a parancsot kézzel szerkesztették (a parancs az elsődleges)."""
        return bool(self._command_manual)

    def _set_command_text(self, text: str) -> None:
        if self.command_preview.toPlainText() == text:
            return
        self._command_updating = True
        try:
            self.command_preview.setPlainText(text)
        finally:
            self._command_updating = False

    def _on_command_text_edited(self) -> None:
        """Kézi szerkesztés: a preset inaktívvá válik, a parancs lesz az elsődleges."""
        if self._command_updating:
            return
        if not self._command_manual:
            self._command_manual = True
            self._update_command_mode_visual()
        if hasattr(self, "_refresh_file_list_items"):
            self._refresh_file_list_items()

    def _update_command_mode_visual(self) -> None:
        """Vizuális visszajelzés, amíg a preset aktív (félkövér + akcentus keret)."""
        preset_active = self._active_preset is not None and not self._command_manual
        accent = get_accent()[0] if preset_active else ""
        key = (preset_active, accent)
        if getattr(self, "_command_mode_visual_key", None) == key:
            return
        self._command_mode_visual_key = key

        font = self.command_preview.font()
        if font.bold() != preset_active:
            font.setBold(preset_active)
            self.command_preview.setFont(font)

        if preset_active:
            self.command_preview.setStyleSheet(
                "QPlainTextEdit#commandPreviewTextEdit {"
                f" border: 1px solid {accent};"
                " border-radius: 6px; padding-left: 4px; }"
            )
        else:
            self.command_preview.setStyleSheet("")

    def _remap_command_text(self, text: str, input_path: str, output_path: str) -> str:
        """A parancsban csak a be- és kimeneti útvonalakat cseréli ki."""
        old_input = extract_command_input_path(text) or self._command_input_snapshot
        old_output = extract_command_output_path(text) or self._command_output_snapshot
        if old_input and input_path and old_input != input_path:
            text = cmd_macros.replace_path(text, old_input, input_path)
        if old_output and output_path and old_output != output_path:
            text = cmd_macros.replace_path(text, old_output, output_path)
        return text

    def _refresh_command(self) -> None:
        input_path = str(self.current_file_info.get("path", "") or "")
        output_path = self.output_path_line.text().strip()

        if self._command_manual:
            # Kézzel szerkesztett parancs: csak az útvonalak frissülnek.
            cmd = self._remap_command_text(
                self.command_preview.toPlainText(), input_path, output_path
            )
        else:
            template = self._active_template()
            fallback_fmt = normalized_output_format(
                self.output_format_combo.currentText(), "mp4"
            )
            if template is None:
                # No preset applied (e.g. "auto apply last preset" disabled):
                # still generate a real command from the current input/output
                # paths instead of leaving a stale placeholder in the preview.
                cmd = build_default_visual_command(
                    input_path=input_path,
                    output_path=output_path,
                    output_format=fallback_fmt,
                )
            else:
                cmd = expand_template_command(
                    template,
                    input_path=input_path,
                    output_path=output_path,
                    fallback_fmt=fallback_fmt,
                    ffprobe_bin=self._ffprobe_bin or "",
                    ffmpeg_bin=self._ffmpeg_bin or "",
                )

        self._set_command_text(cmd_macros.ensure_overwrite_flag(cmd))
        self._command_input_snapshot = input_path
        self._command_output_snapshot = output_path
        if hasattr(self, "_refresh_file_list_items"):
            self._refresh_file_list_items()
        if hasattr(self, "_update_menu_states"):
            self._update_menu_states()

    def _resolve_runtime_macros(self, command: str, input_path: str = "") -> str:
        """Expand ``{codec}`` / ``{bitrate}`` for the given (or current) input."""
        path = input_path or str(self.current_file_info.get("path", "") or "")
        return cmd_macros.expand_runtime(
            command,
            path,
            ffprobe_bin=self._ffprobe_bin or "",
            ffmpeg_bin=self._ffmpeg_bin or "",
        )

    def _prepare_run_command(self, command: str) -> str | None:
        """Normalize ``-y`` and resolve an existing output file before running."""
        command = cmd_macros.ensure_overwrite_flag(command).strip()
        if not command:
            return None
        command = self._resolve_runtime_macros(command)
        self._set_command_text(command)

        output_path = extract_command_output_path(command) or self.output_path_line.text().strip()
        if not output_path or not Path(output_path).exists():
            return command

        from app.gui_qt.dialogs.output_collision_dialog import (
            OVERWRITE,
            RENAME,
            ask_output_collision,
        )

        choice, new_path = ask_output_collision(self, output_path)
        if choice == RENAME and new_path:
            set_line_edit_text_at_start(self.output_path_line, new_path)
            command = cmd_macros.replace_path(command, output_path, new_path)
            self._set_command_text(command)
            self._command_output_snapshot = new_path
            return command
        if choice != OVERWRITE:
            return None
        return command

    def _expand_internal_macros(self, cmd: str) -> str:
        input_path = str(self.current_file_info.get("path", "") or "")
        return cmd_macros.expand_map_channel(cmd, input_path, self._ffprobe_bin or "")

    def _apply_template(self) -> None:
        """A kijelölt sablon betöltése (dupla klikk vagy induló auto-apply)."""
        tmpl = resolve_template_by_index(self._template_manager.templates, self._current_template_idx)
        if tmpl is None:
            return

        self._active_preset = tmpl
        self._command_manual = False
        self._update_preset_button_text()

        tmpl_ext = template_output_extension(tmpl)
        if tmpl_ext:
            if self.output_format_combo.findText(tmpl_ext) < 0:
                self.output_format_combo.addItem(tmpl_ext, tmpl_ext)
            self.output_format_combo.setCurrentText(tmpl_ext)

        if self.current_file_info:
            set_line_edit_text_at_start(
                self.output_path_line,
                self._compute_output_path(
                    str(self.current_file_info.get("path", "") or ""),
                    template_output_suffix(tmpl),
                ),
            )

        settings_manager.save_settings(
            {
                "last_used_preset_name": tmpl.get("name", "")
            }
        )

        self._refresh_command()
        self._update_command_mode_visual()

    def _reset_command_to_default(self) -> None:
        """Replace the command with the visual editor's default parameter set."""
        input_path = str(self.current_file_info.get("path", "") or "")
        output_path = self.output_path_line.text().strip()
        output_format = normalized_output_format(
            self.output_format_combo.currentText(), "mp4"
        )
        command = build_default_visual_command(
            input_path=input_path,
            output_path=output_path,
            output_format=output_format,
        )

        self._active_preset = None
        self._command_manual = True
        self._command_input_snapshot = input_path
        self._command_output_snapshot = output_path
        self._set_command_text(cmd_macros.ensure_overwrite_flag(command))
        self._update_command_mode_visual()
        if hasattr(self, "_refresh_file_list_items"):
            self._refresh_file_list_items()
        self._set_status(trs("Default state restored"), 2500)

    def _open_settings(self) -> None:
        from app.gui_qt.dialogs.settings_dialog import SettingsDialog

        dlg = SettingsDialog(parent=self)
        dlg.check_updates_requested.connect(self.check_for_updates_manual)
        dlg.exec()
        if hasattr(self, "_rebuild_menu_bar"):
            self._rebuild_menu_bar()
        self._apply_saved_layout()
        if dlg.reset_layout_requested:
            defaults = settings_manager.default_layout_settings()
            def _sizes(key: str) -> list[int]:
                return [int(part) for part in defaults[key].split(",")[:2]]
            if self.conversion_v_splitter.count() >= 2:
                self.conversion_v_splitter.setSizes(_sizes("splitter_conversion_vertical"))
            self.files_meta_splitter.setSizes(_sizes("splitter_files_metadata"))
            self.templates_details_splitter.setSizes(_sizes("splitter_templates_details"))
        self._refresh_output_path_from_input()
        self._refresh_command()
        self._refresh_queue_controls()
        self._apply_console_visibility()
        if self.current_file_info:
            self._render_metadata(self.current_file_info)

    def _show_command_context_menu(self, pos) -> None:
        menu = QMenu(self.command_preview)
        copy_action = menu.addAction(trs("Copy"))
        clear_action = menu.addAction(trs("Clear"))
        menu.addSeparator()

        undo_action = menu.addAction(trs("Undo"))
        undo_action.setEnabled(self.command_preview.document().isUndoAvailable())
        undo_action.triggered.connect(self.command_preview.undo)

        redo_action = menu.addAction(trs("Redo"))
        redo_action.setEnabled(self.command_preview.document().isRedoAvailable())
        redo_action.triggered.connect(self.command_preview.redo)
        menu.addSeparator()

        cut_action = menu.addAction(trs("Cut"))
        cut_action.setEnabled(self.command_preview.textCursor().hasSelection())
        cut_action.triggered.connect(self.command_preview.cut)

        paste_action = menu.addAction(trs("Paste"))
        paste_action.setEnabled(self.command_preview.canPaste())
        paste_action.triggered.connect(self.command_preview.paste)

        select_all_action = menu.addAction(trs("Select all"))
        select_all_action.triggered.connect(self.command_preview.selectAll)

        action = menu.exec(self.command_preview.mapToGlobal(pos))
        if action == copy_action:
            self._copy_command()
        elif action == clear_action:
            self.command_preview.clear()

    def _copy_command(self) -> None:
        cmd = cmd_macros.ensure_overwrite_flag(self.command_preview.toPlainText().strip())
        if not cmd:
            return
        self._set_command_text(cmd)
        QApplication.clipboard().setText(cmd)
        self._set_status(trs("✅ Copied to clipboard"), 2500)

    def _validate_current_preview_command(self) -> None:
        command = self.command_preview.toPlainText().strip()
        input_path = str(self.current_file_info.get("path", "") or "")
        command = self._resolve_runtime_macros(command, input_path)
        output_path = self.output_path_line.text().strip()
        if not output_path and input_path:
            suffix = ""
            tmpl = self._active_template()
            if tmpl is not None:
                suffix = template_output_suffix(tmpl)
            output_path = self._compute_output_path(input_path, suffix)

        validation_error = validate_queue_snapshot(command, input_path, output_path)
        if validation_error:
            QMessageBox.warning(self, trs("Command check"), validation_error)
            self._set_status(trs("⚠️ Command check failed"), 3500)
            return

        QMessageBox.information(self, trs("Command check"), trs("The command appears to be executable."))
        self._set_status(trs("✅ Command OK"), 2500)

    def _run_command(self) -> None:
        if is_process_running(self._process):
            self._user_stopped = True
            self._process.kill()
            self._set_status(trs("⛔ Stopped"))
            return

        command = cmd_macros.ensure_overwrite_flag(self.command_preview.toPlainText().strip())
        if not command:
            QMessageBox.warning(self, trs("Empty command"), trs("The command field is empty."))
            return
        self._set_command_text(command)

        if self._pending_loudness_paths:
            choice = ask_ebu_conflict(self, len(self._pending_loudness_paths))
            if choice == "cancel":
                return
            elif choice == "wait":
                self._auto_run_command = command
                return
            else:
                self._cancel_loudness_analysis()

        prepared = self._prepare_run_command(command)
        if prepared is None:
            return
        self._execute_run(prepared)

    def _execute_run(self, command: str) -> None:
        """Elindítja az FFmpeg folyamatot a megadott paranccsal."""
        self._run_duration_seconds = float(self.current_file_info.get("__duration_seconds", 0.0) or 0.0)
        self._stderr_buffer = ""
        self._stdout_buffer = ""
        self._ffmpeg_full_log = f"$ {command}\n\n"
        self._eta_estimator.reset()
        self._clear_ffmpeg_console()
        init_run_progress_display(self.run_progress, self._run_duration_seconds)

        self._run_active_filename = Path(str(self.current_file_info.get("path", "") or "")).name
        status = trs("⏳ Running...")
        if self._run_active_filename:
            status = f"{status} ({self._run_active_filename})"
        self._set_status(status)
        self.run_command_button.setText(trs("■ Stop"))
        self._user_stopped = False
        self._start_command(command)

    def _cancel_loudness_analysis(self) -> None:
        """Elveti a folyamatban lévő EBU elemzés eredményeit és elrejti a progress bart."""
        self._pending_loudness_paths.clear()
        self._loudness_progress.clear()
        self._auto_run_command = None
        self._update_loudness_progress_bar()

    def _on_process_stderr(self) -> None:
        if self._process is None:
            return
        data = bytes(self._process.readAllStandardError()).decode("utf-8", errors="replace")
        self._stderr_buffer = append_capped_text(self._stderr_buffer, data, 12000)
        self._ffmpeg_full_log += data
        if len(self._ffmpeg_full_log) > self._FFMPEG_LOG_CAP * 2:
            self._ffmpeg_full_log = self._ffmpeg_full_log[-self._FFMPEG_LOG_CAP:]
        self._append_ffmpeg_console(data)
        # Only update status text, not progress bar (timer is the primary source).
        self._maybe_parse_progress_text(self._stderr_buffer)

    def _on_process_stdout(self) -> None:
        if self._process is None:
            return
        data = bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._stdout_buffer = append_capped_text(self._stdout_buffer, data, 12000)
        # Only update status text, not progress bar (timer is the primary source).
        self._maybe_parse_progress_text(self._stdout_buffer)

    def _maybe_parse_progress_text(self, source_text: str) -> None:
        """Throttle regex parsing of the FFmpeg output buffer.

        readyRead* fires for every small output chunk; parsing the whole
        buffer each time is wasteful. The progress bar is updated by a 500 ms
        timer anyway, so status-text parsing is limited to a few times/second.
        While duration is still unknown, parse immediately so auto-detection
        stays prompt.
        """
        now = time.monotonic()
        if (
            self._run_duration_seconds <= 0
            or (now - getattr(self, "_last_progress_text_parse", 0.0))
            >= self._PROGRESS_TEXT_INTERVAL
        ):
            self._last_progress_text_parse = now
            self._apply_process_progress_update(source_text, update_progress_bar=False)

    def _apply_process_progress_update(self, source_text: str, update_progress_bar: bool = True) -> None:
        progress_update = resolve_stderr_progress_update(
            source_text,
            self._run_duration_seconds,
            self._eta_estimator,
        )
        self._run_duration_seconds = float(progress_update["run_duration_seconds"])
        if bool(progress_update.get("should_reset_progress")):
            self.run_progress.setProperty("maximum", 100)
            self.run_progress.setProperty("value", 0)

        if progress_update.get("status_text"):
            status = str(progress_update["status_text"])
            if self._run_active_filename:
                status = f"{status} ({self._run_active_filename})"
            self._set_status(status)

        # Only update progress bar if requested
        if update_progress_bar:
            pct = progress_update.get("progress_percent")
            if pct is None:
                return
            self.run_progress.setProperty("maximum", 100)
            self.run_progress.setProperty("value", int(pct))

    # ------------------------------------------------------------------ delete original

    @staticmethod
    def _valid_original_delete_paths(
        input_path: str, output_path: str
    ) -> tuple[str, str, str] | None:
        inp = str(input_path or "").strip()
        out = str(output_path or "").strip()
        if not inp or not out:
            return None
        try:
            inp_p = Path(inp)
            out_p = Path(out)
            if not inp_p.is_file() or not out_p.is_file():
                return None
            if out_p.stat().st_size <= 0:
                return None
            inp_key = str(inp_p.resolve()).lower()
            out_key = str(out_p.resolve()).lower()
            if inp_key == out_key:
                return None
            return inp, out, inp_key
        except OSError:
            return None

    def _queue_original_delete_if_needed(
        self, input_path: str, output_path: str, label: str = ""
    ) -> None:
        """Queue a pending delete-original confirmation after a success."""
        if not bool(
            settings_manager.get_settings().get(
                "delete_original_after_conversion", False
            )
        ):
            return
        validated = self._valid_original_delete_paths(input_path, output_path)
        if validated is None:
            return
        inp, out, key = validated
        pending = getattr(self, "_pending_original_deletions", None)
        if pending is None:
            self._pending_original_deletions = []
            pending = self._pending_original_deletions
        if any(str(entry.get("key", "")) == key for entry in pending):
            return
        pending.append(
            {
                "input_path": inp,
                "output_path": out,
                "label": str(label or Path(inp).name),
                "key": key,
            }
        )

    def _has_pending_conversion_activity(self) -> bool:
        if is_process_running(self._process) or getattr(self, "_queue_active_item", None) is not None:
            return True
        if bool(getattr(self, "_queue_pending_start", False)):
            return True
        return bool(getattr(self, "_queue_auto_start_scheduled", False))

    def _delete_original_now(self, entry: dict) -> tuple[str, str]:
        validated = self._valid_original_delete_paths(
            str(entry.get("input_path", "") or ""),
            str(entry.get("output_path", "") or ""),
        )
        if validated is None:
            return "", ""
        inp = validated[0]
        try:
            Path(inp).unlink()
            return inp, ""
        except OSError as exc:
            return "", f"{Path(inp).name}: {exc}"

    def _finalize_original_deletions(
        self, deleted_paths: list[str], failures: list[str]
    ) -> None:
        if deleted_paths:
            if hasattr(self, "_remove_paths_from_loaded_files"):
                self._remove_paths_from_loaded_files(deleted_paths)
            if len(deleted_paths) == 1:
                message = trs("Original file deleted: {var}").replace(
                    "{var}", Path(deleted_paths[0]).name, 1
                )
            else:
                message = trs("{var} original files deleted").replace(
                    "{var}", str(len(deleted_paths)), 1
                )
            self._set_status(message, 3500)
        if failures:
            QMessageBox.warning(self, trs("Delete originals"), "\n".join(failures))

    def _maybe_process_pending_delete_prompts(self) -> None:
        if getattr(self, "_delete_prompt_active", False):
            return
        pending = getattr(self, "_pending_original_deletions", None)
        if not pending:
            return
        if self._has_pending_conversion_activity():
            return
        if not bool(
            settings_manager.get_settings().get(
                "delete_original_after_conversion", False
            )
        ):
            pending.clear()
            return

        # Do not stack a delete prompt on top of another embedded dialog
        # (Settings, Crop, FFmpeg installer, ...).
        try:
            from app.gui_qt.dialogs._modal_backdrop import ModalBackdrop

            if any(
                isinstance(widget, ModalBackdrop) and widget.isVisible()
                for widget in self.findChildren(ModalBackdrop)
            ):
                QTimer.singleShot(200, self._maybe_process_pending_delete_prompts)
                return
        except Exception:
            pass

        self._delete_prompt_active = True
        deleted_paths: list[str] = []
        failures: list[str] = []
        try:
            while pending:
                entry = pending.pop(0)
                if self._valid_original_delete_paths(
                    str(entry.get("input_path", "") or ""),
                    str(entry.get("output_path", "") or ""),
                ) is None:
                    continue
                if not bool(
                    settings_manager.get_settings().get(
                        "delete_original_after_conversion", False
                    )
                ):
                    pending.clear()
                    break
                from app.gui_qt.dialogs.delete_original_dialog import (
                    DeleteOriginalDialog,
                )

                dlg = DeleteOriginalDialog(
                    str(entry.get("input_path", "") or ""),
                    str(entry.get("output_path", "") or ""),
                    label=str(entry.get("label", "") or ""),
                    remaining_count=len(pending),
                    parent=self,
                )
                dlg.exec()
                choice = dlg.choice
                if choice == "yes":
                    deleted, error = self._delete_original_now(entry)
                    if deleted:
                        deleted_paths.append(deleted)
                    if error:
                        failures.append(error)
                elif choice == "no":
                    continue
                elif choice == "yes_all":
                    for target in [entry, *pending]:
                        deleted, error = self._delete_original_now(target)
                        if deleted:
                            deleted_paths.append(deleted)
                        if error:
                            failures.append(error)
                    pending.clear()
                    break
                elif choice == "no_all":
                    pending.clear()
                    break
        finally:
            self._delete_prompt_active = False
            self._finalize_original_deletions(deleted_paths, failures)

    def _on_process_finished(self, exit_code: int, _status) -> None:
        """Handle FFmpeg process completion (blocking mode)."""
        # Stop the periodic progress update timer
        self._progress_timer.stop()
        
        active_io = dict(getattr(self, "_active_run_io", {}) or {})
        self._active_run_io = {}
        queue_item = self._queue_active_item
        self._queue_active_item = None
        self._run_active_filename = ""
        self.run_command_button.setText(trs("Run"))

        if queue_item is not None:
            queue_result = apply_queue_item_finish_state(queue_item, exit_code, self._user_stopped)
            delete_failures: list[str] = []
            had_concat_delete = bool(getattr(queue_item, "delete_inputs", None))
            if queue_item.status == "Done":
                delete_failures = self._delete_concat_originals(queue_item)
                if not had_concat_delete:
                    self._queue_original_delete_if_needed(
                        str(
                            getattr(queue_item, "input_path", "")
                            or active_io.get("input_path", "")
                        ),
                        self._queue_actual_output_path(queue_item)
                        or str(active_io.get("output_path", "") or ""),
                        str(
                            getattr(queue_item, "label", "")
                            or active_io.get("label", "")
                        ),
                    )
            _q_status = "success" if exit_code == 0 else ("stopped" if self._user_stopped else "error")
            self.append_conversion_log(queue_item.input_path, queue_item.output_path, _q_status, exit_code, self._ffmpeg_full_log)
            self._set_status(queue_result["status_text"], int(queue_result["timeout_ms"]))
            if queue_result.get("play_sound"):
                self._play_notification_sound(str(queue_result["play_sound"]))

            self._save_queue_state()
            self._refresh_queue_view()
            self._sync_easy_after_run_state()
            if delete_failures:
                QMessageBox.warning(
                    self,
                    trs("Delete originals"),
                    "\n".join(delete_failures),
                )

            if bool(queue_result.get("start_next_queue")):
                QTimer.singleShot(0, self._start_next_queue_item)
            else:
                self._refresh_queue_controls()
            QTimer.singleShot(0, self._maybe_process_pending_delete_prompts)
            return

        _r_status = "success" if exit_code == 0 else ("stopped" if self._user_stopped else "error")
        # The selected media file is the original source; for fast-cut concat
        # commands the command's -i argument is only a temporary .txt list.
        _r_input = str(
            self.current_file_info.get("path", "")
            or active_io.get("input_path", "")
            or ""
        )
        _r_output = (
            str(active_io.get("output_path", "") or "").strip()
            or self.output_path_line.text().strip()
        )
        self.append_conversion_log(_r_input, _r_output, _r_status, exit_code, self._ffmpeg_full_log)

        pending_queue_start = bool(self._queue_pending_start)
        if (
            not pending_queue_start
            and not self._user_stopped
            and exit_code == 0
            and bool(
                settings_manager.get_settings().get(
                    "auto_start_queue_after_conversion", True
                )
            )
            and any(
                item.status in ("Waiting", "Deferred")
                for item in self._queue_items
            )
        ):
            pending_queue_start = True

        finish_result = resolve_process_finish_state(
            exit_code,
            self._user_stopped,
            pending_queue_start,
            self._stderr_buffer,
        )
        self._queue_pending_start = bool(finish_result["queue_pending_start"])
        if pending_queue_start:
            self._queue_auto_start_scheduled = True
        self._set_status(str(finish_result["status_text"]), int(finish_result["timeout_ms"]))
        apply_finish_result_to_progress_bar(self.run_progress, finish_result)
        if finish_result.get("play_sound"):
            self._play_notification_sound(str(finish_result["play_sound"]))
        show_finish_error_dialog(self, finish_result)
        self._sync_easy_after_run_state()
        if exit_code == 0 and not self._user_stopped:
            delete_output = (
                str(active_io.get("output_path", "") or "").strip()
                or extract_command_output_path(self.command_preview.toPlainText())
                or _r_output
            )
            self._queue_original_delete_if_needed(
                _r_input,
                delete_output,
                str(active_io.get("label", "") or "")
                or (Path(_r_input).name if _r_input else ""),
            )
        QTimer.singleShot(0, self._maybe_process_pending_delete_prompts)
        if schedule_next_queue_start(
            finish_result.get("start_next_delay_ms"),
            self._start_next_queue_item,
        ):
            return

    # ------------------------------------------------------------------ console

    def _append_ffmpeg_console(self, text: str) -> None:
        """Append raw FFmpeg output to the console widget (no-op when hidden)."""
        if not hasattr(self, "ffmpeg_console") or not self.ffmpeg_console.isVisible():
            return
        cursor = self.ffmpeg_console.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.ffmpeg_console.setTextCursor(cursor)
        self.ffmpeg_console.insertPlainText(text)
        self.ffmpeg_console.ensureCursorVisible()

    def _clear_ffmpeg_console(self) -> None:
        if hasattr(self, "ffmpeg_console"):
            self.ffmpeg_console.clear()

    def _apply_console_visibility(self) -> None:
        if hasattr(self, "ffmpeg_console"):
            show = bool(settings_manager.get_settings().get("show_ffmpeg_console", False))
            conversion_index = self.builder_tabs.indexOf(self.conversion_tab)
            if conversion_index >= 0 and self.builder_tabs.currentIndex() != conversion_index:
                show = False
            self.ffmpeg_console.setVisible(show)
