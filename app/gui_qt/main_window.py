#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Qt main window for FFBuilder."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QProcess, QTimer, QThreadPool
from app.gui_qt.ui.ui_main_window import Ui_MainWindow
from app.shared.i18n import trs
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTreeWidget,
)

from app.domain import cmd_macros
from app.domain.file_types import format_file_size
from app.services.ffmpeg.manager import find_binaries
from app.gui_qt.main_window_mixins import (
    EasyModeMixin,
    FileMetadataMixin,
    LogTabMixin,
    MenuBarMixin,
    QueueFlowMixin,
    RunFlowMixin,
    ShellMixin,
    TemplateCategoryMixin,
    MenuBarMixin,
    UiWiringMixin,
)
from app.gui_qt.main_window_parts import (
    _ConversionQueueItem,
    _EtaEstimator,
    _HardwareStatusWorker,
    _LoudnessWorker,
    _MetadataWorker,
    clear_status_display,
    is_process_running,
    resolve_notification_sound_path,
    set_status_display,
)
from app.shared import settings as settings_manager
from app.shared.version import APP_VERSION, app_window_title
from app.shared.utils.sound_utils import play_sound
from app.templates.template_repository import TemplateManager

_ROOT_DIR = Path(__file__).resolve().parents[2]

def _quote_if_needed(value: str) -> str:
    return cmd_macros.quote_if_needed(value)


