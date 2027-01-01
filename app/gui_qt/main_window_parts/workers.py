"""Background worker classes used by the main window."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal

_log = logging.getLogger(__name__)

from app.services.media.file_info_service import extract_info
from app.services.media.hardware_detector import HardwareDetector
from app.services.update.checker import fetch_latest_release, is_newer_version


class _LoudnessWorkerSignals(QObject):
    finished = Signal(str, dict)
    progress = Signal(str, float)


class _MetadataWorkerSignals(QObject):
    finished = Signal(str, dict)


class _MetadataWorker(QRunnable):
    def __init__(self, file_path: str, ffprobe_bin: str, ffmpeg_bin: str) -> None:
        super().__init__()
        self._file_path = file_path
        self._ffprobe_bin = ffprobe_bin
        self._ffmpeg_bin = ffmpeg_bin
        self.signals = _MetadataWorkerSignals()

    def run(self) -> None:
        try:
            info = extract_info(self._file_path, self._ffprobe_bin, ffmpeg=self._ffmpeg_bin, include_loudness=False)
        except Exception as exc:
            info = {
                "path": self._file_path,
                "filename": Path(self._file_path).name,
                "error": str(exc),
            }
        self.signals.finished.emit(self._file_path, info)


class _ThumbnailWorkerSignals(QObject):
    finished = Signal(str, bytes)


class _ThumbnailWorker(QRunnable):
    """Extract one small PNG thumbnail frame from a video via ffmpeg."""

    def __init__(self, file_path: str, ffmpeg_bin: str, seek_seconds: float = 0.0) -> None:
        super().__init__()
        self._file_path = file_path
        self._ffmpeg_bin = ffmpeg_bin
        self._seek_seconds = max(0.0, float(seek_seconds or 0.0))
        self.signals = _ThumbnailWorkerSignals()

    def run(self) -> None:
        data = b""
        try:
            if self._ffmpeg_bin:
                cmd = [self._ffmpeg_bin, "-hide_banner", "-loglevel", "error"]
                if self._seek_seconds > 0:
                    cmd += ["-ss", f"{self._seek_seconds:.3f}"]
                cmd += [
                    "-i", self._file_path,
                    "-frames:v", "1",
                    "-vf", "scale=236:-2",
                    "-f", "image2pipe",
                    "-vcodec", "png",
                    "-",
                ]
                result = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                    check=False,
                )
                if result.returncode == 0 and result.stdout:
                    data = bytes(result.stdout)
        except Exception:
            data = b""
        self.signals.finished.emit(self._file_path, data)


class _HardwareStatusWorkerSignals(QObject):
    finished = Signal(str, object)


class _HardwareStatusWorker(QRunnable):
    def __init__(self, ffmpeg_bin: str | None) -> None:
        super().__init__()
        self._ffmpeg_bin = ffmpeg_bin
        self.signals = _HardwareStatusWorkerSignals()

    def run(self) -> None:
        try:
            from app.services.media.hardware_detector import _get_available_encoders

            profile = HardwareDetector(ffmpeg_path=self._ffmpeg_bin).detect(probe_encoders=False)
            gpu_names = ", ".join(gpu.name for gpu in profile.gpus) or "Unknown GPU"
            rec = profile.recommended
            if rec.hwaccel:
                text = f"{gpu_names} -> {rec.label}"
            else:
                text = f"{gpu_names} -> CPU encoding"
            # Probe the encoder list separately: if probing fails we still keep
            # the heuristic recommendation instead of wrongly falling back to CPU.
            encoders = (
                sorted(_get_available_encoders(profile.ffmpeg_path or ""))
                if profile.ffmpeg_path
                else []
            )
            self.signals.finished.emit(
                text, {"profile": profile, "encoders": encoders}
            )
        except Exception:
            self.signals.finished.emit(
                "Hardware detection unavailable", {"profile": None, "encoders": []}
            )




class _ContentAspectWorkerSignals(QObject):
    progress = Signal(int, int, str)
    finished = Signal(object)


class _ContentAspectWorker(QRunnable):
    """Analyse videos for visible content aspect ratio in the background."""

    def __init__(
        self,
        paths: list[str],
        ffmpeg_bin: str | None,
        ffprobe_bin: str | None,
    ) -> None:
        super().__init__()
        self._paths = list(paths)
        self._ffmpeg_bin = ffmpeg_bin or ""
        self._ffprobe_bin = ffprobe_bin or ""
        self.signals = _ContentAspectWorkerSignals()

    def run(self) -> None:
        from app.services.media.content_aspect import detect_content_aspect

        results: list[dict] = []
        total = len(self._paths)
        for index, path in enumerate(self._paths, start=1):
            try:
                self.signals.progress.emit(index, total, Path(path).name)
            except Exception:
                pass
            try:
                result = detect_content_aspect(
                    path,
                    ffmpeg_bin=self._ffmpeg_bin,
                    ffprobe_bin=self._ffprobe_bin,
                )
                results.append({"ok": True, "path": path, "result": result})
            except Exception as exc:
                results.append({"ok": False, "path": path, "error": str(exc)})
        self.signals.finished.emit(results)


class _LoudnessWorker(QRunnable):
    def __init__(self, file_path: str, base_info: dict, ffmpeg_bin: str, ffprobe_bin: str) -> None:
        super().__init__()
        self._file_path = file_path
        self._base_info = dict(base_info)
        self._ffmpeg_bin = ffmpeg_bin
        self._ffprobe_bin = ffprobe_bin
        self.signals = _LoudnessWorkerSignals()

    def run(self) -> None:
        from app.gui_qt.dialogs.audio_analysis_dialog import (
            _AudioAnalysisWorker, _PENDING_PATHS, build_file_info_patch,
            store_cached_results,
        )
        inner = _AudioAnalysisWorker(
            self._file_path,
            self._ffmpeg_bin,
            self._ffprobe_bin,
            prefetched_streams=self._base_info.get("__audio_streams_raw"),
            prefetched_duration=float(self._base_info.get("__duration_seconds", 0.0) or 0.0),
        )
        # Progress forwarding to the main-window progress bar.
        inner.signals.progress.connect(
            lambda pct: self.signals.progress.emit(self._file_path, pct / 100.0)
        )
        try:
            results = inner._analyze()
        except Exception:
            _PENDING_PATHS.discard(self._file_path)
            self.signals.finished.emit(self._file_path, dict(self._base_info))
            return
        if not results:
            _PENDING_PATHS.discard(self._file_path)
            self.signals.finished.emit(self._file_path, dict(self._base_info))
            return
        store_cached_results(self._file_path, results)
        _PENDING_PATHS.discard(self._file_path)
        enriched = dict(self._base_info)
        enriched.update(build_file_info_patch(results[0]))
        self.signals.finished.emit(self._file_path, enriched)


class _UpdateDownloadWorkerSignals(QObject):
    progress = Signal(int, int)
    finished = Signal(dict)


class _UpdateDownloadWorker(QRunnable):
    """Download the platform-specific installer asset with progress."""

    def __init__(
        self,
        url: str,
        file_name: str,
        destination_dir: str,
        *,
        use_windows_setup: bool = False,
    ) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self._url = url
        self._file_name = file_name
        self._destination_dir = destination_dir
        self._use_windows_setup = use_windows_setup
        self._cancelled = False
        self.signals = _UpdateDownloadWorkerSignals()

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        from app.services.update import installer

        try:
            kwargs = {
                "destination_dir": Path(self._destination_dir),
                "progress_callback": lambda received, total: self.signals.progress.emit(
                    int(received), int(total)
                ),
                "cancel_check": lambda: self._cancelled,
            }
            if self._use_windows_setup:
                path = installer.download_windows_setup(
                    self._url, self._file_name, **kwargs
                )
            else:
                path = installer.download_release_dmg(
                    self._url, self._file_name, **kwargs
                )
            self.signals.finished.emit({"ok": True, "path": str(path)})
        except installer.UpdateCancelled:
            self.signals.finished.emit({"ok": False, "cancelled": True})
        except Exception as exc:
            self.signals.finished.emit({"ok": False, "error": str(exc)})


class _UpdateCheckWorkerSignals(QObject):
    finished = Signal(dict)


class _UpdateCheckWorker(QRunnable):
    def __init__(self, repo: str, current_version: str) -> None:
        super().__init__()
        self.setAutoDelete(False)  # Prevent Qt from deleting the C++ object before Python GC
        self._repo = repo
        self._current_version = current_version
        self.signals = _UpdateCheckWorkerSignals()

    def run(self) -> None:
        _log.debug("[UpdateCheck] Worker started – repo=%s current=%s", self._repo, self._current_version)
        try:
            payload = fetch_latest_release(self._repo, timeout_sec=10.0)
            _log.debug("[UpdateCheck] fetch_latest_release returned: ok=%s error=%s latest=%s",
                       payload.get("ok"), payload.get("error"), payload.get("latest_version"))
            if not payload.get("ok"):
                self.signals.finished.emit(payload)
                return

            latest_version = str(payload.get("latest_version", ""))
            payload["current_version"] = self._current_version
            payload["update_available"] = is_newer_version(self._current_version, latest_version)
            _log.debug("[UpdateCheck] update_available=%s (current=%s latest=%s)",
                       payload["update_available"], self._current_version, latest_version)
            self.signals.finished.emit(payload)
        except Exception as exc:
            _log.exception("[UpdateCheck] Unhandled exception in worker – signal will still fire")
            self.signals.finished.emit({"ok": False, "error": f"Unhandled exception: {exc}"})
