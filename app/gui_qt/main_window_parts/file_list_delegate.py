"""Custom delegate that paints thumbnail-style cards for the file list."""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt, QSize
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

ROLE_PATH = int(Qt.ItemDataRole.UserRole)
ROLE_FILENAME = int(Qt.ItemDataRole.UserRole) + 10
ROLE_META1 = int(Qt.ItemDataRole.UserRole) + 11
ROLE_META2 = int(Qt.ItemDataRole.UserRole) + 12
ROLE_THUMBNAIL = int(Qt.ItemDataRole.UserRole) + 13
ROLE_HAS_VIDEO = int(Qt.ItemDataRole.UserRole) + 14

ROW_HEIGHT = 92
_THUMB_HEIGHT = 72
_THUMB_WIDTH = 128
_THUMB_RADIUS = 6


class FileListDelegate(QStyledItemDelegate):
    """Paint each list item as a compact card with a video thumbnail."""

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:  # noqa: N802
        width = option.rect.width() if option.rect.width() > 0 else 320
        return QSize(width, ROW_HEIGHT)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        rect = option.rect.adjusted(1, 1, -1, -1)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        palette = option.palette

        if selected:
            background = palette.highlight().color()
            foreground = palette.highlightedText().color()
        else:
            if hovered:
                background = palette.alternateBase().color()
            else:
                background = palette.base().color()
            foreground = palette.windowText().color()

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(background)
        painter.drawRoundedRect(rect, 7, 7)

        secondary = QColor(foreground)
        secondary.setAlpha(190 if not selected else 215)

        margin = 10
        thumb_h = min(_THUMB_HEIGHT, max(36, rect.height() - 2 * margin))
        thumb_w = min(_THUMB_WIDTH, max(64, int(round(thumb_h * 16 / 9))))
        thumb_rect = QRect(
            rect.left() + margin,
            rect.top() + (rect.height() - thumb_h) // 2,
            thumb_w,
            thumb_h,
        )

        thumb_bg = QColor("#111111") if palette.window().color().lightness() < 128 else QColor("#e6e6e6")
        border_col = QColor(255, 255, 255, 45) if palette.window().color().lightness() < 128 else QColor(0, 0, 0, 45)
        thumb_path = QPainterPath()
        thumb_path.addRoundedRect(thumb_rect, _THUMB_RADIUS, _THUMB_RADIUS)
        painter.save()
        painter.setClipPath(thumb_path)
        painter.fillRect(thumb_rect, thumb_bg)
        thumbnail = index.data(ROLE_THUMBNAIL)
        if isinstance(thumbnail, QPixmap) and not thumbnail.isNull():
            scaled = thumbnail.scaled(
                thumb_rect.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = thumb_rect.left() + (thumb_rect.width() - scaled.width()) // 2
            y = thumb_rect.top() + (thumb_rect.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
        else:
            has_video = bool(index.data(ROLE_HAS_VIDEO))
            if has_video:
                # Simple play-triangle placeholder while the thumbnail loads.
                cx = thumb_rect.center().x()
                cy = thumb_rect.center().y()
                size = max(12, min(thumb_rect.width(), thumb_rect.height()) // 4)
                triangle = QPainterPath()
                triangle.moveTo(cx - size // 2, cy - size)
                triangle.lineTo(cx + size, cy)
                triangle.lineTo(cx - size // 2, cy + size)
                triangle.closeSubpath()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(255, 255, 255, 150))
                painter.drawPath(triangle)
            else:
                painter.setPen(QColor(255, 255, 255, 110) if palette.window().color().lightness() < 128 else QColor(0, 0, 0, 110))
                note_font = QFont(option.font)
                note_font.setBold(True)
                painter.setFont(note_font)
                painter.drawText(thumb_rect, Qt.AlignmentFlag.AlignCenter, "♪")
        painter.restore()
        painter.setPen(border_col)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(thumb_rect, _THUMB_RADIUS, _THUMB_RADIUS)

        text_x = thumb_rect.right() + 14
        text_width = rect.right() - margin - text_x
        if text_width < 40:
            painter.restore()
            return

        base_font = QFont(option.font)
        size = base_font.pointSizeF()
        if size <= 0:
            size = 12.0
        title_font = QFont(base_font)
        title_font.setBold(True)
        meta_font = QFont(base_font)
        meta_font.setPointSizeF(max(8.0, size - 1.0))

        title_fm = QFontMetrics(title_font)
        meta_fm = QFontMetrics(meta_font)
        title_h = title_fm.height()
        meta_h = meta_fm.height()
        spacing = 3
        total_h = title_h + spacing + meta_h + 2 + meta_h
        y = rect.top() + max(6, (rect.height() - total_h) // 2)

        filename = str(index.data(ROLE_FILENAME) or index.data(ROLE_PATH) or "")
        meta1 = str(index.data(ROLE_META1) or "")
        meta2 = str(index.data(ROLE_META2) or "")

        painter.setFont(title_font)
        painter.setPen(foreground)
        painter.drawText(
            QRect(text_x, y, text_width, title_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            title_fm.elidedText(filename, Qt.TextElideMode.ElideMiddle, text_width),
        )
        y += title_h + spacing

        painter.setFont(meta_font)
        painter.setPen(secondary)
        if meta1:
            painter.drawText(
                QRect(text_x, y, text_width, meta_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                meta_fm.elidedText(meta1, Qt.TextElideMode.ElideRight, text_width),
            )
        y += meta_h + 2
        if meta2:
            painter.drawText(
                QRect(text_x, y, text_width, meta_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                meta_fm.elidedText(meta2, Qt.TextElideMode.ElideRight, text_width),
            )

        painter.restore()
