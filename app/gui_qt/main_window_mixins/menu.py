"""Application menu bar (native macOS menu bar / in-window Windows menu)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import QApplication, QMessageBox

from app.gui_qt.main_window_parts import is_process_running
from app.shared import settings as settings_manager
from app.shared.i18n import (
    apply_language_to_app,
    available_languages,
    get_language,
    set_language,
    trs,
)
from app.shared.version import APP_VERSION, GITHUB_RELEASES_URL, GITHUB_REPO

_LANGUAGE_LABELS = {"en": "English", "hu": "Magyar"}


class MenuBarMixin:
    def _menu_action(
        self,
        menu,
        text: str,
        slot=None,
        shortcut=None,
        *,
        role=None,
        name: str = "",
    ) -> QAction:
        action = QAction(trs(text), self)
        if shortcut is not None:
            if isinstance(shortcut, QKeySequence.StandardKey):
                action.setShortcut(QKeySequence(shortcut))
            elif isinstance(shortcut, QKeySequence):
                action.setShortcut(shortcut)
            else:
                action.setShortcut(QKeySequence(str(shortcut)))
        if role is not None:
            action.setMenuRole(role)
        if slot is not None:
            action.triggered.connect(lambda _checked=False, fn=slot: fn())
        menu.addAction(action)
        if name:
            self._menu_action_map[name] = action
        return action

    def _build_menu_bar(self) -> None:
        self._menu_action_map = {}
        bar = self.menuBar()
        bar.clear()

        # ---- File
        file_menu = bar.addMenu(trs("File"))
        self._menu_action(
            file_menu,
            "Open files...",
            self._on_browse_files,
            QKeySequence.StandardKey.Open,
            name="open_files",
        )
        self._recent_files_menu = file_menu.addMenu(trs("Recent files"))
        self._populate_recent_files_menu()
        self._menu_action(
            file_menu,
            "Clear file list",
            self._on_clear_files,
            name="clear_files",
        )
        file_menu.addSeparator()
        self._menu_action(
            file_menu,
            "Settings...",
            self._open_settings,
            QKeySequence("Ctrl+,"),
            role=QAction.MenuRole.PreferencesRole,
            name="settings",
        )
        file_menu.addSeparator()
        self._menu_action(
            file_menu,
            "Quit",
            self.close,
            QKeySequence("Ctrl+Q"),
            role=QAction.MenuRole.QuitRole,
            name="quit",
        )

        # ---- Edit
        edit_menu = bar.addMenu(trs("Edit"))
        self._menu_action(
            edit_menu,
            "Copy command",
            self._copy_command,
            QKeySequence("Ctrl+Shift+C"),
            name="copy_command",
        )
        self._menu_action(
            edit_menu,
            "Delete selected file",
            self._delete_selected_file,
            name="delete_file",
        )

        # ---- View
        view_menu = bar.addMenu(trs("View"))
        self._menu_action(
            view_menu,
            "Easy mode",
            lambda: self._apply_ui_mode("easy", save=True),
            QKeySequence("Ctrl+1"),
            name="view_easy",
        )
        self._menu_action(
            view_menu,
            "Normal mode",
            lambda: self._apply_ui_mode("normal", save=True),
            QKeySequence("Ctrl+2"),
            name="view_normal",
        )
        view_menu.addSeparator()
        self._menu_action(
            view_menu,
            "Conversion tab",
            lambda: self._menu_show_tab(self.conversion_tab),
            QKeySequence("Ctrl+3"),
            name="tab_conversion",
        )
        self._menu_action(
            view_menu,
            "Queue tab",
            lambda: self._menu_show_tab(self._ui.queueTab),
            QKeySequence("Ctrl+4"),
            name="tab_queue",
        )
        self._menu_action(
            view_menu,
            "Presets tab",
            lambda: self._menu_show_tab(self._ui.templatesTab),
            QKeySequence("Ctrl+5"),
            name="tab_presets",
        )
        self._menu_action(
            view_menu,
            "Log tab",
            lambda: self._menu_show_tab(self._ui.logTab),
            QKeySequence("Ctrl+6"),
            name="tab_log",
        )
        view_menu.addSeparator()
        language_menu = view_menu.addMenu(trs("Language"))
        current_lang = get_language()
        for code in available_languages():
            act = QAction(_LANGUAGE_LABELS.get(code, code.upper()), self)
            act.setCheckable(True)
            act.setChecked(code == current_lang)
            act.triggered.connect(
                lambda _checked=False, selected=code: self._menu_set_language(selected)
            )
            language_menu.addAction(act)

        # ---- Presets
        presets_menu = bar.addMenu(trs("Presets"))
        self._menu_action(
            presets_menu,
            "New preset...",
            self._new_template,
            QKeySequence("Ctrl+N"),
            name="new_preset",
        )
        self._menu_action(
            presets_menu,
            "Import presets...",
            self._import_template,
            QKeySequence("Ctrl+Alt+I"),
            name="import_preset",
        )
        self._menu_action(
            presets_menu,
            "Export selected preset...",
            self._export_template,
            QKeySequence("Ctrl+Shift+E"),
            name="export_preset",
        )

        # ---- Queue
        queue_menu = bar.addMenu(trs("Queue"))
        self._menu_action(
            queue_menu,
            "Run / Convert",
            self._menu_run_or_convert,
            QKeySequence("F5"),
            name="run_convert",
        )
        self._menu_action(
            queue_menu,
            "Add selected files to queue",
            self._menu_add_to_queue,
            QKeySequence("Ctrl+Alt+Q"),
            name="add_to_queue",
        )
        queue_menu.addSeparator()
        self._menu_action(
            queue_menu,
            "Start queue",
            self._menu_start_queue,
            QKeySequence("Shift+F5"),
            name="start_queue",
        )
        self._menu_action(
            queue_menu,
            "Stop",
            self._stop_queue,
            QKeySequence("Ctrl+Shift+X"),
            name="stop",
        )
        queue_menu.addSeparator()
        self._menu_action(
            queue_menu,
            "Clear queue",
            self._clear_queue,
            name="clear_queue",
        )
        self._menu_action(
            queue_menu,
            "Clear finished items",
            self._remove_done_queue_items,
            name="clear_done_queue",
        )

        # ---- Tools
        tools_menu = bar.addMenu(trs("Tools"))
        self._menu_action(
            tools_menu,
            "Audio analysis",
            self._run_audio_analysis_for_selection,
            QKeySequence("Ctrl+Shift+L"),
            name="audio_analysis",
        )
        self._menu_action(
            tools_menu,
            "Audio swap...",
            self._open_audio_swap_dialog,
            QKeySequence("Ctrl+Alt+S"),
            name="audio_swap",
        )
        self._menu_action(
            tools_menu,
            "Visual editor...",
            self._open_visual_editor,
            QKeySequence("Ctrl+Alt+V"),
            name="visual_editor",
        )
        self._menu_action(
            tools_menu,
            "Detect content aspect ratio...",
            self._detect_content_aspect_ratio,
            name="content_aspect",
        )
        tools_menu.addSeparator()
        self._menu_action(
            tools_menu,
            "FFmpeg build information...",
            self._show_ffmpeg_build_info,
            name="ffmpeg_info",
        )
        self._menu_action(
            tools_menu,
            "Install full FFmpeg build...",
            self._install_full_ffmpeg_build,
            name="ffmpeg_full",
        )
        tools_menu.addSeparator()
        self._menu_action(
            tools_menu,
            "Check for updates...",
            self.check_for_updates_manual,
            name="check_updates",
        )

        # ---- Help
        help_menu = bar.addMenu(trs("Help"))
        self._menu_action(
            help_menu,
            "User manual",
            lambda: QDesktopServices.openUrl(
                QUrl(f"https://github.com/{GITHUB_REPO}/blob/main/README.md")
            ),
            name="manual",
        )
        self._menu_action(
            help_menu,
            "GitHub releases",
            lambda: QDesktopServices.openUrl(QUrl(GITHUB_RELEASES_URL)),
            name="releases",
        )
        help_menu.addSeparator()
        self._menu_action(
            help_menu,
            "About FFBuilder",
            self._show_about_dialog,
            role=QAction.MenuRole.AboutRole,
            name="about",
        )
        self._update_menu_states()

    def _rebuild_menu_bar(self) -> None:
        self.menuBar().clear()
        self._build_menu_bar()

    # ------------------------------------------------------------------ recent files

    def _populate_recent_files_menu(self) -> None:
        menu = getattr(self, "_recent_files_menu", None)
        if menu is None:
            return
        menu.clear()
        settings = settings_manager.get_settings()
        recent = settings.get("recent_files", []) or []
        if not isinstance(recent, list):
            recent = []
        cleaned = [str(p) for p in recent if isinstance(p, str) and p.strip()][:10]
        if not cleaned:
            empty = menu.addAction(trs("No recent files"))
            empty.setEnabled(False)
            return
        for path in cleaned:
            action = menu.addAction(Path(path).name)
            action.setToolTip(path)
            action.setData(path)
            action.triggered.connect(
                lambda _checked=False, p=path: self._open_recent_file(p)
            )
        menu.addSeparator()
        clear_action = menu.addAction(trs("Clear recent files"))
        clear_action.triggered.connect(self._clear_recent_files)

    def _record_recent_files(self, paths: list[str]) -> None:
        if not paths:
            return
        settings = settings_manager.get_settings()
        existing = settings.get("recent_files", []) or []
        if not isinstance(existing, list):
            existing = []
        merged: list[str] = []
        new_paths: list[str] = []
        for raw in paths:
            path = str(raw or "").strip()
            if not path or not Path(path).exists():
                continue
            new_paths.append(path)
        for path in new_paths + [str(p) for p in existing if isinstance(p, str)]:
            if path and path not in merged:
                merged.append(path)
        merged = merged[:10]
        settings_manager.save_settings({"recent_files": merged})
        self._populate_recent_files_menu()

    def _open_recent_file(self, path: str) -> None:
        if not Path(path).exists():
            QMessageBox.warning(
                self,
                trs("File not found"),
                trs("The recent file no longer exists:\n{var}").replace(
                    "{var}", path, 1
                ),
            )
            self._remove_recent_file(path)
            return
        self._load_files([path])

    def _remove_recent_file(self, path: str) -> None:
        existing = settings_manager.get_settings().get("recent_files", []) or []
        if not isinstance(existing, list):
            existing = []
        filtered = [str(p) for p in existing if isinstance(p, str) and p != path]
        settings_manager.save_settings({"recent_files": filtered})
        self._populate_recent_files_menu()

    def _clear_recent_files(self) -> None:
        settings_manager.save_settings({"recent_files": []})
        self._populate_recent_files_menu()

    # ------------------------------------------------------------------ language / state

    def _menu_set_language(self, code: str) -> None:
        if code == get_language():
            return
        set_language(code)
        apply_language_to_app()
        self._rebuild_menu_bar()

    def _update_menu_states(self) -> None:
        actions = getattr(self, "_menu_action_map", {})
        if not actions:
            return
        has_files = bool(getattr(self, "files", []))
        queue_items = getattr(self, "_queue_items", []) or []
        active_item = getattr(self, "_queue_active_item", None)
        active = active_item is not None
        running = active or is_process_running(getattr(self, "_process", None))
        waiting = any(item.status in ("Waiting", "Deferred") for item in queue_items)
        has_done = any(item.status in ("Done", "Skipped") for item in queue_items)
        command_preview = getattr(self, "command_preview", None)
        has_command = bool(
            command_preview is not None
            and command_preview.toPlainText().strip()
        )

        for name in (
            "clear_files",
            "delete_file",
            "add_to_queue",
            "audio_analysis",
            "audio_swap",
        ):
            action = actions.get(name)
            if action is not None:
                action.setEnabled(has_files)
        if "copy_command" in actions:
            actions["copy_command"].setEnabled(has_command)
        if "run_convert" in actions:
            actions["run_convert"].setEnabled(has_files or running)
        if "start_queue" in actions:
            actions["start_queue"].setEnabled(waiting and not active)
        if "stop" in actions:
            actions["stop"].setEnabled(running)
        if "clear_queue" in actions:
            actions["clear_queue"].setEnabled(bool(queue_items) and not active)
        if "clear_done_queue" in actions:
            actions["clear_done_queue"].setEnabled(has_done)

    # ------------------------------------------------------------------ actions

    def _menu_show_tab(self, tab_widget) -> None:
        if getattr(self, "_ui_mode", "normal") == "easy":
            self._apply_ui_mode("normal", save=True)
        idx = self.builder_tabs.indexOf(tab_widget)
        if idx >= 0:
            self.builder_tabs.setCurrentIndex(idx)

    def _menu_run_or_convert(self) -> None:
        if getattr(self, "_ui_mode", "normal") == "easy":
            self._on_easy_convert_clicked()
        else:
            self._run_command()

    def _menu_add_to_queue(self) -> None:
        self._enqueue_current_file()
        self._menu_show_tab(self._ui.queueTab)

    def _menu_start_queue(self) -> None:
        self._start_queue()

    def _detect_content_aspect_ratio(self) -> None:
        paths = self._selected_media_paths()
        if not paths:
            QMessageBox.information(
                self,
                trs("Detect content aspect ratio"),
                trs("Select a video file first."),
            )
            return
        if getattr(self, "_content_aspect_worker", None) is not None:
            self._set_status(
                trs("Content aspect ratio detection is already running..."), 2500
            )
            return

        from app.gui_qt.main_window_parts import _ContentAspectWorker

        worker = _ContentAspectWorker(
            paths, self._ffmpeg_bin or "", self._ffprobe_bin or ""
        )
        worker.signals.progress.connect(self._on_content_aspect_progress)
        worker.signals.finished.connect(self._on_content_aspect_finished)
        self._content_aspect_worker = worker
        action = self._menu_action_map.get("content_aspect")
        if action is not None:
            action.setEnabled(False)
        self._set_status(trs("Detecting content aspect ratio..."), 0)
        self._thread_pool.start(worker)

    def _on_content_aspect_progress(self, index: int, total: int, filename: str) -> None:
        self._set_status(
            f"{trs('Detecting content aspect ratio...')} ({index}/{total}) {filename}",
            0,
        )

    def _on_content_aspect_finished(self, entries: object) -> None:
        self._content_aspect_worker = None
        action = getattr(self, "_menu_action_map", {}).get("content_aspect")
        if action is not None:
            action.setEnabled(True)
        lines: list[str] = []
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, dict):
                continue
            if not entry.get("ok"):
                lines.append(
                    f"{Path(str(entry.get('path', ''))).name}\n"
                    f"  Error: {entry.get('error', '')}"
                )
                continue
            r = entry.get("result") or {}
            bars = r.get("bars") or {}
            lines.append(
                f"{r.get('filename', '')}\n"
                f"  Source: {r.get('source_width')}x{r.get('source_height')}\n"
                f"  Content: {r.get('content_width')}x{r.get('content_height')} "
                f"at x={r.get('content_x')} y={r.get('content_y')}\n"
                f"  Bars: L{bars.get('left')} R{bars.get('right')} "
                f"T{bars.get('top')} B{bars.get('bottom')} ({r.get('method')})\n"
                f"  Real AR: {float(r.get('aspect', 0.0)):.4f}  ({r.get('ratio')})\n"
                f"  Crop filter: {r.get('crop_filter')}"
            )
        self._set_status(trs("Content aspect ratio detection complete"), 2500)
        success_entries = [
            entry
            for entry in (entries if isinstance(entries, list) else [])
            if isinstance(entry, dict) and entry.get("ok")
        ]
        box = QMessageBox(self)
        box.setWindowTitle(trs("Content aspect ratio"))
        box.setIcon(QMessageBox.Icon.Information)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        box.setText("\n\n".join(lines) if lines else trs("No video files could be analysed."))
        insert_clicked = {"value": False}
        if success_entries:
            insert_button = box.addButton(
                trs("Insert crop"), QMessageBox.ButtonRole.ActionRole
            )
            insert_button.clicked.connect(
                lambda _checked=False: insert_clicked.__setitem__("value", True)
            )
        box.addButton(QMessageBox.StandardButton.Ok)
        box.exec()
        if insert_clicked["value"]:
            self._insert_crop_from_result(success_entries)

    def _insert_crop_from_result(self, entries: list[dict]) -> None:
        if not entries:
            return
        current_path = str(self.current_file_info.get("path", "") or "")
        chosen = next(
            (entry for entry in entries if str(entry.get("path", "")) == current_path),
            entries[0],
        )
        crop_filter = str((chosen.get("result") or {}).get("crop_filter", "") or "")
        if not crop_filter:
            QMessageBox.warning(
                self, trs("Insert crop"), trs("No crop filter available.")
            )
            return

        if getattr(self, "_ui_mode", "normal") == "easy":
            self._apply_ui_mode("normal", save=True)
            idx = self.builder_tabs.indexOf(self.conversion_tab)
            if idx >= 0:
                self.builder_tabs.setCurrentIndex(idx)

        command = self.command_preview.toPlainText().strip()
        if not command:
            QMessageBox.information(
                self, trs("Insert crop"), trs("No command to edit.")
            )
            return

        from app.domain import cmd_macros
        from app.domain.command_edit import insert_crop_filter

        encoder = cmd_macros.expand_codec("{codec}", self._ffmpeg_bin or "")
        try:
            new_command = insert_crop_filter(command, crop_filter, encoder=encoder)
        except Exception as exc:
            QMessageBox.warning(self, trs("Insert crop"), str(exc))
            return

        self._set_command_text(new_command)
        self._on_command_text_edited()
        self._set_status(trs("Crop inserted into command"), 2500)

    def _show_ffmpeg_build_info(self) -> None:
        from app.services.ffmpeg.manager import ffmpeg_capabilities, find_binaries

        ffmpeg = getattr(self, "_ffmpeg_bin", None) or find_binaries()[0]
        if not ffmpeg:
            QMessageBox.warning(
                self, trs("FFmpeg missing"), trs("FFmpeg is not installed.")
            )
            return
        caps = ffmpeg_capabilities(ffmpeg)

        def _mark(ok: bool) -> str:
            return "✓" if ok else "✗"

        arch_text = ", ".join(caps.get("architectures") or []) or trs("unknown")
        lines = [
            f"<b>ffmpeg:</b> {ffmpeg}",
            f"<b>{trs('Version')}:</b> {caps.get('version', '')}",
            f"<b>{trs('Architecture')}:</b> {arch_text}",
            f"<b>zscale (HDR → SDR):</b> {_mark(bool(caps.get('zscale')))}",
            f"<b>subtitles / libass (burn-in):</b> {_mark(bool(caps.get('subtitles')))}",
            f"<b>drawtext (timecode):</b> {_mark(bool(caps.get('drawtext')))}",
        ]
        if caps.get("rosetta"):
            lines.append(
                "<br>"
                + trs(
                    "This FFmpeg binary is Intel-only and runs through Rosetta. Install the full native FFmpeg build for macOS 28 compatibility."
                )
            )
        missing = caps.get("missing", [])
        if missing:
            lines.append(
                "<br>"
                + trs(
                    "This FFmpeg build is missing: {var}. Some HDR / subtitle presets will not work. Use Tools → Install full FFmpeg build."
                ).replace("{var}", ", ".join(str(m) for m in missing), 1)
            )
        else:
            lines.append("<br>" + trs("Full build: all optional filters are available."))
        QMessageBox.information(
            self, trs("FFmpeg build information"), "<br>".join(lines)
        )

    def _install_full_ffmpeg_build(self) -> None:
        from app.gui_qt.dialogs.ffmpeg_installer_dialog import (
            run_ffmpeg_installer_dialog,
        )

        result = run_ffmpeg_installer_dialog(self, force_full=True)
        if result.get("ffmpeg") and result.get("ffprobe"):
            self.refresh_binary_paths(result.get("ffmpeg"), result.get("ffprobe"))
            self._update_menu_states()

    def _show_about_dialog(self) -> None:
        QMessageBox.about(
            self,
            trs("About FFBuilder"),
            (
                f"<b>FFBuilder</b> v{APP_VERSION}<br><br>"
                f"{trs('FFmpeg GUI for Windows and macOS with presets, command preview and conversion queue.')}"
                f"<br><br><a href='https://github.com/{GITHUB_REPO}'>"
                f"github.com/{GITHUB_REPO}</a>"
            ),
        )