class MainWindow(
    EasyModeMixin,
    UiWiringMixin,
    FileMetadataMixin,
    LogTabMixin,
    QueueFlowMixin,
    RunFlowMixin,
    ShellMixin,
    TemplateCategoryMixin,
    MenuBarMixin,
    QMainWindow,
):
    """Qt main window for FFBuilder."""

    def __init__(self, effective_version: str | None = None) -> None:
        super().__init__()
        self._ui = Ui_MainWindow()
        self._ui.setupUi(self)
        self.setWindowTitle(app_window_title())

        self._effective_version: str = effective_version or APP_VERSION

        self.files: list[dict] = []
        self._file_index_by_path: dict[str, int] = {}
        self.current_file_info: dict = {}
        self._template_manager = TemplateManager()
        self._current_template_idx: int | None = None
        self._active_preset: dict | None = None
        self._command_manual: bool = False
        self._command_updating: bool = False
        self._command_input_snapshot: str = ""
        self._command_output_snapshot: str = ""
        self._process: QProcess | None = None
        self._ffmpeg_bin, self._ffprobe_bin = find_binaries()
        self._layout_save_timer = QTimer()
        self._layout_save_timer.setSingleShot(True)
        self._layout_save_timer.timeout.connect(self._save_layout_settings)
        self._status_clear_timer = QTimer()
        self._status_clear_timer.setSingleShot(True)
        self._status_clear_timer.timeout.connect(self._on_status_clear_timer)
        self._applying_template_move = False
        self._user_stopped = False
        self._run_duration_seconds = 0.0
        self._run_active_filename: str = ""
        self._stderr_buffer = ""
        self._stdout_buffer = ""
        self._ffmpeg_full_log = ""
        self._eta_estimator = _EtaEstimator()
        self._thread_pool = QThreadPool.globalInstance()
        self._hardware_status_worker: _HardwareStatusWorker | None = None
        self._hardware_profile = None
        self._hardware_encoders: set[str] = set()
        self._queue_items: list[_ConversionQueueItem] = []
        self._queue_active_item: _ConversionQueueItem | None = None
        self._queue_next_id = 1
        self._queue_overwrite_approved: set[int] = set()
        self._queue_tree_widget: QTreeWidget | None = None
        self._queue_status_label: QLabel | None = None
        self._queue_start_button: QPushButton | None = None
        self._queue_stop_button: QPushButton | None = None
        self._queue_clear_button: QPushButton | None = None
        self._queue_clear_done_button: QPushButton | None = None
        self._pending_loudness_paths: set[str] = set()
        self._loudness_progress: dict[str, float] = {}
        self._manual_analysis_paths: set[str] = set()
        self._pending_graph_saves: dict[str, str] = {}
        self._graph_save_total = 0
        self._graph_save_done = 0
        self._graph_save_failed = 0
        self._auto_run_command: str | None = None
        self._queue_pending_start: bool = False
        self._pending_original_deletions: list[dict] = []
        self._delete_prompt_active: bool = False
        self._queue_auto_start_scheduled: bool = False
        self._active_run_io: dict = {}
        self._pending_metadata_paths: set[str] = set()
        self._file_thumbnails: dict[str, object] = {}
        self._pending_thumbnail_paths: set[str] = set()
        self._update_check_in_progress = False
        self._update_check_forced = False
        self._update_check_retries_left = 2
        self._update_check_worker: _UpdateCheckWorker | None = None
        self._update_download_worker = None
        self._update_progress_dialog = None

        self._wire_widgets()
        self._build_queue_panel()
        self._build_log_panel()
        self._build_easy_mode()
        self._purge_old_log_entries()
        self._load_queue_state()
        self._apply_theme_palette()
        self._apply_platform_icons()
        app_widget = QApplication.instance()
        if app_widget is not None:
            app_widget.styleHints().colorSchemeChanged.connect(self._schedule_theme_refresh)
            app_widget.installEventFilter(self)
            app_widget.aboutToQuit.connect(
                lambda: self._save_queue_state(immediate=True)
            )
        self._populate_output_formats()
        self._load_templates()
        self._build_menu_bar()
        self._update_hardware_status()
        self._apply_saved_layout()
        self._refresh_command()
        self._apply_ui_mode(
            str(settings_manager.get_settings().get("ui_mode", "easy")),
            save=False,
        )
        self.installEventFilter(self)
        self.setAcceptDrops(True)

        QTimer.singleShot(1400, self._maybe_check_for_updates)

    def _update_hardware_status(self) -> None:
        self.hardware_status_label.setProperty("_i18n_text", "Detecting hardware...")
        self.hardware_status_label.setText(trs("Detecting hardware..."))
        worker = _HardwareStatusWorker(ffmpeg_bin=self._ffmpeg_bin)
        worker.signals.finished.connect(self._on_hardware_status_ready)
        self._hardware_status_worker = worker
        self._thread_pool.start(worker)

    def _on_hardware_status_ready(self, text: str, payload: object = None) -> None:
        self.hardware_status_label.setProperty("_i18n_text", text)
        self.hardware_status_label.setText(trs(text))
        payload_dict = payload if isinstance(payload, dict) else {}
        self._hardware_profile = payload_dict.get("profile")
        self._hardware_encoders = set(payload_dict.get("encoders") or [])
        self._hardware_status_worker = None
        if hasattr(self, "_refresh_easy_hardware_state"):
            self._refresh_easy_hardware_state()

    def _on_browse_files(self) -> None:
        start_dir = settings_manager.get_settings().get("last_open_dir", "") or ""
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            trs("Open file(s)"),
            start_dir,
            "Media files (*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm *.m4v *.mpeg *.mpg *.mp3 *.wav *.ogg *.aac *.flac *.m4a *.wma *.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff *.gif);;All files (*.*)",
        )
        if not paths:
            return
        settings_manager.save_settings({"last_open_dir": str(Path(paths[0]).parent)})
        self._load_files(paths)

    def _load_files(self, paths: list[str]) -> None:
        if not self._ffprobe_bin:
            # The installer may have completed after window initialization.
            self.refresh_binary_paths()

        if not self._ffprobe_bin:
            QMessageBox.warning(self, trs("FFprobe missing"), trs("ffprobe not found, file metadata cannot be loaded."))
            return

        known_paths = set(self._file_index_by_path)
        new_paths: list[str] = []
        for path in paths:
            if path in known_paths:
                continue
            known_paths.add(path)
            new_paths.append(path)
        if not new_paths:
            return
        first_new_row = len(self.files)

        for path in new_paths:
            info = self._minimal_info(path, loading=True)
            self._file_index_by_path[path] = len(self.files)
            self.files.append(info)
            self.files_list_widget.addItem(self._make_files_list_item(info))
            self._start_metadata_load(path)

        self._update_files_status_label()
        # Select only the freshly added files (so e.g. adding 2 files to an
        # existing list leaves exactly those last two selected).
        self.files_list_widget.clearSelection()
        for row in range(first_new_row, len(self.files)):
            item = self.files_list_widget.item(row)
            if item is not None:
                item.setSelected(True)
        if self.files:
            self.files_list_widget.setCurrentRow(len(self.files) - 1)
        self._update_clear_files_button()
        self._refresh_file_list_items()
        if hasattr(self, "_record_recent_files"):
            self._record_recent_files(new_paths)
        # Loading (or dropping) files always brings the Conversion tab forward.
        conversion_idx = self.builder_tabs.indexOf(self.conversion_tab)
        if conversion_idx >= 0 and self.builder_tabs.currentIndex() != conversion_idx:
            self.builder_tabs.setCurrentIndex(conversion_idx)

    def _minimal_info(self, path: str, loading: bool = False) -> dict:
        size_text = "unknown"
        try:
            size_text = format_file_size(os.path.getsize(path))
        except OSError:
            pass

        info = {
            "path": path,
            "filename": Path(path).name,
            "size": size_text,
        }
        if loading:
            info["__loading__"] = True
        return info

    def _start_metadata_load(self, file_path: str) -> None:
        if not file_path or not self._ffprobe_bin:
            return
        if file_path in self._pending_metadata_paths:
            return

        self._pending_metadata_paths.add(file_path)
        worker = _MetadataWorker(file_path, self._ffprobe_bin, self._ffmpeg_bin)
        worker.signals.finished.connect(self._on_metadata_load_finished)
        self._thread_pool.start(worker)

    def _on_metadata_load_finished(self, file_path: str, info: dict) -> None:
        self._pending_metadata_paths.discard(file_path)

        idx = self._file_index_by_path.get(file_path, -1)
        if idx < 0:
            return

        info.pop("__loading__", None)
        self.files[idx] = info
        self._update_file_row_at(idx)
        if info.get("video_streams"):
            self._start_thumbnail_load(file_path, info)

        if self.files_list_widget.currentRow() == idx:
            self.current_file_info = info
            self._render_metadata(info)
            self._refresh_output_path_from_input()
            self._refresh_command()
            self._refresh_queue_controls()

        if settings_manager.get_settings().get("auto_ebu_analysis", True):
            self._start_loudness_analysis(file_path, info)

        if (
            getattr(self, "_ui_mode", "normal") == "easy"
            and hasattr(self, "_sync_easy_state")
        ):
            self._sync_easy_state()

    def _start_loudness_analysis(self, file_path: str, base_info: dict) -> None:
        if not self._ffmpeg_bin or not file_path:
            return
        if str(base_info.get("audio", "")) == "no audio":
            return
        if file_path in self._pending_loudness_paths:
            return

        # Ha a teljes audió analízis dialógus már lefutott erre a fájlra,
        # nincs szükség külön LoudnessWorker-re — az eredményt a cache-ből vesszük.
        try:
            from app.gui_qt.dialogs.audio_analysis_dialog import get_cached_result
            cached = get_cached_result(file_path)
            if cached is not None:
                enriched = dict(base_info)
                enriched.update({
                    "lufs": cached.integrated,
                    "lra": cached.loudness_range,
                    "true_peak": cached.true_peak_max,
                    "loudness_gate": "N/A",
                })
                self._on_loudness_analysis_finished(file_path, enriched)
                return
        except Exception:
            pass

        from app.gui_qt.dialogs.audio_analysis_dialog import _PENDING_PATHS
        _PENDING_PATHS.add(file_path)
        self._pending_loudness_paths.add(file_path)
        self._loudness_progress[file_path] = 0.0
        self._update_files_status_label()
        self._update_loudness_progress_bar()
        worker = _LoudnessWorker(file_path, base_info, self._ffmpeg_bin, self._ffprobe_bin)
        worker.signals.progress.connect(self._on_loudness_analysis_progress)
        worker.signals.finished.connect(self._on_loudness_analysis_finished)
        self._thread_pool.start(worker)

    def _on_loudness_analysis_progress(self, file_path: str, progress: float) -> None:
        if file_path not in self._pending_loudness_paths:
            return
        self._loudness_progress[file_path] = max(0.0, min(1.0, float(progress)))
        self._update_loudness_progress_bar()
        self._update_manual_analysis_status()

    def _update_manual_analysis_status(self) -> None:
        """Show the on-demand analysis progress in the status bar."""
        pending = [
            path
            for path in self._manual_analysis_paths
            if path in self._pending_loudness_paths
        ]
        if not pending:
            return
        if len(pending) == 1:
            pct = int(round(self._loudness_progress.get(pending[0], 0.0) * 100))
            text = trs("Audio analysis: {var}%").replace("{var}", str(pct))
        else:
            avg = sum(self._loudness_progress.get(path, 0.0) for path in pending) / len(pending)
            pct = int(round(max(0.0, min(1.0, avg)) * 100))
            text = (
                trs("Audio analysis ({var} files): {pct}%")
                .replace("{var}", str(len(pending)))
                .replace("{pct}", str(pct))
            )
        self.files_status_label.setText(text)

    def _apply_cached_audio_analysis(self, file_path: str) -> None:
        """Apply an already cached analysis to the metadata of a file."""
        from app.gui_qt.dialogs.audio_analysis_dialog import (
            build_file_info_patch,
            get_all_cached_results,
        )

        cached = get_all_cached_results(file_path)
        if not cached:
            return
        patch = build_file_info_patch(cached[0])
        idx = self._file_index_by_path.get(file_path, -1)
        if idx < 0:
            return
        updated = dict(self.files[idx])
        updated.update(patch)
        self.files[idx] = updated
        self._update_file_row_at(idx)
        if self.files_list_widget.currentRow() == idx:
            self.current_file_info = updated
            self._render_metadata(updated)
            self._refresh_command()
            self._refresh_queue_controls()

    def _start_manual_audio_analysis(self, file_path: str, info: dict) -> bool:
        """Run the full audio analysis in the background on demand.

        Returns True while an analysis is running for the file.
        """
        from app.gui_qt.dialogs.audio_analysis_dialog import get_all_cached_results

        if not self._ffmpeg_bin:
            self._set_status(trs("Audio analysis unavailable"), 2500)
            return False
        if str(info.get("audio", "")) == "no audio":
            self._set_status(trs("No audio track found"), 2500)
            return False

        self._manual_analysis_paths.add(file_path)
        if file_path in self._pending_loudness_paths:
            self._update_manual_analysis_status()
            return True

        if get_all_cached_results(file_path):
            self._apply_cached_audio_analysis(file_path)
            self._manual_analysis_paths.discard(file_path)
            self._set_status(trs("Audio analysis already available"), 2500)
            return False

        self._start_loudness_analysis(file_path, info)
        if file_path in self._pending_loudness_paths:
            self._update_manual_analysis_status()
            return True
        self._manual_analysis_paths.discard(file_path)
        return False

    def _on_loudness_analysis_finished(self, file_path: str, enriched_info: dict) -> None:
        is_manual = file_path in self._manual_analysis_paths
        self._manual_analysis_paths.discard(file_path)
        self._pending_loudness_paths.discard(file_path)
        self._loudness_progress.pop(file_path, None)

        idx = self._file_index_by_path.get(file_path, -1)
        if idx >= 0:
            self.files[idx] = enriched_info
            self._update_file_row_at(idx)
            if self.files_list_widget.currentRow() == idx:
                self.current_file_info = enriched_info
                self._render_metadata(enriched_info)
                self._refresh_command()

        self._update_files_status_label()
        self._update_loudness_progress_bar()

        graph_save_started = self._maybe_save_pending_graph(file_path)

        if is_manual and not graph_save_started and not self._pending_graph_saves:
            if self._manual_analysis_paths:
                self._update_manual_analysis_status()
            else:
                from app.gui_qt.dialogs.audio_analysis_dialog import get_all_cached_results

                if get_all_cached_results(file_path):
                    self._set_status(trs("Audio analysis complete"), 2500)
                else:
                    self._set_status(trs("Audio analysis failed"), 3000)

        if not self._pending_loudness_paths and self._auto_run_command:
            cmd = self._auto_run_command
            self._auto_run_command = None
            prepared = self._prepare_run_command(cmd)
            if prepared is not None:
                self._execute_run(prepared)

    def _maybe_save_pending_graph(self, file_path: str) -> bool:
        """Save the graph of a file that was waiting for its analysis."""
        out_path = self._pending_graph_saves.pop(file_path, None)
        if not out_path:
            return False

        from app.gui_qt.dialogs.audio_analysis_dialog import get_all_cached_results

        cached = get_all_cached_results(file_path)
        if cached and self._write_loudness_graph(cached[0], out_path):
            self._graph_save_done += 1
        else:
            self._graph_save_failed += 1

        if not self._pending_graph_saves:
            self._finish_graph_saves()
        return True

    def _write_loudness_graph(self, result, out_path: str) -> bool:
        """Render and save one loudness graph as a PNG."""
        try:
            from app.gui_qt.dialogs.audio_analysis_dialog import LoudnessGraphWidget

            widget = LoudnessGraphWidget(result)
            pix = widget.render_to_pixmap(3508, 2481)
            widget.deleteLater()
            return bool(pix.save(out_path, "PNG"))
        except Exception:
            return False

    def _finish_graph_saves(self) -> None:
        done = self._graph_save_done
        failed = self._graph_save_failed
        self._graph_save_total = 0
        if failed:
            text = (
                trs("Audio graphs saved: {ok}, failed: {failed}")
                .replace("{ok}", str(done))
                .replace("{failed}", str(failed))
            )
        else:
            text = trs("Audio graphs saved: {var}").replace("{var}", str(done))
        self._set_status(text, 5000)

    def _update_loudness_progress_bar(self) -> None:
        pending = list(self._pending_loudness_paths)
        if not pending:
            self.loudness_progress_bar.setRange(0, 100)
            self.loudness_progress_bar.setVisible(False)
            self.loudness_progress_bar.setValue(0)
            self.loudness_progress_bar.setFormat(trs("EBU: %p%"))
            return

        avg = sum(self._loudness_progress.get(path, 0.0) for path in pending) / float(len(pending))
        pct = int(max(0.0, min(1.0, avg)) * 100)
        self.loudness_progress_bar.setVisible(True)
        self.loudness_progress_bar.setTextVisible(True)
        if pct <= 0:
            self.loudness_progress_bar.setRange(0, 0)
            self.loudness_progress_bar.setFormat(trs("EBU analysis ({var} files): %p%").replace("{var}", str(len(pending))))
        else:
            self.loudness_progress_bar.setRange(0, 100)
            self.loudness_progress_bar.setValue(pct)
            self.loudness_progress_bar.setFormat(trs("EBU analysis ({var} files): %p%").replace("{var}", str(len(pending))))

    def _update_files_status_label(self) -> None:
        file_count = len(self.files)
        if file_count <= 0:
            self.files_status_label.setProperty("i18n_template", "No files loaded")
            self.files_status_label.setProperty("i18n_args", [])
            self.files_status_label.setText(trs("No files loaded"))
            return
        self.files_status_label.setProperty("i18n_template", "{var} files loaded")
        self.files_status_label.setProperty("i18n_args", [file_count])
        self.files_status_label.setText(trs("{var} files loaded").replace("{var}", str(file_count)))

    def _on_status_clear_timer(self) -> None:
        if is_process_running(self._process):
            return
        clear_status_display(self.run_progress)

    def _set_status(self, text: str, timeout_ms: int = 0) -> None:
        set_status_display(self.run_progress, self._status_clear_timer, text, timeout_ms)

    def _play_notification_sound(self, kind: str) -> None:
        settings = settings_manager.get_settings()
        sound_path = resolve_notification_sound_path(_ROOT_DIR, kind, settings)
        if sound_path:
            play_sound(sound_path)

