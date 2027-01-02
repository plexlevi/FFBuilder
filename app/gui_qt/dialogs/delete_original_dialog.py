#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Confirmation dialog shown after successful conversions (delete original)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.gui_qt.dialogs._modal_backdrop import exec_with_backdrop
from app.shared.i18n import trs


class DeleteOriginalDialog(QDialog):
    """Ask whether the source file should be deleted after conversion.

    ``choice`` is one of ``"yes"``, ``"no"``, ``"yes_all"``, ``"no_all"``.
    """

    def __init__(
        self,
        input_path: str,
        output_path: str = "",
        *,
        label: str = "",
        remaining_count: int = 0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(trs("Delete original file?"))
        self.setProperty("_closeButtonSide", "left")
        self.setMinimumWidth(520)
        self._choice = ""
        self._remaining_count = max(0, int(remaining_count or 0))
        self._build_ui(input_path, output_path, label)
        self.resize(560, self.sizeHint().height())

    @property
    def choice(self) -> str:
        return self._choice or "no"

    def exec(self) -> int:
        return exec_with_backdrop(self)

    def reject(self) -> None:
        if not self._choice:
            self._choice = "no"
        super().reject()

    def _set_choice(self, value: str) -> None:
        self._choice = value
        self.accept()

    def _build_ui(self, input_path: str, output_path: str, label: str) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 42, 20, 16)
        outer.setSpacing(10)

        title = QLabel(trs("Delete original file?"), self)
        title.setStyleSheet("font-size: 16pt; font-weight: 600;")
        outer.addWidget(title)

        question = QLabel(
            trs("Are you sure you want to delete the original file after conversion?"),
            self,
        )
        question.setWordWrap(True)
        question.setStyleSheet("font-size: 11pt;")
        outer.addWidget(question)

        sep = QFrame(self)
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: rgba(128,128,128,0.35);")
        outer.addWidget(sep)

        name = str(label or Path(input_path).name)
        file_label = QLabel(name, self)
        file_label.setStyleSheet("font-size: 12pt; font-weight: 600;")
        file_label.setWordWrap(True)
        outer.addWidget(file_label)

        path_label = QLabel(str(input_path), self)
        path_label.setWordWrap(True)
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        path_label.setStyleSheet("font-size: 10pt; opacity: 0.8;")
        outer.addWidget(path_label)

        if output_path:
            kept_title = QLabel(trs("Converted output:"), self)
            kept_title.setStyleSheet("font-size: 10pt; opacity: 0.8; margin-top: 4px;")
            outer.addWidget(kept_title)
            output_label = QLabel(str(output_path), self)
            output_label.setWordWrap(True)
            output_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            output_label.setStyleSheet("font-size: 10pt; opacity: 0.8;")
            outer.addWidget(output_label)

        if self._remaining_count > 0:
            remaining = QLabel(
                trs("More completed conversions are waiting: {var}").replace(
                    "{var}", str(self._remaining_count), 1
                ),
                self,
            )
            remaining.setWordWrap(True)
            remaining.setStyleSheet("font-size: 10pt; opacity: 0.8; margin-top: 4px;")
            outer.addWidget(remaining)

        outer.addSpacing(4)

        yes_button = QPushButton(trs("Yes"), self)
        yes_button.setObjectName("deleteOriginalYesButton")
        yes_button.setAutoDefault(False)
        yes_button.clicked.connect(lambda _checked=False: self._set_choice("yes"))
        no_button = QPushButton(trs("No"), self)
        no_button.setObjectName("deleteOriginalNoButton")
        no_button.setDefault(True)
        no_button.clicked.connect(lambda _checked=False: self._set_choice("no"))

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(yes_button)
        row.addWidget(no_button)
        outer.addLayout(row)

        if self._remaining_count > 0:
            yes_all_button = QPushButton(trs("Yes to all"), self)
            yes_all_button.setObjectName("deleteOriginalYesAllButton")
            yes_all_button.setAutoDefault(False)
            yes_all_button.clicked.connect(
                lambda _checked=False: self._set_choice("yes_all")
            )
            no_all_button = QPushButton(trs("No to all"), self)
            no_all_button.setObjectName("deleteOriginalNoAllButton")
            no_all_button.setAutoDefault(False)
            no_all_button.clicked.connect(
                lambda _checked=False: self._set_choice("no_all")
            )
            all_row = QHBoxLayout()
            all_row.setContentsMargins(0, 0, 0, 0)
            all_row.setSpacing(8)
            all_row.addWidget(yes_all_button)
            all_row.addWidget(no_all_button)
            outer.addLayout(all_row)
