# -*- coding: utf-8 -*-
"""Easy / Normal UI mode switching and the simplified converter page flow."""

from __future__ import annotations

import logging
import platform
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMessageBox,
    QStackedWidget,
    QToolButton,
    QWidget,
)

from app.domain import cmd_macros, command_size_estimator
from app.gui_qt.easy import (
    EASY_AUDIO_BITRATE_OPTIONS,
    EASY_AUDIO_CHANNEL_OPTIONS,
    EASY_AUDIO_TRACK_OPTIONS,
    EASY_FORMAT_TILES,
    EASY_FPS_OPTIONS,
    EASY_RESOLUTIONS,
    EASY_SAMPLE_RATE_OPTIONS,
    EASY_SPEED_OPTIONS,
    EASY_VIDEO_BITRATE_OPTIONS,
    EasyEncodeOptions,
    EasyEncodingTarget,
    EasyPage,
    audio_codec_options,
    build_preset_command,
    default_audio_codec,
    estimate_output_bytes,
    estimate_quality_bitrate_kbps,
    format_estimated_size,
    preset_by_id,
    preset_for_codec,
    preset_to_template,
    profile_options,
    quality_for_bitrate_kbps,
    resolution_height,
    tile_preset_id,
    video_codecs_for_preset,
)
from app.gui_qt.main_window_parts import (
    _ConversionQueueItem,
    expand_template_command,
    is_process_running,
    resolve_template_by_index,
    set_line_edit_text_at_start,
    template_output_extension,
    template_output_suffix,
    validate_queue_snapshot,
)
from app.shared import settings as settings_manager
from app.shared.i18n import trs
from app.shared.utils.theme import get_accent

_log = logging.getLogger(__name__)


