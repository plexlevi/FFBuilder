#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Simple video cutter dialog: timeline segments, trimming, fast/precise export."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QPointF, QRectF, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.domain.video_cut import (
    MIN_SEGMENT_DURATION,
    CutSegment,
    delete_segment,
    find_segment_at_time,
    format_timecode,
    move_segment,
    split_at_source_time,
    total_duration,
    trim_segment,
)
from app.gui_qt.dialogs._modal_backdrop import exec_with_backdrop
from app.services.media.frame_preview import (
    extract_preview_frame,
    extract_thumbnail_strip,
)
from app.shared.i18n import trs
from app.shared.utils.theme import get_accent


def _accent_color() -> QColor:
    color = QColor(get_accent()[0])
    if not color.isValid():
        color = QColor(90, 160, 255)
    return color


class CutPreviewWidget(QWidget):
    """Static frame preview at the current playhead time."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._image = QImage()
        self.setMinimumSize(420, 230)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_image(self, image: QImage) -> None:
        self._image = image
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(16, 18, 22))
        if self._image.isNull():
            painter.setPen(QColor(200, 205, 215, 180))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                trs("Loading video preview..."),
            )
            return
        margin = 8.0
        avail_w = max(1.0, self.width() - 2.0 * margin)
        avail_h = max(1.0, self.height() - 2.0 * margin)
        iw = max(1, self._image.width())
        ih = max(1, self._image.height())
        scale = min(avail_w / iw, avail_h / ih)
        draw_w = iw * scale
        draw_h = ih * scale
        target = QRectF(
            (self.width() - draw_w) / 2.0,
            (self.height() - draw_h) / 2.0,
            draw_w,
            draw_h,
        )
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawImage(target, self._image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor(255, 255, 255, 55), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(target)


class CutTimelineWidget(QWidget):
    """Source timeline with segments, trim handles and a draggable playhead."""

    playhead_changed = Signal(float)
    segment_selected = Signal(int)
    segment_trimmed = Signal(int, float, float)

    def __init__(self, duration: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._duration = max(0.01, float(duration or 0.01))
        self._segments: list[CutSegment] = []
        self._selected = -1
        self._playhead = 0.0
        self._thumbnail: QImage | None = None
        self._drag_mode: str | None = None
        self._trim_index = -1
        self.setMinimumHeight(142)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip(
            trs(
                "Click or drag on the timeline to move the playhead. "
                "Drag the selected segment edges to trim."
            )
        )

    def set_segments(self, segments: list[CutSegment]) -> None:
        self._segments = [CutSegment(float(s.start), float(s.end)) for s in segments]
        self.update()

    def set_selected(self, index: int) -> None:
        self._selected = int(index)
        self.update()

    def set_playhead(self, seconds: float) -> None:
        self._playhead = max(0.0, min(float(seconds), self._duration))
        self.update()

    def set_thumbnail(self, image: QImage | None) -> None:
        self._thumbnail = image
        self.update()

    # -- coordinate helpers -------------------------------------------------
    def _track_rect(self) -> QRectF:
        left = 14.0
        right = 14.0
        top = 10.0
        bottom = 24.0
        return QRectF(
            left,
            top,
            max(1.0, self.width() - left - right),
            max(1.0, self.height() - top - bottom),
        )

    def _x_for_time(self, seconds: float) -> float:
        track = self._track_rect()
        t = max(0.0, min(float(seconds), self._duration))
        return track.left() + (t / self._duration) * track.width()

    def _time_for_x(self, x: float) -> float:
        track = self._track_rect()
        if track.width() <= 0:
            return 0.0
        ratio = (float(x) - track.left()) / track.width()
        return max(0.0, min(1.0, ratio)) * self._duration

    # -- painting -----------------------------------------------------------
    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(16, 18, 22))
        track = self._track_rect()
        painter.setPen(QPen(QColor(255, 255, 255, 35), 1))
        painter.setBrush(QColor(35, 38, 45))
        painter.drawRoundedRect(track, 4.0, 4.0)

        if self._thumbnail is not None and not self._thumbnail.isNull():
            clip = QPainterPath()
            clip.addRoundedRect(track, 4.0, 4.0)
            painter.save()
            painter.setClipPath(clip)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            tiles = 10
            tile_w = self._thumbnail.width() / float(tiles)
            tile_h = float(self._thumbnail.height())
            dest_w = track.width() / float(tiles)
            dest_h = track.height()
            dest_aspect = dest_w / max(1.0, dest_h)
            for i in range(tiles):
                sx = i * tile_w
                sw = tile_w
                sh = tile_h
                sy = 0.0
                src_aspect = sw / max(1.0, sh)
                if src_aspect > dest_aspect:
                    new_sw = sh * dest_aspect
                    sx += (sw - new_sw) / 2.0
                    sw = new_sw
                elif src_aspect < dest_aspect:
                    new_sh = sw / dest_aspect
                    sy += (sh - new_sh) / 2.0
                    sh = new_sh
                dest = QRectF(track.left() + i * dest_w, track.top(), dest_w + 0.5, dest_h)
                painter.drawImage(dest, self._thumbnail, QRectF(sx, sy, sw, sh))
            painter.fillRect(track, QColor(0, 0, 0, 55))
            painter.restore()

        # Time ruler.
        painter.setPen(QColor(210, 215, 225, 150))
        font = painter.font()
        font.setPointSize(9)
        painter.setFont(font)
        tick_count = 8
        for i in range(tick_count + 1):
            t = self._duration * i / tick_count
            x = self._x_for_time(t)
            painter.setPen(QPen(QColor(255, 255, 255, 35), 1))
            painter.drawLine(QPointF(x, track.top()), QPointF(x, track.bottom()))
            painter.setPen(QColor(200, 205, 215, 170))
            label = self._ruler_label(t)
            metrics = painter.fontMetrics()
            tw = metrics.horizontalAdvance(label)
            lx = min(max(track.left(), x - tw / 2.0), track.right() - tw)
            painter.drawText(QPointF(lx, self.height() - 7.0), label)

        accent = _accent_color()
        draw_order = [
            idx for idx in range(len(self._segments)) if idx != self._selected
        ] + ([self._selected] if 0 <= self._selected < len(self._segments) else [])
        for idx in draw_order:
            seg = self._segments[idx]
            x1 = self._x_for_time(seg.start)
            x2 = self._x_for_time(seg.end)
            if x2 < x1:
                x1, x2 = x2, x1
            rect = QRectF(x1, track.top() + 2.0, max(3.0, x2 - x1), track.height() - 4.0)
            selected = idx == self._selected
            fill = QColor(accent)
            fill.setAlpha(110 if selected else 55)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(fill)
            painter.drawRoundedRect(rect, 3.0, 3.0)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if selected:
                painter.setPen(QPen(accent, 2))
                painter.drawRoundedRect(rect, 3.0, 3.0)
                # Trim handles.
                painter.setPen(QPen(QColor(20, 20, 20, 200), 1))
                painter.setBrush(QColor(250, 250, 250, 240))
                for hx in (rect.left(), rect.right()):
                    painter.drawRect(QRectF(hx - 3.0, rect.top() + 2.0, 6.0, rect.height() - 4.0))
            else:
                painter.setPen(QPen(QColor(255, 255, 255, 70), 1))
                painter.drawRoundedRect(rect, 3.0, 3.0)

        # Playhead.
        px = self._x_for_time(self._playhead)
        painter.setPen(QPen(QColor(255, 255, 255, 235), 2))
        painter.drawLine(QPointF(px, track.top() - 2.0), QPointF(px, track.bottom() + 2.0))
        painter.setBrush(QColor(255, 255, 255, 235))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(
            [
                QPointF(px - 5.0, track.top() - 8.0),
                QPointF(px + 5.0, track.top() - 8.0),
                QPointF(px, track.top() - 1.0),
            ]
        )

    @staticmethod
    def _ruler_label(seconds: float) -> str:
        value = max(0.0, float(seconds or 0.0))
        if value >= 3600:
            hours = int(value // 3600)
            minutes = int((value % 3600) // 60)
            return f"{hours}:{minutes:02d}"
        if value >= 60:
            minutes = int(value // 60)
            secs = int(value % 60)
            return f"{minutes}:{secs:02d}"
        if value >= 10:
            return f"{int(round(value))}s"
        return f"{value:.1f}s"

    # -- interaction --------------------------------------------------------
    def _selected_handles(self) -> tuple[float, float] | None:
        if not (0 <= self._selected < len(self._segments)):
            return None
        seg = self._segments[self._selected]
        return self._x_for_time(seg.start), self._x_for_time(seg.end)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        pos = event.position()
        track = self._track_rect()
        if pos.x() < track.left() - 8 or pos.x() > track.right() + 8:
            return super().mousePressEvent(event)
        handles = self._selected_handles()
        threshold = 9.0
        if handles is not None:
            start_x, end_x = handles
            if abs(pos.x() - start_x) <= threshold:
                self._drag_mode = "trim_start"
                self._trim_index = self._selected
                event.accept()
                return
            if abs(pos.x() - end_x) <= threshold:
                self._drag_mode = "trim_end"
                self._trim_index = self._selected
                event.accept()
                return
        t = self._time_for_x(pos.x())
        idx = find_segment_at_time(self._segments, t, self._selected)
        if idx is not None:
            self.segment_selected.emit(idx)
        self._drag_mode = "scrub"
        self.playhead_changed.emit(t)
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        if self._drag_mode in ("trim_start", "trim_end") and 0 <= self._trim_index < len(self._segments):
            seg = self._segments[self._trim_index]
            t = self._time_for_x(pos.x())
            if self._drag_mode == "trim_start":
                new_start = min(max(0.0, t), max(0.0, seg.end - MIN_SEGMENT_DURATION))
                new_end = seg.end
                self.playhead_changed.emit(new_start)
            else:
                new_start = seg.start
                new_end = max(min(self._duration, t), min(self._duration, seg.start + MIN_SEGMENT_DURATION))
                self.playhead_changed.emit(new_end)
            self.segment_trimmed.emit(self._trim_index, new_start, new_end)
            event.accept()
            return
        if self._drag_mode == "scrub":
            t = self._time_for_x(pos.x())
            self.playhead_changed.emit(t)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._drag_mode is not None:
            self._drag_mode = None
            self._trim_index = -1
            event.accept()
            return
        super().mouseReleaseEvent(event)


class _CutLoadWorkerSignals(QObject):
    loaded = Signal(bytes, bytes)
    failed = Signal(str)


class _CutLoadWorker(QRunnable):
    """Load initial preview frame + thumbnail strip off the UI thread."""

    def __init__(self, path: str, ffmpeg_bin: str, duration: float) -> None:
        super().__init__()
        self._path = path
        self._ffmpeg_bin = ffmpeg_bin
        self._duration = duration
        self.signals = _CutLoadWorkerSignals()

    def run(self) -> None:
        try:
            frame = extract_preview_frame(
                self._path,
                self._ffmpeg_bin,
                timestamp=0.0,
                timeout=15,
            )
        except Exception as exc:
            try:
                self.signals.failed.emit(str(exc))
            except RuntimeError:
                pass
            return
        try:
            strip = extract_thumbnail_strip(
                self._path,
                self._ffmpeg_bin,
                duration_seconds=self._duration,
            )
        except Exception:
            strip = b""
        try:
            self.signals.loaded.emit(bytes(frame), bytes(strip or b""))
        except RuntimeError:
            pass


class _CutFrameWorkerSignals(QObject):
    loaded = Signal(int, bytes)
    failed = Signal(int, str)


class _CutFrameWorker(QRunnable):
    """Extract one preview frame for the current playhead time."""

    def __init__(
        self, path: str, ffmpeg_bin: str, timestamp: float, request_id: int
    ) -> None:
        super().__init__()
        self._path = path
        self._ffmpeg_bin = ffmpeg_bin
        self._timestamp = float(timestamp)
        self._request_id = int(request_id)
        self.signals = _CutFrameWorkerSignals()

    def run(self) -> None:
        try:
            png = extract_preview_frame(
                self._path,
                self._ffmpeg_bin,
                timestamp=self._timestamp,
                timeout=12,
            )
        except Exception as exc:
            try:
                self.signals.failed.emit(self._request_id, str(exc))
            except RuntimeError:
                pass
            return
        try:
            self.signals.loaded.emit(self._request_id, bytes(png))
        except RuntimeError:
            pass


class CutDialog(QDialog):
    """Simple video cutter dialog with segments, trim and concat export."""

    def __init__(
        self,
        input_path: str,
        ffmpeg_bin: str = "",
        *,
        duration_seconds: float = 0.0,
        has_audio: bool = True,
        default_output_path: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(trs("Video cut"))
        self.setProperty("_closeButtonSide", "left")
        self.resize(1120, 720)
        self.setMinimumSize(900, 580)
        self._input_path = str(input_path or "")
        self._ffmpeg_bin = str(ffmpeg_bin or "")
        self._duration = max(0.01, float(duration_seconds or 0.01))
        self._has_audio = bool(has_audio)
        self._default_output_path = str(default_output_path or "")
        self._segments: list[CutSegment] = [CutSegment(0.0, self._duration)]
        self._selected = 0
        self._playhead = 0.0
        self._image = QImage()
        self._error_text = ""
        self._syncing = False
        self._cancelled = False
        self._load_worker: _CutLoadWorker | None = None
        self._frame_worker: _CutFrameWorker | None = None
        self._frame_worker_running = False
        self._pending_frame_time: float | None = None
        self._frame_request_id = 0
        self._wanted_time = 0.0
        self._last_requested_time = -1.0
        self._seek_timer = QTimer(self)
        self._seek_timer.setSingleShot(True)
        self._seek_timer.setInterval(120)
        self._seek_timer.timeout.connect(self._request_frame_at_wanted)

        self._build_shell_ui()
        self._start_initial_load()

    @property
    def has_frame(self) -> bool:
        return not self._image.isNull()

    @property
    def error_text(self) -> str:
        return self._error_text

    def export_request(self) -> dict:
        if not self.has_frame or not self._segments:
            return {}
        output_path = ""
        if hasattr(self, "_output_edit"):
            output_path = self._output_edit.text().strip()
        mode = "fast"
        if hasattr(self, "_mode_combo"):
            mode = str(self._mode_combo.currentData() or "fast")
        return {
            "input_path": self._input_path,
            "output_path": output_path,
            "segments": [CutSegment(s.start, s.end) for s in self._segments],
            "mode": mode,
            "has_audio": self._has_audio,
            "duration_seconds": total_duration(self._segments),
        }

    def exec(self) -> int:
        return exec_with_backdrop(self)

    def done(self, result: int) -> None:
        self._cancelled = True
        self._seek_timer.stop()
        super().done(result)

    # -- loading ------------------------------------------------------------
    def _start_initial_load(self) -> None:
        worker = _CutLoadWorker(self._input_path, self._ffmpeg_bin, self._duration)
        worker.signals.loaded.connect(self._on_initial_loaded)
        worker.signals.failed.connect(self._on_initial_failed)
        self._load_worker = worker
        QThreadPool.globalInstance().start(worker)

    def _on_initial_loaded(self, frame_png: bytes, strip_png: bytes) -> None:
        if self._cancelled:
            return
        self._load_worker = None
        image = QImage.fromData(bytes(frame_png), "PNG")
        if image.isNull():
            self._on_initial_failed(trs("Could not load the preview frame."))
            return
        self._image = image
        self._strip_image = (
            QImage.fromData(bytes(strip_png), "PNG") if strip_png else QImage()
        )
        self._error_text = ""
        self._source_info.setText(
            f"{Path(self._input_path).name}   •   {format_timecode(self._duration)}"
        )
        self._editor_page = self._build_editor_page()
        self._stack.addWidget(self._editor_page)
        self._stack.setCurrentWidget(self._editor_page)
        self._hint_label.setText(
            trs(
                "Click or drag on the timeline to move the playhead. "
                "Drag the selected segment edges to trim."
            )
        )
        self._export_button.setEnabled(True)
        self._refresh_all(select_index=0, move_playhead=False)
        self._set_playhead(0.0, request_frame=False)
        self._preview_widget.set_image(self._image)

    def _on_initial_failed(self, message: str) -> None:
        if self._cancelled:
            return
        self._load_worker = None
        self._error_text = str(message or trs("Could not load the preview frame."))
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(10)
        layout.addStretch(1)
        title = QLabel(trs("Could not load the preview frame."), page)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 14pt; font-weight: 600;")
        layout.addWidget(title)
        detail = QLabel(self._error_text, page)
        detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        detail.setWordWrap(True)
        detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        detail.setStyleSheet("font-size: 11pt; opacity: 0.8;")
        layout.addWidget(detail)
        layout.addStretch(1)
        self._stack.addWidget(page)
        self._stack.setCurrentWidget(page)
        self._hint_label.setText("")
        self._export_button.setEnabled(False)

    # -- UI shell -----------------------------------------------------------
    def _build_shell_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 42, 20, 16)
        outer.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        title = QLabel(trs("Video cut"), self)
        title.setStyleSheet("font-size: 16pt; font-weight: 600;")
        header_row.addWidget(title)
        header_row.addStretch(1)
        self._source_info = QLabel(Path(self._input_path).name, self)
        header_row.addWidget(self._source_info)
        outer.addLayout(header_row)

        self._stack = QStackedWidget(self)
        loading_page = QWidget(self)
        loading_layout = QVBoxLayout(loading_page)
        loading_layout.setContentsMargins(40, 40, 40, 40)
        loading_layout.setSpacing(12)
        loading_layout.addStretch(1)
        loading_label = QLabel(trs("Loading video and thumbnails..."), loading_page)
        loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_label.setStyleSheet("font-size: 14pt; font-weight: 600;")
        loading_layout.addWidget(loading_label)
        progress = QProgressBar(loading_page)
        progress.setRange(0, 0)
        progress.setTextVisible(False)
        progress.setFixedHeight(6)
        progress.setMaximumWidth(280)
        progress_row = QHBoxLayout()
        progress_row.setContentsMargins(0, 0, 0, 0)
        progress_row.addStretch(1)
        progress_row.addWidget(progress)
        progress_row.addStretch(1)
        loading_layout.addLayout(progress_row)
        loading_file = QLabel(Path(self._input_path).name, loading_page)
        loading_file.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_file.setStyleSheet("font-size: 11pt; opacity: 0.7;")
        loading_layout.addWidget(loading_file)
        loading_layout.addStretch(1)
        self._stack.addWidget(loading_page)
        self._stack.setCurrentWidget(loading_page)
        outer.addWidget(self._stack, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(8)
        self._hint_label = QLabel("", self)
        self._hint_label.setWordWrap(True)
        self._hint_label.setStyleSheet("font-size: 10pt; opacity: 0.75;")
        footer.addWidget(self._hint_label, 1)
        self._cancel_button = QPushButton(trs("Cancel"), self)
        self._cancel_button.setObjectName("cutCancelButton")
        self._cancel_button.setAutoDefault(False)
        self._cancel_button.clicked.connect(self.reject)
        footer.addWidget(self._cancel_button)
        self._export_button = QPushButton(trs("Export"), self)
        self._export_button.setObjectName("cutExportButton")
        self._export_button.setDefault(True)
        self._export_button.setEnabled(False)
        self._export_button.clicked.connect(self._on_export_clicked)
        footer.addWidget(self._export_button)
        outer.addLayout(footer)

    # -- editor page --------------------------------------------------------
    def _build_editor_page(self) -> QWidget:
        page = QWidget(self)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(8)

        content_row = QHBoxLayout()
        content_row.setContentsMargins(0, 0, 0, 0)
        content_row.setSpacing(12)

        left_column = QVBoxLayout()
        left_column.setContentsMargins(0, 0, 0, 0)
        left_column.setSpacing(6)

        self._preview_widget = CutPreviewWidget(page)
        left_column.addWidget(self._preview_widget, 1)

        self._timeline = CutTimelineWidget(self._duration, page)
        self._timeline.playhead_changed.connect(self._on_timeline_playhead)
        self._timeline.segment_selected.connect(self._on_timeline_segment_selected)
        self._timeline.segment_trimmed.connect(self._on_timeline_segment_trimmed)
        left_column.addWidget(self._timeline)
        strip = getattr(self, "_strip_image", QImage())
        if isinstance(strip, QImage) and not strip.isNull():
            self._timeline.set_thumbnail(strip)

        playhead_row = QHBoxLayout()
        playhead_row.setContentsMargins(0, 0, 0, 0)
        self._playhead_label = QLabel("", page)
        self._playhead_label.setStyleSheet("font-size: 10pt; opacity: 0.85;")
        playhead_row.addWidget(self._playhead_label)
        playhead_row.addStretch(1)
        left_column.addLayout(playhead_row)
        content_row.addLayout(left_column, 3)

        right_panel = QWidget(page)
        right_panel.setMinimumWidth(310)
        right_panel.setMaximumWidth(380)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(6)

        segments_title = QLabel(trs("Segments"), right_panel)
        segments_title.setStyleSheet("font-size: 11pt; font-weight: 600;")
        right_layout.addWidget(segments_title)

        self._segment_list = QListWidget(right_panel)
        self._segment_list.setMinimumHeight(170)
        self._segment_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self._segment_list.currentRowChanged.connect(self._on_list_row_changed)
        right_layout.addWidget(self._segment_list, 1)

        move_row = QHBoxLayout()
        move_row.setContentsMargins(0, 0, 0, 0)
        move_row.setSpacing(6)
        self._up_button = QPushButton(trs("Move up"), right_panel)
        self._up_button.setAutoDefault(False)
        self._up_button.clicked.connect(lambda _c=False: self._move_selected(-1))
        self._down_button = QPushButton(trs("Move down"), right_panel)
        self._down_button.setAutoDefault(False)
        self._down_button.clicked.connect(lambda _c=False: self._move_selected(1))
        self._delete_button = QPushButton(trs("Delete segment"), right_panel)
        self._delete_button.setAutoDefault(False)
        self._delete_button.clicked.connect(self._delete_selected_segment)
        move_row.addWidget(self._up_button)
        move_row.addWidget(self._down_button)
        move_row.addWidget(self._delete_button)
        right_layout.addLayout(move_row)

        self._split_button = QPushButton(trs("Split at playhead"), right_panel)
        self._split_button.setObjectName("cutSplitButton")
        self._split_button.setAutoDefault(False)
        self._split_button.clicked.connect(self._split_at_playhead)
        right_layout.addWidget(self._split_button)

        trim_title = QLabel(trs("Selected segment trim"), right_panel)
        trim_title.setStyleSheet("font-size: 11pt; font-weight: 600; margin-top: 4px;")
        right_layout.addWidget(trim_title)

        trim_row = QHBoxLayout()
        trim_row.setContentsMargins(0, 0, 0, 0)
        trim_row.setSpacing(8)
        start_wrap = QVBoxLayout()
        start_wrap.setContentsMargins(0, 0, 0, 0)
        start_wrap.setSpacing(2)
        start_lbl = QLabel(trs("Trim start"), right_panel)
        start_lbl.setStyleSheet("font-size: 10pt;")
        start_wrap.addWidget(start_lbl)
        self._start_spin = self._make_time_spin()
        self._start_spin.valueChanged.connect(self._on_trim_spins_changed)
        start_wrap.addWidget(self._start_spin)
        trim_row.addLayout(start_wrap)
        end_wrap = QVBoxLayout()
        end_wrap.setContentsMargins(0, 0, 0, 0)
        end_wrap.setSpacing(2)
        end_lbl = QLabel(trs("Trim end"), right_panel)
        end_lbl.setStyleSheet("font-size: 10pt;")
        end_wrap.addWidget(end_lbl)
        self._end_spin = self._make_time_spin()
        self._end_spin.valueChanged.connect(self._on_trim_spins_changed)
        end_wrap.addWidget(self._end_spin)
        trim_row.addLayout(end_wrap)
        right_layout.addLayout(trim_row)

        self._trim_time_label = QLabel("", right_panel)
        self._trim_time_label.setStyleSheet("font-size: 10pt; opacity: 0.8;")
        right_layout.addWidget(self._trim_time_label)

        self._total_label = QLabel("", right_panel)
        self._total_label.setStyleSheet("font-size: 11pt; font-weight: 600; margin-top: 4px;")
        right_layout.addWidget(self._total_label)
        content_row.addWidget(right_panel, 0)
        page_layout.addLayout(content_row, 1)

        options_row = QHBoxLayout()
        options_row.setContentsMargins(0, 0, 0, 0)
        options_row.setSpacing(8)
        mode_lbl = QLabel(trs("Mode"), page)
        options_row.addWidget(mode_lbl)
        self._mode_combo = QComboBox(page)
        self._mode_combo.setProperty("no_translate", True)
        self._mode_combo.addItem(trs("Fast copy (default)"), "fast")
        self._mode_combo.addItem(trs("Precise cut"), "precise")
        self._mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        options_row.addWidget(self._mode_combo)
        options_row.addStretch(1)
        page_layout.addLayout(options_row)

        self._mode_info_label = QLabel("", page)
        self._mode_info_label.setStyleSheet("font-size: 10pt; opacity: 0.78;")
        self._mode_info_label.setWordWrap(True)
        page_layout.addWidget(self._mode_info_label)

        output_row = QHBoxLayout()
        output_row.setContentsMargins(0, 0, 0, 0)
        output_row.setSpacing(8)
        out_lbl = QLabel(trs("Output file"), page)
        output_row.addWidget(out_lbl)
        self._output_edit = QLineEdit(self._default_output_path, page)
        output_row.addWidget(self._output_edit, 1)
        self._browse_output_button = QPushButton(trs("Browse"), page)
        self._browse_output_button.setAutoDefault(False)
        self._browse_output_button.clicked.connect(self._browse_output)
        output_row.addWidget(self._browse_output_button)
        page_layout.addLayout(output_row)

        self._on_mode_changed(0)
        return page

    def _make_time_spin(self) -> QDoubleSpinBox:
        spin = QDoubleSpinBox(self)
        spin.setRange(0.0, float(self._duration))
        spin.setDecimals(3)
        spin.setSingleStep(0.100)
        spin.setSuffix(" s")
        spin.setKeyboardTracking(False)
        spin.setMinimumWidth(108)
        return spin

    # -- refresh helpers ----------------------------------------------------
    def _refresh_all(
        self, *, select_index: int | None = None, move_playhead: bool = False
    ) -> None:
        if select_index is not None:
            self._selected = max(0, min(int(select_index), len(self._segments) - 1))
        if not self._segments:
            self._selected = -1
        elif self._selected < 0 or self._selected >= len(self._segments):
            self._selected = max(0, min(self._selected, len(self._segments) - 1))
        self._rebuild_segment_list()
        self._update_timeline()
        self._update_trim_controls()
        self._update_playhead_label()
        if move_playhead and 0 <= self._selected < len(self._segments):
            self._set_playhead(self._segments[self._selected].start, request_frame=True)

    def _rebuild_segment_list(self) -> None:
        self._syncing = True
        try:
            self._segment_list.blockSignals(True)
            self._segment_list.clear()
            for idx, seg in enumerate(self._segments):
                item = QListWidgetItem(self._segment_text(idx, seg))
                self._segment_list.addItem(item)
            if 0 <= self._selected < self._segment_list.count():
                self._segment_list.setCurrentRow(self._selected)
            else:
                self._segment_list.setCurrentRow(-1)
        finally:
            self._segment_list.blockSignals(False)
            self._syncing = False

    def _update_segment_texts(self) -> None:
        for idx in range(self._segment_list.count()):
            item = self._segment_list.item(idx)
            if item is None:
                continue
            if 0 <= idx < len(self._segments):
                item.setText(self._segment_text(idx, self._segments[idx]))

    @staticmethod
    def _segment_text(index: int, seg: CutSegment) -> str:
        length = max(0.0, float(seg.end) - float(seg.start))
        return (
            f"#{index + 1}   {format_timecode(seg.start)} – "
            f"{format_timecode(seg.end)}   ({length:.3f} s)"
        )

    def _update_timeline(self) -> None:
        self._timeline.set_segments(self._segments)
        self._timeline.set_selected(self._selected)
        self._timeline.set_playhead(self._playhead)

    def _update_trim_controls(self) -> None:
        valid = 0 <= self._selected < len(self._segments)
        self._start_spin.setEnabled(valid)
        self._end_spin.setEnabled(valid)
        self._up_button.setEnabled(valid and self._selected > 0)
        self._down_button.setEnabled(valid and self._selected < len(self._segments) - 1)
        self._delete_button.setEnabled(len(self._segments) > 1 and valid)
        self._syncing = True
        try:
            if valid:
                seg = self._segments[self._selected]
                self._start_spin.setRange(0.0, max(0.0, self._duration - MIN_SEGMENT_DURATION))
                self._end_spin.setRange(MIN_SEGMENT_DURATION, self._duration)
                self._start_spin.setValue(float(seg.start))
                self._end_spin.setValue(float(seg.end))
                self._trim_time_label.setText(
                    f"{format_timecode(seg.start)} – {format_timecode(seg.end)}  "
                    f"({max(0.0, seg.end - seg.start):.3f} s)"
                )
            else:
                self._trim_time_label.setText(trs("No segment selected"))
        finally:
            self._syncing = False
        total = total_duration(self._segments)
        self._total_label.setText(
            trs("Output duration: {var}").replace("{var}", format_timecode(total))
            + "  •  "
            + trs("{var} segments").replace("{var}", str(len(self._segments)))
        )

    def _update_playhead_label(self) -> None:
        self._playhead_label.setText(
            trs("Playhead: {var} / {var}")
            .replace("{var}", format_timecode(self._playhead), 1)
            .replace("{var}", format_timecode(self._duration), 1)
        )

    def _set_playhead(self, seconds: float, *, request_frame: bool = True) -> None:
        t = max(0.0, min(float(seconds), self._duration))
        self._playhead = t
        if hasattr(self, "_timeline"):
            self._timeline.set_playhead(t)
        if hasattr(self, "_playhead_label"):
            self._update_playhead_label()
        if request_frame and self.has_frame:
            self._schedule_frame(t)

    # -- segment operations -------------------------------------------------
    def _on_list_row_changed(self, row: int) -> None:
        if self._syncing:
            return
        if 0 <= row < len(self._segments):
            self._selected = row
            if hasattr(self, "_timeline"):
                self._timeline.set_selected(row)
            self._update_trim_controls()
            self._set_playhead(self._segments[row].start, request_frame=True)

    def _on_timeline_segment_selected(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._segments):
            return
        self._selected = idx
        self._syncing = True
        try:
            self._segment_list.blockSignals(True)
            self._segment_list.setCurrentRow(idx)
        finally:
            self._segment_list.blockSignals(False)
            self._syncing = False
        self._timeline.set_selected(idx)
        self._update_trim_controls()

    def _on_timeline_playhead(self, seconds: float) -> None:
        self._set_playhead(seconds, request_frame=True)

    def _on_timeline_segment_trimmed(
        self, idx: int, start: float, end: float
    ) -> None:
        if idx < 0 or idx >= len(self._segments):
            return
        self._segments = trim_segment(
            self._segments, idx, start, end, self._duration
        )
        self._update_segment_texts()
        self._update_timeline()
        self._update_trim_controls()

    def _on_trim_spins_changed(self, _value: float) -> None:
        if self._syncing or not (0 <= self._selected < len(self._segments)):
            return
        self._segments = trim_segment(
            self._segments,
            self._selected,
            float(self._start_spin.value()),
            float(self._end_spin.value()),
            self._duration,
        )
        self._update_segment_texts()
        self._update_timeline()
        self._update_trim_controls()

    def _split_at_playhead(self) -> None:
        new_segments, new_idx = split_at_source_time(
            self._segments, self._playhead, selected_index=self._selected
        )
        if new_idx is None:
            self._hint_label.setText(
                trs("Cannot split at the playhead here.")
            )
            return
        self._segments = new_segments
        self._selected = new_idx
        self._refresh_all(select_index=new_idx, move_playhead=False)
        self._hint_label.setText(
            trs(
                "Click or drag on the timeline to move the playhead. "
                "Drag the selected segment edges to trim."
            )
        )

    def _delete_selected_segment(self) -> None:
        if len(self._segments) <= 1 or not (0 <= self._selected < len(self._segments)):
            return
        self._segments = delete_segment(self._segments, self._selected)
        new_idx = min(self._selected, len(self._segments) - 1)
        self._refresh_all(select_index=new_idx, move_playhead=False)

    def _move_selected(self, delta: int) -> None:
        if not (0 <= self._selected < len(self._segments)):
            return
        target = self._selected + int(delta)
        if target < 0 or target >= len(self._segments):
            return
        self._segments = move_segment(self._segments, self._selected, delta)
        self._selected = target
        self._refresh_all(select_index=target, move_playhead=False)

    # -- mode / output ------------------------------------------------------
    def _on_mode_changed(self, _index: int) -> None:
        mode = str(self._mode_combo.currentData() or "fast")
        if mode == "precise":
            text = trs("Precise cut: frame-accurate, re-encodes the video.")
        else:
            text = trs("Fast copy: keyframe-based, no re-encode (quickest).")
        self._mode_info_label.setText(text)

    def _browse_output(self) -> None:
        current = self._output_edit.text().strip()
        ext = Path(current or self._default_output_path).suffix or ".mp4"
        start_dir = str(Path(current).parent) if current else ""
        path, _ = QFileDialog.getSaveFileName(
            self,
            trs("Output file"),
            start_dir,
            f"Video (*{ext});;All files (*.*)",
        )
        if path:
            ext_out = Path(path).suffix
            if not ext_out:
                path += ext
            self._output_edit.setText(path)

    def _on_export_clicked(self) -> None:
        if not self._segments:
            QMessageBox.warning(
                self, trs("Video cut"), trs("No segments to export.")
            )
            return
        output_path = self._output_edit.text().strip()
        if not output_path:
            QMessageBox.warning(
                self, trs("Video cut"), trs("Output path is empty.")
            )
            return
        try:
            same = str(Path(output_path).resolve()).lower() == str(
                Path(self._input_path).resolve()
            ).lower()
        except OSError:
            same = output_path == self._input_path
        if same:
            QMessageBox.warning(
                self,
                trs("Video cut"),
                trs("The output file cannot be the same as the input file."),
            )
            return
        self.accept()

    # -- async preview frame ------------------------------------------------
    def _schedule_frame(self, seconds: float) -> None:
        self._wanted_time = max(0.0, min(float(seconds), self._duration))
        self._seek_timer.start()

    def _request_frame_at_wanted(self) -> None:
        if self._cancelled or not self.has_frame:
            return
        target = self._wanted_time
        if self._frame_worker_running:
            self._pending_frame_time = target
            return
        self._start_frame_worker(target)

    def _start_frame_worker(self, timestamp: float) -> None:
        if self._cancelled:
            return
        self._frame_worker_running = True
        self._last_requested_time = float(timestamp)
        self._frame_request_id += 1
        rid = self._frame_request_id
        worker = _CutFrameWorker(
            self._input_path, self._ffmpeg_bin, timestamp, rid
        )
        worker.signals.loaded.connect(self._on_frame_loaded)
        worker.signals.failed.connect(self._on_frame_failed)
        self._frame_worker = worker
        QThreadPool.globalInstance().start(worker)

    def _on_frame_loaded(self, request_id: int, png: bytes) -> None:
        if self._cancelled:
            return
        self._frame_worker_running = False
        self._frame_worker = None
        if request_id == self._frame_request_id:
            image = QImage.fromData(bytes(png), "PNG")
            if not image.isNull() and hasattr(self, "_preview_widget"):
                self._preview_widget.set_image(image)
        self._continue_pending_frame()

    def _on_frame_failed(self, _request_id: int, _message: str) -> None:
        if self._cancelled:
            return
        self._frame_worker_running = False
        self._frame_worker = None
        self._continue_pending_frame()

    def _continue_pending_frame(self) -> None:
        if self._cancelled:
            return
        pending = self._pending_frame_time
        self._pending_frame_time = None
        target = self._wanted_time
        if pending is None and abs(target - self._last_requested_time) < 0.02:
            return
        if abs(target - self._last_requested_time) < 0.02:
            return
        self._start_frame_worker(target)
