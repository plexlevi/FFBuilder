"""Mixin classes used to split MainWindow by feature area."""

from .easy_mode import EasyModeMixin
from .file_metadata import FileMetadataMixin
from .log_tab import LogTabMixin
from .menu import MenuBarMixin
from .queue import QueueFlowMixin
from .run_flow import RunFlowMixin
from .shell import ShellMixin
from .templates import TemplateCategoryMixin
from .ui_wiring import UiWiringMixin

__all__ = [
    "EasyModeMixin",
    "FileMetadataMixin",
    "LogTabMixin",
    "MenuBarMixin",
    "QueueFlowMixin",
    "RunFlowMixin",
    "ShellMixin",
    "TemplateCategoryMixin",
    "UiWiringMixin",
]
