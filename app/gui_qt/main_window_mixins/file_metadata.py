"""File-list and metadata panel workflow extracted from MainWindow."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHeaderView,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QTreeWidgetItem,
)

from app.domain import command_size_estimator, video_concat
from app.domain.file_types import is_image_path
from app.gui_qt.easy.easy_presets import format_estimated_size
from app.gui_qt.main_window_parts import (
    _ThumbnailWorker,
    build_metadata_columns,
    compute_output_path_with_suffix,
    default_file_info_save_path,
    delete_files_by_rows,
    find_available_output_path,
    normalized_output_format,
    resolve_audio_analysis_request,
    resolve_current_file_info_text,
    resolve_file_rows_for_deletion,
    resolve_selected_file_for_open,
    resolve_selected_file_info,
    remove_paths_from_loudness_state,
)
from app.gui_qt.main_window_parts.file_list_delegate import (
    ROLE_FILENAME,
    ROLE_HAS_VIDEO,
    ROLE_META1,
    ROLE_META2,
    ROLE_PATH,
    ROLE_THUMBNAIL,
    ROW_HEIGHT,
)
from app.shared.i18n import trs

_META_FIELDS = [
    ("Path", "path"),
    ("Size", "size"),
    ("Duration", "duration"),
    ("Title", "meta_title"),
    ("Date", "meta_date"),
    ("Encoder", "meta_encoder"),
    ("Comment", "meta_comment"),
    ("Resolution", "resolution"),
    ("Video BR", "video_bitrate"),
    ("FPS", "fps"),
    ("Field order", "field_order"),
    ("Aspect ratio", "aspect_ratio"),
    ("Video codec", "codec"),
    ("Profile", "profile"),
    ("Level", "level"),
    ("Bit depth", "bit_depth"),
    ("Pixel fmt", "color"),
    ("Color space", "color_space"),
    ("Color primaries", "color_primaries"),
    ("Color transfer", "color_transfer"),
    ("HDR", "hdr"),
    ("Video title", "video_title"),
    ("Video lang", "video_language"),
    ("Audio", "audio"),
    ("Audio BR", "audio_bitrate"),
    ("Audio Sample Rate", "audio_sample_rate"),
    ("Audio Bit Depth", "audio_bit_depth"),
    ("Audio Channels", "audio_channels"),
    ("Audio Layout", "audio_channel_layout"),
    ("Audio Language", "audio_language"),
    ("Audio Title", "audio_title"),
    ("Audio LUFS", "lufs"),
    ("Audio LRA", "lra"),
    ("Audio True Peak", "true_peak"),
    ("Audio Loudness Gate", "loudness_gate"),
    ("Container", "container_format"),
    ("Total BR", "bitrate"),
]

_LOUDNESS_KEYS = {"lufs", "lra", "true_peak", "loudness_gate"}

# Trimmed metadata set for Easy mode: only the important fields.
_EASY_META_FIELDS = [
    ("Path", "path"),
    ("Size", "size"),
    ("Duration", "duration"),
    ("Resolution", "resolution"),
    ("Video codec", "codec"),
    ("FPS", "fps"),
    ("Audio", "audio"),
    ("Audio BR", "audio_bitrate"),
]


_CODEC_DISPLAY = {
    "H264": "H.264",
    "AVC": "H.264",
    "AVC1": "H.264",
    "H265": "H.265",
    "HEVC": "H.265",
    "H265HEVC": "H.265",
    "VP9": "VP9",
    "VP8": "VP8",
    "AV1": "AV1",
    "PRORES": "ProRes",
    "MPEG4": "MPEG-4",
    "MPEG2VIDEO": "MPEG-2",
    "MP3": "MP3",
    "AAC": "AAC",
    "AC3": "AC3",
    "FLAC": "FLAC",
    "OPUS": "Opus",
    "MJPEG": "JPEG",
    "PNG": "PNG",
    "BMP": "BMP",
    "GIF": "GIF",
    "TIFF": "TIFF",
    "WEBP": "WebP",
}


def _clean_meta_value(value: object) -> str:
    text = str(value or "").strip()
    if text.lower() in ("", "—", "unknown", "none", "n/a", "no audio"):
        return ""
    if text.lower().startswith("n/a"):
        return ""
    return text


def _format_codec_label(codec: object) -> str:
    raw = _clean_meta_value(codec)
    if not raw:
        return ""
    key = raw.upper().replace(".", "").replace("-", "").strip()
    return _CODEC_DISPLAY.get(key, raw)


class FileMetadataMixin:
    def _update_clear_files_button(self) -> None:
        has_selection = bool(self.files_list_widget.selectedItems())
        self.clear_files_button.setEnabled(has_selection)

    def eventFilter(self, obj, event) -> bool:
        if obj is self.files_list_widget:
            event_type = event.type()
            if event_type in (QEvent.Type.DragEnter, QEvent.Type.DragMove):
                if event.mimeData().hasUrls():
                    event.acceptProposedAction()
                    return True
            elif event_type == QEvent.Type.Drop:
                if event.mimeData().hasUrls():
                    paths = [
                        u.toLocalFile()
                        for u in event.mimeData().urls()
                        if u.isLocalFile()
                    ]
                    if paths:
                        self._load_files(paths)
                    event.acceptProposedAction()
                    return True
            elif event_type == QEvent.Type.KeyPress:
                if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
                    if self.files_list_widget.selectedItems():
                        self._delete_selected_file()
                    return True
        return super().eventFilter(obj, event)

    def _rebuild_file_index(self) -> None:
        self._file_index_by_path = {
            str(item.get("path", "") or ""): idx
            for idx, item in enumerate(self.files)
            if str(item.get("path", "") or "")
        }

    def _command_size_params(self) -> command_size_estimator.CommandSizeParams:
        if not hasattr(self, "command_preview"):
            return command_size_estimator.CommandSizeParams(invalid=True)
        return command_size_estimator.parse_command_params(
            self.command_preview.toPlainText()
        )

    def _apply_file_item_display(
        self,
        item: QListWidgetItem,
        info: dict,
        params: command_size_estimator.CommandSizeParams | None,
    ) -> None:
        path = str(info.get("path", "") or "")
        filename = str(info.get("filename", "") or Path(path).name)
        item.setText(filename)
        item.setData(ROLE_PATH, path)
        item.setData(ROLE_FILENAME, filename)
        item.setSizeHint(QSize(0, ROW_HEIGHT))

        loading = bool(info.get("__loading__"))
        if loading:
            meta1 = trs("Loading metadata...")
            estimated_text = trs("Estimated out: —")
        else:
            parts: list[str] = []
            is_image = bool(info.get("__is_image")) or is_image_path(path)
            video_codec = _format_codec_label(info.get("codec", ""))
            resolution = _clean_meta_value(info.get("resolution", ""))
            fps = "" if is_image else _clean_meta_value(info.get("fps", ""))
            if video_codec:
                parts.append(video_codec)
            if resolution:
                parts.append(resolution)
            if fps and resolution:
                parts.append(f"{fps} fps")
            if not parts:
                audio = _clean_meta_value(info.get("audio", ""))
                if audio:
                    audio_codec = _format_codec_label(audio.split(",", 1)[0])
                    if audio_codec:
                        parts.append(audio_codec)
                sample_rate = _clean_meta_value(info.get("audio_sample_rate", ""))
                if sample_rate:
                    parts.append(sample_rate)
                channels = (
                    _clean_meta_value(info.get("audio_channel_layout", ""))
                    or _clean_meta_value(info.get("audio_channels", ""))
                )
                if channels:
                    parts.append(channels)
            meta1 = " | ".join(parts) if parts else trs("Unknown")

            estimated_bytes = 0
            if params is not None:
                try:
                    estimated_bytes = command_size_estimator.estimate_output_bytes(
                        params, info
                    )
                except Exception:
                    estimated_bytes = 0
            if estimated_bytes > 0:
                estimated_text = trs("Estimated out: ~ {var}").replace(
                    "{var}", format_estimated_size(estimated_bytes)
                )
            else:
                estimated_text = trs("Estimated out: —")

        meta2 = " | ".join(
            p for p in (_clean_meta_value(info.get("size", "")), estimated_text) if p
        )

        item.setData(ROLE_META1, meta1)
        item.setData(ROLE_META2, meta2)
        has_video = bool(info.get("video_streams")) or bool(
            _clean_meta_value(info.get("codec", ""))
        )
        item.setData(ROLE_HAS_VIDEO, has_video)
        item.setData(ROLE_THUMBNAIL, self._file_thumbnails.get(path))

    def _refresh_file_list_items(
        self, params: command_size_estimator.CommandSizeParams | None = None
    ) -> None:
        if not hasattr(self, "files_list_widget"):
            return
        if params is None:
            params = self._command_size_params()
        for row, info in enumerate(self.files):
            item = self.files_list_widget.item(row)
            if item is None:
                continue
            self._apply_file_item_display(item, info, params)
        self.files_list_widget.viewport().update()

    def _update_file_row_at(
        self, idx: int, params: command_size_estimator.CommandSizeParams | None = None
    ) -> None:
        if not hasattr(self, "files_list_widget"):
            return
        if idx < 0 or idx >= len(self.files):
            return
        item = self.files_list_widget.item(idx)
        if item is None:
            return
        if params is None:
            params = self._command_size_params()
        self._apply_file_item_display(item, self.files[idx], params)
        self.files_list_widget.viewport().update()

    def _start_thumbnail_load(self, file_path: str, info: dict) -> None:
        if not file_path or not self._ffmpeg_bin:
            return
        if (
            file_path in self._pending_thumbnail_paths
            or file_path in self._file_thumbnails
        ):
            return
        if not info.get("video_streams"):
            return
        self._pending_thumbnail_paths.add(file_path)
        try:
            duration = float(info.get("__duration_seconds", 0.0) or 0.0)
        except (TypeError, ValueError):
            duration = 0.0
        seek_seconds = min(1.0, duration * 0.1) if duration > 1.0 else 0.0
        worker = _ThumbnailWorker(
            file_path, self._ffmpeg_bin, seek_seconds=seek_seconds
        )
        worker.signals.finished.connect(self._on_thumbnail_load_finished)
        self._thread_pool.start(worker)

    def _on_thumbnail_load_finished(self, file_path: str, png_bytes: bytes) -> None:
        self._pending_thumbnail_paths.discard(file_path)
        idx = self._file_index_by_path.get(file_path, -1)
        if idx < 0 or not png_bytes:
            return
        pixmap = QPixmap()
        if not pixmap.loadFromData(png_bytes):
            return
        self._file_thumbnails[file_path] = pixmap
        self._update_file_row_at(idx)
        if hasattr(self, "easy_page"):
            self.easy_page.update_file_thumbnail(file_path, pixmap)

    def _make_files_list_item(self, info: dict) -> QListWidgetItem:
        path = str(info.get("path", "") or "")
        filename = str(info.get("filename", "") or Path(path).name)
        item = QListWidgetItem(filename)
        item.setData(Qt.ItemDataRole.UserRole, path)
        self._apply_file_item_display(item, info, None)
        return item

    def _remove_paths_from_loaded_files(self, paths: list[str]) -> None:
        """Remove successfully deleted source files from the loaded file list."""
        raw_paths = [str(p) for p in (paths or []) if str(p or "").strip()]
        if not raw_paths or not hasattr(self, "files_list_widget"):
            return

        def _norm(value: object) -> str:
            text = str(value or "").strip()
            if not text:
                return ""
            try:
                return str(Path(text).resolve()).lower()
            except OSError:
                return text.lower()

        removed_keys = {_norm(p) for p in raw_paths}
        removed_keys.discard("")
        new_files = [
            info
            for info in self.files
            if _norm(info.get("path", "")) not in removed_keys
        ]
        if len(new_files) == len(self.files):
            return

        old_current = self.files_list_widget.currentRow()
        old_path = str(
            (getattr(self, "current_file_info", None) or {}).get("path", "") or ""
        )
        self.files[:] = new_files
        self._rebuild_file_index()

        for raw in raw_paths:
            self._file_thumbnails.pop(raw, None)
            self._pending_thumbnail_paths.discard(raw)
            self._pending_metadata_paths.discard(raw)
            self._pending_loudness_paths.discard(raw)
            self._loudness_progress.pop(raw, None)
            if hasattr(self, "_remove_recent_file"):
                try:
                    self._remove_recent_file(raw)
                except Exception:
                    pass

        if self.files:
            current_idx = self._file_index_by_path.get(old_path)
            if current_idx is None:
                current_idx = max(0, min(old_current, len(self.files) - 1))
            self._rebuild_files_list_widget(current_row=current_idx)
            self._on_file_selected(current_idx)
        else:
            self._rebuild_files_list_widget(current_row=-1)
            self._clear_selected_file_state()
        self._update_files_status_label()
        self._update_clear_files_button()
        if hasattr(self, "_sync_easy_state"):
            self._sync_easy_state()

    def _rebuild_files_list_widget(self, *, current_row: int | None = None) -> None:
        if current_row is None:
            current_row = self.files_list_widget.currentRow()
        self.files_list_widget.blockSignals(True)
        try:
            self.files_list_widget.clear()
            for info in self.files:
                self.files_list_widget.addItem(self._make_files_list_item(info))
            if 0 <= current_row < self.files_list_widget.count():
                self.files_list_widget.setCurrentRow(current_row)
            elif current_row >= 0:
                self.files_list_widget.setCurrentRow(-1)
        finally:
            self.files_list_widget.blockSignals(False)
        self._refresh_file_list_items()

    def _on_files_rows_moved(self, *_args) -> None:
        """Keep ``self.files`` in the same order as the drag-reordered list."""
        info_by_path = {
            str(info.get("path", "") or ""): info for info in self.files
        }
        new_files: list[dict] = []
        for row in range(self.files_list_widget.count()):
            item = self.files_list_widget.item(row)
            path = str(item.data(Qt.ItemDataRole.UserRole) or "")
            info = info_by_path.get(path)
            if info is None:
                return
            new_files.append(info)
        if len(new_files) != len(self.files):
            return
        self.files[:] = new_files
        self._rebuild_file_index()
        idx = self.files_list_widget.currentRow()
        if 0 <= idx < len(self.files):
            self._on_file_selected(idx)
        else:
            self._clear_selected_file_state()
        self._update_clear_files_button()

    def _on_clear_files(self) -> None:
        self.files.clear()
        self._file_index_by_path.clear()
        self._file_thumbnails.clear()
        self._pending_thumbnail_paths.clear()
        self._manual_analysis_paths.clear()
        self._pending_metadata_paths.clear()
        self._pending_loudness_paths.clear()
        self._loudness_progress.clear()
        self.files_list_widget.clear()
        self._clear_selected_file_state()
        self._update_files_status_label()
        self._update_loudness_progress_bar()

    def _clear_selected_file_state(self) -> None:
        self.current_file_info = {}
        self.metadata_tree.clear()
        self._refresh_command()
        self._refresh_queue_controls()

    def _selected_media_paths(self) -> list[str]:
        rows = sorted({self.files_list_widget.row(it) for it in self.files_list_widget.selectedItems()})
        if not rows:
            current = self.files_list_widget.currentRow()
            if current >= 0:
                rows = [current]
        paths: list[str] = []
        for row in rows:
            if 0 <= row < len(self.files):
                path = str(self.files[row].get("path", "") or "").strip()
                if path:
                    paths.append(path)
        return paths

    def _open_audio_swap_dialog(self) -> None:
        paths = self._selected_media_paths()
        if not paths:
            QMessageBox.information(self, trs("Audio swap"), trs("Select at least one video."))
            return

        # Import lazily so application startup stays fast.
        from app.gui_qt.dialogs.audio_swap_dialog import AudioSwapDialog

        dlg = AudioSwapDialog(
            paths,
            ffmpeg_bin=self._ffmpeg_bin or "",
            ffprobe_bin=self._ffprobe_bin or "",
            output_format=self.output_format_combo.currentText().strip() or "mp4",
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.jobs:
            self._enqueue_audio_swap_jobs(dlg.jobs)

    def _show_file_context_menu(self, pos) -> None:
        row = self.files_list_widget.indexAt(pos).row()
        if row >= 0:
            already_selected = {
                self.files_list_widget.row(it)
                for it in self.files_list_widget.selectedItems()
            }
            if row not in already_selected:
                # In ExtendedSelection mode setCurrentRow changes the current item
                # but does NOT update the selection. Clear and re-select so that
                # _enqueue_current_file sees the right-clicked file in selectedItems().
                self.files_list_widget.clearSelection()
                self.files_list_widget.setCurrentRow(row)
                item = self.files_list_widget.item(row)
                if item is not None:
                    item.setSelected(True)

        multi = len(self.files_list_widget.selectedItems()) > 1
        selected_video_paths = [
            path for path in self._selected_media_paths()
            if video_concat.is_video_path(path)
        ]

        menu = QMenu(self.files_list_widget)
        queue_action = menu.addAction(trs("Add to queue"))
        concat_menu = menu.addMenu(trs("Concatenate selected videos"))
        concat_keep_action = concat_menu.addAction(trs("Keep originals"))
        concat_delete_action = concat_menu.addAction(
            trs("Delete originals after concatenation")
        )
        concat_menu.menuAction().setEnabled(len(selected_video_paths) >= 2)
        audio_swap_action = menu.addAction(trs("Audio swap..."))
        audio_swap_action.setEnabled(
            bool(self.files_list_widget.selectedItems()) or self.files_list_widget.currentRow() >= 0
        )
        menu.addSeparator()
        play_action = folder_action = audio_action = None
        if not multi:
            play_action = menu.addAction(trs("Play"))
            folder_action = menu.addAction(trs("Open folder"))
            menu.addSeparator()
        audio_action = menu.addAction(trs("Audio analysis"))
        save_chart_action = menu.addAction(trs("Save chart"))
        save_chart_action.setEnabled(
            bool(self.files_list_widget.selectedItems())
            or self.files_list_widget.currentRow() >= 0
        )
        menu.addSeparator()
        delete_action = menu.addAction(trs("Delete selected"))
        menu.addSeparator()
        clear_all_action = menu.addAction(trs("Clear all"))
        clear_all_action.setEnabled(bool(self.files))
        action = menu.exec(self.files_list_widget.mapToGlobal(pos))
        if action == queue_action:
            self._enqueue_current_file()
            self._show_queue_tab()
        elif action == concat_keep_action:
            self._concatenate_selected_videos(delete_originals=False)
        elif action == concat_delete_action:
            self._concatenate_selected_videos(delete_originals=True)
        elif action == audio_swap_action:
            self._open_audio_swap_dialog()
        elif action is not None and play_action is not None and action == play_action:
            self._play_selected_file()
        elif action is not None and folder_action is not None and action == folder_action:
            file_path = self.current_file_info.get("path", "")
            if file_path:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(file_path).parent)))
        elif action is not None and audio_action is not None and action == audio_action:
            self._run_audio_analysis_for_selection()
        elif action == save_chart_action:
            self._save_audio_graphs()
        elif action == delete_action:
            self._delete_selected_file()
        elif action == clear_all_action:
            self._on_clear_files()

    def _concatenate_selected_videos(self, delete_originals: bool = False) -> None:
        """Queue a stream-copy concatenation of selected videos in list order."""
        paths = [
            path for path in self._selected_media_paths()
            if video_concat.is_video_path(path)
        ]
        if len(paths) < 2:
            QMessageBox.information(
                self,
                trs("Concatenate selected videos"),
                trs("Select at least two videos."),
            )
            return

        first_path = paths[0]
        extension = Path(first_path).suffix.lstrip(".").lower()
        if not extension:
            extension = normalized_output_format(
                self.output_format_combo.currentText(), "mp4"
            )
        # Concatenation always gets an explicit `_concat` suffix and a free
        # filename; never reuse the "numbering" naming mode here, because that
        # could produce the next recording's name and overwrite another file.
        base_output = compute_output_path_with_suffix(
            first_path, extension, "_concat"
        )
        output_path = find_available_output_path(base_output, reserved=paths)

        try:
            list_path = video_concat.write_concat_list_file(paths)
        except Exception as exc:
            QMessageBox.critical(
                self, trs("Concatenate selected videos"), str(exc)
            )
            return

        command = video_concat.build_concat_command(list_path, output_path)
        total_duration = 0.0
        for path in paths:
            idx = self._file_index_by_path.get(path, -1)
            if 0 <= idx < len(self.files):
                try:
                    total_duration += float(
                        self.files[idx].get("__duration_seconds", 0.0) or 0.0
                    )
                except (TypeError, ValueError):
                    pass

        self._enqueue_concat_job(
            paths,
            output_path,
            command,
            total_duration,
            delete_inputs=paths if delete_originals else None,
        )

    def _run_audio_analysis_for_selection(self) -> None:
        """Analyse the selected file, or all selected files in the background."""
        paths = self._selected_media_paths()
        if not paths:
            QMessageBox.information(self, trs("No file"), trs("Select a file first."))
            return
        if len(paths) == 1:
            self._open_audio_analysis()
            return

        ran_any = False
        for path in paths:
            idx = self._file_index_by_path.get(path, -1)
            info = (
                self.files[idx] if 0 <= idx < len(self.files)
                else {"path": path, "filename": Path(path).name}
            )
            self._start_manual_audio_analysis(path, info)

    def _save_audio_graphs(self) -> None:
        """Save loudness graphs for all selected files into a chosen folder."""
        from app.gui_qt.dialogs.audio_analysis_dialog import get_all_cached_results

        paths = self._selected_media_paths()
        if not paths:
            QMessageBox.information(self, trs("No file"), trs("Select a file first."))
            return

        folder = QFileDialog.getExistingDirectory(
            self, trs("Save audio graphs"), str(Path.home() / "Desktop")
        )
        if not folder:
            return

        self._pending_graph_saves.clear()
        self._graph_save_total = len(paths)
        self._graph_save_done = 0
        self._graph_save_failed = 0
        used_names: set[str] = set()

        for path in paths:
            out_path = self._unique_graph_output_path(folder, path, used_names)
            cached = get_all_cached_results(path)
            if cached:
                if self._write_loudness_graph(cached[0], out_path):
                    self._graph_save_done += 1
                else:
                    self._graph_save_failed += 1
                continue

            idx = self._file_index_by_path.get(path, -1)
            info = self.files[idx] if 0 <= idx < len(self.files) else None
            if info is None or not self._ffmpeg_bin or str(info.get("audio", "")) == "no audio":
                self._graph_save_failed += 1
                continue

            self._pending_graph_saves[path] = out_path
            started = self._start_manual_audio_analysis(path, info)
            if path in self._pending_graph_saves and not started:
                # The analysis could not start: count it as a failure.
                self._pending_graph_saves.pop(path, None)
                self._graph_save_failed += 1

        if self._pending_graph_saves:
            self._set_status(trs("Saving audio graphs..."), 0)
        else:
            self._finish_graph_saves()

    def _unique_graph_output_path(self, folder: str, media_path: str, used: set[str]) -> str:
        stem = Path(media_path).stem or "graph"
        candidate = Path(folder) / f"{stem}_loudnessGraph.png"
        counter = 2
        while str(candidate).lower() in used or candidate.exists():
            candidate = Path(folder) / f"{stem}_loudnessGraph_{counter}.png"
            counter += 1
        used.add(str(candidate).lower())
        return str(candidate)

    def _show_metadata_context_menu(self, pos) -> None:
        menu = QMenu(self.metadata_tree)
        copy_action = menu.addAction(trs("Copy full file info"))
        save_action = menu.addAction(trs("Save file info as TXT"))
        action = menu.exec(self.metadata_tree.mapToGlobal(pos))
        if action == copy_action:
            self._copy_current_file_info()
        elif action == save_action:
            self._save_current_file_info_txt()

    def _copy_current_file_info(self) -> None:
        resolved = resolve_current_file_info_text(self.current_file_info, _META_FIELDS, _LOUDNESS_KEYS)
        if resolved.get("error_text"):
            QMessageBox.information(self, str(resolved["error_title"]), str(resolved["error_text"]))
            return
        QApplication.clipboard().setText(str(resolved["text"]))
        self._set_status(trs("File info copied to clipboard"), 2500)

    def _save_current_file_info_txt(self) -> None:
        resolved = resolve_current_file_info_text(self.current_file_info, _META_FIELDS, _LOUDNESS_KEYS)
        if resolved.get("error_text"):
            QMessageBox.information(self, str(resolved["error_title"]), str(resolved["error_text"]))
            return

        input_path = str(self.current_file_info.get("path", "") or "").strip()
        default_path = default_file_info_save_path(input_path)

        path, _ = QFileDialog.getSaveFileName(
            self,
            trs("Save file info"),
            default_path,
            "Text file (*.txt)",
        )
        if not path:
            return

        try:
            Path(path).write_text(str(resolved["text"]), encoding="utf-8")
            self._set_status(trs("File info saved"), 2500)
        except Exception as exc:
            QMessageBox.critical(self, trs("Save error"), trs("Could not save file:\n{var}").replace("{var}", str(exc), 1))

    def _delete_selected_file(self) -> None:
        selected_rows = [self.files_list_widget.row(it) for it in self.files_list_widget.selectedItems()]
        rows = resolve_file_rows_for_deletion(
            selected_rows,
            self.files_list_widget.currentRow(),
            len(self.files),
        )
        if not rows:
            return

        for idx in rows:
            self.files_list_widget.takeItem(idx)
        delete_result = delete_files_by_rows(self.files, rows)
        self._rebuild_file_index()
        remove_paths_from_loudness_state(
            self._pending_loudness_paths,
            self._loudness_progress,
            list(delete_result["removed_paths"]),
        )

        if not bool(delete_result["has_files"]):
            self._on_clear_files()
            return

        new_idx = int(delete_result["new_index"])
        self.files_list_widget.setCurrentRow(new_idx)
        self._on_file_selected(new_idx)
        self._update_files_status_label()
        self._update_loudness_progress_bar()

    def _play_selected_file(self) -> None:
        resolved = resolve_selected_file_for_open(self.files, self.files_list_widget.currentRow())
        if resolved.get("error_text"):
            QMessageBox.warning(self, str(resolved["error_title"]), str(resolved["error_text"]))
            return

        url = QUrl.fromLocalFile(str(resolved["path"]))
        if not QDesktopServices.openUrl(url):
            QMessageBox.warning(self, trs("Open error"), trs("Failed to open the video in the default player."))

    def _open_audio_analysis(self) -> None:
        request = resolve_audio_analysis_request(self.current_file_info, self._ffmpeg_bin, self._ffprobe_bin)
        if request.get("error_text"):
            QMessageBox.warning(self, str(request["error_title"]), str(request["error_text"]))
            return
        path = str(request["path"])

        from app.gui_qt.dialogs.audio_analysis_dialog import AudioAnalysisDialog

        dlg = AudioAnalysisDialog(
            path,
            ffmpeg_bin=self._ffmpeg_bin,
            ffprobe_bin=self._ffprobe_bin,
            parent=self,
            prefetched_streams=self.current_file_info.get("__audio_streams_raw"),
            prefetched_duration=float(self.current_file_info.get("__duration_seconds", 0.0) or 0.0),
        )
        dlg.exec()

        patch = dlg.get_file_info_patch()
        if not patch:
            return

        idx = self._file_index_by_path.get(path, -1)
        if idx < 0:
            return

        updated = dict(self.files[idx])
        updated.update(patch)
        self.files[idx] = updated

        if self.files_list_widget.currentRow() == idx:
            self.current_file_info = updated
            self._render_metadata(updated)
            self._refresh_command()
            self._refresh_queue_controls()

    def _on_file_double_clicked(self, item) -> None:
        """Start the audio analysis in the background for the double-clicked file."""
        row = self.files_list_widget.row(item)
        if row < 0 or row >= len(self.files):
            return
        if self.files_list_widget.currentRow() != row:
            self.files_list_widget.setCurrentRow(row)
        info = self.files[row]
        file_path = str(info.get("path", "") or "").strip()
        if file_path:
            self._start_manual_audio_analysis(file_path, info)

    def _on_file_selected(self, idx: int) -> None:
        info = resolve_selected_file_info(self.files, idx)
        if info is None:
            self._clear_selected_file_state()
            return

        self.current_file_info = info
        self._render_metadata(info)
        self._refresh_output_path_from_input()
        self._refresh_command()
        self._refresh_queue_controls()

    def _render_metadata(self, info: dict) -> None:
        fields = (
            _EASY_META_FIELDS
            if getattr(self, "_ui_mode", "normal") == "easy"
            else _META_FIELDS
        )
        video_rows, audio_rows = build_metadata_columns(info, fields, _LOUDNESS_KEYS)
        self.metadata_tree.clear()

        # Left column: video/other data, right column: audio data.
        row_count = max(len(video_rows), len(audio_rows))
        for idx in range(row_count):
            video_pair = video_rows[idx] if idx < len(video_rows) else ("", "")
            audio_pair = audio_rows[idx] if idx < len(audio_rows) else ("", "")
            item = QTreeWidgetItem(
                [video_pair[0], video_pair[1], audio_pair[0], audio_pair[1]]
            )
            self.metadata_tree.addTopLevelItem(item)

        # Keep both halves at the same width: the field columns get a common
        # width, the value columns share the rest equally.
        header = self.metadata_tree.header()
        self.metadata_tree.resizeColumnToContents(0)
        self.metadata_tree.resizeColumnToContents(2)
        field_width = max(
            self.metadata_tree.columnWidth(0), self.metadata_tree.columnWidth(2)
        )
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self.metadata_tree.setColumnWidth(0, field_width)
        self.metadata_tree.setColumnWidth(2, field_width)
