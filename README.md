# FFBuilder

FFBuilder is a desktop application that brings the power of FFmpeg into a clear, easy-to-use interface.

In short: you do not have to type long command lines every time. You can work with presets, visual parameter controls, hardware-accelerated encoding, and a processing queue — or switch to the simplified **Easy mode** that looks and works like a regular media converter.

## Table Of Contents

- [Features](#features)
- [Easy Mode](#easy-mode)
- [Normal Mode](#normal-mode)
- [Hardware Acceleration](#hardware-acceleration)
- [Who Is This For?](#who-is-this-for)
- [Typical Workflow](#typical-workflow)
- [Quick Start (Developer Run)](#quick-start-developer-run)
- [Command Line Options](#command-line-options)
- [Building The App](#building-the-app)
- [Planned](#planned)

## Features

- **Easy mode** — a simple converter view with format tiles, a quality slider, estimated output size, and full video/audio/trim settings
- **Normal mode** — full control with templates (presets), command preview, visual editor, and queue
- **Presets** — categorized FFmpeg templates with description and command preview; create your own presets
- **Audio track replacement** (external audio or tracks from other videos)
- **Processing queue** — batch conversion with collision handling, automatic numbering (`_001`, `_002`, …), and optional auto-start after a running conversion
- **Hardware-aware video encoding** — automatically uses the best available GPU encoder (Apple VideoToolbox, NVIDIA NVENC, Intel QuickSync, AMD AMF), with CPU fallback
- **Audio analysis** — LUFS, LRA, True Peak measurements
- **Output tools** — resolution scaling, FPS, target bitrate, H.264/H.265 profiles, 8/10-bit pixel formats, keyframe interval, audio codec/bitrate/channels/sample rate, -18 LUFS loudness normalization, trimming, faststart
- **Easy mode / Normal mode toggle** — switches instantly, settings are shared
- **Languages** — English and Hungarian

## Easy Mode

Easy mode is designed to be foolproof while still giving access to the important parameters:

- Format tiles: MP4 (H.264), MP4 (H.265/HEVC), MOV (ProRes), MKV, WebM (VP9), MP3, M4A, WAV, FLAC
- File panel with drag & drop, compact file details, and quick info strip
- Video: codec, resolution (Original / 4K / 1080p / 720p / 480p / 360p), FPS, quality slider, target bitrate, encoding speed, profile, pixel format, keyframe interval, color depth
- Audio: codec, bitrate, channels, sample rate, -18 LUFS normalization, audio track selection
- Time / Trim: start, end, full length
- Output: file path, filename pattern, faststart
- Live estimated output size based on the selected settings
- GPU status indicator (e.g. "Apple VideoToolbox · hardware acceleration active")
- Format tiles and settings are remembered between sessions

Start directly in Easy mode:

```bash
python main.py --easy
```

## Normal Mode

- **Conversion tab** — file list, file metadata, preset selector, editable command preview, visual editor, output settings, and run button
- **Queue tab** — multiple conversion jobs; adding items while a conversion is running can automatically start the queue when the current conversion finishes (configurable in Settings)
- **Presets tab** — categorized presets; selecting one shows its description and FFmpeg command
- **Log tab** — conversion history
- **Settings** — output naming (template suffix / custom suffix / numbering), sounds, layout, automatic EBU analysis, FFmpeg console, queue auto-start, language, log retention

## Hardware Acceleration

At startup FFBuilder detects the machine's GPU once and picks the best available encoder:

| Platform | GPU | Encoder |
|---|---|---|
| macOS | Apple Silicon / Intel | VideoToolbox (`h264_videotoolbox`, `hevc_videotoolbox`) |
| Windows | NVIDIA | NVENC (`h264_nvenc`, `hevc_nvenc`, `av1_nvenc`) |
| Windows | Intel | QuickSync (`h264_qsv`, `hevc_qsv`, `av1_qsv`) |
| Windows | AMD | AMF (`h264_amf`, `hevc_amf`, `av1_amf`) |
| Any | no GPU | CPU (`libx264`, `libx265`, …) |

If hardware encoding is not available, FFBuilder falls back to CPU encoding automatically. On macOS the native `aac_at` audio encoder is used when available.

## Who Is This For?

- Anyone who converts media files regularly
- FFmpeg users who prefer a GUI workflow
- Users who reuse the same conversion settings often
- Anyone who wants a simple converter without giving up advanced options

## Typical Workflow

**Easy mode**

1. Load files (drag & drop or click to browse)
2. Pick a format tile
3. Adjust resolution, quality, FPS, audio and other options as needed
4. Check the estimated output size and press **Convert**

**Normal mode**

1. Load files
2. Choose a preset (for example web, archive, audio export)
3. Set output path and format
4. (Optional) Fine-tune options in the visual editor or edit the command directly
5. Run the conversion or add files to the queue

## Quick Start (Developer Run)

FFBuilder needs **FFmpeg** and **FFprobe** (available in `PATH`, or via Homebrew / the app's built-in FFmpeg installer).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Requirements: Python 3.10+ and PySide6 (see `requirements.txt`).

## Command Line Options

| Option | Description |
|---|---|
| `--easy` | Start in Easy mode |
| `--log-level LEVEL` | Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR` (default: `WARNING`) |
| `--fake-version VER` | Pretend the app is this version for the update check |

## Building The App

### macOS

```bash
cd FFBuilder
RELEASE_AUTOMATION=off VERSION=1.5.11 bash installers/build_macos.sh
```

The result is `dist/FFBuilder.app` and `dist/FFBuilder-1.5.11-macos.dmg`.

### Windows

Requirements: Python 3.10+ and [Inno Setup 6](https://jrsoftware.org/isdl.php). The build script tries to install Inno Setup automatically via `winget` / `choco` if `ISCC.exe` is not found, otherwise it prints the download link.

From `cmd.exe` (or by double-clicking `build_windows.bat`):

```bat
cd FFBuilder
installers\build_windows.bat
```

The script reads the version from `app/shared/version.py` (or the `VERSION` environment variable), installs the Python dependencies and PyInstaller, builds the application with its icon and version info, then compiles the Inno Setup installer:

- `dist\FFBuilder\FFBuilder.exe` — application folder
- `dist\FFBuilder-1.5.11-windows-setup.exe` — installer

You can also run the **Build Windows Installer (manual)** GitHub Actions workflow to build the installer in CI and download it as an artifact. Release tags (`v*`) build both the macOS DMG and the Windows installer and attach them to the GitHub Release.

## Planned

- Installers for Windows and Linux
- More presets
- Additional batch operations
