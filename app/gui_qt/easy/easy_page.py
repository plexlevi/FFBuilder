# -*- coding: utf-8 -*-
"""Simplified 'Easy mode' converter page.

Passive view: emits signals and exposes small setters/getters. Layout follows
the toolbar + inspector concept: format tiles on top, file panel on the left,
scrollable inspector on the right, and an action bar at the bottom.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.shared.i18n import trs
from app.shared.utils.theme import is_dark_mode


class _ElidedLabel(QLabel):
    """Single-line label that elides its text instead of forcing a large
    minimum width (long filenames must not prevent window resizing)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = ""
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def setText(self, text: str) -> None:  # type: ignore[override]
        self._full_text = str(text or "")
        self.setToolTip(self._full_text)
        self._apply_elide()

    def text(self) -> str:  # type: ignore[override]
        return self._full_text

    def _apply_elide(self) -> None:
        width = max(0, self.width() - 2)
        elided = self.fontMetrics().elidedText(
            self._full_text, Qt.TextElideMode.ElideMiddle, width
        )
        QLabel.setText(self, elided)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._apply_elide()


class _EasySection(QFrame):
    """Collapsible inspector section card with label/control rows."""

    def __init__(self, title_source: str, parent: QWidget | None = None, *, expanded: bool = True) -> None:
        super().__init__(parent)
        self.setObjectName("easySectionCard")
        self.row_labels: dict[str, QLabel] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 10)
        layout.setSpacing(6)

        self.header_button = QToolButton(self)
        self.header_button.setObjectName("easySectionHeader")
        self.header_button.setText(trs(title_source))
        self.header_button.setProperty("_i18n_text", title_source)
        self._was_expanded = bool(expanded)
        self.header_button.setCheckable(True)
        self.header_button.setChecked(expanded)
        self.header_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.header_button.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.header_button.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.header_button.toggled.connect(self._on_toggled)
        layout.addWidget(self.header_button)

        self.content = QWidget(self)
        self.content.setObjectName("easySectionContent")
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(6)
        self.content.setVisible(expanded)
        layout.addWidget(self.content)

    def _on_toggled(self, checked: bool) -> None:
        self.content.setVisible(bool(checked))
        self.header_button.setArrowType(
            Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow
        )

    def set_available(self, available: bool) -> None:
        """Enable/disable the whole section; disabled sections are collapsed."""
        available = bool(available)
        if not available:
            self._was_expanded = self.header_button.isChecked()
            self.header_button.blockSignals(True)
            self.header_button.setChecked(False)
            self.header_button.blockSignals(False)
            self._on_toggled(False)
            self.header_button.setEnabled(False)
            self.content.setEnabled(False)
        else:
            self.header_button.setEnabled(True)
            self.content.setEnabled(True)
            expand = getattr(self, "_was_expanded", True)
            self.header_button.blockSignals(True)
            self.header_button.setChecked(expand)
            self.header_button.blockSignals(False)
            self._on_toggled(expand)

    def add_row(self, label_source: str, widget: QWidget, *, label_width: int = 185) -> QWidget:
        row = QWidget(self.content)
        row.setObjectName("easyRow")
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(8)
        label = QLabel(trs(label_source), row)
        label.setObjectName("easyRowLabel")
        label.setProperty("_i18n_text", label_source)
        label.setFixedWidth(label_width)
        self.row_labels[label_source] = label
        row_layout.addWidget(label)
        row_layout.addWidget(widget, 1)
        self.content_layout.addWidget(row)
        return widget