class EasyModeMixin:
    # ------------------------------------------------------------------ setup

    def _build_easy_mode(self) -> None:
        layout = self._ui.verticalLayout_2
        index = layout.indexOf(self._ui.mainVSplitter)
        if index >= 0:
            layout.removeWidget(self._ui.mainVSplitter)
        self._root_stack = QStackedWidget(self._ui.centralwidget)
        self._root_stack.setObjectName("rootStack")
        if index >= 0:
            layout.insertWidget(index, self._root_stack)
        else:
            layout.addWidget(self._root_stack)
        self._root_stack.addWidget(self._ui.mainVSplitter)

        self.easy_page = EasyPage(self._root_stack)
        self._root_stack.addWidget(self.easy_page)

        self._build_mode_toggle()

        settings = settings_manager.get_settings()
        self.easy_page.set_format_tiles(EASY_FORMAT_TILES)
        saved_preset = preset_by_id(settings.get("easy_last_preset", ""))
        self.easy_page.set_current_preset(saved_preset.id)
        self.easy_page.populate_resolutions(
            EASY_RESOLUTIONS, str(settings.get("easy_resolution", "") or "original")
        )
        self.easy_page.populate_fps(
            EASY_FPS_OPTIONS, str(settings.get("easy_fps", "") or "original")
        )
        self.easy_page.populate_video_bitrates(
            EASY_VIDEO_BITRATE_OPTIONS,
            str(settings.get("easy_video_bitrate", "") or "auto"),
        )
        self.easy_page.populate_speeds(
            EASY_SPEED_OPTIONS, str(settings.get("easy_speed", "") or "auto")
        )
        self.easy_page.populate_audio_bitrates(
            EASY_AUDIO_BITRATE_OPTIONS,
            str(settings.get("easy_audio_bitrate", "") or "auto"),
        )
        self.easy_page.populate_channels(
            EASY_AUDIO_CHANNEL_OPTIONS,
            str(settings.get("easy_channels", "") or "original"),
        )
        self.easy_page.populate_sample_rates(
            EASY_SAMPLE_RATE_OPTIONS,
            str(settings.get("easy_sample_rate", "") or "original"),
        )
        self.easy_page.populate_audio_tracks(
            EASY_AUDIO_TRACK_OPTIONS,
            str(settings.get("easy_audio_tracks", "") or "all"),
        )
        try:
            quality = int(settings.get("easy_quality", 60))
        except (TypeError, ValueError):
            quality = 60
        self.easy_page.set_quality(quality)
        try:
            image_scale = int(settings.get("easy_image_scale", 100))
        except (TypeError, ValueError):
            image_scale = 100
        self.easy_page.set_image_scale(image_scale)
        self.easy_page.set_checkbox("loudnorm", bool(settings.get("easy_loudnorm", False)))
        self.easy_page.set_checkbox(
            "full_length", bool(settings.get("easy_full_length", True))
        )
        self.easy_page.set_checkbox(
            "faststart", bool(settings.get("easy_faststart", True))
        )
        self.easy_page.set_trim_texts(
            str(settings.get("easy_trim_start", "") or "00:00:00"),
            str(settings.get("easy_trim_end", "") or "00:00:00"),
        )
        self.easy_page.set_output_path_text(self.output_path_line.text())

        self.easy_page.tile_selected.connect(self._on_easy_tile_selected)
        self.easy_page.file_selected.connect(self._on_easy_file_selected)
        self.easy_page.files_selected.connect(self._on_easy_files_selected)
        self.easy_page.files_reordered.connect(self._on_easy_files_reordered)
        self.easy_page.files_dropped.connect(self._on_easy_files_dropped)
        self.easy_page.browse_requested.connect(self._on_easy_browse_files)
        self.easy_page.delete_requested.connect(self._on_easy_delete_rows)
        self.easy_page.resolution_changed.connect(self._on_easy_resolution_changed)
        self.easy_page.image_scale_changed.connect(self._on_easy_image_scale_changed)
        self.easy_page.quality_changed.connect(self._on_easy_quality_changed)
        self.easy_page.fps_changed.connect(self._on_easy_fps_changed)
        self.easy_page.video_codec_changed.connect(self._on_easy_video_codec_changed)
        self.easy_page.target_bitrate_changed.connect(
            self._on_easy_target_bitrate_changed
        )
        self.easy_page.speed_changed.connect(self._on_easy_speed_changed)
        self.easy_page.profile_changed.connect(self._on_easy_profile_changed)
        self.easy_page.audio_codec_changed.connect(self._on_easy_audio_codec_changed)
        self.easy_page.audio_bitrate_changed.connect(self._on_easy_audio_bitrate_changed)
        self.easy_page.channels_changed.connect(self._on_easy_channels_changed)
        self.easy_page.sample_rate_changed.connect(self._on_easy_sample_rate_changed)
        self.easy_page.loudnorm_changed.connect(self._on_easy_loudnorm_changed)
        self.easy_page.audio_tracks_changed.connect(self._on_easy_audio_tracks_changed)
        self.easy_page.trim_changed.connect(self._on_easy_trim_changed)
        self.easy_page.full_length_changed.connect(self._on_easy_full_length_changed)
        self.easy_page.output_path_edited.connect(self._on_easy_output_path_edited)
        self.easy_page.browse_output_requested.connect(self._on_easy_browse_output)
        self.easy_page.faststart_changed.connect(self._on_easy_faststart_changed)
        self.easy_page.convert_requested.connect(self._on_easy_convert_clicked)
        self.easy_page.open_output_requested.connect(self._on_easy_open_output)

        for combo in (
            self.easy_page.video_codec_combo,
            self.easy_page.resolution_combo,
            self.easy_page.fps_combo,
            self.easy_page.bitrate_combo,
            self.easy_page.speed_combo,
            self.easy_page.profile_combo,
            self.easy_page.audio_codec_combo,
            self.easy_page.audio_bitrate_combo,
            self.easy_page.channels_combo,
            self.easy_page.sample_rate_combo,
            self.easy_page.audio_tracks_combo,
        ):
            combo.installEventFilter(self._combo_wheel_guard)

        self._easy_custom_template: dict | None = None
        self._easy_custom_template_idx: int | None = None
        self.easy_page.preset_menu.triggered.connect(
            self._on_easy_preset_menu_triggered
        )
        self.easy_page.recalculate_requested.connect(
            self._recalculate_preset_for_current_video
        )
        self._easy_last_output_dir = ""
        self._easy_syncing_controls = False
        current_bitrate = self.easy_page.current_target_bitrate()
        base_bitrate_ids = {str(data) for _label, data in EASY_VIDEO_BITRATE_OPTIONS}
        self._easy_bitrate_derived = (
            str(current_bitrate).isdigit() and str(current_bitrate) not in base_bitrate_ids
        )

        self._easy_quality_save_timer = QTimer(self)
        self._easy_quality_save_timer.setSingleShot(True)
        self._easy_quality_save_timer.setInterval(300)
        self._easy_quality_save_timer.timeout.connect(self._save_easy_quality)

        self._easy_sync_timer = QTimer(self)
        self._easy_sync_timer.setInterval(250)
        self._easy_sync_timer.timeout.connect(self._on_easy_sync_timer)

        self._apply_accent_styles()

    def _build_mode_toggle(self) -> None:
        container = QWidget(self._ui.centralwidget)
        container.setObjectName("modeToggleContainer")
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        self._mode_normal_button = QToolButton(container)
        self._mode_normal_button.setObjectName("modeNormalButton")
        self._mode_normal_button.setText(trs("Normal"))
        self._mode_normal_button.setProperty("_i18n_text", "Normal")
        self._mode_normal_button.setProperty(
            "_i18n_toolTip",
            "Full editor with templates, command preview and visual editor.",
        )
        self._mode_normal_button.setToolTip(
            trs("Full editor with templates, command preview and visual editor.")
        )
        self._mode_normal_button.setCheckable(True)
        self._mode_normal_button.setAutoExclusive(True)
        row.addWidget(self._mode_normal_button)

        self._mode_easy_button = QToolButton(container)
        self._mode_easy_button.setObjectName("modeEasyButton")
        self._mode_easy_button.setText(trs("Easy"))
        self._mode_easy_button.setProperty("_i18n_text", "Easy")
        self._mode_easy_button.setProperty(
            "_i18n_toolTip", "Simple converter with a few ready-made presets."
        )
        self._mode_easy_button.setToolTip(
            trs("Simple converter with a few ready-made presets.")
        )
        self._mode_easy_button.setCheckable(True)
        self._mode_easy_button.setAutoExclusive(True)
        row.addWidget(self._mode_easy_button)

        self._mode_normal_button.clicked.connect(
            lambda: self._on_mode_toggle_clicked("normal")
        )
        self._mode_easy_button.clicked.connect(
            lambda: self._on_mode_toggle_clicked("easy")
        )

        top_layout = self._ui.topBarLayout
        idx = top_layout.indexOf(self._ui.settingsButton)
        if idx >= 0:
            top_layout.insertWidget(idx, container)
        else:
            top_layout.addWidget(container)

    # ------------------------------------------------------------------ mode switch

    def _on_mode_toggle_clicked(self, mode: str) -> None:
        if mode == getattr(self, "_ui_mode", "normal"):
            self._update_mode_buttons()
            return
        self._apply_ui_mode(mode, save=True)

    def _update_mode_buttons(self) -> None:
        is_easy = getattr(self, "_ui_mode", "normal") == "easy"
        self._mode_easy_button.setChecked(is_easy)
        self._mode_normal_button.setChecked(not is_easy)

    def _apply_ui_mode(self, mode: str, *, save: bool = True) -> None:
        mode = "easy" if str(mode or "").strip().lower() == "easy" else "normal"
        self._ui_mode = mode
        is_easy = mode == "easy"

        self._update_mode_buttons()

        if is_easy:
            if self._easy_custom_template is not None:
                self._refresh_easy_custom_template()
            else:
                self._easy_apply_preset(preset_by_id(self.easy_page.current_preset_id()))
            self._root_stack.setCurrentIndex(1)
            self._ui.statusBarContentWidget.setVisible(False)
            self._sync_easy_state()
        else:
            self._root_stack.setCurrentIndex(0)
            self._ui.statusBarContentWidget.setVisible(True)
            self._easy_sync_timer.stop()
            if self.current_file_info:
                self._render_metadata(self.current_file_info)

        if save:
            settings_manager.save_settings({"ui_mode": mode})
        if hasattr(self, "_update_menu_states"):
            self._update_menu_states()

    # ------------------------------------------------------------------ hardware

    def _refresh_easy_hardware_state(self) -> None:
        """Called when the startup hardware detection has finished."""
        target = self._easy_encoding_target()
        _log.info(
            "[Easy] hardware ready: os=%s gpu_available=%s h264=%s hevc=%s aac=%s",
            target.os, target.gpu_available, target.h264_encoder,
            target.hevc_encoder, target.aac_encoder,
        )
        if not hasattr(self, "easy_page"):
            return
        self._update_easy_gpu_status()
        if getattr(self, "_ui_mode", "normal") == "easy":
            self._reapply_easy_preset_if_active(full=True)

    def _easy_encoding_target(self) -> EasyEncodingTarget:
        profile = getattr(self, "_hardware_profile", None)
        encoders = set(getattr(self, "_hardware_encoders", set()) or set())

        if profile is None:
            if platform.system() == "Darwin" and getattr(self, "_ffmpeg_bin", None):
                return EasyEncodingTarget(
                    os="macos",
                    gpu_label="Apple VideoToolbox",
                    h264_encoder="h264_videotoolbox",
                    hevc_encoder="hevc_videotoolbox",
                    aac_encoder="aac",
                    gpu_available=True,
                )
            return EasyEncodingTarget()

        aac = "aac_at" if profile.os == "macos" and "aac_at" in encoders else "aac"

        chosen = None
        if encoders:
            for option in sorted(profile.all_options, key=lambda o: o.priority):
                if not option.hwaccel:
                    continue
                if option.hwaccel not in ("videotoolbox", "cuda", "qsv", "d3d11va"):
                    continue
                if option.encoder_h264 in encoders:
                    chosen = option
                    break
        else:
            rec = profile.recommended
            if (
                rec is not None
                and rec.available
                and rec.hwaccel in ("videotoolbox", "cuda", "qsv", "d3d11va")
                and rec.encoder_h264
            ):
                chosen = rec

        h264 = ""
        hevc = ""
        gpu_label = ""
        if chosen is not None:
            if not encoders or chosen.encoder_h264 in encoders:
                h264 = chosen.encoder_h264 or ""
            if chosen.encoder_hevc and (not encoders or chosen.encoder_hevc in encoders):
                hevc = chosen.encoder_hevc
            if h264 or hevc:
                gpu_label = str(chosen.label or "")

        return EasyEncodingTarget(
            os=profile.os,
            gpu_label=gpu_label,
            h264_encoder=h264,
            hevc_encoder=hevc,
            aac_encoder=aac,
            gpu_available=bool(h264 or hevc),
        )

    def _update_easy_gpu_status(self) -> None:
        if not hasattr(self, "easy_page"):
            return
        if self._easy_custom_template is not None:
            name = str(self._easy_custom_template.get("name", "") or "")
            self.easy_page.set_gpu_status(
                trs("Custom preset: {var}").replace("{var}", name, 1), False
            )
            return
        preset = preset_by_id(self.easy_page.current_preset_id())
        if preset.is_image:
            self.easy_page.set_gpu_status(trs("Image conversion (CPU)"), False)
            return
        target = self._easy_encoding_target()
        if target.gpu_available:
            text = trs("GPU acceleration active: {var}").replace(
                "{var}", target.gpu_label or "GPU"
            )
            self.easy_page.set_gpu_status(text, True)
        else:
            self.easy_page.set_gpu_status(
                trs("CPU encoding (no GPU acceleration)"), False
            )

    # ------------------------------------------------------------------ file list

    def _on_easy_browse_files(self) -> None:
        self._on_browse_files()
        self._sync_easy_state()

    def _on_easy_files_dropped(self, paths: list) -> None:
        if paths:
            self._load_files([str(p) for p in paths])
            self._sync_easy_state()

    def _on_easy_file_selected(self, row: int) -> None:
        if 0 <= row < self.files_list_widget.count():
            self.files_list_widget.blockSignals(True)
            try:
                self.files_list_widget.setCurrentRow(row)
                self.files_list_widget.clearSelection()
                for item in self.easy_page.file_list.selectedItems():
                    easy_row = self.easy_page.file_list.row(item)
                    if 0 <= easy_row < self.files_list_widget.count():
                        target = self.files_list_widget.item(easy_row)
                        if target is not None:
                            target.setSelected(True)
            finally:
                self.files_list_widget.blockSignals(False)
            self._on_file_selected(row)
            self._sync_easy_state()

    def _on_easy_files_selected(self, rows: list) -> None:
        self.files_list_widget.blockSignals(True)
        try:
            self.files_list_widget.clearSelection()
            for row in rows:
                target_row = int(row)
                if 0 <= target_row < self.files_list_widget.count():
                    item = self.files_list_widget.item(target_row)
                    if item is not None:
                        item.setSelected(True)
            current = self.easy_page.file_list.currentRow()
            if 0 <= current < self.files_list_widget.count():
                self.files_list_widget.setCurrentRow(current)
        finally:
            self.files_list_widget.blockSignals(False)
        current = self.files_list_widget.currentRow()
        if 0 <= current < len(self.files):
            self._on_file_selected(current)
        self._sync_easy_state()

    def _on_easy_files_reordered(self, paths: list) -> None:
        info_by_path = {
            str(info.get("path", "") or ""): info for info in self.files
        }
        new_files = []
        for path in paths:
            info = info_by_path.get(str(path or ""))
            if info is None:
                return
            new_files.append(info)
        if len(new_files) != len(self.files):
            return
        self.files[:] = new_files
        self._rebuild_file_index()
        easy_row = self.easy_page.file_list.currentRow()
        self._rebuild_files_list_widget(current_row=easy_row)
        idx = self.files_list_widget.currentRow()
        if 0 <= idx < len(self.files):
            self._on_file_selected(idx)
        else:
            self._clear_selected_file_state()
        self._sync_easy_state()

    def _on_easy_delete_rows(self, rows: list) -> None:
        hidden = self.files_list_widget
        hidden.blockSignals(True)
        try:
            hidden.clearSelection()
            for row in rows:
                item = hidden.item(int(row))
                if item is not None:
                    item.setSelected(True)
            if rows:
                hidden.setCurrentRow(int(rows[0]))
        finally:
            hidden.blockSignals(False)
        self._delete_selected_file()
        self._sync_easy_state()

    # ------------------------------------------------------------------ control handlers

    def _on_easy_preset_menu_triggered(self, action) -> None:
        idx = action.data()
        if idx is None:
            return
        try:
            idx = int(idx)
        except (TypeError, ValueError):
            return
        tmpl = resolve_template_by_index(self._template_manager.templates, idx)
        if tmpl is None:
            return
        self._easy_apply_custom_template(idx, tmpl)

    def _easy_apply_custom_template(self, idx: int, tmpl: dict) -> None:
        self._easy_custom_template = tmpl
        self._easy_custom_template_idx = int(idx)
        self._current_template_idx = int(idx)
        self._active_preset = tmpl
        self._command_manual = False
        self._sync_template_list_to_index(int(idx))
        settings_manager.save_settings(
            {"last_used_preset_name": str(tmpl.get("name", "") or "")}
        )
        self.easy_page.clear_tile_selection()
        self._refresh_easy_custom_template()

    def _refresh_easy_custom_template(self) -> None:
        tmpl = self._easy_custom_template
        if tmpl is None:
            return
        ext = template_output_extension(tmpl)
        if ext:
            if self.output_format_combo.findText(ext) < 0:
                self.output_format_combo.addItem(ext, ext)
            if self.output_format_combo.currentText() != ext:
                self.output_format_combo.setCurrentText(ext)
        if self.current_file_info:
            input_path = str(self.current_file_info.get("path", "") or "")
            if input_path:
                set_line_edit_text_at_start(
                    self.output_path_line,
                    self._compute_easy_output_path(input_path, tmpl),
                )
        self.easy_page.clear_tile_selection()
        self.easy_page.set_video_section_enabled(True)
        self.easy_page.set_audio_section_enabled(True)
        self.easy_page.set_trim_section_enabled(True)
        self.easy_page.set_custom_template_mode(True)
        self._refresh_command()
        self._update_command_mode_visual()
        self._update_preset_button_text()
        self.easy_page.set_output_path_text(self.output_path_line.text())
        self._update_easy_filename_pattern()
        self._update_easy_estimate()
        self._update_easy_gpu_status()

    def _on_easy_tile_selected(self, tile_id: str) -> None:
        if tile_id == "image":
            current = preset_by_id(self.easy_page.current_preset_id())
            if current.is_image:
                preset = current
            else:
                saved = preset_by_id(
                    settings_manager.get_settings().get("easy_last_image_format", "jpg")
                )
                preset = saved if saved.is_image else preset_by_id("jpg")
        else:
            preset = preset_by_id(tile_preset_id(tile_id))
        settings_manager.save_settings({"easy_last_preset": preset.id})
        if preset.is_image:
            settings_manager.save_settings({"easy_last_image_format": preset.id})
        self._easy_apply_preset(preset)

    def _on_easy_resolution_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_resolution": data})
        preset = preset_by_id(self.easy_page.current_preset_id())
        self._recompute_derived_bitrate_if_needed(preset)
        self._reapply_easy_preset_if_active()

    def _on_easy_quality_changed(self, value: int) -> None:
        preset = preset_by_id(self.easy_page.current_preset_id())
        if preset.supports_quality and preset.supports_bitrate:
            kbps = estimate_quality_bitrate_kbps(
                preset,
                value,
                self._easy_effective_height(),
                self._easy_reference_fps(),
            )
            self.easy_page.set_bitrate_kbps(kbps)
            self._easy_bitrate_derived = True
        self._reapply_easy_preset_if_active()
        self._easy_quality_save_timer.start()

    def _save_easy_quality(self) -> None:
        settings_manager.save_settings(
            {
                "easy_quality": self.easy_page.current_quality(),
                "easy_video_bitrate": self.easy_page.current_target_bitrate(),
            }
        )

    def _on_easy_fps_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_fps": data})
        preset = preset_by_id(self.easy_page.current_preset_id())
        self._recompute_derived_bitrate_if_needed(preset)
        self._reapply_easy_preset_if_active()

    def _on_easy_video_codec_changed(self, codec_id: str) -> None:
        current = preset_by_id(self.easy_page.current_preset_id())
        new_preset = preset_for_codec(current, codec_id)
        if new_preset.id != current.id:
            settings_manager.save_settings({"easy_last_preset": new_preset.id})
            if new_preset.is_image:
                settings_manager.save_settings({"easy_last_image_format": new_preset.id})
            self._easy_apply_preset(new_preset)
        else:
            self._reapply_easy_preset_if_active()

    def _on_easy_image_scale_changed(self, value: int) -> None:
        settings_manager.save_settings({"easy_image_scale": int(value)})
        self._reapply_easy_preset_if_active()

    def _on_easy_target_bitrate_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_video_bitrate": data})
        self._easy_bitrate_derived = False
        preset = preset_by_id(self.easy_page.current_preset_id())
        if str(data).isdigit() and preset.supports_quality:
            quality = quality_for_bitrate_kbps(
                preset,
                int(data),
                self._easy_effective_height(),
                self._easy_reference_fps(),
            )
            self.easy_page.set_quality(quality)
            settings_manager.save_settings({"easy_quality": quality})
        self._reapply_easy_preset_if_active()

    def _on_easy_speed_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_speed": data})
        self._reapply_easy_preset_if_active()

    def _on_easy_profile_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_profile": data})
        self._reapply_easy_preset_if_active()

    def _on_easy_audio_codec_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_audio_codec": data})
        self._reapply_easy_preset_if_active()

    def _on_easy_audio_bitrate_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_audio_bitrate": data})
        self._reapply_easy_preset_if_active()

    def _on_easy_channels_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_channels": data})
        self._reapply_easy_preset_if_active()

    def _on_easy_sample_rate_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_sample_rate": data})
        self._reapply_easy_preset_if_active()

    def _on_easy_loudnorm_changed(self, checked: bool) -> None:
        settings_manager.save_settings({"easy_loudnorm": bool(checked)})
        self._reapply_easy_preset_if_active()

    def _on_easy_audio_tracks_changed(self, data: str) -> None:
        settings_manager.save_settings({"easy_audio_tracks": data})
        self._reapply_easy_preset_if_active()

    def _on_easy_trim_changed(self) -> None:
        settings_manager.save_settings(
            {
                "easy_trim_start": self.easy_page.current_trim_start(),
                "easy_trim_end": self.easy_page.current_trim_end(),
            }
        )
        self._reapply_easy_preset_if_active()

    def _on_easy_full_length_changed(self, checked: bool) -> None:
        settings_manager.save_settings({"easy_full_length": bool(checked)})
        self._reapply_easy_preset_if_active()

    def _on_easy_faststart_changed(self, checked: bool) -> None:
        settings_manager.save_settings({"easy_faststart": bool(checked)})
        self._reapply_easy_preset_if_active()

    def _on_easy_browse_output(self) -> None:
        self._on_browse_output()
        self._sync_easy_state()

    def _on_easy_output_path_edited(self, text: str) -> None:
        set_line_edit_text_at_start(self.output_path_line, text)
        self._refresh_command()
        self._update_easy_estimate()

    # ------------------------------------------------------------------ preset handling

    def _reapply_easy_preset_if_active(self, *, full: bool = False) -> None:
        active = self._active_preset or {}
        preset_id = str(active.get("_easy_preset_id", "") or "")
        if not preset_id or getattr(self, "_ui_mode", "normal") != "easy":
            return
        preset = preset_by_id(preset_id)
        if full:
            self._easy_apply_preset(preset)
        else:
            self._refresh_easy_command_from_options(preset)

    def _refresh_easy_command_from_options(self, preset) -> None:
        """Fast path for option changes: rebuild only command/template/estimate.

        The combo contents, output path, format, tile selection and section
        visibility cannot change when an Easy option (resolution, quality,
        audio settings, trim, ...) changes, so avoid the full preset rebuild.
        """
        target = self._easy_encoding_target()
        options = self._easy_options()
        command = build_preset_command(
            preset,
            target,
            options=options,
            prefer_gpu=True,
            reference_height=self._easy_reference_height(),
            reference_fps=self._easy_reference_fps(),
        )
        self._active_preset = preset_to_template(preset, trs(preset.label), command)
        self._command_manual = False
        self._refresh_command()
        self._update_command_mode_visual()
        self._update_easy_option_states(preset, options)
        self._update_easy_estimate()
        _log.debug("[Easy] option update preset=%s command=%s", preset.id, command)

    def _easy_options(self) -> EasyEncodeOptions:
        page = self.easy_page
        full_length = page.current_full_length()
        return EasyEncodeOptions(
            resolution=page.current_resolution(),
            quality=page.current_quality(),
            fps=page.current_fps(),
            target_bitrate=page.current_target_bitrate(),
            speed=page.current_speed(),
            profile=page.current_profile(),
            audio_codec=page.current_audio_codec(),
            audio_bitrate=page.current_audio_bitrate(),
            audio_channels=page.current_channels(),
            sample_rate=page.current_sample_rate(),
            loudnorm=page.current_loudnorm(),
            audio_tracks=page.current_audio_tracks(),
            trim_start="" if full_length else page.current_trim_start(),
            trim_end="" if full_length else page.current_trim_end(),
            faststart=page.current_faststart(),
            image_scale_percent=page.current_image_scale(),
        )

    @staticmethod
    def _codec_display_label(codec_id: str, target: EasyEncodingTarget) -> str:
        if codec_id == "h264":
            if target.gpu_available and target.h264_encoder:
                return f"H.264 ({target.gpu_label or 'GPU'})"
            return "H.264 (CPU)"
        if codec_id == "hevc":
            if target.gpu_available and target.hevc_encoder:
                return f"H.265 ({target.gpu_label or 'GPU'})"
            return "H.265 (CPU)"
        if codec_id == "prores":
            return "ProRes (CPU)"
        if codec_id == "vp9":
            return "VP9 (CPU)"
        if codec_id == "jpg":
            return "JPG"
        if codec_id == "png":
            return "PNG"
        if codec_id == "gif":
            return "GIF"
        if codec_id == "bmp":
            return "BMP"
        if codec_id == "tiff":
            return "TIFF"
        return codec_id.upper()

    def _sync_easy_dynamic_combos(self, preset, target: EasyEncodingTarget) -> None:
        page = self.easy_page
        settings = settings_manager.get_settings()

        # Video codec
        codecs = video_codecs_for_preset(preset)
        if codecs:
            codec_options = [
                (self._codec_display_label(cid, target), cid) for cid in codecs
            ]
            current_codec = preset.kind if preset.kind in codecs else codecs[0]
        else:
            codec_options = [(
                "— (image)" if preset.is_image else "— (audio only)", "none"
            )]
            current_codec = "none"
        page.set_video_codec_options(codec_options, current_codec)

        # Audio codec
        a_opts = audio_codec_options(preset)
        a_ids = [cid for _lbl, cid in a_opts]
        saved_a = str(settings.get("easy_audio_codec", "") or "")
        current_a = saved_a if saved_a in a_ids else default_audio_codec(preset)
        page.set_audio_codec_options(a_opts, current_a)

        # Profile
        prof_opts = profile_options(preset)
        prof_ids = [pid for _lbl, pid in prof_opts]
        saved_prof = str(settings.get("easy_profile", "") or "auto")
        current_prof = saved_prof if saved_prof in prof_ids else "auto"
        page.set_profile_options(prof_opts, current_prof)


    def _update_easy_option_states(self, preset, options: EasyEncodeOptions) -> None:
        codec_id = options.audio_codec or default_audio_codec(preset)
        lossless = codec_id in ("pcm_s16le", "pcm_s24le", "flac")
        no_audio = codec_id == "no_audio"
        is_image = preset.is_image
        is_audio = preset.kind in ("mp3", "wav", "flac")
        has_audio_section = preset.is_video or is_audio
        self.easy_page.set_controls_enabled(
            video_codec=preset.is_video or is_image,
            resolution=preset.is_video or is_image,
            fps=preset.is_video,
            quality=preset.supports_quality,
            target_bitrate=preset.supports_bitrate,
            speed=preset.kind in ("h264", "hevc", "vp9"),
            profile=preset.kind in ("h264", "hevc"),
            audio_codec=has_audio_section,
            audio_bitrate=has_audio_section and not lossless and not no_audio,
            channels=has_audio_section and not no_audio,
            sample_rate=has_audio_section and not no_audio,
            loudnorm=has_audio_section and not no_audio,
            audio_tracks=preset.is_video and not no_audio,
            trim_start=not is_image,
            trim_end=not is_image,
            full_length=not is_image,
            faststart=preset.output_extension in ("mp4", "mov"),
        )

    def _easy_apply_preset(self, preset) -> None:
        self._easy_custom_template = None
        self._easy_custom_template_idx = None
        self.easy_page.set_current_preset(preset.id)
        self.easy_page.set_resolution_mode(preset.is_image)
        if preset.is_image:
            settings_manager.save_settings({"easy_last_image_format": preset.id})
        target = self._easy_encoding_target()
        self._sync_easy_dynamic_combos(preset, target)
        # When the preset (codec) changes and a numeric target bitrate is set,
        # move the quality slider to the matching position for the new codec.
        prev_preset_id = getattr(self, "_easy_applied_preset_id", None)
        if preset.supports_quality and preset.supports_bitrate and preset.id != prev_preset_id:
            raw_bitrate = self.easy_page.current_target_bitrate()
            if str(raw_bitrate).isdigit():
                quality = quality_for_bitrate_kbps(
                    preset,
                    int(raw_bitrate),
                    self._easy_effective_height(),
                    self._easy_reference_fps(),
                )
                self.easy_page.set_quality(quality)
                settings_manager.save_settings({"easy_quality": quality})
        self._easy_applied_preset_id = preset.id
        options = self._easy_options()
        ref_h = self._easy_reference_height()
        command = build_preset_command(
            preset,
            target,
            options=options,
            prefer_gpu=True,
            reference_height=ref_h,
            reference_fps=self._easy_reference_fps(),
        )
        tmpl = preset_to_template(preset, trs(preset.label), command)

        self._active_preset = tmpl
        self._command_manual = False
        self._current_template_idx = None

        self.templates_list.blockSignals(True)
        self.templates_list.clearSelection()
        self.templates_list.setCurrentRow(-1)
        self.templates_list.blockSignals(False)

        fmt_idx = self.output_format_combo.findText(preset.output_extension)
        if fmt_idx >= 0 and fmt_idx != self.output_format_combo.currentIndex():
            self.output_format_combo.setCurrentIndex(fmt_idx)

        if self.current_file_info:
            input_path = str(self.current_file_info.get("path", "") or "")
            output_path = self._compute_easy_output_path(input_path, tmpl)
            set_line_edit_text_at_start(self.output_path_line, output_path)

        self._refresh_command()
        self._update_command_mode_visual()
        self._update_preset_button_text()
        self._update_easy_option_states(preset, options)
        is_audio = preset.kind in ("mp3", "wav", "flac")
        self.easy_page.set_video_section_enabled(preset.is_video or preset.is_image)
        self.easy_page.set_audio_section_enabled(preset.is_video or is_audio)
        self.easy_page.set_trim_section_enabled(preset.is_video or is_audio)
        self.easy_page.set_output_path_text(self.output_path_line.text())
        self._update_easy_filename_pattern()
        self._update_easy_estimate()
        self._update_easy_gpu_status()
        _log.debug("[Easy] preset=%s command=%s", preset.id, command)

    # ------------------------------------------------------------------ output path / estimate

    def _easy_output_dir_override(self) -> Path | None:
        line = self.output_path_line.text().strip()
        if not line or not self.current_file_info:
            return None
        current_input = str(self.current_file_info.get("path", "") or "")
        if not current_input:
            return None
        line_dir = Path(line).parent
        if str(line_dir) and line_dir != Path(current_input).parent:
            return line_dir
        return None

    def _compute_easy_output_path(self, input_path: str, tmpl: dict) -> str:
        suffix = template_output_suffix(tmpl)
        output_path = self._compute_output_path(input_path, suffix)
        out_dir = self._easy_output_dir_override()
        if out_dir is not None and input_path:
            output_path = str(out_dir / Path(output_path).name)
        return output_path

    def _update_easy_filename_pattern(self) -> None:
        settings = settings_manager.get_settings()
        mode = settings.get("output_naming_mode", "template")
        if mode == "custom":
            suffix = str(settings.get("custom_suffix", "_converted") or "_converted")
            text = trs("Original name + {var}").replace("{var}", suffix)
        elif mode == "numbering":
            text = trs("Original name + _001, _002…")
        else:
            tmpl = self._active_preset or {}
            suffix = template_output_suffix(tmpl)
            if suffix:
                text = trs("Original name + {var}").replace("{var}", suffix)
            else:
                text = trs("Original name (same as input)")
        self.easy_page.set_filename_pattern_text(text)

    @staticmethod
    def _parse_resolution(text: object) -> tuple[int, int]:
        raw = str(text or "").strip().lower().replace("×", "x")
        if "x" not in raw:
            return 0, 0
        left, right = raw.split("x", 1)
        try:
            return int(left.strip()), int(right.strip())
        except ValueError:
            return 0, 0

    @staticmethod
    def _parse_fps(text: object) -> float:
        raw = str(text or "").strip().lower().replace(",", ".")
        if not raw or raw in ("unknown", "—", "-"):
            return 30.0
        try:
            return float(raw.split()[0].split("/")[0])
        except (ValueError, IndexError):
            return 30.0

    @staticmethod
    def _parse_channels(text: object) -> int:
        raw = str(text or "").strip().lower()
        if not raw:
            return 2
        if raw.isdigit():
            return max(1, int(raw))
        mapping = {"mono": 1, "stereo": 2, "5.1": 6, "7.1": 8, "4.0": 4, "5.0": 5}
        return mapping.get(raw, 2)

    @staticmethod
    def _fmt_duration(seconds: float) -> str:
        try:
            total = max(0, int(round(float(seconds or 0))))
        except (TypeError, ValueError):
            total = 0
        h = total // 3600
        m = (total % 3600) // 60
        s = total % 60
        return f"{h:02d}:{m:02d}:{s:02d}"

    @staticmethod
    def _clean_meta(value: object) -> str:
        text = str(value or "").strip()
        if text in ("", "—", "unknown", "None"):
            return ""
        return text

    def _easy_reference_height(self) -> float:
        height = 0
        for info in self.files:
            _w, h = self._parse_resolution(info.get("resolution", ""))
            if h > height:
                height = h
        if height <= 0 and self.current_file_info:
            _w, h = self._parse_resolution(self.current_file_info.get("resolution", ""))
            height = h
        return float(height or 1080)

    def _easy_effective_height(self) -> float:
        source = self._easy_reference_height()
        res_h = resolution_height(self.easy_page.current_resolution())
        if res_h > 0 and source > 0:
            return float(min(int(source), int(res_h)))
        return float(res_h or source or 1080)

    def _easy_reference_fps(self) -> float:
        fps_opt = str(self.easy_page.current_fps() or "original")
        if fps_opt != "original":
            try:
                value = float(fps_opt)
                if value > 0:
                    return value
            except (TypeError, ValueError):
                pass
        candidates = []
        if self.current_file_info:
            candidates.append(self.current_file_info)
        candidates.extend(self.files)
        for info in candidates:
            raw = self._clean_meta(info.get("fps", ""))
            if not raw:
                continue
            try:
                value = float(raw.split()[0].split("/")[0])
                if value > 0:
                    return value
            except (TypeError, ValueError, IndexError):
                continue
        return 30.0

    def _easy_is_derived_bitrate(self) -> bool:
        if getattr(self, "_easy_bitrate_derived", False):
            return True
        current = str(self.easy_page.current_target_bitrate() or "")
        if not current.isdigit():
            return False
        base_ids = {str(data) for _label, data in EASY_VIDEO_BITRATE_OPTIONS}
        return current not in base_ids

    def _recompute_derived_bitrate_if_needed(self, preset) -> None:
        if (
            not preset.supports_quality
            or not preset.supports_bitrate
            or not self._easy_is_derived_bitrate()
        ):
            return
        kbps = estimate_quality_bitrate_kbps(
            preset,
            self.easy_page.current_quality(),
            self._easy_effective_height(),
            self._easy_reference_fps(),
        )
        self.easy_page.set_bitrate_kbps(kbps)
        self._easy_bitrate_derived = True
        settings_manager.save_settings({"easy_video_bitrate": str(kbps)})

    def _update_easy_estimate(self) -> None:
        if not hasattr(self, "easy_page"):
            return
        preset = preset_by_id(self.easy_page.current_preset_id())
        target = self._easy_encoding_target()
        options = self._easy_options()
        ref_h = self._easy_reference_height()

        total_bytes = 0
        known_count = 0
        if self._easy_custom_template is not None:
            tmpl = self._easy_custom_template
            fallback_fmt = template_output_extension(tmpl) or "mp4"
            for info in self.files:
                path = str(info.get("path", "") or "")
                if not path:
                    continue
                output_path = self._compute_easy_output_path(path, tmpl)
                command = expand_template_command(
                    tmpl,
                    input_path=path,
                    output_path=output_path,
                    fallback_fmt=fallback_fmt,
                    ffprobe_bin=self._ffprobe_bin or "",
                    ffmpeg_bin=self._ffmpeg_bin or "",
                )
                params = command_size_estimator.parse_command_params(command)
                total_bytes += command_size_estimator.estimate_output_bytes(params, info)
                known_count += 1
            size_text = format_estimated_size(total_bytes) if known_count else "—"
            self.easy_page.set_estimated_size(
                trs("Estimated size: ~ {var}").replace("{var}", size_text)
            )
            return
        for info in self.files:
            try:
                duration = float(info.get("__duration_seconds", 0.0) or 0.0)
            except (TypeError, ValueError):
                duration = 0.0
            if duration <= 0.0 and not preset.is_image:
                continue
            width, height = self._parse_resolution(info.get("resolution", ""))
            fps = self._parse_fps(info.get("fps", ""))
            channels = self._parse_channels(info.get("audio_channels", ""))
            sample_rate = 0
            raw_sr = str(info.get("audio_sample_rate", "") or "").lower()
            for token in raw_sr.replace("hz", " ").split():
                if token.isdigit() and int(token) >= 8000:
                    sample_rate = int(token)
                    break
            total_bytes += estimate_output_bytes(
                preset,
                target,
                options=options,
                prefer_gpu=True,
                reference_height=ref_h,
                duration_seconds=duration,
                source_width=width,
                source_height=height,
                source_fps=fps,
                audio_channels=channels,
                source_sample_rate=sample_rate,
            )
            known_count += 1

        size_text = format_estimated_size(total_bytes) if known_count else "—"
        self.easy_page.set_estimated_size(
            trs("Estimated size: ~ {var}").replace("{var}", size_text)
        )

    # ------------------------------------------------------------------ conversion flow

    def _on_easy_convert_clicked(self) -> None:
        if is_process_running(self._process) or self._queue_active_item is not None:
            self._stop_queue()
            return
        self._easy_start_conversion()

    def _easy_start_conversion(self) -> None:
        if is_process_running(self._process) or self._queue_active_item is not None:
            return

        preset = preset_by_id(self.easy_page.current_preset_id())
        if self._easy_custom_template is not None:
            tmpl = self._easy_custom_template
            fallback_fmt = template_output_extension(tmpl) or "mp4"
        else:
            self._easy_apply_preset(preset)
            tmpl = self._active_preset or preset_to_template(preset, trs(preset.label), "")
            fallback_fmt = preset.output_extension

        if not self.files:
            QMessageBox.information(self, trs("No files"), trs("Select files to convert."))
            return

        items: list[_ConversionQueueItem] = []
        failed: list[str] = []
        next_id = 1

        for info in self.files:
            input_path = str(info.get("path", "") or "")
            if not input_path:
                continue
            output_path = self._compute_easy_output_path(input_path, tmpl)
            command = expand_template_command(
                tmpl,
                input_path=input_path,
                output_path=output_path,
                fallback_fmt=fallback_fmt,
                ffprobe_bin=self._ffprobe_bin or "",
                ffmpeg_bin=self._ffmpeg_bin or "",
            )
            command = cmd_macros.ensure_overwrite_flag(command)
            validation_error = validate_queue_snapshot(command, input_path, output_path)
            if validation_error:
                failed.append(str(info.get("filename", "") or Path(input_path).name))
                continue
            items.append(
                _ConversionQueueItem(
                    queue_id=next_id,
                    label=str(info.get("filename", "") or Path(input_path).name),
                    input_path=input_path,
                    output_path=output_path,
                    command=command,
                    duration_seconds=float(info.get("__duration_seconds", 0.0) or 0.0),
                )
            )
            next_id += 1

        if not items:
            QMessageBox.warning(
                self,
                trs("Conversion failed"),
                trs("No file could be queued for conversion."),
            )
            return

        if failed:
            QMessageBox.warning(self, trs("Skipped files"), "\n".join(failed))

        self._queue_items = items
        self._queue_next_id = next_id
        self._queue_active_item = None
        self._queue_overwrite_approved.clear()
        self._save_queue_state()
        self._refresh_queue_view()
        self._sync_easy_state()
        self._start_queue()

    # ------------------------------------------------------------------ state sync

    def _easy_file_rows(self) -> list[tuple[str, str, str, bool]]:
        rows: list[tuple[str, str, str, bool]] = []
        for info in self.files:
            name = str(info.get("filename", "") or Path(str(info.get("path", ""))).name)
            path = str(info.get("path", "") or "")
            if info.get("__loading__"):
                rows.append((name, "…", path, False))
                continue
            duration_text = ""
            try:
                dur_sec = float(info.get("__duration_seconds", 0.0) or 0.0)
            except (TypeError, ValueError):
                dur_sec = 0.0
            if dur_sec > 0:
                duration_text = trs("{var}").replace("{var}", self._fmt_duration(dur_sec))
            else:
                duration_text = self._clean_meta(info.get("duration", ""))
            parts = [
                self._clean_meta(info.get("size", "")),
                self._clean_meta(info.get("resolution", "")),
                self._clean_meta(info.get("codec", "")),
                duration_text,
            ]
            rows.append((
                name,
                " · ".join(p for p in parts if p),
                path,
                bool(info.get("video_streams")),
            ))
        return rows

    def _easy_source_metadata(self) -> dict[str, str]:
        info = self.current_file_info or {}
        if not info:
            return {}
        meta: dict[str, str] = {
            "codec": self._clean_meta(info.get("codec", "")),
            "resolution": self._clean_meta(info.get("resolution", "")),
            "fps": self._clean_meta(info.get("fps", "")),
        }
        video_bitrate = self._clean_meta(info.get("video_bitrate", ""))
        if video_bitrate.lower().startswith("n/a"):
            video_bitrate = ""
        if not video_bitrate:
            total_bitrate = self._clean_meta(info.get("bitrate", ""))
            if total_bitrate.lower().startswith("n/a"):
                total_bitrate = ""
            video_bitrate = total_bitrate
        meta["video_bitrate"] = video_bitrate
        raw_audio = self._clean_meta(info.get("audio", ""))
        no_audio = raw_audio.lower() == "no audio"
        if raw_audio:
            if no_audio:
                meta["audio_codec"] = trs("No audio")
            else:
                meta["audio_codec"] = raw_audio.split(",", 1)[0].strip()
        if not no_audio:
            def _clean_audio(value: object) -> str:
                text = self._clean_meta(value)
                if text.lower().startswith("n/a"):
                    return ""
                return text
            meta["audio_bitrate"] = _clean_audio(info.get("audio_bitrate", ""))
            meta["audio_channels"] = (
                _clean_audio(info.get("audio_channel_layout", ""))
                or _clean_audio(info.get("audio_channels", ""))
            )
            meta["audio_sample_rate"] = _clean_audio(info.get("audio_sample_rate", ""))
        try:
            duration = float(info.get("__duration_seconds", 0.0) or 0.0)
        except (TypeError, ValueError):
            duration = 0.0
        if duration > 0:
            meta["duration"] = self._fmt_duration(duration)
        else:
            meta["duration"] = self._clean_meta(info.get("duration", ""))
        return meta

    def _on_easy_sync_timer(self) -> None:
        self._sync_easy_state(refresh_estimate=False)

    def _sync_easy_state(self, *, refresh_estimate: bool = True) -> None:
        if not hasattr(self, "easy_page"):
            return

        running = (
            is_process_running(self._process)
            or self._queue_active_item is not None
        )
        # Only poll while a conversion/queue is actually running; idle Easy
        # mode does not need a 250 ms timer eating CPU.
        timer = getattr(self, "_easy_sync_timer", None)
        if timer is not None:
            should_run = running and getattr(self, "_ui_mode", "normal") == "easy"
            if should_run and not timer.isActive():
                timer.start()
            elif not should_run and timer.isActive():
                timer.stop()

        rows = self._easy_file_rows()
        current_row = self.files_list_widget.currentRow()
        selected_rows = sorted({
            self.files_list_widget.row(it)
            for it in self.files_list_widget.selectedItems()
        })
        self.easy_page.set_files(rows, current_row, selected_rows=selected_rows)
        self.easy_page.set_file_thumbnails(self._file_thumbnails)
        self.easy_page.set_source_metadata(self._easy_source_metadata())

        # Keep the Easy output field in sync with the engine's output path.
        if not self.easy_page.output_path_edit.hasFocus():
            self.easy_page.set_output_path_text(self.output_path_line.text())
        self._update_easy_filename_pattern()

        latest_by_input: dict[str, _ConversionQueueItem] = {}
        for queue_item in self._queue_items:
            if queue_item.input_path:
                latest_by_input[queue_item.input_path] = queue_item

        current_paths: list[str] = []
        done_outputs: list[str] = []
        for info in self.files:
            path = str(info.get("path", "") or "")
            if path:
                current_paths.append(path)
            queue_item = latest_by_input.get(path)
            if queue_item is not None and queue_item.status == "Done" and queue_item.output_path:
                done_outputs.append(queue_item.output_path)

        self.easy_page.set_has_files(bool(self.files))
        self.easy_page.set_busy(running)

        percent = 0
        status_text = ""
        if running:
            percent = max(0, min(100, int(self.run_progress.value())))
            fmt = self.run_progress.format().strip()
            if fmt:
                status_text = fmt
            elif self._queue_active_item is not None:
                status_text = trs("Running: {var}").replace(
                    "{var}", self._queue_active_item.label, 1
                )
            else:
                status_text = trs("⏳ Running...")
        else:
            latest_items = [
                latest_by_input[path] for path in current_paths if path in latest_by_input
            ]
            if latest_items:
                if all(item.status == "Done" for item in latest_items):
                    percent = 100
                    status_text = trs("Done – {var} file(s)").replace(
                        "{var}", str(len(latest_items)), 1
                    )
                elif any(
                    item.status.startswith("Error") or item.status == "Invalid command"
                    for item in latest_items
                ):
                    status_text = trs("Some files failed")
                elif any(item.status == "Stopped" for item in latest_items):
                    status_text = trs("Stopped")
            if not status_text:
                if not self.files:
                    status_text = trs("Select files to start.")
                else:
                    status_text = trs("Choose a format and press Convert.")

        self.easy_page.set_progress(percent, status_text)
        if refresh_estimate:
            self._update_easy_estimate()
            self._update_easy_gpu_status()

        self._easy_last_output_dir = ""
        if done_outputs:
            out_dir = Path(done_outputs[-1]).parent
            if out_dir.exists():
                self._easy_last_output_dir = str(out_dir)
        self.easy_page.set_open_enabled(bool(self._easy_last_output_dir) and not running)

    def _on_easy_open_output(self) -> None:
        target = getattr(self, "_easy_last_output_dir", "")
        if target and Path(target).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    # ------------------------------------------------------------------ theming

    def _apply_accent_styles(self) -> None:
        super()._apply_accent_styles()
        if not hasattr(self, "easy_page"):
            return
        ah, _ar, _ag, _ab = get_accent()
        accent = QColor(ah)
        self.easy_page.apply_accent_style(
            accent.name(),
            accent.darker(120).name(),
            accent.lighter(115).name(),
        )
        self.easy_page.refresh_theme()
