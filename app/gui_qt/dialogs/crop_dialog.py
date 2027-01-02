#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Interactive crop editor dialog with live output preview."""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    QPointF,
    QRectF,
    QRunnable,
    Qt,
    QThreadPool,
    Signal,
)
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.domain.crop_geometry import (
    center_crop,
    crop_filter_string,
    fit_aspect_crop,
    move_crop,
    normalize_crop,
    resize_centered_crop,
    resize_crop,
)
from app.gui_qt.dialogs._modal_backdrop import exec_with_backdrop
from app.services.media.frame_preview import extract_preview_frame
from app.shared.i18n import trs
from app.shared.utils.theme import get_accent


_HANDLE_NAMES = ("nw", "n", "ne", "e", "se", "s", "sw", "w")


def _ratio_caption(width: int, height: int) -> str:
    w = max(1, int(width))
    h = max(1, int(height))
    divisor = math.gcd(w, h)
    return f"{w // divisor}:{h // divisor}"


class CropCanvas(QWidget):
    """Image preview with a draggable/resizable crop rectangle."""

    crop_changed = Signal()

    def __init__(self, image: QImage, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._image = image
        self._aspect: float | None = None
        self._keep_centered = True
        self._crop = normalize_crop(
            0, 0, image.width(), image.height(), image.width(), image.height()
        )
        self._drag_mode: str | None = None
        self._active_handle: str | None = None
        self._drag_start_widget = QPointF()
        self._drag_start_crop = self._crop
        self._new_anchor = QPointF()
        self.setMinimumSize(440, 280)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    # -- public API ---------------------------------------------------------
    @property
    def image(self) -> QImage:
        return self._image

    @property
    def crop(self) -> tuple[int, int, int, int]:
        return self._crop

    @property
    def aspect_ratio(self) -> float | None:
        return self._aspect

    @property
    def keep_centered(self) -> bool:
        return self._keep_centered

    def set_keep_centered(
        self, enabled: bool, *, recenter: bool = True, emit: bool = True
    ) -> None:
        self._keep_centered = bool(enabled)
        if self._keep_centered and recenter:
            centered = center_crop(
                self._crop, self._image.width(), self._image.height()
            )
            if centered != self._crop:
                self._crop = centered
                self.update()
                if emit:
                    self.crop_changed.emit()
                return
        if emit:
            self.crop_changed.emit()

    def _unlock_centering(self) -> None:
        if not self._keep_centered:
            return
        self._keep_centered = False
        self.crop_changed.emit()

    def set_crop(self, rect: tuple[int, int, int, int], *, emit: bool = False) -> None:
        normalized = normalize_crop(
            *rect, self._image.width(), self._image.height()
        )
        if normalized == self._crop:
            return
        self._crop = normalized
        self.update()
        if emit:
            self.crop_changed.emit()

    def set_aspect_ratio(self, aspect: float | None) -> None:
        self._aspect = aspect if aspect and aspect > 0 else None
        if self._aspect is not None:
            fitted = fit_aspect_crop(
                self._crop,
                self._image.width(),
                self._image.height(),
                self._aspect,
            )
            if self._keep_centered:
                fitted = center_crop(
                    fitted, self._image.width(), self._image.height()
                )
            self.set_crop(fitted, emit=True)

    def reset_crop(self) -> None:
        self.set_crop(
            (0, 0, self._image.width(), self._image.height()), emit=True
        )

    # -- coordinate conversion ---------------------------------------------
    def _display_rect(self) -> QRectF:
        margin = 12.0
        avail_w = max(1.0, self.width() - 2 * margin)
        avail_h = max(1.0, self.height() - 2 * margin)
        iw = max(1, self._image.width())
        ih = max(1, self._image.height())
        scale = min(avail_w / iw, avail_h / ih)
        draw_w = iw * scale
        draw_h = ih * scale
        left = (self.width() - draw_w) / 2.0
        top = (self.height() - draw_h) / 2.0
        return QRectF(left, top, draw_w, draw_h)

    def _image_to_widget_point(self, ix: float, iy: float) -> QPointF:
        dr = self._display_rect()
        sx = dr.width() / max(1, self._image.width())
        sy = dr.height() / max(1, self._image.height())
        return QPointF(dr.left() + ix * sx, dr.top() + iy * sy)

    def _crop_widget_rect(self) -> QRectF:
        x, y, w, h = self._crop
        top_left = self._image_to_widget_point(x, y)
        bottom_right = self._image_to_widget_point(x + w, y + h)
        return QRectF(top_left, bottom_right)

    def _widget_to_image(self, pos: QPointF) -> tuple[float, float]:
        dr = self._display_rect()
        if dr.width() <= 0 or dr.height() <= 0:
            return 0.0, 0.0
        ix = (pos.x() - dr.left()) * self._image.width() / dr.width()
        iy = (pos.y() - dr.top()) * self._image.height() / dr.height()
        return ix, iy

    def _handle_points(self) -> dict[str, QPointF]:
        wr = self._crop_widget_rect()
        cx = wr.center().x()
        cy = wr.center().y()
        return {
            "nw": wr.topLeft(),
            "n": QPointF(cx, wr.top()),
            "ne": wr.topRight(),
            "e": QPointF(wr.right(), cy),
            "se": wr.bottomRight(),
            "s": QPointF(cx, wr.bottom()),
            "sw": wr.bottomLeft(),
            "w": QPointF(wr.left(), cy),
        }

    def _handle_at(self, pos: QPointF) -> str | None:
        threshold = 10.0
        points = self._handle_points()
        for name in ("nw", "ne", "se", "sw"):
            p = points[name]
            if abs(pos.x() - p.x()) <= threshold and abs(pos.y() - p.y()) <= threshold:
                return name
        wr = self._crop_widget_rect()
        if wr.left() - threshold <= pos.x() <= wr.right() + threshold:
            if abs(pos.y() - wr.top()) <= threshold:
                return "n"
            if abs(pos.y() - wr.bottom()) <= threshold:
                return "s"
        if wr.top() - threshold <= pos.y() <= wr.bottom() + threshold:
            if abs(pos.x() - wr.left()) <= threshold:
                return "w"
            if abs(pos.x() - wr.right()) <= threshold:
                return "e"
        return None

    def _update_hover_cursor(self, _pos: QPointF) -> None:
        # Deliberately do not call QWidget.setCursor()/setOverrideCursor():
        # on macOS 27 with some Qt builds that path crashes in
        # QImage::toCGImage()/CGImageCreate while creating the cursor bitmap.
        # Handle hit-testing still works via _handle_at() on mouse press.
        return

    # -- mouse / keyboard interaction --------------------------------------
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        pos = event.position()
        if not self._display_rect().contains(pos):
            return super().mousePressEvent(event)
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self._drag_start_widget = QPointF(pos)
        self._drag_start_crop = self._crop
        handle = self._handle_at(pos)
        if handle is not None:
            self._drag_mode = "resize"
            self._active_handle = handle
        elif self._crop_widget_rect().contains(pos):
            self._unlock_centering()
            self._drag_mode = "move"
        else:
            self._unlock_centering()
            self._drag_mode = "new"
            self._new_anchor = QPointF(pos)
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        pos = event.position()
        if self._drag_mode is None:
            self._update_hover_cursor(pos)
            return
        ix, iy = self._widget_to_image(pos)
        iw, ih = self._image.width(), self._image.height()
        if self._drag_mode == "resize" and self._active_handle:
            if self._keep_centered:
                updated = resize_centered_crop(
                    self._drag_start_crop,
                    self._active_handle,
                    ix,
                    iy,
                    iw,
                    ih,
                    aspect=self._aspect,
                )
            else:
                updated = resize_crop(
                    self._drag_start_crop,
                    self._active_handle,
                    ix,
                    iy,
                    iw,
                    ih,
                    aspect=self._aspect,
                )
            self.set_crop(updated, emit=True)
        elif self._drag_mode == "move":
            dr = self._display_rect()
            if dr.width() > 0 and dr.height() > 0:
                dx = (pos.x() - self._drag_start_widget.x()) * iw / dr.width()
                dy = (pos.y() - self._drag_start_widget.y()) * ih / dr.height()
                self.set_crop(
                    move_crop(self._drag_start_crop, dx, dy, iw, ih), emit=True
                )
        elif self._drag_mode == "new":
            ax, ay = self._widget_to_image(self._new_anchor)
            ax = max(0.0, min(ax, float(iw)))
            ay = max(0.0, min(ay, float(ih)))
            w = abs(ix - ax)
            h = abs(iy - ay)
            if self._aspect and self._aspect > 0:
                if w / max(h, 1e-6) > self._aspect:
                    h = w / self._aspect
                else:
                    w = h * self._aspect
            x = min(ax, ix) if ix >= ax else ax - w
            y = min(ay, iy) if iy >= ay else ay - h
            self.set_crop(
                normalize_crop(x, y, max(2, w), max(2, h), iw, ih), emit=True
            )
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._drag_mode is not None:
            self._drag_mode = None
            self._active_handle = None
            self._update_hover_cursor(event.position())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        step = 10 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
        dx = dy = 0
        if event.key() == Qt.Key.Key_Left:
            dx = -step
        elif event.key() == Qt.Key.Key_Right:
            dx = step
        elif event.key() == Qt.Key.Key_Up:
            dy = -step
        elif event.key() == Qt.Key.Key_Down:
            dy = step
        if dx or dy:
            self._unlock_centering()
            self.set_crop(
                move_crop(
                    self._crop,
                    dx,
                    dy,
                    self._image.width(),
                    self._image.height(),
                ),
                emit=True,
            )
            event.accept()
            return
        super().keyPressEvent(event)

    # -- painting -----------------------------------------------------------
    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(16, 18, 22))
        if self._image.isNull():
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        display = self._display_rect()
        painter.drawImage(display, self._image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        crop_wr = self._crop_widget_rect()
        overlay = QColor(0, 0, 0, 150)
        # Darken everything outside the crop rectangle.
        painter.fillRect(
            QRectF(display.left(), display.top(), display.width(), max(0.0, crop_wr.top() - display.top())),
            overlay,
        )
        painter.fillRect(
            QRectF(display.left(), crop_wr.bottom(), display.width(), max(0.0, display.bottom() - crop_wr.bottom())),
            overlay,
        )
        painter.fillRect(
            QRectF(display.left(), crop_wr.top(), max(0.0, crop_wr.left() - display.left()), crop_wr.height()),
            overlay,
        )
        painter.fillRect(
            QRectF(crop_wr.right(), crop_wr.top(), max(0.0, display.right() - crop_wr.right()), crop_wr.height()),
            overlay,
        )

        accent = QColor(get_accent()[0])
        if not accent.isValid():
            accent = QColor(245, 245, 245)
        # Rule-of-thirds guides.
        guide_pen = QPen(QColor(255, 255, 255, 90), 1)
        painter.setPen(guide_pen)
        for fraction in (1.0 / 3.0, 2.0 / 3.0):
            gx = crop_wr.left() + crop_wr.width() * fraction
            gy = crop_wr.top() + crop_wr.height() * fraction
            painter.drawLine(QPointF(gx, crop_wr.top()), QPointF(gx, crop_wr.bottom()))
            painter.drawLine(QPointF(crop_wr.left(), gy), QPointF(crop_wr.right(), gy))

        painter.setPen(QPen(QColor(0, 0, 0, 180), 3))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(crop_wr)
        painter.setPen(QPen(accent, 2))
        painter.drawRect(crop_wr)

        # Resize handles.
        painter.setPen(QPen(QColor(20, 20, 20, 220), 1))
        painter.setBrush(QColor(255, 255, 255, 240))
        for point in self._handle_points().values():
            painter.drawRect(QRectF(point.x() - 4.0, point.y() - 4.0, 8.0, 8.0))


class CropPreviewWidget(QWidget):
    """Shows the cropped result with wheel zoom and mouse drag panning."""

    _MIN_ZOOM = 1.0
    _MAX_ZOOM = 16.0
    _ZOOM_STEP = 1.15
    _MARGIN = 10.0

    def __init__(
        self,
        image: QImage,
        crop: tuple[int, int, int, int],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._image = image
        self._crop = crop
        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        self._panning = False
        self._drag_start = QPointF()
        self._drag_start_pan = QPointF()
        self.setMinimumSize(260, 180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setObjectName("cropResultPreview")
        tip = trs("Scroll to zoom, drag to pan, double-click to reset.")
        self.setToolTip(tip)
        self.setProperty("_i18n_toolTip", "Scroll to zoom, drag to pan, double-click to reset.")

    @property
    def zoom(self) -> float:
        return self._zoom

    @property
    def pan(self) -> QPointF:
        return QPointF(self._pan)

    def reset_view(self) -> None:
        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        self._panning = False
        self.update()

    def set_crop(self, crop: tuple[int, int, int, int]) -> None:
        self._crop = crop
        self._pan = self._clamp_pan(self._pan)
        self.update()

    def _base_size(self) -> tuple[float, float, float, float]:
        x, y, w, h = self._crop
        iw = max(1, int(w))
        ih = max(1, int(h))
        avail_w = max(1.0, self.width() - 2.0 * self._MARGIN)
        avail_h = max(1.0, self.height() - 2.0 * self._MARGIN)
        scale = min(avail_w / iw, avail_h / ih)
        return avail_w, avail_h, iw * scale, ih * scale

    def _target_rect(
        self,
        *,
        zoom: float | None = None,
        pan: QPointF | None = None,
    ) -> QRectF:
        _avail_w, _avail_h, base_w, base_h = self._base_size()
        z = self._zoom if zoom is None else zoom
        p = self._pan if pan is None else pan
        draw_w = base_w * z
        draw_h = base_h * z
        left = (self.width() - draw_w) / 2.0 + p.x()
        top = (self.height() - draw_h) / 2.0 + p.y()
        return QRectF(left, top, draw_w, draw_h)

    def _clamp_pan(self, pan: QPointF) -> QPointF:
        if self._zoom <= self._MIN_ZOOM + 1e-6:
            return QPointF(0.0, 0.0)
        avail_w, avail_h, base_w, base_h = self._base_size()
        draw_w = base_w * self._zoom
        draw_h = base_h * self._zoom
        max_x = max(0.0, (draw_w - avail_w) / 2.0)
        max_y = max(0.0, (draw_h - avail_h) / 2.0)
        return QPointF(
            max(-max_x, min(float(pan.x()), max_x)),
            max(-max_y, min(float(pan.y()), max_y)),
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._pan = self._clamp_pan(self._pan)

    def wheelEvent(self, event) -> None:  # noqa: N802
        delta = event.angleDelta().y()
        if delta == 0:
            return super().wheelEvent(event)
        old_zoom = self._zoom
        factor = self._ZOOM_STEP if delta > 0 else 1.0 / self._ZOOM_STEP
        new_zoom = max(self._MIN_ZOOM, min(self._MAX_ZOOM, old_zoom * factor))
        if abs(new_zoom - old_zoom) < 1e-6:
            event.accept()
            return
        pos = event.position()
        old_rect = self._target_rect()
        if old_rect.width() > 0 and old_rect.height() > 0:
            u = max(0.0, min(1.0, (pos.x() - old_rect.left()) / old_rect.width()))
            v = max(0.0, min(1.0, (pos.y() - old_rect.top()) / old_rect.height()))
        else:
            u = v = 0.5
        self._zoom = new_zoom
        if new_zoom <= self._MIN_ZOOM + 1e-6:
            self._pan = QPointF(0.0, 0.0)
        else:
            centered = self._target_rect(zoom=new_zoom, pan=QPointF(0.0, 0.0))
            pan_x = pos.x() + (0.5 - u) * centered.width() - self.width() / 2.0
            pan_y = pos.y() + (0.5 - v) * centered.height() - self.height() / 2.0
            self._pan = self._clamp_pan(QPointF(pan_x, pan_y))
        self.update()
        event.accept()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if self._zoom > self._MIN_ZOOM + 1e-6:
                self._panning = True
                self._drag_start = QPointF(event.position())
                self._drag_start_pan = QPointF(self._pan)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._panning:
            delta = event.position() - self._drag_start
            target = QPointF(
                self._drag_start_pan.x() + delta.x(),
                self._drag_start_pan.y() + delta.y(),
            )
            self._pan = self._clamp_pan(target)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._panning:
            self._panning = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.reset_view()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(16, 18, 22))
        x, y, w, h = self._crop
        if w <= 0 or h <= 0:
            return
        target = self._target_rect()
        source = QRectF(x, y, w, h)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawImage(target, self._image, source)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor(255, 255, 255, 60), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(target)

        if self._zoom > self._MIN_ZOOM + 0.01:
            text = f"{int(round(self._zoom * 100))}%"
            font = painter.font()
            font.setBold(True)
            font.setPointSize(10)
            painter.setFont(font)
            metrics = painter.fontMetrics()
            badge = QRectF(10.0, 10.0, metrics.horizontalAdvance(text) + 18.0, 24.0)
            painter.fillRect(badge, QColor(0, 0, 0, 165))
            painter.setPen(QColor(255, 255, 255, 235))
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, text)


class _CropFrameWorkerSignals(QObject):
    loaded = Signal(bytes)
    failed = Signal(str)


class _CropFrameWorker(QRunnable):
    """Extract the dialog preview frame off the UI thread."""

    def __init__(self, path: str, ffmpeg_bin: str, duration_seconds: float) -> None:
        super().__init__()
        self._path = path
        self._ffmpeg_bin = ffmpeg_bin
        self._duration_seconds = duration_seconds
        self.signals = _CropFrameWorkerSignals()

    def run(self) -> None:
        try:
            png = extract_preview_frame(
                self._path,
                self._ffmpeg_bin,
                duration_seconds=self._duration_seconds,
            )
        except Exception as exc:
            try:
                self.signals.failed.emit(str(exc))
            except RuntimeError:
                pass
            return
        try:
            self.signals.loaded.emit(bytes(png))
        except RuntimeError:
            pass


class CropDialog(QDialog):
    """Interactive crop editor for the currently selected video/image."""

    def __init__(
        self,
        input_path: str,
        ffmpeg_bin: str = "",
        *,
        duration_seconds: float = 0.0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(trs("Crop"))
        self.setProperty("_closeButtonSide", "left")
        self.resize(1060, 680)
        self.setMinimumSize(820, 540)
        self._input_path = str(input_path or "")
        self._ffmpeg_bin = str(ffmpeg_bin or "")
        self._duration_seconds = float(duration_seconds or 0.0)
        self._image = QImage()
        self._error_text = ""
        self._syncing = False
        self._cancelled = False
        self._worker: _CropFrameWorker | None = None
        self._canvas: CropCanvas | None = None
        self._editor_page: QWidget | None = None
        self._build_shell_ui()
        self._start_frame_load()

    @property
    def has_frame(self) -> bool:
        return not self._image.isNull()

    @property
    def error_text(self) -> str:
        return self._error_text

    def crop_filter(self) -> str:
        if not self.has_frame or self._canvas is None:
            return ""
        return crop_filter_string(self._canvas.crop)

    def exec(self) -> int:
        return exec_with_backdrop(self)

    def done(self, result: int) -> None:  # noqa: D401
        self._cancelled = True
        super().done(result)

    # -- loading ------------------------------------------------------------
    def _start_frame_load(self) -> None:
        worker = _CropFrameWorker(
            self._input_path, self._ffmpeg_bin, self._duration_seconds
        )
        worker.signals.loaded.connect(self._on_frame_loaded)
        worker.signals.failed.connect(self._on_frame_failed)
        self._worker = worker
        QThreadPool.globalInstance().start(worker)

    def _on_frame_loaded(self, png: bytes) -> None:
        if self._cancelled:
            return
        self._worker = None
        image = QImage.fromData(bytes(png), "PNG")
        if image.isNull():
            self._on_frame_failed(trs("Could not decode the preview frame."))
            return
        self._image = image
        self._error_text = ""
        self._source_info.setText(
            f"{Path(self._input_path).name}   •   "
            f"{self._image.width()} × {self._image.height()}"
        )
        self._editor_page = self._build_editor_page()
        self._stack.addWidget(self._editor_page)
        self._stack.setCurrentWidget(self._editor_page)
        self._hint_label.setText(
            trs("Drag the rectangle or its handles. Output preview: scroll to zoom, drag to pan, double-click to reset.")
        )
        self._add_button.setEnabled(True)

    def _on_frame_failed(self, message: str) -> None:
        if self._cancelled:
            return
        self._worker = None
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
        self._add_button.setEnabled(False)

    # -- UI shell -----------------------------------------------------------
    def _build_shell_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 42, 20, 16)
        outer.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        title = QLabel(trs("Interactive crop"), self)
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
        loading_label = QLabel(trs("Loading video preview..."), loading_page)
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
        self._cancel_button.setObjectName("cropCancelButton")
        self._cancel_button.setAutoDefault(False)
        self._cancel_button.clicked.connect(self.reject)
        footer.addWidget(self._cancel_button)
        self._add_button = QPushButton(trs("Add"), self)
        self._add_button.setObjectName("cropAddButton")
        self._add_button.setDefault(True)
        self._add_button.setEnabled(False)
        self._add_button.clicked.connect(self.accept)
        footer.addWidget(self._add_button)
        outer.addLayout(footer)

    # -- editor page --------------------------------------------------------
    def _build_editor_page(self) -> QWidget:
        page = QWidget(self)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        content_row = QHBoxLayout()
        content_row.setContentsMargins(0, 0, 0, 0)
        content_row.setSpacing(12)

        left_column = QVBoxLayout()
        left_column.setContentsMargins(0, 0, 0, 0)
        left_column.setSpacing(8)

        self._canvas = CropCanvas(self._image, page)
        self._canvas.set_keep_centered(True, recenter=False, emit=False)
        self._canvas.crop_changed.connect(self._on_canvas_changed)
        left_column.addWidget(self._canvas, 1)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(8)

        aspect_wrap = QVBoxLayout()
        aspect_wrap.setContentsMargins(0, 0, 0, 0)
        aspect_wrap.setSpacing(2)
        aspect_lbl = QLabel(trs("Aspect ratio"), page)
        aspect_lbl.setStyleSheet("font-size: 10pt;")
        aspect_wrap.addWidget(aspect_lbl)
        self._aspect_combo = QComboBox(page)
        self._aspect_combo.setProperty("no_translate", True)
        self._aspect_combo.addItem(trs("Free"), 0.0)
        self._aspect_combo.addItem("16:9", 16.0 / 9.0)
        self._aspect_combo.addItem("9:16", 9.0 / 16.0)
        self._aspect_combo.addItem("4:3", 4.0 / 3.0)
        self._aspect_combo.addItem("3:4", 3.0 / 4.0)
        self._aspect_combo.addItem("1:1", 1.0)
        if self._image.height() > 0:
            self._aspect_combo.addItem(
                trs("Original"),
                self._image.width() / float(self._image.height()),
            )
        self._aspect_combo.setMinimumWidth(104)
        self._aspect_combo.currentIndexChanged.connect(self._on_aspect_changed)
        aspect_wrap.addWidget(self._aspect_combo)
        controls.addLayout(aspect_wrap)

        self._center_check = QCheckBox(trs("Keep centered"), page)
        self._center_check.setProperty("_i18n_text", "Keep centered")
        self._center_check.setChecked(True)
        self._center_check.setToolTip(
            trs("Resize stays centered; drag inside the box to move it freely.")
        )
        self._center_check.setProperty(
            "_i18n_toolTip",
            "Resize stays centered; drag inside the box to move it freely.",
        )
        self._center_check.toggled.connect(self._on_keep_centered_toggled)
        controls.addWidget(
            self._center_check, 0, Qt.AlignmentFlag.AlignBottom
        )

        self._x_spin = self._make_spin(0, self._image.width() - 2, 0)
        self._y_spin = self._make_spin(0, self._image.height() - 2, 0)
        self._w_spin = self._make_spin(2, max(2, self._image.width()), 2, step=2)
        self._h_spin = self._make_spin(2, max(2, self._image.height()), 2, step=2)
        for label, spin in (
            ("X", self._x_spin),
            ("Y", self._y_spin),
            ("Width", self._w_spin),
            ("Height", self._h_spin),
        ):
            wrap = QVBoxLayout()
            wrap.setContentsMargins(0, 0, 0, 0)
            wrap.setSpacing(2)
            lbl = QLabel(trs(label), page)
            lbl.setStyleSheet("font-size: 10pt;")
            wrap.addWidget(lbl)
            wrap.addWidget(spin)
            controls.addLayout(wrap)
        controls.addStretch(1)
        left_column.addLayout(controls)
        content_row.addLayout(left_column, 3)

        right_column = QVBoxLayout()
        right_column.setContentsMargins(0, 0, 0, 0)
        right_column.setSpacing(8)
        preview_title = QLabel(trs("Output preview"), page)
        preview_title.setStyleSheet("font-size: 11pt; font-weight: 600;")
        right_column.addWidget(preview_title)
        self._preview_widget = CropPreviewWidget(
            self._image, self._canvas.crop, page
        )
        right_column.addWidget(self._preview_widget, 1)
        self._info_label = QLabel("", page)
        self._info_label.setStyleSheet("font-size: 11pt; font-weight: 600;")
        right_column.addWidget(self._info_label)
        self._ratio_label = QLabel("", page)
        self._ratio_label.setStyleSheet("font-size: 10pt; opacity: 0.8;")
        right_column.addWidget(self._ratio_label)
        self._crop_label = QLabel("", page)
        self._crop_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._crop_label.setStyleSheet(
            "font-family: Menlo, Consolas, monospace; font-size: 11pt;"
            " padding: 4px 6px; border-radius: 4px;"
            " background: rgba(128,128,128,0.15);"
        )
        right_column.addWidget(self._crop_label)
        content_row.addLayout(right_column, 2)
        page_layout.addLayout(content_row, 1)

        self._on_canvas_changed()
        return page

    def _make_spin(
        self, minimum: int, maximum: int, value: int, *, step: int = 1
    ) -> QSpinBox:
        spin = QSpinBox(self)
        spin.setRange(int(minimum), int(max(minimum, maximum)))
        spin.setSingleStep(int(step))
        spin.setValue(int(value))
        spin.setMinimumWidth(64)
        spin.valueChanged.connect(self._on_spin_changed)
        return spin

    # -- sync ---------------------------------------------------------------
    def _on_keep_centered_toggled(self, checked: bool) -> None:
        if self._canvas is None:
            return
        self._canvas.set_keep_centered(bool(checked), recenter=True, emit=True)
        self._sync_from_crop(self._canvas.crop)

    def _on_aspect_changed(self, _index: int) -> None:
        if self._canvas is None:
            return
        data = self._aspect_combo.currentData()
        try:
            aspect = float(data or 0.0)
        except (TypeError, ValueError):
            aspect = 0.0
        self._canvas.set_aspect_ratio(aspect if aspect > 0 else None)

    def _on_canvas_changed(self) -> None:
        if self._canvas is not None:
            self._sync_from_crop(self._canvas.crop)

    def _sync_from_crop(self, crop: tuple[int, int, int, int]) -> None:
        if self._syncing or not self.has_frame:
            return
        self._syncing = True
        try:
            x, y, w, h = crop
            iw, ih = self._image.width(), self._image.height()
            centered = bool(
                self._canvas is not None and self._canvas.keep_centered
            )
            self._center_check.blockSignals(True)
            self._center_check.setChecked(centered)
            self._center_check.blockSignals(False)
            self._x_spin.setRange(0, max(0, iw - w))
            self._y_spin.setRange(0, max(0, ih - h))
            self._w_spin.setRange(2, max(2, iw if iw % 2 == 0 else iw - 1))
            self._h_spin.setRange(2, max(2, ih if ih % 2 == 0 else ih - 1))
            self._x_spin.setEnabled(not centered)
            self._y_spin.setEnabled(not centered)
            self._x_spin.setValue(x)
            self._y_spin.setValue(y)
            self._w_spin.setValue(w)
            self._h_spin.setValue(h)
            self._preview_widget.set_crop(crop)
            self._info_label.setText(f"{w} × {h} px")
            self._ratio_label.setText(
                f"{trs('Aspect ratio')}: {_ratio_caption(w, h)}  ({w / max(h, 1):.3f})"
            )
            self._crop_label.setText(crop_filter_string(crop))
        finally:
            self._syncing = False

    def _on_spin_changed(self, _value: int) -> None:
        if self._syncing or not self.has_frame or self._canvas is None:
            return
        iw, ih = self._image.width(), self._image.height()
        if self._canvas.keep_centered:
            crop = normalize_crop(0, 0, self._w_spin.value(), self._h_spin.value(), iw, ih)
            crop = center_crop(crop, iw, ih)
        else:
            crop = normalize_crop(
                self._x_spin.value(),
                self._y_spin.value(),
                self._w_spin.value(),
                self._h_spin.value(),
                iw,
                ih,
            )
        self._canvas.set_crop(crop, emit=False)
        self._sync_from_crop(crop)
