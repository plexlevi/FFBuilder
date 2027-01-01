"""Application menu bar (native macOS menu bar / in-window Windows menu)."""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import QMessageBox

from app.shared.i18n import trs
from app.shared.version import APP_VERSION, GITHUB_RELEASES_URL, GITHUB_REPO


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
        self._menu_action_map: dict[str, QAction] = {}
        bar = self.menuBar()

        # ---- File
        file_menu = bar.addMenu(trs("File"))
        self._menu_action(
            file_menu,
            "Open files...",
            self._on_browse_files,
            QKeySequence.StandardKey.Open,
            name="open_files",
        )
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
