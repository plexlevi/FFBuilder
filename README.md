# FFBuilder — FFmpeg GUI with Queue & Multiple File Conversion

FFBuilder is a desktop **FFmpeg GUI** for Windows and macOS. It lets you convert **multiple files** at once through a built-in **FFmpeg queue**, using presets and a clean interface — without typing long FFmpeg command lines.

In short: FFBuilder is an easy-to-use FFmpeg frontend with a batch conversion queue, a simplified Easy mode that looks like a regular media converter, and a full Normal mode with presets, visual parameter controls, editable FFmpeg command preview, and hardware-accelerated encoding.

## Table Of Contents

- [FFmpeg GUI](#ffmpeg-gui)
- [FFmpeg Queue and Multiple Files](#ffmpeg-queue-and-multiple-files)
- [Features](#features)
- [Easy Mode](#easy-mode)
- [Normal Mode](#normal-mode)
- [Hardware Acceleration](#hardware-acceleration)
- [Who Is This For?](#who-is-this-for)
- [Typical Workflow](#typical-workflow)
- [Frequently Asked Questions](#frequently-asked-questions)
- [Quick Start (Developer Run)](#quick-start-developer-run)
- [Command Line Options](#command-line-options)
- [Building The App](#building-the-app)
- [Planned](#planned)

## FFmpeg GUI

FFBuilder is an **FFmpeg GUI** that brings the most useful FFmpeg features into one desktop window:

- Convert video and audio with ready-made presets (MP4, MKV, MOV, WebM, MP3, M4A, WAV, FLAC, and more)
- Use the **Easy mode** for a simple converter experience with format tiles, quality slider, target bitrate and estimated output size
- Use the **Normal mode** when you need full control: presets with FFmpeg command preview, visual editor, editable commands, file metadata and conversion logs
- Automatic hardware acceleration (Apple VideoToolbox, NVIDIA NVENC, Intel QuickSync, AMD AMF) with CPU fallback
- Runs on Windows and macOS, with English and Hungarian interface

## FFmpeg Queue and Multiple Files

FFBuilder's **FFmpeg queue** is built for processing **multiple files**:

- Add as many files as you want, choose a preset, then start the **FFmpeg queue** to convert them one after another
- **Convert multiple files at once** with the same settings — no need to run FFmpeg separately for every file
- The queue handles output file collisions with overwrite, skip, or automatic numbered filenames (`_001`, `_002`, …)
- Optional **auto-start**: when a conversion is already running and you add more files to the queue, the queue can start automatically when the current conversion finishes
- In Easy mode, pressing **Convert** processes every loaded file with the selected format and options

## Features

- **FFmpeg GUI** — a desktop frontend for FFmpeg with a clear, easy-to-use interface
- **FFmpeg queue** — batch conversion of multiple files with collision handling, automatic numbering (`_001`, `_002`, …), and optional auto-start after a running conversion
- **FFmpeg multiple files** — load a set of files, apply one preset or Easy mode configuration to all of them, and convert them in one queue
- **Easy mode** — a simple converter view with format tiles, quality slider, linked target bitrate, estimated output size, and video/audio/trim settings
- **Normal mode** — full control with templates (presets), editable command preview, visual editor, and queue
- **Presets** — categorized FFmpeg templates with description and FFmpeg command preview; create your own presets
- **Audio track replacement** (external audio or tracks from other videos)
- **Hardware-aware video encoding** — automatically uses the best available GPU encoder with CPU fallback
- **Audio analysis** — LUFS, LRA, True Peak measurements
- **Output tools** — resolution scaling, FPS, quality slider, target bitrate, H.264/H.265 profiles, audio codec/bitrate/channels/sample rate, -18 LUFS loudness normalization, trimming, faststart
- **Easy mode / Normal mode toggle** — switches instantly, settings are shared
- **Languages** — English and Hungarian

## Easy Mode

Easy mode is designed to be foolproof while still giving access to the important parameters:

- Format tiles: MP4 (H.264), MP4 (H.265/HEVC), MOV (ProRes), MKV, WebM (VP9), MP3, M4A, WAV, FLAC
- File panel with drag & drop, compact file details, and quick info strip
- Video: codec, resolution (Original / 4K / 1080p / 720p / 480p / 360p), FPS, quality slider, target bitrate (linked with the quality slider), encoding speed, profile
- Audio: codec, bitrate, channels, sample rate, -18 LUFS normalization, audio track selection
- Time / Trim: start, end, full length
- Output: file path, filename pattern, faststart
- Live estimated output size based on the selected settings
- GPU status indicator (e.g. "Apple VideoToolbox · hardware acceleration active")
- Audio-only formats automatically collapse and disable the Video section
- Irrelevant controls are visually disabled (e.g. bitrate for PCM/FLAC, audio settings when "No audio" is selected)
- Format tiles and settings are remembered between sessions

Start directly in Easy mode:

```bash
python main.py --easy
```

## Normal Mode

- **Conversion tab** — file list, file metadata, preset selector, editable command preview, visual editor, output settings, and run button
- **Queue tab** — multiple conversion jobs (**FFmpeg queue**); adding items while a conversion is running can automatically start the queue when the current conversion finishes (configurable in Settings)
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

- Anyone looking for an **FFmpeg GUI** instead of the command line
- Users who want to convert **multiple files** with FFmpeg using a **queue**
- FFmpeg users who prefer a GUI workflow with editable commands
- Users who reuse the same conversion settings often

## Typical Workflow

**Easy mode**

1. Load files (drag & drop or click to browse)
2. Pick a format tile
3. Adjust resolution, quality, FPS, audio and other options as needed
4. Check the estimated output size and press **Convert** to process all loaded files

**Normal mode**

1. Load files
2. Choose a preset (for example web, archive, audio export)
3. Set output path and format
4. (Optional) Fine-tune options in the visual editor or edit the command directly
5. Run the conversion or add multiple files to the **FFmpeg queue**

## Frequently Asked Questions

### Is FFBuilder an FFmpeg GUI?

Yes. FFBuilder is a desktop **FFmpeg GUI** for Windows and macOS. It wraps FFmpeg in a graphical interface with presets, a visual parameter editor, an editable command preview, and a conversion queue.

### How do I convert multiple files with FFmpeg?

With FFBuilder you don't need to write a shell loop. Load all the files you want, choose a preset or Easy mode settings, add them to the queue, and start the queue. FFBuilder runs FFmpeg on each file one after another and handles output names and collisions for you.

### Does FFBuilder have an FFmpeg queue?

Yes. FFBuilder has a built-in **FFmpeg queue** where you can collect multiple conversion jobs, reorder them, edit their output paths, and run them in batch. You can also enable automatic queue start after an already running conversion finishes.

### Can FFmpeg convert multiple files at once?

FFmpeg itself is a command-line tool; FFBuilder provides a batch conversion queue so you can convert **multiple files** with one click instead of running FFmpeg manually for each file.

### Does FFBuilder work on Windows and macOS?

Yes. FFBuilder is developed primarily for macOS (Apple Silicon) and Windows (including installers and an automatic FFmpeg installer). It uses PySide6 for the interface.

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

- Linux installer
- More presets
- Additional batch operations