class EasyPage(QWidget):
    tile_selected = Signal(str)
    recalculate_requested = Signal()
    file_selected = Signal(int)
    files_selected = Signal(list)
    files_reordered = Signal(list)
    files_dropped = Signal(list)
    browse_requested = Signal()
    delete_requested = Signal(list)

    resolution_changed = Signal(str)
    image_scale_changed = Signal(int)
    quality_changed = Signal(int)
    fps_changed = Signal(str)
    video_codec_changed = Signal(str)
    target_bitrate_changed = Signal(str)
    speed_changed = Signal(str)
    profile_changed = Signal(str)
    audio_codec_changed = Signal(str)
    audio_bitrate_changed = Signal(str)
    channels_changed = Signal(str)
    sample_rate_changed = Signal(str)
    loudnorm_changed = Signal(bool)
    audio_tracks_changed = Signal(str)
    trim_changed = Signal()
    full_length_changed = Signal(bool)
    output_path_edited = Signal(str)
    browse_output_requested = Signal()
    faststart_changed = Signal(bool)
    convert_requested = Signal()
    open_output_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("easyPage")
        self.setAcceptDrops(True)
        self._populating_combos = False
        self._gpu_status_key: tuple[str, bool] | None = None
        self._syncing_files = False
        self._files_key: tuple | None = None
        self._tile_buttons: dict[str, QPushButton] = {}
        self._current_preset_id = "mp4_h264"
        self._running = False
        self._has_files = False
        self._enabled_flags: dict[str, bool] = {}
        self._control_map: dict[str, QWidget] = {}
        self._base_bitrate_ids: set[str] = set()
        self._source_meta: dict[str, str] = {}
        self._thumbnails: dict[str, QPixmap] = {}
        self._placeholder_icons: dict[bool, QIcon] = {}
        self._build_ui()

    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _source_label(source: str, object_name: str, parent: QWidget | None = None, *, wrap: bool = False) -> QLabel:
        label = QLabel(trs(source), parent)
        label.setObjectName(object_name)
        label.setProperty("_i18n_text", source)
        if wrap:
            label.setWordWrap(True)
        return label

    @staticmethod
    def _source_button(source: str, object_name: str, parent: QWidget | None = None) -> QPushButton:
        button = QPushButton(trs(source), parent)
        button.setObjectName(object_name)
        button.setProperty("_i18n_text", source)
        button.setAutoDefault(False)
        return button

    @staticmethod
    def _set_source_text(button, source: str) -> None:
        button.setProperty("_i18n_text", source)
        button.setText(trs(source))

    # ------------------------------------------------------------------ UI build

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 6)
        outer.setSpacing(8)

        # Preset selector (all built-in and user presets).
        preset_row = QHBoxLayout()
        preset_row.setContentsMargins(0, 0, 0, 0)
        preset_row.setSpacing(6)
        preset_row.addWidget(
            self._source_label("Presets", "easyPresetsLabel", self)
        )
        self.preset_button = QToolButton(self)
        self.preset_button.setObjectName("easyPresetButton")
        self.preset_button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.preset_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextOnly
        )
        self.preset_button.setMinimumWidth(220)
        self.preset_button.setMaximumWidth(360)
        self.preset_button.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.preset_button.setText(trs("Preset"))
        self.preset_button.setToolTip(trs("Choose a preset"))
        self.preset_menu = QMenu(self.preset_button)
        self.preset_button.setMenu(self.preset_menu)
        preset_row.addWidget(self.preset_button)
        self.recalculate_button = QToolButton(self)
        self.recalculate_button.setObjectName("easyRecalculateButton")
        self.recalculate_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextOnly
        )
        self.recalculate_button.setText(trs("Recalculate"))
        self.recalculate_button.setProperty("_i18n_text", "Recalculate")
        self.recalculate_button.setToolTip(
            trs("Recalculate the selected preset values for the current video.")
        )
        self.recalculate_button.setProperty(
            "_i18n_toolTip",
            "Recalculate the selected preset values for the current video.",
        )
        self.recalculate_button.clicked.connect(self.recalculate_requested.emit)
        preset_row.addWidget(self.recalculate_button)
        preset_row.addStretch(1)
        outer.addLayout(preset_row)

        # Format tiles row (populated by set_format_tiles).
        self.tiles_layout = QHBoxLayout()
        self.tiles_layout.setContentsMargins(0, 0, 0, 0)
        self.tiles_layout.setSpacing(8)
        self._tile_group = QButtonGroup(self)
        self._tile_group.setExclusive(True)
        outer.addLayout(self.tiles_layout)

        # Main area: left file panel + right inspector.
        main_row = QHBoxLayout()
        main_row.setContentsMargins(0, 0, 0, 0)
        main_row.setSpacing(10)

        # ---- Left column
        left = QWidget(self)
        left.setObjectName("easyLeftPanel")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        left_header = QHBoxLayout()
        left_header.setContentsMargins(0, 0, 0, 0)
        left_header.setSpacing(6)
        left_header.addWidget(self._source_label("Files", "easyLeftTitle", left))
        left_header.addStretch(1)
        self.browse_button = self._source_button("Choose files", "easyBrowseButton", left)
        self.browse_button.clicked.connect(self.browse_requested.emit)
        left_header.addWidget(self.browse_button)
        self.clear_button = self._source_button("Delete", "easyClearButton", left)
        self.clear_button.clicked.connect(self._on_delete_clicked)
        left_header.addWidget(self.clear_button)
        left_layout.addLayout(left_header)

        self.file_list = QListWidget(left)
        self.file_list.setObjectName("easyFileList")
        self.file_list.setSelectionMode(
            QListWidget.SelectionMode.ExtendedSelection
        )
        self.file_list.setUniformItemSizes(False)
        self.file_list.setSpacing(4)
        self.file_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.file_list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.file_list.setMinimumWidth(0)
        self.file_list.setIconSize(QSize(96, 54))
        self.file_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.file_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.file_list.setDragEnabled(True)
        self.file_list.setAcceptDrops(True)
        self.file_list.setDropIndicatorShown(True)
        self.file_list.currentRowChanged.connect(self._on_current_row_changed)
        self.file_list.itemSelectionChanged.connect(self._on_file_selection_changed)
        self.file_list.model().rowsMoved.connect(self._on_file_rows_moved)
        self.file_list.installEventFilter(self)
        left_layout.addWidget(self.file_list, 1)

        main_row.addWidget(left, 11)

        # ---- Right inspector (scrollable)
        self.inspector_scroll = QScrollArea(self)
        self.inspector_scroll.setObjectName("easyInspectorScroll")
        self.inspector_scroll.setWidgetResizable(True)
        self.inspector_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.inspector_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        inspector = QWidget()
        inspector.setObjectName("easyInspector")
        inspector_layout = QVBoxLayout(inspector)
        inspector_layout.setContentsMargins(0, 0, 6, 0)
        inspector_layout.setSpacing(8)
        self.inspector_scroll.setWidget(inspector)

        # --- Video section
        video_section = _EasySection("Video", inspector)
        self.video_section = video_section
        self.video_codec_combo = self._combo(video_section, "Codec")
        self.resolution_stack = QStackedWidget(video_section.content)
        self.resolution_stack.setObjectName("easyResolutionStack")
        self.resolution_combo = QComboBox(self.resolution_stack)
        self.resolution_combo.setObjectName("easyInspectorCombo")
        self.resolution_combo.setMinimumHeight(34)
        self.resolution_stack.addWidget(self.resolution_combo)
        self.image_scale_spin = QSpinBox(self.resolution_stack)
        self.image_scale_spin.setObjectName("easyImageScaleSpin")
        self.image_scale_spin.setMinimumHeight(34)
        self.image_scale_spin.setRange(10, 400)
        self.image_scale_spin.setSingleStep(5)
        self.image_scale_spin.setValue(100)
        self.image_scale_spin.setSuffix("%")
        self.image_scale_spin.setKeyboardTracking(False)
        self.image_scale_spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.image_scale_spin.setToolTip(
            trs("Image scale (10-400%), aspect ratio is preserved")
        )
        self.image_scale_spin.valueChanged.connect(self._on_image_scale_changed)
        self.resolution_stack.addWidget(self.image_scale_spin)
        video_section.add_row("Resolution", self.resolution_stack)
        self.fps_combo = self._combo(video_section, "FPS")

        quality_row = QWidget(video_section.content)
        quality_row.setObjectName("easyRow")
        quality_layout = QHBoxLayout(quality_row)
        quality_layout.setContentsMargins(0, 0, 0, 0)
        quality_layout.setSpacing(8)
        self.quality_slider = QSlider(Qt.Orientation.Horizontal, quality_row)
        self.quality_slider.setObjectName("easyQualitySlider")
        self.quality_slider.setRange(0, 100)
        self.quality_slider.setValue(60)
        self.quality_slider.setSingleStep(5)
        self.quality_slider.setPageStep(10)
        self.quality_slider.valueChanged.connect(self._on_quality_value_changed)
        quality_layout.addWidget(self.quality_slider, 1)
        self.quality_value_label = QLabel("60%", quality_row)
        self.quality_value_label.setObjectName("easyRowValue")
        self.quality_value_label.setFixedWidth(52)
        self.quality_value_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        quality_layout.addWidget(self.quality_value_label)
        video_section.add_row("Quality", quality_row)

        self.bitrate_combo = self._combo(video_section, "Target bitrate")
        self.speed_combo = self._combo(video_section, "Speed")
        self.profile_combo = self._combo(video_section, "Profile")
        inspector_layout.addWidget(video_section)

        # --- Audio section
        audio_section = _EasySection("Audio", inspector)
        self.audio_section = audio_section
        self.audio_codec_combo = self._combo(audio_section, "Audio codec")
        self.audio_bitrate_combo = self._combo(audio_section, "Bitrate")
        self.channels_combo = self._combo(audio_section, "Channels")
        self.sample_rate_combo = self._combo(audio_section, "Sample rate")
        self.loudnorm_check = self._check(audio_section, "Volume", "-18 LUFS normalization")
        self.loudnorm_check.toggled.connect(self._on_check_toggled_factory(self.loudnorm_changed))
        self.audio_tracks_combo = self._combo(audio_section, "Audio tracks")
        inspector_layout.addWidget(audio_section)

        # --- Time / trim section
        trim_section = _EasySection("Time / Trim", inspector)
        self.trim_section = trim_section
        self.trim_start_edit = self._line_edit(trim_section, "Trim start", "00:00:00")
        self.trim_end_edit = self._line_edit(trim_section, "Trim end", "00:00:00")
        self.trim_start_edit.textEdited.connect(self._on_trim_edited)
        self.trim_end_edit.textEdited.connect(self._on_trim_edited)
        self.full_length_check = self._check(trim_section, "Duration", "Full length")
        self.full_length_check.setChecked(True)
        self.full_length_check.toggled.connect(self._on_full_length_toggled)
        inspector_layout.addWidget(trim_section)

        # --- Output section
        output_section = _EasySection("Output", inspector)
        output_row = QWidget(output_section.content)
        output_row.setObjectName("easyRow")
        output_row_layout = QHBoxLayout(output_row)
        output_row_layout.setContentsMargins(0, 0, 0, 0)
        output_row_layout.setSpacing(6)
        self.output_path_edit = QLineEdit(output_row)
        self.output_path_edit.setObjectName("easyOutputPathEdit")
        self.output_path_edit.textEdited.connect(self._on_output_path_edited)
        output_row_layout.addWidget(self.output_path_edit, 1)
        self.browse_output_button = self._source_button(
            "Browse", "easyBrowseOutputButton", output_row
        )
        self.browse_output_button.clicked.connect(self.browse_output_requested.emit)
        output_row_layout.addWidget(self.browse_output_button)
        output_section.add_row("File path", output_row)
        self.filename_pattern_label = QLabel("", output_section.content)
        self.filename_pattern_label.setObjectName("easyRowValue")
        self.filename_pattern_label.setWordWrap(True)
        output_section.add_row("Filename", self.filename_pattern_label)
        self.faststart_check = self._check(output_section, "Options", "Fast start (faststart)")
        self.faststart_check.setChecked(True)
        self.faststart_check.toggled.connect(self._on_check_toggled_factory(self.faststart_changed))
        inspector_layout.addWidget(output_section)
        inspector_layout.addStretch(1)

        main_row.addWidget(self.inspector_scroll, 9)
        outer.addLayout(main_row, 1)

        # ---- Bottom action bar
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setObjectName("easyProgressBar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(8)
        outer.addWidget(self.progress_bar)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 2, 0, 0)
        footer.setSpacing(10)
        footer_left = QVBoxLayout()
        footer_left.setContentsMargins(0, 0, 0, 0)
        footer_left.setSpacing(2)
        self.status_label = _ElidedLabel(self)
        self.status_label.setObjectName("easyStatusLabel")
        self.status_label.setWordWrap(False)
        footer_left.addWidget(self.status_label)
        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(14)
        self.size_estimate_label = QLabel("", self)
        self.size_estimate_label.setObjectName("easySizeEstimate")
        meta_row.addWidget(self.size_estimate_label)
        self.gpu_label = _ElidedLabel(self)
        self.gpu_label.setObjectName("easyGpuLabel")
        self.gpu_label.setTextFormat(Qt.TextFormat.PlainText)
        meta_row.addWidget(self.gpu_label)
        meta_row.addStretch(1)
        footer_left.addLayout(meta_row)
        footer.addLayout(footer_left, 1)

        self.open_output_button = self._source_button(
            "Open folder", "easyOpenOutputButton", self
        )
        self.open_output_button.clicked.connect(self.open_output_requested.emit)
        self.open_output_button.setEnabled(False)
        footer.addWidget(self.open_output_button)
        self.convert_button = self._source_button("Convert", "easyConvertButton", self)
        self.convert_button.setMinimumHeight(40)
        self.convert_button.setMinimumWidth(160)
        self.convert_button.clicked.connect(self.convert_requested.emit)
        footer.addWidget(self.convert_button)
        outer.addLayout(footer)

        for combo, signal in (
            (self.video_codec_combo, self.video_codec_changed),
            (self.resolution_combo, self.resolution_changed),
            (self.fps_combo, self.fps_changed),
            (self.bitrate_combo, self.target_bitrate_changed),
            (self.speed_combo, self.speed_changed),
            (self.profile_combo, self.profile_changed),
            (self.audio_codec_combo, self.audio_codec_changed),
            (self.audio_bitrate_combo, self.audio_bitrate_changed),
            (self.channels_combo, self.channels_changed),
            (self.sample_rate_combo, self.sample_rate_changed),
            (self.audio_tracks_combo, self.audio_tracks_changed),
        ):
            self._connect_combo(combo, signal)

        # Control map for generic enable/disable handling.
        self._control_map = {
            "video_codec": self.video_codec_combo,
            "resolution": self.resolution_stack,
            "fps": self.fps_combo,
            "quality": self.quality_slider,
            "target_bitrate": self.bitrate_combo,
            "speed": self.speed_combo,
            "profile": self.profile_combo,
            "audio_codec": self.audio_codec_combo,
            "audio_bitrate": self.audio_bitrate_combo,
            "channels": self.channels_combo,
            "sample_rate": self.sample_rate_combo,
            "loudnorm": self.loudnorm_check,
            "audio_tracks": self.audio_tracks_combo,
            "trim_start": self.trim_start_edit,
            "trim_end": self.trim_end_edit,
            "full_length": self.full_length_check,
            "faststart": self.faststart_check,
        }

    def _combo(self, section: _EasySection, label_source: str) -> QComboBox:
        combo = QComboBox(section.content)
        combo.setObjectName("easyInspectorCombo")
        combo.setMinimumHeight(34)
        section.add_row(label_source, combo)
        return combo

    def _check(self, section: _EasySection, label_source: str, text_source: str) -> QCheckBox:
        check = QCheckBox(section.content)
        check.setProperty("_i18n_text", text_source)
        check.setText(trs(text_source))
        section.add_row(label_source, check)
        return check

    def _line_edit(self, section: _EasySection, label_source: str, placeholder: str) -> QLineEdit:
        edit = QLineEdit(section.content)
        edit.setObjectName("easyTrimEdit")
        edit.setPlaceholderText(placeholder)
        edit.setMaxLength(12)
        section.add_row(label_source, edit)
        return edit

    def _on_check_toggled_factory(self, signal):
        def _handler(checked: bool) -> None:
            if self._populating_combos:
                return
            self._update_row_labels()
            signal.emit(bool(checked))
        return _handler

    def _on_trim_edited(self, _text: str) -> None:
        self._update_row_labels()
        self.trim_changed.emit()

    def _on_full_length_toggled(self, checked: bool) -> None:
        self._refresh_controls()
        if not self._populating_combos:
            self.full_length_changed.emit(bool(checked))

    # ------------------------------------------------------------------ format tiles

    def set_format_tiles(self, tiles) -> None:
        while self.tiles_layout.count():
            item = self.tiles_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._tile_buttons = {}
        for index, (tile_id, title, subtitle, _preset_id) in enumerate(tiles):
            button = QPushButton(self)
            button.setObjectName("easyFormatTile")
            button.setCheckable(True)
            button.setMinimumHeight(68)
            button.setMinimumWidth(58)
            button.setSizePolicy(
                QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
            )
            button.setText(f"{trs(title)}\n{trs(subtitle)}")
            button.setToolTip(f"{title} {subtitle}")
            button.clicked.connect(
                lambda _checked=False, tid=tile_id: self._on_tile_clicked(tid)
            )
            self._tile_group.addButton(button, index)
            self.tiles_layout.addWidget(button, 1)
            self._tile_buttons[tile_id] = button

    def _on_tile_clicked(self, tile_id: str) -> None:
        self.tile_selected.emit(tile_id)

    def set_current_preset(self, preset_id: str) -> None:
        self._current_preset_id = str(preset_id or "")
        tile_id = self._tile_id_for_preset(self._current_preset_id)
        for tid, button in self._tile_buttons.items():
            button.blockSignals(True)
            button.setChecked(tid == tile_id)
            button.blockSignals(False)

    @staticmethod
    def _tile_id_for_preset(preset_id: str) -> str:
        from app.gui_qt.easy.easy_presets import tile_id_for_preset

        return tile_id_for_preset(preset_id)

    def current_preset_id(self) -> str:
        return self._current_preset_id

    def clear_tile_selection(self) -> None:
        """Uncheck every format tile (used when a custom preset is active)."""
        self._tile_group.setExclusive(False)
        for button in self._tile_buttons.values():
            button.setChecked(False)
        self._tile_group.setExclusive(True)

    def set_custom_template_mode(self, enabled: bool) -> None:
        """Disable the Easy inspector controls while a custom preset is active."""
        if not enabled:
            return
        self.set_controls_enabled(
            video_codec=False,
            resolution=False,
            quality=False,
            fps=False,
            target_bitrate=False,
            speed=False,
            profile=False,
            audio_codec=False,
            audio_bitrate=False,
            channels=False,
            sample_rate=False,
            loudnorm=False,
            audio_tracks=False,
            trim_start=False,
            trim_end=False,
            full_length=False,
            faststart=False,
        )

    # ------------------------------------------------------------------ file list

    def _on_current_row_changed(self, row: int) -> None:
        if self._syncing_files:
            return
        if row >= 0:
            self.file_selected.emit(row)

    def _on_file_selection_changed(self) -> None:
        if self._syncing_files:
            return
        rows = sorted({self.file_list.row(it) for it in self.file_list.selectedItems()})
        self.files_selected.emit(rows)

    def _on_file_rows_moved(self, *_args) -> None:
        if self._syncing_files:
            return
        paths: list[str] = []
        for row in range(self.file_list.count()):
            item = self.file_list.item(row)
            paths.append(str(item.data(Qt.ItemDataRole.UserRole) or ""))
        if paths and all(paths):
            self.files_reordered.emit(paths)

    def _on_delete_clicked(self) -> None:
        rows = self.selected_rows()
        if rows:
            self.delete_requested.emit(rows)

    def selected_rows(self) -> list[int]:
        rows = sorted({self.file_list.row(item) for item in self.file_list.selectedItems()})
        if not rows and self.file_list.currentRow() >= 0:
            rows = [self.file_list.currentRow()]
        return rows

    def _placeholder_icon(self, has_video: bool) -> QIcon:
        flag = bool(has_video)
        cached = self._placeholder_icons.get(flag)
        if cached is not None:
            return cached
        pix = QPixmap(192, 108)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        dark = is_dark_mode()
        bg = QColor("#2a2a2a") if dark else QColor("#e8e8e8")
        border = QColor(255, 255, 255, 50) if dark else QColor(0, 0, 0, 50)
        p.setBrush(bg)
        p.setPen(QPen(border, 3))
        p.drawRoundedRect(2, 2, 188, 104, 12, 12)
        if flag:
            path = QPainterPath()
            path.moveTo(78, 34)
            path.lineTo(128, 54)
            path.lineTo(78, 74)
            path.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 160) if dark else QColor(50, 50, 50, 150))
            p.drawPath(path)
        else:
            note_font = QFont("Tuffy")
            note_font.setBold(True)
            note_font.setPixelSize(52)
            p.setFont(note_font)
            p.setPen(QColor(255, 255, 255, 160) if dark else QColor(50, 50, 50, 150))
            p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "♪")
        p.end()
        pix.setDevicePixelRatio(2.0)
        icon = QIcon(pix)
        self._placeholder_icons[flag] = icon
        return icon

    def _apply_item_icon(
        self,
        item: QListWidgetItem,
        path: str,
        has_video: bool,
    ) -> None:
        thumb = self._thumbnails.get(path)
        if thumb is not None and not thumb.isNull():
            item.setIcon(QIcon(thumb))
        else:
            item.setIcon(self._placeholder_icon(has_video))

    def set_file_thumbnails(self, thumbnails: dict[str, QPixmap]) -> None:
        self._thumbnails = dict(thumbnails)
        for row in range(self.file_list.count()):
            item = self.file_list.item(row)
            path = str(item.data(Qt.ItemDataRole.UserRole) or "")
            has_video = bool(item.data(Qt.ItemDataRole.UserRole + 1))
            self._apply_item_icon(item, path, has_video)

    def update_file_thumbnail(self, path: str, pixmap: QPixmap) -> None:
        self._thumbnails[path] = pixmap
        for row in range(self.file_list.count()):
            item = self.file_list.item(row)
            if str(item.data(Qt.ItemDataRole.UserRole) or "") == path:
                item.setIcon(QIcon(pixmap))
                break

    def set_files(
        self,
        rows: list[tuple[str, str, str, bool]] | list[tuple[str, str, str]] | list[tuple[str, str]],
        current_row: int,
        selected_rows: list[int] | None = None,
    ) -> None:
        key = tuple(rows)
        if key != self._files_key:
            self._files_key = key
            self._syncing_files = True
            self.file_list.clear()
            for row_data in rows:
                name = row_data[0]
                subtitle = row_data[1]
                path = row_data[2] if len(row_data) > 2 else ""
                has_video = bool(row_data[3]) if len(row_data) > 3 else True
                item = QListWidgetItem(f"{name}\n{subtitle}" if subtitle else name)
                item.setSizeHint(QSize(0, 72 if subtitle else 60))
                item.setToolTip(name)
                item.setData(Qt.ItemDataRole.UserRole, str(path or ""))
                item.setData(Qt.ItemDataRole.UserRole + 1, has_video)
                self._apply_item_icon(item, str(path or ""), has_video)
                self.file_list.addItem(item)
            self._syncing_files = False
        if current_row != self.file_list.currentRow():
            self._syncing_files = True
            if 0 <= current_row < self.file_list.count():
                self.file_list.setCurrentRow(current_row)
            else:
                self.file_list.setCurrentRow(-1)
            self._syncing_files = False
        if selected_rows is not None:
            self._syncing_files = True
            try:
                self.file_list.clearSelection()
                for row_idx in selected_rows:
                    item = self.file_list.item(int(row_idx))
                    if item is not None:
                        item.setSelected(True)
            finally:
                self._syncing_files = False
        has_files = bool(rows)
        if has_files != self._has_files:
            self._has_files = has_files
            self._refresh_controls()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if obj is self.file_list:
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
                        self.files_dropped.emit(paths)
                    event.acceptProposedAction()
                    return True
        return super().eventFilter(obj, event)

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            if paths:
                self.files_dropped.emit(paths)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)

    # ------------------------------------------------------------------ combos

    def _emit_combo(self, combo: QComboBox, signal) -> None:
        if self._populating_combos:
            return
        data = str(combo.currentData() or "")
        if data:
            signal.emit(data)

    def _connect_combo(self, combo: QComboBox, signal) -> None:
        combo.currentIndexChanged.connect(
            lambda _i, c=combo, s=signal: self._emit_combo(c, s)
        )

    def _populate_combo(self, combo: QComboBox, options, current_id: str) -> None:
        desired = [(str(label), str(data)) for label, data in options]
        existing = [
            (combo.itemText(i), str(combo.itemData(i)))
            for i in range(combo.count())
        ]
        if existing == desired:
            idx = combo.findData(current_id)
            if idx < 0:
                idx = 0
            if idx != combo.currentIndex():
                self._populating_combos = True
                try:
                    combo.setCurrentIndex(idx)
                finally:
                    self._populating_combos = False
            return
        self._populating_combos = True
        try:
            combo.clear()
            for label, data in desired:
                combo.addItem(label, data)
            idx = combo.findData(current_id)
            if idx < 0:
                idx = 0
            combo.setCurrentIndex(idx)
        finally:
            self._populating_combos = False
        self._refresh_controls()

    @staticmethod
    def _combo_value(combo: QComboBox, fallback: str) -> str:
        data = combo.currentData()
        return str(data) if data not in (None, "") else fallback

    def populate_resolutions(self, options, current_id: str) -> None:
        self._populate_combo(self.resolution_combo, [(label, rid) for rid, label, _h in options], current_id)

    def populate_fps(self, options, current_id: str) -> None:
        self._populate_combo(self.fps_combo, options, current_id)

    def populate_video_bitrates(self, options, current_id: str) -> None:
        self._base_bitrate_ids = {str(data) for _label, data in options}
        self._populate_combo(self.bitrate_combo, options, current_id)
        if str(current_id or "").isdigit() and self.bitrate_combo.findData(current_id) < 0:
            self._ensure_custom_bitrate_item(int(current_id))

    def _ensure_custom_bitrate_item(self, kbps: int) -> None:
        kbps = max(1, int(kbps))
        data = str(kbps)
        idx = self.bitrate_combo.findData(data)
        if idx >= 0 and idx == self.bitrate_combo.currentIndex():
            return
        changed_structure = False
        self._populating_combos = True
        try:
            if idx < 0:
                changed_structure = True
                # Remove obsolete custom entries, keep the base list intact.
                for i in reversed(range(self.bitrate_combo.count())):
                    if str(self.bitrate_combo.itemData(i)) not in self._base_bitrate_ids:
                        self.bitrate_combo.removeItem(i)
                insert_pos = self.bitrate_combo.count()
                for i in range(1, self.bitrate_combo.count()):
                    try:
                        if int(self.bitrate_combo.itemData(i)) > kbps:
                            insert_pos = i
                            break
                    except (TypeError, ValueError):
                        continue
                self.bitrate_combo.insertItem(insert_pos, f"{kbps} kbps", data)
                idx = insert_pos
            if idx >= 0:
                self.bitrate_combo.setCurrentIndex(idx)
        finally:
            self._populating_combos = False
        if changed_structure:
            self._refresh_controls()

    def set_bitrate_kbps(self, kbps: int) -> None:
        self._ensure_custom_bitrate_item(kbps)

    def populate_speeds(self, options, current_id: str) -> None:
        self._populate_combo(self.speed_combo, options, current_id)

    def populate_audio_bitrates(self, options, current_id: str) -> None:
        self._populate_combo(self.audio_bitrate_combo, options, current_id)

    def populate_channels(self, options, current_id: str) -> None:
        self._populate_combo(self.channels_combo, options, current_id)

    def populate_sample_rates(self, options, current_id: str) -> None:
        self._populate_combo(self.sample_rate_combo, options, current_id)

    def populate_audio_tracks(self, options, current_id: str) -> None:
        self._populate_combo(self.audio_tracks_combo, options, current_id)

    def set_video_codec_options(self, options, current_id: str) -> None:
        self._populate_combo(self.video_codec_combo, options, current_id)

    def set_profile_options(self, options, current_id: str) -> None:
        self._populate_combo(self.profile_combo, options, current_id)

    def set_audio_codec_options(self, options, current_id: str) -> None:
        self._populate_combo(self.audio_codec_combo, options, current_id)

    def current_resolution(self) -> str:
        return self._combo_value(self.resolution_combo, "original")

    def current_image_scale(self) -> int:
        return int(self.image_scale_spin.value())

    def set_image_scale(self, value: int) -> None:
        spin = self.image_scale_spin
        spin.blockSignals(True)
        spin.setValue(max(spin.minimum(), min(spin.maximum(), int(value))))
        spin.blockSignals(False)

    def set_resolution_mode(self, image: bool) -> None:
        self.resolution_stack.setCurrentIndex(1 if image else 0)

    def _on_image_scale_changed(self, value: int) -> None:
        if self._populating_combos:
            return
        self.image_scale_changed.emit(int(value))

    def current_fps(self) -> str:
        return self._combo_value(self.fps_combo, "original")

    def current_video_codec(self) -> str:
        return self._combo_value(self.video_codec_combo, "")

    def current_target_bitrate(self) -> str:
        return self._combo_value(self.bitrate_combo, "auto")

    def current_speed(self) -> str:
        return self._combo_value(self.speed_combo, "auto")

    def current_profile(self) -> str:
        return self._combo_value(self.profile_combo, "auto")

    def current_audio_codec(self) -> str:
        return self._combo_value(self.audio_codec_combo, "")

    def current_audio_bitrate(self) -> str:
        return self._combo_value(self.audio_bitrate_combo, "auto")

    def current_channels(self) -> str:
        return self._combo_value(self.channels_combo, "original")

    def current_sample_rate(self) -> str:
        return self._combo_value(self.sample_rate_combo, "original")

    def current_audio_tracks(self) -> str:
        return self._combo_value(self.audio_tracks_combo, "all")

    def current_quality(self) -> int:
        return int(self.quality_slider.value())

    def set_quality(self, value: int) -> None:
        slider = self.quality_slider
        slider.blockSignals(True)
        slider.setValue(max(slider.minimum(), min(slider.maximum(), int(value))))
        slider.blockSignals(False)
        self.quality_value_label.setText(f"{slider.value()}%")

    def _on_quality_value_changed(self, value: int) -> None:
        self.quality_value_label.setText(f"{value}%")
        self._update_row_labels()
        if not self._populating_combos:
            self.quality_changed.emit(int(value))

    def current_loudnorm(self) -> bool:
        return bool(self.loudnorm_check.isChecked())

    def current_full_length(self) -> bool:
        return bool(self.full_length_check.isChecked())

    def current_trim_start(self) -> str:
        return self.trim_start_edit.text().strip()

    def current_trim_end(self) -> str:
        return self.trim_end_edit.text().strip()

    def current_faststart(self) -> bool:
        return bool(self.faststart_check.isChecked())

    def _on_output_path_edited(self, text: str) -> None:
        self.output_path_edited.emit(text)

    # ------------------------------------------------------------------ setters

    def set_checkbox(self, name: str, checked: bool) -> None:
        widget = getattr(self, f"{name}_check")
        widget.blockSignals(True)
        widget.setChecked(bool(checked))
        widget.blockSignals(False)

    def set_trim_texts(self, start: str, end: str) -> None:
        for edit, value in ((self.trim_start_edit, start), (self.trim_end_edit, end)):
            edit.blockSignals(True)
            edit.setText(str(value or ""))
            edit.blockSignals(False)

    def set_output_path_text(self, text: str) -> None:
        if self.output_path_edit.text() == text:
            return
        self.output_path_edit.blockSignals(True)
        self.output_path_edit.setText(text)
        self.output_path_edit.setCursorPosition(0)
        self.output_path_edit.blockSignals(False)

    def set_filename_pattern_text(self, text: str) -> None:
        if self.filename_pattern_label.text() != text:
            self.filename_pattern_label.setText(text)

    def set_estimated_size(self, text: str) -> None:
        if self.size_estimate_label.text() != text:
            self.size_estimate_label.setText(text)

    def set_gpu_status(self, text: str, active: bool) -> None:
        key = (text, bool(active))
        if key == self._gpu_status_key:
            return
        self._gpu_status_key = key
        self._apply_gpu_status_style(*key)

    def _apply_gpu_status_style(self, text: str, active: bool) -> None:
        if not text:
            self.gpu_label.setText("")
            return
        if is_dark_mode():
            dot_color = "#6fcf97" if active else "#a8a8a8"
        else:
            # Light theme: dark enough text/dot for white background.
            dot_color = "#1e7e34" if active else "#555555"
        # Use plain text for the elided label (rich text would be cut mid-tag).
        self.gpu_label.setText(f"● {text}")
        self.gpu_label.setStyleSheet(f"color: {dot_color};")
        self.gpu_label.setToolTip(text)

    def refresh_theme(self) -> None:
        """Re-apply theme-dependent inline colors after a light/dark switch."""
        if self._gpu_status_key is not None:
            self._apply_gpu_status_style(*self._gpu_status_key)

    def _set_row_label(self, section: _EasySection, key: str, value: str) -> None:
        label = section.row_labels.get(key)
        if label is None:
            return
        value = str(value or "").strip()
        text = f"{trs(key)} ({value})" if value else trs(key)
        if label.text() != text:
            label.setText(text)
        label.setProperty("_i18n_text", text)

    def set_source_metadata(self, meta: dict) -> None:
        clean = {str(k): str(v or "").strip() for k, v in (meta or {}).items()}
        if clean == self._source_meta:
            return
        self._source_meta = clean
        self._update_row_labels()

    def _update_row_labels(self) -> None:
        meta = self._source_meta
        vs = self.video_section
        # Video section: show metadata of the opened video next to the matching
        # labels; setting-only rows stay plain.
        self._set_row_label(vs, "Codec", meta.get("codec", ""))
        self._set_row_label(vs, "Resolution", meta.get("resolution", ""))
        self._set_row_label(vs, "FPS", meta.get("fps", ""))
        self._set_row_label(vs, "Quality", "")
        self._set_row_label(vs, "Target bitrate", meta.get("video_bitrate", ""))
        self._set_row_label(vs, "Speed", "")
        self._set_row_label(vs, "Profile", "")

        aus = self.audio_section
        self._set_row_label(aus, "Audio codec", meta.get("audio_codec", ""))
        self._set_row_label(aus, "Bitrate", meta.get("audio_bitrate", ""))
        self._set_row_label(aus, "Channels", meta.get("audio_channels", ""))
        self._set_row_label(aus, "Sample rate", meta.get("audio_sample_rate", ""))
        self._set_row_label(aus, "Volume", "")
        self._set_row_label(aus, "Audio tracks", "")

        ts = self.trim_section
        self._set_row_label(ts, "Trim start", "")
        self._set_row_label(ts, "Trim end", "")
        self._set_row_label(ts, "Duration", meta.get("duration", ""))

    def set_controls_enabled(self, **flags: bool) -> None:
        new_flags = {k: bool(v) for k, v in flags.items()}
        if all(self._enabled_flags.get(k) == v for k, v in new_flags.items()):
            return
        self._enabled_flags.update(new_flags)
        self._refresh_controls()

    def set_video_section_enabled(self, enabled: bool) -> None:
        self.video_section.set_available(bool(enabled))

    def set_audio_section_enabled(self, enabled: bool) -> None:
        self.audio_section.set_available(bool(enabled))

    def set_trim_section_enabled(self, enabled: bool) -> None:
        self.trim_section.set_available(bool(enabled))

    def set_has_files(self, has_files: bool) -> None:
        has_files = bool(has_files)
        if has_files == self._has_files:
            return
        self._has_files = has_files
        self._refresh_controls()

    def set_busy(self, running: bool) -> None:
        running = bool(running)
        if running == self._running:
            return
        self._running = running
        self._set_source_text(self.convert_button, "Stop" if running else "Convert")
        self._refresh_controls()

    def _refresh_controls(self) -> None:
        running = self._running
        full_length = self.full_length_check.isChecked()

        for name, widget in self._control_map.items():
            if name == "full_length":
                enabled = not running
            elif name in ("trim_start", "trim_end"):
                enabled = not running and full_length is False
            else:
                enabled = not running and self._enabled_flags.get(name, True)
                if isinstance(widget, QComboBox) and widget.count() <= 1:
                    enabled = False
                if name == "audio_codec" and isinstance(widget, QComboBox) and widget.count() <= 1:
                    enabled = False
            widget.setEnabled(bool(enabled))

        self.browse_button.setEnabled(not running)
        self.clear_button.setEnabled(not running and self._has_files)
        self.recalculate_button.setEnabled(not running)
        self.browse_output_button.setEnabled(not running)
        for button in self._tile_buttons.values():
            button.setEnabled(not running)
        self.convert_button.setEnabled(running or self._has_files)
        if running:
            self.open_output_button.setEnabled(False)
        self._update_row_labels()

    def set_progress(self, percent: int, status_text: str) -> None:
        self.progress_bar.setValue(max(0, min(100, int(percent))))
        if self.status_label.text() != status_text:
            self.status_label.setText(status_text)

    def set_open_enabled(self, enabled: bool) -> None:
        self.open_output_button.setEnabled(bool(enabled) and not self._running)

    def apply_accent_style(self, accent: str, darker: str, lighter: str) -> None:
        if is_dark_mode():
            disabled_bg, disabled_border, disabled_fg = "#7a7a7a", "#666666", "#dddddd"
        else:
            disabled_bg, disabled_border, disabled_fg = "#c8c8c8", "#b0b0b0", "#444444"
        self.convert_button.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: #ffffff;"
            f" border: 1px solid {darker}; border-radius: 8px;"
            f" font-weight: 600; padding: 8px 18px; }}"
            f" QPushButton:hover {{ background: {lighter}; }}"
            f" QPushButton:pressed {{ background: {darker}; }}"
            f" QPushButton:disabled {{ background: {disabled_bg}; border-color: {disabled_border};"
            f" color: {disabled_fg}; }}"
        )
