#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Simple video cutter dialog: timeline segments, trimming, fast/precise export."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QObject,
    QPointF,
    QRectF,
    QRunnable,
    Qt,
    QThreadPool,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollBar,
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
    extract_thumbnail_at,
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
    view_changed = Signal()

    def __init__(self, duration: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._duration = max(0.01, float(duration or 0.01))
        self._segments: list[CutSegment] = []
        self._selected = -1
        self._playhead = 0.0
        self._thumbs: list[tuple[float, QImage]] = []
        self._zoom = 1.0
        self._view_start = 0.0
        self._min_zoom = 1.0
        self._max_zoom = 64.0
        self._drag_mode: str | None = None
        self._trim_index = -1
        self._panning = False
        self._pan_start_x = 0.0
        self._pan_start_view = 0.0
        self._scrub_last_x = 0.0
        self._scrub_edge_dir = 0
        self._scrub_scroll_timer = QTimer(self)
        self._scrub_scroll_timer.setInterval(30)
        self._scrub_scroll_timer.timeout.connect(self._on_scrub_scroll_tick)
        self.setMinimumHeight(142)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip(
            trs(
                "Click or drag on the timeline to move the playhead; the view "
                "follows it page-by-page when it leaves the visible range. "
                "Drag the selected segment edges to trim. "
                "Scroll or pinch to zoom; Shift+scroll, middle-drag or scrollbar to pan."
            )
        )

    @property
    def zoom(self) -> float:
        return self._zoom

    @property
    def playhead(self) -> float:
        return self._playhead

    def visible_duration(self) -> float:
        return self._duration / max(1.0, self._zoom)

    def view_start(self) -> float:
        return self._view_start

    def _clamp_view_start(self, value: float) -> float:
        max_start = max(0.0, self._duration - self.visible_duration())
        return max(0.0, min(float(value), max_start))

    def set_view_start(self, seconds: float, *, emit: bool = True) -> None:
        clamped = self._clamp_view_start(seconds)
        if abs(clamped - self._view_start) < 1e-9:
            return
        self._view_start = clamped
        self.update()
        if emit:
            self.view_changed.emit()

    def follow_playhead(self, *, page: bool = True, emit: bool = True) -> bool:
        """Bring the playhead back into view, shifting by whole pages."""
        vis = self.visible_duration()
        if self._duration <= vis + 1e-9:
            new_start = 0.0
        else:
            start = self._view_start
            end = start + vis
            t = self._playhead
            if start - 1e-9 <= t <= end + 1e-9:
                return False
            if page:
                if t > end:
                    steps = int((t - end) // vis) + 1
                    new_start = start + steps * vis
                else:
                    steps = int((start - t) // vis) + 1
                    new_start = start - steps * vis
            else:
                if t > end:
                    new_start = t - vis * 0.1
                else:
                    new_start = t - vis * 0.9
            new_start = self._clamp_view_start(new_start)
        if abs(new_start - self._view_start) < 1e-9:
            return False
        self._view_start = new_start
        self.update()
        if emit:
            self.view_changed.emit()
        return True

    def _apply_zoom_factor(
        self, factor: float, *, anchor_x: float | None = None
    ) -> None:
        new_zoom = max(
            self._min_zoom, min(self._max_zoom, self._zoom * float(factor))
        )
        if abs(new_zoom - self._zoom) < 1e-6:
            return
        track = self._track_rect()
        if anchor_x is None:
            anchor_x = track.left() + track.width() / 2.0
        ratio = 0.5
        if track.width() > 0:
            ratio = max(
                0.0, min(1.0, (float(anchor_x) - track.left()) / track.width())
            )
        anchor_time = self._view_start + ratio * self.visible_duration()
        self._zoom = new_zoom
        if self._zoom <= self._min_zoom + 1e-6:
            self._view_start = 0.0
        else:
            new_vis = self.visible_duration()
            self._view_start = self._clamp_view_start(
                anchor_time - ratio * new_vis
            )
        self.update()
        self.view_changed.emit()

    def reset_view(self) -> None:
        self._zoom = 1.0
        self._view_start = 0.0
        self.update()
        self.view_changed.emit()

    def set_segments(self, segments: list[CutSegment]) -> None:
        self._segments = [CutSegment(float(s.start), float(s.end)) for s in segments]
        self.update()

    def set_selected(self, index: int) -> None:
        self._selected = int(index)
        self.update()

    def set_playhead(self, seconds: float) -> None:
        self._playhead = max(0.0, min(float(seconds), self._duration))
        self.update()

    def add_thumbnail(self, timestamp: float, image: QImage | None) -> None:
        if image is None or image.isNull():
            return
        t = max(0.0, min(float(timestamp or 0.0), self._duration))
        if image.height() > 96:
            image = image.scaledToHeight(96, Qt.TransformationMode.SmoothTransformation)
        for idx, (cached_t, _img) in enumerate(self._thumbs):
            if abs(cached_t - t) < 0.02:
                self._thumbs[idx] = (t, image)
                self.update()
                return
        self._thumbs.append((t, image))
        self._thumbs.sort(key=lambda pair: pair[0])
        if len(self._thumbs) > 240:
            # Keep a bounded cache: retain the best thumbnail for each visible
            # tile, then fill the rest with entries nearest the view.
            step = self._tile_step_time()
            tolerance = max(0.005, step * 0.35)
            samples = self._tile_sample_times()
            keep_indices: set[int] = set()
            for sample in samples:
                best_idx = -1
                best_diff = tolerance
                for idx, pair in enumerate(self._thumbs):
                    diff = abs(pair[0] - sample)
                    if diff <= best_diff:
                        best_diff = diff
                        best_idx = idx
                if best_idx >= 0:
                    keep_indices.add(best_idx)
            mid = self._view_start + self.visible_duration() / 2.0
            others = [
                (idx, pair)
                for idx, pair in enumerate(self._thumbs)
                if idx not in keep_indices
            ]
            others.sort(key=lambda item: abs(item[1][0] - mid))
            remaining = max(0, 240 - len(keep_indices))
            keep_indices.update(idx for idx, _pair in others[:remaining])
            self._thumbs = [
                pair for idx, pair in enumerate(self._thumbs) if idx in keep_indices
            ]
        self.update()

    def _tile_width(self) -> float:
        track = self._track_rect()
        return max(90.0, track.height() * 1.55)

    def _tile_step_time(self) -> float:
        track = self._track_rect()
        if track.width() <= 0:
            return self._duration
        return self.visible_duration() * self._tile_width() / track.width()

    def _tile_sample_times(self) -> list[float]:
        track = self._track_rect()
        if track.width() <= 0:
            return []
        tile_w = self._tile_width()
        vis = self.visible_duration()
        start = self.view_start()
        times: list[float] = []
        x = 0.0
        while x < track.width() - 1e-6:
            t = start + (x / track.width()) * vis
            if 0.0 <= t <= self._duration:
                times.append(t)
            x += tile_w
        return times

    def _nearest_thumbnail(
        self, timestamp: float, tolerance: float
    ) -> QImage | None:
        best: QImage | None = None
        best_diff = tolerance
        for cached_t, image in self._thumbs:
            diff = abs(cached_t - timestamp)
            if diff <= best_diff:
                best_diff = diff
                best = image
        return best

    def missing_thumbnail_times(
        self, exclude: list[float] | None = None
    ) -> list[float]:
        step = self._tile_step_time()
        tolerance = max(0.005, step * 0.35)
        excluded = list(exclude or [])
        missing: list[float] = []
        for t in self._tile_sample_times():
            if any(abs(t - ct) <= tolerance for ct, _ in self._thumbs):
                continue
            if any(abs(t - et) <= tolerance for et in excluded):
                continue
            missing.append(t)
        return missing

    # -- coordinate helpers -------------------------------------------------
    def _track_rect(self) -> QRectF:
        left = 34.0
        right = 12.0
        top = 26.0
        bottom = 8.0
        return QRectF(
            left,
            top,
            max(1.0, self.width() - left - right),
            max(1.0, self.height() - top - bottom),
        )

    def _x_for_time(self, seconds: float) -> float:
        track = self._track_rect()
        t = max(0.0, min(float(seconds), self._duration))
        vis = max(1e-9, self.visible_duration())
        return track.left() + ((t - self._view_start) / vis) * track.width()

    def _time_for_x(self, x: float) -> float:
        track = self._track_rect()
        if track.width() <= 0:
            return self._view_start
        ratio = (float(x) - track.left()) / track.width()
        ratio = max(0.0, min(1.0, ratio))
        return max(
            0.0,
            min(self._duration, self._view_start + ratio * self.visible_duration()),
        )

    # -- painting -----------------------------------------------------------
    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(16, 18, 22))
        track = self._track_rect()
        painter.setPen(QPen(QColor(255, 255, 255, 35), 1))
        painter.setBrush(QColor(35, 38, 45))
        painter.drawRoundedRect(track, 4.0, 4.0)

        if self._thumbs:
            clip = QPainterPath()
            clip.addRoundedRect(track, 4.0, 4.0)
            painter.save()
            painter.setClipPath(clip)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            tile_w = self._tile_width()
            step = self._tile_step_time()
            tolerance = max(0.005, step * 0.35)
            vis = self.visible_duration()
            start = self.view_start()
            x = track.left()
            while x < track.right() - 1e-6:
                tile_right = min(track.right(), x + tile_w)
                width = max(1.0, tile_right - x)
                sample_t = start + ((x - track.left()) / track.width()) * vis
                image = (
                    self._nearest_thumbnail(sample_t, tolerance)
                    if 0.0 <= sample_t <= self._duration
                    else None
                )
                dest = QRectF(x, track.top(), width, track.height())
                if image is not None and not image.isNull():
                    dest_aspect = dest.width() / max(1.0, dest.height())
                    sw = float(max(1, image.width()))
                    sh = float(max(1, image.height()))
                    sx = 0.0
                    sy = 0.0
                    src_aspect = sw / max(1.0, sh)
                    if src_aspect > dest_aspect:
                        new_sw = sh * dest_aspect
                        sx = (sw - new_sw) / 2.0
                        sw = new_sw
                    elif src_aspect < dest_aspect:
                        new_sh = sw / dest_aspect
                        sy = (sh - new_sh) / 2.0
                        sh = new_sh
                    painter.drawImage(dest, image, QRectF(sx, sy, sw, sh))
                else:
                    painter.fillRect(dest, QColor(40, 43, 51))
                painter.setPen(QPen(QColor(255, 255, 255, 22), 1))
                painter.drawLine(
                    QPointF(tile_right, track.top()),
                    QPointF(tile_right, track.bottom()),
                )
                x += tile_w
            painter.fillRect(track, QColor(0, 0, 0, 35))
            painter.restore()

        # Track header label.
        head_font = painter.font()
        head_font.setPointSize(8)
        head_font.setBold(True)
        painter.setFont(head_font)
        painter.setPen(QColor(200, 205, 215, 150))
        painter.drawText(
            QRectF(0.0, track.top(), 28.0, track.height()),
            Qt.AlignmentFlag.AlignCenter,
            "V1",
        )

        # Time ruler (top, editor-style).
        font = painter.font()
        font.setPointSize(9)
        font.setBold(False)
        painter.setFont(font)
        tick_count = 8
        visible = self.visible_duration()
        start = self.view_start()
        for i in range(tick_count + 1):
            t = start + visible * i / tick_count
            if t < -1e-9 or t > self._duration + 1e-9:
                continue
            t = max(0.0, min(self._duration, t))
            x = self._x_for_time(t)
            painter.setPen(QPen(QColor(255, 255, 255, 35), 1))
            painter.drawLine(QPointF(x, track.top()), QPointF(x, track.bottom()))
            painter.setPen(QPen(QColor(200, 205, 215, 110), 1))
            painter.drawLine(QPointF(x, 20.0), QPointF(x, track.top()))
            painter.setPen(QColor(205, 210, 220, 185))
            label = self._ruler_label(t)
            metrics = painter.fontMetrics()
            tw = metrics.horizontalAdvance(label)
            lx = min(max(track.left(), x - tw / 2.0), track.right() - tw)
            painter.drawText(QPointF(lx, 15.0), label)

        accent = _accent_color()
        painter.save()
        painter.setClipRect(
            QRectF(track.left(), 0.0, track.width(), float(self.height()))
        )
        draw_order = [
            idx for idx in range(len(self._segments)) if idx != self._selected
        ] + ([self._selected] if 0 <= self._selected < len(self._segments) else [])
        for idx in draw_order:
            seg = self._segments[idx]
            x1 = self._x_for_time(seg.start)
            x2 = self._x_for_time(seg.end)
            if x2 < x1:
                x1, x2 = x2, x1
            if x2 < track.left() - 4.0 or x1 > track.right() + 4.0:
                continue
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
            if rect.width() > 30.0:
                painter.save()
                painter.setPen(QColor(255, 255, 255, 225))
                lbl_font = painter.font()
                lbl_font.setPointSize(8)
                lbl_font.setBold(True)
                painter.setFont(lbl_font)
                painter.drawText(
                    rect.adjusted(4.0, 0.0, -4.0, 0.0),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                    f"#{idx + 1}",
                )
                painter.restore()

        painter.restore()

        # Playhead (line through ruler + track, handle in the ruler).
        px = self._x_for_time(self._playhead)
        if track.left() - 8.0 <= px <= track.right() + 8.0:
            painter.setPen(QPen(QColor(255, 255, 255, 235), 2))
            painter.drawLine(QPointF(px, 6.0), QPointF(px, track.bottom() + 2.0))
            painter.setBrush(QColor(255, 255, 255, 235))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(
                [
                    QPointF(px - 5.0, 2.0),
                    QPointF(px + 5.0, 2.0),
                    QPointF(px, 10.0),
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

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.update()
        self.view_changed.emit()

    # -- interaction --------------------------------------------------------
    def _selected_handles(self) -> tuple[float, float] | None:
        if not (0 <= self._selected < len(self._segments)):
            return None
        seg = self._segments[self._selected]
        return self._x_for_time(seg.start), self._x_for_time(seg.end)

    def event(self, event) -> bool:  # noqa: N802
        try:
            if event.type() == QEvent.Type.NativeGesture:
                if event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture:
                    factor = max(0.5, min(2.0, 1.0 + float(event.value())))
                    anchor_x = None
                    try:
                        anchor_x = float(event.position().x())
                    except Exception:
                        anchor_x = None
                    self._apply_zoom_factor(factor, anchor_x=anchor_x)
                    event.accept()
                    return True
        except Exception:
            pass
        return super().event(event)

    def wheelEvent(self, event) -> None:  # noqa: N802
        delta_y = event.angleDelta().y()
        delta_x = event.angleDelta().x()
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if (delta_y == 0 and delta_x == 0):
            return super().wheelEvent(event)
        is_touchpad_scroll = False
        try:
            pixel_delta = event.pixelDelta()
            if pixel_delta is not None and not pixel_delta.isNull():
                is_touchpad_scroll = True
        except Exception:
            pass
        try:
            phase = event.phase()
            if phase != Qt.ScrollPhase.NoScrollPhase:
                is_touchpad_scroll = True
        except Exception:
            pass
        if is_touchpad_scroll:
            # Two-finger vertical touchpad scrolling must do nothing (no zoom).
            if delta_x != 0 and abs(delta_x) > abs(delta_y):
                direction = -1.0 if delta_x > 0 else 1.0
                self.set_view_start(
                    self._view_start + direction * self.visible_duration() * 0.15
                )
            event.accept()
            return
        if shift or (delta_y == 0 and delta_x != 0):
            amount = delta_x if delta_x != 0 else delta_y
            direction = -1.0 if amount > 0 else 1.0
            self.set_view_start(
                self._view_start + direction * self.visible_duration() * 0.15
            )
            event.accept()
            return
        factor = 1.25 if delta_y > 0 else 1.0 / 1.25
        anchor_x = None
        try:
            anchor_x = float(event.position().x())
        except Exception:
            anchor_x = None
        self._apply_zoom_factor(factor, anchor_x=anchor_x)
        event.accept()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = True
            self._pan_start_x = float(event.position().x())
            self._pan_start_view = self._view_start
            event.accept()
            return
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
        self._scrub_last_x = float(pos.x())
        self._update_scrub_edge_dir(float(pos.x()))
        self.playhead_changed.emit(t)
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        if self._panning:
            track = self._track_rect()
            if track.width() > 0:
                dx = float(pos.x()) - self._pan_start_x
                self.set_view_start(
                    self._pan_start_view - dx * self.visible_duration() / track.width()
                )
            event.accept()
            return
        if self._drag_mode in ("trim_start", "trim_end") and 0 <= self._trim_index < len(self._segments):
            seg = self._segments[self._trim_index]
            t = self._time_for_x(pos.x())
            if self._drag_mode == "trim_start":
                new_start = min(max(0.0, t), max(0.0, seg.end - MIN_SEGMENT_DURATION))
                new_end = seg.end
            else:
                new_start = seg.start
                new_end = max(min(self._duration, t), min(self._duration, seg.start + MIN_SEGMENT_DURATION))
            self.segment_trimmed.emit(self._trim_index, new_start, new_end)
            event.accept()
            return
        if self._drag_mode == "scrub":
            track = self._track_rect()
            x = float(pos.x())
            self._update_scrub_edge_dir(x)
            if track.width() > 0:
                dx = x - self._scrub_last_x
                self._scrub_last_x = x
                target = max(
                    0.0,
                    min(
                        self._duration,
                        self._playhead + dx * self.visible_duration() / track.width(),
                    ),
                )
                if abs(target - self._playhead) > 1e-9:
                    self.playhead_changed.emit(target)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def _update_scrub_edge_dir(self, x: float) -> None:
        track = self._track_rect()
        edge = max(18.0, track.width() * 0.03)
        if x >= track.right() - edge:
            self._scrub_edge_dir = 1
        elif x <= track.left() + edge:
            self._scrub_edge_dir = -1
        else:
            self._scrub_edge_dir = 0
        if self._drag_mode == "scrub" and self._scrub_edge_dir != 0:
            if not self._scrub_scroll_timer.isActive():
                self._scrub_scroll_timer.start()
        else:
            self._scrub_scroll_timer.stop()

    def _on_scrub_scroll_tick(self) -> None:
        if self._drag_mode != "scrub" or self._scrub_edge_dir == 0:
            self._scrub_scroll_timer.stop()
            return
        step = (
            self._scrub_edge_dir
            * self.visible_duration()
            * 0.6
            * (self._scrub_scroll_timer.interval() / 1000.0)
        )
        target = max(0.0, min(self._duration, self._playhead + step))
        if abs(target - self._playhead) < 1e-9:
            self._scrub_scroll_timer.stop()
            return
        self.playhead_changed.emit(target)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.MiddleButton and self._panning:
            self._panning = False
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and self._drag_mode is not None:
            self._drag_mode = None
            self._trim_index = -1
            self._scrub_edge_dir = 0
            self._scrub_scroll_timer.stop()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class _CutLoadWorkerSignals(QObject):
    loaded = Signal(bytes, object)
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
                scale_width=1280,
                image_format="mjpeg",
                timeout=15,
            )
        except Exception as exc:
            try:
                self.signals.failed.emit(str(exc))
            except RuntimeError:
                pass
            return
        try:
            self.signals.loaded.emit(bytes(frame), [])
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
                scale_width=1280,
                image_format="mjpeg",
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


class _CutThumbBatchWorkerSignals(QObject):
    thumb = Signal(float, bytes)
    failed = Signal(float)
    done = Signal()


class _CutThumbBatchWorker(QRunnable):
    """Generate visible-window timeline thumbnails with fast seeks."""

    def __init__(
        self, path: str, ffmpeg_bin: str, timestamps: list[float]
    ) -> None:
        super().__init__()
        self._path = path
        self._ffmpeg_bin = ffmpeg_bin
        self._timestamps = [float(t) for t in timestamps]
        self.signals = _CutThumbBatchWorkerSignals()

    def run(self) -> None:
        for timestamp in self._timestamps:
            data = extract_thumbnail_at(
                self._path,
                self._ffmpeg_bin,
                timestamp=timestamp,
                height=72,
            )
            if data:
                try:
                    self.signals.thumb.emit(float(timestamp), bytes(data))
                except RuntimeError:
                    return
            else:
                try:
                    self.signals.failed.emit(float(timestamp))
                except RuntimeError:
                    return
        try:
            self.signals.done.emit()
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
        fps: float = 30.0,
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
        try:
            self._fps = max(1.0, float(fps or 30.0))
        except (TypeError, ValueError):
            self._fps = 30.0
        self._k_held = False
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
        self._frame_times: dict[int, float] = {}
        self._wanted_time = 0.0
        self._last_requested_time = -1.0
        self._seek_timer = QTimer(self)
        self._seek_timer.setSingleShot(True)
        self._seek_timer.setInterval(120)
        self._seek_timer.timeout.connect(self._request_frame_at_wanted)
        self._thumb_worker: _CutThumbBatchWorker | None = None
        self._thumb_worker_running = False
        self._thumb_failed_times: list[float] = []
        self._thumb_timer = QTimer(self)
        self._thumb_timer.setSingleShot(True)
        self._thumb_timer.setInterval(90)
        self._thumb_timer.timeout.connect(self._request_timeline_thumbnails)
        self._shuttle_direction = 0
        self._shuttle_rate = 1.0
        self._shuttle_timer = QTimer(self)
        self._shuttle_timer.setInterval(40)
        self._shuttle_timer.timeout.connect(self._on_shuttle_tick)
        self._last_deleted_segment: tuple[int, CutSegment] | None = None
        self._restore_ready = False

        self._build_shell_ui()
        self._install_shortcuts()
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
        precise = bool(
            hasattr(self, "_precise_check") and self._precise_check.isChecked()
        )
        return {
            "input_path": self._input_path,
            "segments": [CutSegment(s.start, s.end) for s in self._segments],
            "mode": "precise" if precise else "fast",
            "has_audio": self._has_audio,
            "duration_seconds": total_duration(self._segments),
        }

    def exec(self) -> int:
        return exec_with_backdrop(self)

    def done(self, result: int) -> None:
        self._cancelled = True
        self._k_held = False
        self._seek_timer.stop()
        self._thumb_timer.stop()
        self._shuttle_timer.stop()
        app = QApplication.instance()
        if app is not None:
            try:
                app.removeEventFilter(self)
            except Exception:
                pass
        super().done(result)

    # -- loading ------------------------------------------------------------
    def _start_initial_load(self) -> None:
        worker = _CutLoadWorker(self._input_path, self._ffmpeg_bin, self._duration)
        worker.signals.loaded.connect(self._on_initial_loaded)
        worker.signals.failed.connect(self._on_initial_failed)
        self._load_worker = worker
        QThreadPool.globalInstance().start(worker)

    def _on_initial_loaded(self, frame_png: bytes, thumbs: object) -> None:
        if self._cancelled:
            return
        self._load_worker = None
        image = QImage.fromData(bytes(frame_png))
        if image.isNull():
            self._on_initial_failed(trs("Could not load the preview frame."))
            return
        self._image = image
        self._initial_thumbs = list(thumbs) if isinstance(thumbs, list) else []
        self._error_text = ""
        self._source_info.setText(
            f"{Path(self._input_path).name}   •   {format_timecode(self._duration)}"
        )
        self._editor_page = self._build_editor_page()
        self._stack.addWidget(self._editor_page)
        self._stack.setCurrentWidget(self._editor_page)
        self._hint_label.setText(self._default_hint_text())
        self._export_button.setEnabled(True)
        if hasattr(self, "_timeline"):
            self._timeline.add_thumbnail(0.0, self._image)
        self._refresh_all(select_index=0, move_playhead=False)
        self._set_playhead(0.0, request_frame=False)
        self._preview_widget.set_image(self._image)
        self._thumb_timer.start(20)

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
        outer.setContentsMargins(20, 10, 20, 14)
        outer.setSpacing(8)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(28, 0, 0, 0)
        title = QLabel(trs("Video cut"), self)
        title.setStyleSheet("font-size: 16pt; font-weight: 600;")
        header_row.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter)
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
        self._hint_label.setStyleSheet("font-size: 12pt; opacity: 0.88;")
        footer.addWidget(self._hint_label, 1)
        self._cancel_button = QPushButton(trs("Cancel"), self)
        self._cancel_button.setObjectName("cutCancelButton")
        self._cancel_button.setAutoDefault(False)
        self._cancel_button.clicked.connect(self.reject)
        footer.addWidget(self._cancel_button)
        self._export_button = QPushButton(trs("Apply"), self)
        self._export_button.setObjectName("cutApplyButton")
        self._export_button.setToolTip(
            trs("Insert the generated FFmpeg cut command into the command preview.")
        )
        self._export_button.setDefault(True)
        self._export_button.setEnabled(False)
        self._export_button.clicked.connect(self._on_export_clicked)
        footer.addWidget(self._export_button)
        outer.addLayout(footer)

    @staticmethod
    def _default_hint_text() -> str:
        return trs(
            "Vágás a lejátszásfejnél · Szegmens mozgatása fel/le · "
            "Szegmens törlése/visszaállítása · Pontos vágás · Alkalmaz"
        )

    # -- editor page --------------------------------------------------------
    def _build_editor_page(self) -> QWidget:
        page = QWidget(self)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(8)

        self._preview_widget = CutPreviewWidget(page)
        page_layout.addWidget(self._preview_widget, 1)

        self._timeline = CutTimelineWidget(self._duration, page)
        self._timeline.playhead_changed.connect(self._on_timeline_playhead)
        self._timeline.segment_selected.connect(self._on_timeline_segment_selected)
        self._timeline.segment_trimmed.connect(self._on_timeline_segment_trimmed)
        self._timeline.view_changed.connect(self._on_timeline_view_changed)
        page_layout.addWidget(self._timeline)
        self._timeline_scroll = QScrollBar(Qt.Orientation.Horizontal, page)
        self._timeline_scroll.setObjectName("cutTimelineScroll")
        self._timeline_scroll.valueChanged.connect(self._on_timeline_scroll_changed)
        page_layout.addWidget(self._timeline_scroll)
        self._syncing_timeline_scroll = False

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(6)
        self._playhead_label = QLabel("", page)
        self._playhead_label.setStyleSheet("font-size: 10pt; opacity: 0.85;")
        toolbar.addWidget(self._playhead_label)
        toolbar.addStretch(1)

        self._split_button = QPushButton(trs("Split at playhead"), page)
        self._split_button.setObjectName("cutSplitButton")
        self._split_button.setAutoDefault(False)
        self._split_button.setToolTip(trs("Split at playhead") + " (B)")
        self._split_button.clicked.connect(self._split_at_playhead)
        toolbar.addWidget(self._split_button)

        self._up_button = QPushButton("↑", page)
        self._up_button.setObjectName("cutMoveUpButton")
        self._up_button.setFixedWidth(34)
        self._up_button.setAutoDefault(False)
        self._up_button.setToolTip(trs("Move up"))
        self._up_button.clicked.connect(lambda _c=False: self._move_selected(-1))
        toolbar.addWidget(self._up_button)

        self._down_button = QPushButton("↓", page)
        self._down_button.setObjectName("cutMoveDownButton")
        self._down_button.setFixedWidth(34)
        self._down_button.setAutoDefault(False)
        self._down_button.setToolTip(trs("Move down"))
        self._down_button.clicked.connect(lambda _c=False: self._move_selected(1))
        toolbar.addWidget(self._down_button)

        self._delete_button = QPushButton(trs("Delete segment"), page)
        self._delete_button.setObjectName("cutDeleteButton")
        self._delete_button.setAutoDefault(False)
        self._delete_button.setToolTip(trs("Delete segment") + " (X)")
        self._delete_button.clicked.connect(self._delete_selected_segment)
        toolbar.addWidget(self._delete_button)

        self._precise_check = QCheckBox(trs("Precise cut"), page)
        self._precise_check.setObjectName("cutPreciseCheck")
        self._precise_check.setChecked(False)
        self._precise_check.setToolTip(
            trs(
                "Fast copy is default: keyframe-accurate, no re-encode. "
                "Enable precise cut for frame-accurate re-encoding."
            )
        )
        toolbar.addWidget(self._precise_check)
        page_layout.addLayout(toolbar)
        self._update_timeline_scrollbar()
        return page

    def _on_timeline_view_changed(self) -> None:
        self._update_timeline_scrollbar()
        if hasattr(self, "_thumb_timer") and not self._thumb_timer.isActive():
            self._thumb_timer.start()

    def _request_timeline_thumbnails(self) -> None:
        if self._cancelled or not hasattr(self, "_timeline"):
            return
        missing = self._timeline.missing_thumbnail_times(
            exclude=self._thumb_failed_times
        )
        if not missing:
            return
        if self._thumb_worker_running:
            return
        batch = missing[:10]
        if not batch:
            return
        self._thumb_worker_running = True
        worker = _CutThumbBatchWorker(
            self._input_path, self._ffmpeg_bin, batch
        )
        worker.signals.thumb.connect(self._on_timeline_thumb_ready)
        worker.signals.failed.connect(self._on_timeline_thumb_failed)
        worker.signals.done.connect(self._on_timeline_thumb_batch_done)
        self._thumb_worker = worker
        QThreadPool.globalInstance().start(worker)

    def _on_timeline_thumb_ready(self, timestamp: float, png: bytes) -> None:
        if self._cancelled:
            return
        image = QImage.fromData(bytes(png), "PNG")
        if image.isNull() or not hasattr(self, "_timeline"):
            if hasattr(self, "_timeline"):
                self._on_timeline_thumb_failed(float(timestamp))
            return
        self._timeline.add_thumbnail(float(timestamp), image)

    def _on_timeline_thumb_failed(self, timestamp: float) -> None:
        t = float(timestamp)
        if any(abs(t - existing) < 0.05 for existing in self._thumb_failed_times):
            return
        self._thumb_failed_times.append(t)
        if len(self._thumb_failed_times) > 400:
            self._thumb_failed_times = self._thumb_failed_times[-400:]

    def _on_timeline_thumb_batch_done(self) -> None:
        self._thumb_worker_running = False
        self._thumb_worker = None
        if self._cancelled:
            return
        if hasattr(self, "_thumb_timer"):
            self._thumb_timer.start(10)

    def _update_timeline_scrollbar(self) -> None:
        if not hasattr(self, "_timeline_scroll") or not hasattr(self, "_timeline"):
            return
        if getattr(self, "_syncing_timeline_scroll", False):
            return
        self._syncing_timeline_scroll = True
        try:
            vis = self._timeline.visible_duration()
            max_start = max(0.0, self._duration - vis)
            max_val = int(round(max_start * 1000.0))
            self._timeline_scroll.setRange(0, max_val)
            self._timeline_scroll.setPageStep(max(1, int(round(vis * 1000.0))))
            self._timeline_scroll.setSingleStep(max(1, int(round(vis * 50.0))))
            self._timeline_scroll.setValue(
                int(round(self._timeline.view_start() * 1000.0))
            )
            self._timeline_scroll.setEnabled(max_val > 0)
        finally:
            self._syncing_timeline_scroll = False

    def _on_timeline_scroll_changed(self, value: int) -> None:
        if getattr(self, "_syncing_timeline_scroll", False):
            return
        if hasattr(self, "_timeline"):
            self._timeline.set_view_start(value / 1000.0, emit=False)

    # -- refresh helpers ----------------------------------------------------
    def _refresh_all(
        self, *, select_index: int | None = None, move_playhead: bool = False
    ) -> None:
        if select_index is not None and self._segments:
            self._selected = max(0, min(int(select_index), len(self._segments) - 1))
        if not self._segments:
            self._selected = -1
        elif self._selected < 0 or self._selected >= len(self._segments):
            self._selected = max(0, min(self._selected, len(self._segments) - 1))
        self._update_timeline()
        self._update_toolbar()
        self._update_playhead_label()
        if move_playhead and 0 <= self._selected < len(self._segments):
            self._set_playhead(self._segments[self._selected].start, request_frame=True)

    def _update_timeline(self) -> None:
        self._timeline.set_segments(self._segments)
        self._timeline.set_selected(self._selected)
        self._timeline.set_playhead(self._playhead)

    def _update_toolbar(self) -> None:
        valid = 0 <= self._selected < len(self._segments)
        self._up_button.setEnabled(valid and self._selected > 0)
        self._down_button.setEnabled(valid and self._selected < len(self._segments) - 1)
        self._delete_button.setEnabled(len(self._segments) > 1 and valid)
        self._split_button.setEnabled(bool(self._segments))

    def _update_playhead_label(self) -> None:
        text = (
            trs("Playhead: {var} / {var}")
            .replace("{var}", format_timecode(self._playhead), 1)
            .replace("{var}", format_timecode(self._duration), 1)
        )
        if self._shuttle_direction > 0:
            text += f"   •   ▶ {self._shuttle_rate:g}×"
        elif self._shuttle_direction < 0:
            text += f"   •   ◀ {self._shuttle_rate:g}×"
        self._playhead_label.setText(text)

    def _sync_selected_segment_to_playhead(self) -> None:
        if not self._segments:
            return
        idx = find_segment_at_time(
            self._segments, self._playhead, selected_index=self._selected
        )
        if idx is None or idx == self._selected:
            return
        self._selected = idx
        if hasattr(self, "_timeline"):
            self._timeline.set_selected(idx)
        if hasattr(self, "_up_button"):
            self._update_toolbar()

    def _set_playhead(self, seconds: float, *, request_frame: bool = True) -> None:
        t = max(0.0, min(float(seconds), self._duration))
        self._playhead = t
        if hasattr(self, "_timeline"):
            self._timeline.set_playhead(t)
            self._timeline.follow_playhead(page=True, emit=True)
        self._sync_selected_segment_to_playhead()
        if hasattr(self, "_playhead_label"):
            self._update_playhead_label()
        if hasattr(self, "_timeline_scroll"):
            self._update_timeline_scrollbar()
        if hasattr(self, "_thumb_timer") and not self._thumb_timer.isActive():
            self._thumb_timer.start()
        if request_frame and self.has_frame:
            self._schedule_frame(t)

    # -- segment operations -------------------------------------------------
    def _clear_restore_state(self) -> None:
        self._restore_ready = False
        self._last_deleted_segment = None

    def _on_timeline_segment_selected(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._segments):
            return
        self._clear_restore_state()
        self._selected = idx
        if hasattr(self, "_timeline"):
            self._timeline.set_selected(idx)
        self._update_toolbar()

    def _on_timeline_playhead(self, seconds: float) -> None:
        self._shuttle_stop()
        self._clear_restore_state()
        self._set_playhead(seconds, request_frame=True)

    def _on_timeline_segment_trimmed(
        self, idx: int, start: float, end: float
    ) -> None:
        if idx < 0 or idx >= len(self._segments):
            return
        self._clear_restore_state()
        self._segments = trim_segment(
            self._segments, idx, start, end, self._duration
        )
        self._update_timeline()
        self._update_toolbar()

    def _split_at_playhead(self) -> None:
        self._shuttle_stop()
        self._clear_restore_state()
        new_segments, new_idx = split_at_source_time(
            self._segments, self._playhead, selected_index=self._selected
        )
        if new_idx is None:
            self._hint_label.setText(trs("Cannot split at the playhead here."))
            return
        self._segments = new_segments
        self._selected = new_idx
        self._refresh_all(select_index=new_idx, move_playhead=False)
        self._hint_label.setText(self._default_hint_text())

    def _delete_selected_segment(self) -> None:
        if len(self._segments) <= 1 or not (0 <= self._selected < len(self._segments)):
            return
        self._shuttle_stop()
        saved_index = self._selected
        saved_segment = self._segments[saved_index]
        self._segments = delete_segment(self._segments, saved_index)
        self._last_deleted_segment = (
            saved_index,
            CutSegment(saved_segment.start, saved_segment.end),
        )
        self._restore_ready = True
        new_idx = min(saved_index, len(self._segments) - 1)
        self._refresh_all(select_index=new_idx, move_playhead=False)

    def _toggle_delete_restore_selected_segment(self) -> None:
        if not self.has_frame or not hasattr(self, "_segments"):
            return
        if self._restore_ready and self._last_deleted_segment is not None:
            idx, seg = self._last_deleted_segment
            idx = max(0, min(int(idx), len(self._segments)))
            self._segments = (
                list(self._segments[:idx])
                + [CutSegment(seg.start, seg.end)]
                + list(self._segments[idx:])
            )
            self._last_deleted_segment = None
            self._restore_ready = False
            self._refresh_all(select_index=idx, move_playhead=False)
            return
        self._delete_selected_segment()

    def _move_selected(self, delta: int) -> None:
        if not (0 <= self._selected < len(self._segments)):
            return
        target = self._selected + int(delta)
        if target < 0 or target >= len(self._segments):
            return
        self._clear_restore_state()
        self._segments = move_segment(self._segments, self._selected, delta)
        self._selected = target
        self._refresh_all(select_index=target, move_playhead=False)

    # -- keyboard shortcuts / shuttle -------------------------------------
    def _install_shortcuts(self) -> None:
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        try:
            if not self.isVisible():
                return super().eventFilter(watched, event)
            etype = event.type()
            if etype not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                return super().eventFilter(watched, event)
            if not self.has_frame or not hasattr(self, "_timeline"):
                return super().eventFilter(watched, event)
            key = event.key()
            if key not in (
                Qt.Key.Key_J,
                Qt.Key.Key_K,
                Qt.Key.Key_L,
                Qt.Key.Key_B,
                Qt.Key.Key_X,
            ):
                return super().eventFilter(watched, event)
            modifiers = event.modifiers()
            if modifiers & (
                Qt.KeyboardModifier.ControlModifier
                | Qt.KeyboardModifier.AltModifier
                | Qt.KeyboardModifier.MetaModifier
            ):
                return super().eventFilter(watched, event)
            if etype == QEvent.Type.KeyRelease:
                if key == Qt.Key.Key_K:
                    if not event.isAutoRepeat():
                        self._k_held = False
                    event.accept()
                    return True
                return super().eventFilter(watched, event)
            # KeyPress
            if event.isAutoRepeat():
                event.accept()
                return True
            if key == Qt.Key.Key_K:
                self._k_held = True
                self._shuttle_stop()
                event.accept()
                return True
            if key == Qt.Key.Key_L:
                if self._k_held:
                    self._step_frame(1)
                else:
                    self._shuttle_forward()
                event.accept()
                return True
            if key == Qt.Key.Key_J:
                if self._k_held:
                    self._step_frame(-1)
                else:
                    self._shuttle_reverse()
                event.accept()
                return True
            if key == Qt.Key.Key_B:
                self._shortcut_split()
                event.accept()
                return True
            if key == Qt.Key.Key_X:
                self._toggle_delete_restore_selected_segment()
                event.accept()
                return True
        except Exception:
            pass
        return super().eventFilter(watched, event)

    def _shortcut_split(self) -> None:
        if not self.has_frame or not hasattr(self, "_timeline"):
            return
        self._split_at_playhead()

    def _step_frame(self, direction: int) -> None:
        if not self.has_frame or not hasattr(self, "_timeline"):
            return
        self._shuttle_stop()
        self._clear_restore_state()
        frame_duration = 1.0 / max(1.0, self._fps)
        target = max(
            0.0,
            min(self._duration, self._playhead + int(direction) * frame_duration),
        )
        if abs(target - self._playhead) < 1e-9:
            return
        self._set_playhead(target, request_frame=True)

    def _shuttle_forward(self) -> None:
        if not self.has_frame or not hasattr(self, "_timeline"):
            return
        self._clear_restore_state()
        if self._shuttle_direction != 1:
            self._shuttle_direction = 1
            self._shuttle_rate = 1.0
        else:
            self._shuttle_rate = min(8.0, self._shuttle_rate * 2.0)
        if not self._shuttle_timer.isActive():
            self._shuttle_timer.start()
        self._update_playhead_label()

    def _shuttle_reverse(self) -> None:
        if not self.has_frame or not hasattr(self, "_timeline"):
            return
        self._clear_restore_state()
        if self._shuttle_direction != -1:
            self._shuttle_direction = -1
            self._shuttle_rate = 1.0
        else:
            self._shuttle_rate = min(8.0, self._shuttle_rate * 2.0)
        if not self._shuttle_timer.isActive():
            self._shuttle_timer.start()
        self._update_playhead_label()

    def _shuttle_stop(self) -> None:
        if self._shuttle_direction != 0 or self._shuttle_timer.isActive():
            self._shuttle_direction = 0
            self._shuttle_rate = 1.0
            self._shuttle_timer.stop()
            if hasattr(self, "_playhead_label"):
                self._update_playhead_label()

    def _on_shuttle_tick(self) -> None:
        if self._cancelled or self._shuttle_direction == 0 or not self.has_frame:
            self._shuttle_stop()
            return
        step = (
            self._shuttle_direction
            * self._shuttle_rate
            * (self._shuttle_timer.interval() / 1000.0)
        )
        target = max(0.0, min(self._duration, self._playhead + step))
        if abs(target - self._playhead) < 1e-9:
            self._shuttle_stop()
            return
        self._set_playhead(target, request_frame=True)

    def _on_export_clicked(self) -> None:
        if not self._segments:
            QMessageBox.warning(
                self, trs("Video cut"), trs("No segments to export.")
            )
            return
        if total_duration(self._segments) <= 0.0:
            QMessageBox.warning(
                self, trs("Video cut"), trs("No segments to export.")
            )
            return
        self.accept()

    # -- async preview frame ------------------------------------------------
    def _schedule_frame(self, seconds: float) -> None:
        self._wanted_time = max(0.0, min(float(seconds), self._duration))
        if self._cancelled or not self.has_frame:
            return
        if self._frame_worker_running:
            # Keep only the latest scrubbed time; it starts as soon as the
            # current FFmpeg extraction finishes (no waiting for mouse-up).
            self._pending_frame_time = self._wanted_time
            return
        self._start_frame_worker(self._wanted_time)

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
        self._frame_times[rid] = float(timestamp)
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
        frame_time = self._frame_times.pop(request_id, self._wanted_time)
        if request_id == self._frame_request_id:
            image = QImage.fromData(bytes(png))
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
        if self._cancelled or not self.has_frame:
            return
        self._pending_frame_time = None
        target = self._wanted_time
        if abs(target - self._last_requested_time) < 0.02:
            return
        self._start_frame_worker(target)
