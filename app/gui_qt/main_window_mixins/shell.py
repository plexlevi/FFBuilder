"""Application shell behavior: updates, theming, layout persistence, and app-level events."""

from __future__ import annotations

import logging
from pathlib import Path

_log = logging.getLogger(__name__)

from PySide6.QtCore import QEvent, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication, QMessageBox

from app.gui_qt.main_window_parts import _UpdateCheckWorker
from app.services.ffmpeg.manager import find_binaries
from app.shared import settings as settings_manager
from app.shared.utils.theme import get_accent, init_accent, invalidate_cache, is_dark_mode
from app.shared.version import APP_VERSION, GITHUB_RELEASES_URL, GITHUB_REPO

_ROOT_DIR = Path(__file__).resolve().parents[3]


class ShellMixin:
    def _prewarm_imports(self) -> None:
        try:
            import app.gui_qt.dialogs.audio_analysis_dialog  # noqa: F401
        except Exception:
            pass

    def _maybe_check_for_updates(self) -> None:
        settings = settings_manager.get_settings()
        auto = settings.get("auto_check_updates", True)
        _log.debug("[UpdateCheck] _maybe_check_for_updates: auto=%s in_progress=%s", auto, self._update_check_in_progress)
        if not auto:
            return
        if self._update_check_in_progress:
            _log.warning("[UpdateCheck] Skipped – already in progress (possible stuck state)")
            return

        self._update_check_in_progress = True
        worker = _UpdateCheckWorker(GITHUB_REPO, getattr(self, "_effective_version", APP_VERSION))
        worker.signals.finished.connect(self._on_update_check_finished)
        self._update_check_worker = worker
        # Safety watchdog: if the worker never responds in 20s, reset the flag
        QTimer.singleShot(20_000, self._update_check_watchdog)
        _log.debug("[UpdateCheck] Worker started")
        self._thread_pool.start(worker)

    def _update_check_watchdog(self) -> None:
        """Reset stuck in_progress flag if the worker never delivered a result."""
        if self._update_check_in_progress:
            _log.error("[UpdateCheck] WATCHDOG: worker did not finish in 20s – resetting in_progress flag")
            self._update_check_in_progress = False
            self._update_check_forced = False
            self._update_check_worker = None
            self._set_status("⚠️ Frissítés keresése sikertelen (időtúllépés)", 6000)

    def check_for_updates_manual(self) -> None:
        """Manuális frissítés-keresés – kihagyott verziót is megmutatja."""
        _log.debug("[UpdateCheck] Manual check requested. in_progress=%s", self._update_check_in_progress)
        self._update_check_forced = True
        if self._update_check_in_progress:
            self._set_status("🔄 Frissítés keresése folyamatban...", 3000)
            return
        self._update_check_in_progress = True
        self._set_status("🔄 Frissítés keresése...", 0)
        worker = _UpdateCheckWorker(GITHUB_REPO, getattr(self, "_effective_version", APP_VERSION))
        worker.signals.finished.connect(self._on_update_check_finished)
        self._update_check_worker = worker
        # Safety watchdog: if the worker never responds in 20s, reset the flag
        QTimer.singleShot(20_000, self._update_check_watchdog)
        _log.debug("[UpdateCheck] Manual worker started")
        self._thread_pool.start(worker)

    def _on_update_check_finished(self, payload: dict) -> None:
        forced = getattr(self, "_update_check_forced", False)
        _log.debug("[UpdateCheck] _on_update_check_finished: ok=%s forced=%s update_available=%s error=%s",
                   payload.get("ok"), forced, payload.get("update_available"), payload.get("error"))
        self._update_check_forced = False
        self._update_check_in_progress = False
        self._update_check_worker = None  # Release reference; safe: signal already delivered
        if not payload.get("ok"):
            _log.warning("[UpdateCheck] Check failed: %s", payload.get("error"))
            if getattr(self, "_update_check_retries_left", 0) > 0:
                self._update_check_retries_left -= 1
                _log.debug("[UpdateCheck] Scheduling retry, retries_left=%s", self._update_check_retries_left)
                QTimer.singleShot(30_000, self._maybe_check_for_updates)
            return
        if not payload.get("update_available"):
            # Silently confirm in status bar so the user can see the check ran
            latest = str(payload.get("latest_version", "")).strip()
            if latest:
                self._set_status(f"✓ Naprakész (v{latest})", 4000)
            return

        latest_version = str(payload.get("latest_version", "")).strip()
        if not latest_version:
            return

        settings = settings_manager.get_settings()
        skipped = str(settings.get("skip_update_version", "")).strip()
        if skipped == latest_version and not forced:
            self._set_status(f"ℹ️ v{latest_version} kihagyva", 3000)
            return

        html_url = str(payload.get("html_url", "")).strip() or GITHUB_RELEASES_URL

        _log.debug("[UpdateCheck] Scheduling update dialog (latest=%s)", latest_version)
        QTimer.singleShot(0, lambda: self._show_update_dialog(latest_version, html_url))

    def _show_update_dialog(self, latest_version: str, html_url: str) -> None:
        try:
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Icon.Information)
            msg.setWindowTitle("Frissítés elérhető")
            msg.setTextFormat(Qt.TextFormat.RichText)
            msg.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            text = (
                f"<b>Új verzió érhető el: v{latest_version}</b><br>"
                f"Jelenlegi verzió: v{APP_VERSION}<br><br>"
                f'<a href="{html_url}">Megnyitás GitHubon</a><br><br>'
                "Mit szeretnél tenni?"
            )
            msg.setText(text)

            chosen = {"value": None}
            download_btn = msg.addButton("Letöltés", QMessageBox.ButtonRole.AcceptRole)
            try:
                _ah, _ar, _ag, _ab = get_accent()
                _accent = QColor(_ah)
                _darker = _accent.darker(120)
                _lighter = _accent.lighter(115)
                download_btn.setStyleSheet(
                    "QPushButton {"
                    f" background-color: {_accent.name()};"
                    " color: #ffffff;"
                    f" border: 1px solid {_darker.name()};"
                    " border-radius: 6px;"
                    " font-weight: 600;"
                    " padding: 6px 12px;"
                    "}"
                    f"QPushButton:hover {{ background-color: {_lighter.name()}; }}"
                    f"QPushButton:pressed {{ background-color: {_darker.name()}; }}"
                )
            except Exception:
                _log.exception("[UpdateCheck] Failed to style download button")

            later_btn = msg.addButton("Később", QMessageBox.ButtonRole.RejectRole)
            skip_btn = msg.addButton("Verzió kihagyása", QMessageBox.ButtonRole.DestructiveRole)
            download_btn.clicked.connect(lambda _checked=False: chosen.__setitem__("value", "download"))
            later_btn.clicked.connect(lambda _checked=False: chosen.__setitem__("value", "later"))
            skip_btn.clicked.connect(lambda _checked=False: chosen.__setitem__("value", "skip"))
            msg.setDefaultButton(download_btn)
            self.raise_()
            self.activateWindow()
            _log.debug("[UpdateCheck] Showing update dialog")
            msg.exec()

            # Compare via button signals: clickedButton() wrappers may be
            # recreated while the dialog is running (localization filter).
            if chosen["value"] == "download":
                settings_manager.save_settings({"skip_update_version": ""})
                QDesktopServices.openUrl(QUrl(html_url))
                return
            if chosen["value"] == "skip":
                settings_manager.save_settings({"skip_update_version": latest_version})
                self._set_status(f"ℹ️ v{latest_version} frissítés elrejtve", 3500)
                return
            if chosen["value"] == "later":
                self._set_status(f"ℹ️ Új verzió: v{latest_version}", 3500)
        except Exception:
            _log.exception("[UpdateCheck] Exception in _show_update_dialog")

    def refresh_binary_paths(self, ffmpeg: str | None = None, ffprobe: str | None = None) -> None:
        """Refresh cached ffmpeg/ffprobe paths after runtime install changes."""
        if ffmpeg and ffprobe:
            self._ffmpeg_bin, self._ffprobe_bin = ffmpeg, ffprobe
        else:
            self._ffmpeg_bin, self._ffprobe_bin = find_binaries(refresh=True)
        self._update_hardware_status()

    def _apply_theme_palette(self) -> None:
        styles_dir = _ROOT_DIR / "assets" / "styles"
        common_qss = styles_dir / "common.qss"
        themed_qss = styles_dir / ("dark.qss" if is_dark_mode() else "light.qss")

        style_chunks: list[str] = []
        for style_file in (common_qss, themed_qss):
            if style_file.exists():
                style_chunks.append(style_file.read_text(encoding="utf-8"))

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet("\n".join(style_chunks))
        else:
            self.setStyleSheet("\n".join(style_chunks))

    def _apply_accent_styles(self) -> None:
        _ah, _ar, _ag, _ab = get_accent()
        _accent = QColor(_ah)
        _darker = _accent.darker(120)
        _lighter = _accent.lighter(115)
        self.run_command_button.setStyleSheet(
            f"QPushButton {{ background: {_accent.name()}; color: #ffffff;"
            f" border: 1px solid {_darker.name()}; border-radius: 6px;"
            f" font-weight: 600; min-width: 88px; padding: 4px 8px; }}"
            f" QPushButton:hover {{ background: {_lighter.name()}; }}"
            f" QPushButton:pressed {{ background: {_darker.name()}; }}"
        )

    def _apply_platform_icons(self) -> None:
        icon_dir = _ROOT_DIR / "assets" / "icons" / ("dark" if is_dark_mode() else "light")

        def _load_icon(file_name: str) -> QIcon:
            path = icon_dir / file_name
            if not path.exists():
                return QIcon()
            return QIcon(str(path))

        app_icon = _load_icon("app.svg")
        if app_icon.isNull():
            app_icon = QIcon(str(_ROOT_DIR / "assets" / "icons" / "app.svg"))
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)

    def _on_system_theme_changed(self, *_args) -> None:
        app = QApplication.instance()
        if app is not None:
            init_accent(app.palette().color(QPalette.ColorRole.Highlight))
        invalidate_cache()
        self._apply_theme_palette()
        self._apply_platform_icons()
        self._apply_accent_styles()
        self._update_command_mode_visual()

    def eventFilter(self, watched, event):
        event_type = event.type()
        if watched is QApplication.instance() and event_type in {
            QEvent.Type.ApplicationPaletteChange,
            QEvent.Type.PaletteChange,
            QEvent.Type.ThemeChange,
        }:
            QTimer.singleShot(0, self._on_system_theme_changed)

        if watched is self:
            if event_type == QEvent.Resize:
                if settings_manager.get_settings().get("save_pane_sizes", True):
                    self._layout_save_timer.start(180)
            elif event_type == QEvent.Close:
                self._save_layout_settings()
                self._save_queue_state()
            elif event_type == QEvent.DragEnter:
                if event.mimeData().hasUrls():
                    event.acceptProposedAction()
            elif event_type == QEvent.Drop:
                urls = event.mimeData().urls()
                paths = [u.toLocalFile() for u in urls if u.isLocalFile()]
                if paths:
                    self._load_files(paths)
        return super().eventFilter(watched, event)

    def _on_splitter_changed(self, _pos: int, _index: int) -> None:
        if settings_manager.get_settings().get("save_pane_sizes", True):
            self._layout_save_timer.start(120)

    def _apply_saved_layout(self) -> None:
        settings = settings_manager.get_settings()
        size = str(settings.get("window_size", "1140x760"))
        if "x" in size:
            try:
                w, h = size.split("x", 1)
                self.resize(int(w), int(h))
            except Exception:
                self.resize(1140, 760)

        if not settings.get("save_pane_sizes", True):
            return

        def _parse_sizes(text: str, fallback: list[int]) -> list[int]:
            try:
                vals = [int(part.strip()) for part in str(text).split(",") if part.strip()]
                if len(vals) >= 2:
                    return vals[:2]
            except Exception:
                pass
            return fallback

        h_sizes = _parse_sizes(settings.get("splitter_main_horizontal", "320,820"), [320, 820])
        v_sizes = _parse_sizes(settings.get("splitter_main_vertical", "560,260"), [560, 260])
        cv_sizes = _parse_sizes(
            settings.get("splitter_conversion_vertical", "400,300"), [400, 300]
        )
        fm_sizes = _parse_sizes(settings.get("splitter_files_metadata", "300,240"), [300, 240])
        td_sizes = _parse_sizes(settings.get("splitter_templates_details", "260,260"), [260, 260])
        if self.main_h_splitter.count() >= 2:
            self.main_h_splitter.setSizes(h_sizes)
        if self.conversion_v_splitter.count() >= 2:
            self.conversion_v_splitter.setSizes(cv_sizes)
        self.files_meta_splitter.setSizes(fm_sizes)
        self.templates_details_splitter.setSizes(td_sizes)

    def _save_layout_settings(self) -> None:
        # Do not overwrite the normal-mode splitter sizes while the easy page
        # is shown (its widgets are hidden, so their sizes would be zero).
        if getattr(self, "_ui_mode", "normal") == "easy":
            return
        settings = settings_manager.get_settings()
        if not settings.get("save_pane_sizes", True):
            return

        h_sizes = self.main_h_splitter.sizes()
        cv_sizes = self.conversion_v_splitter.sizes()
        fm_sizes = self.files_meta_splitter.sizes()
        td_sizes = self.templates_details_splitter.sizes()
        data = {
            "window_size": f"{self.width()}x{self.height()}",
            "splitter_conversion_vertical": ",".join(str(v) for v in cv_sizes[:2]),
            "splitter_files_metadata": ",".join(str(v) for v in fm_sizes[:2]),
            "splitter_templates_details": ",".join(str(v) for v in td_sizes[:2]),
        }
        if self.main_h_splitter.count() >= 2:
            data["splitter_main_horizontal"] = ",".join(str(v) for v in h_sizes[:2])
        settings_manager.save_settings(data)
