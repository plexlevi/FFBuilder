# FFBuilder — FFmpeg GUI with Queue & Multiple File Conversion

FFBuilder is a desktop **FFmpeg GUI** for Windows and macOS. It lets you convert **multiple files** at once through a built-in **FFmpeg queue**, using presets and a clean interface — without typing long FFmpeg command lines.

In short: FFBuilder is an easy-to-use FFmpeg frontend with a batch conversion queue, a simplified Easy mode that looks like a regular media converter, and a full Normal mode with presets, visual parameter controls, editable FFmpeg command preview, and hardware-accelerated encoding.

## Table Of Contents

- [Screenshots](#screenshots)
- [Installation](#installation)
  - [Windows — step by step](#windows--step-by-step)
  - [macOS — step by step](#macos--step-by-step)
  - [Developer run (from source)](#developer-run-from-source)
- [FFmpeg GUI](#ffmpeg-gui)
- [FFmpeg Queue and Multiple Files](#ffmpeg-queue-and-multiple-files)
- [Features](#features)
- [Easy Mode](#easy-mode)
- [Normal Mode](#normal-mode)
- [Hardware Acceleration](#hardware-acceleration)
- [Who Is This For?](#who-is-this-for)
- [Typical Workflow](#typical-workflow)
- [Frequently Asked Questions](#frequently-asked-questions)
- [Command Line Options](#command-line-options)
- [Building The App](#building-the-app)
- [Planned](#planned)

## Screenshots

**Easy mode — simple converter view with format tiles, quality slider, linked target bitrate and estimated output size**

![FFBuilder Easy mode](docs/screenshots/easy-mode.png)

**Easy mode — audio-only format (Video section collapses and becomes inactive)**

![FFBuilder Easy mode audio only](docs/screenshots/easy-mode-audio.png)

**Normal mode — Conversion tab with file metadata, preset selector and editable FFmpeg command preview**

![FFBuilder Normal mode conversion](docs/screenshots/normal-mode.png)

**Presets tab — categorized FFmpeg presets with description and command preview**

![FFBuilder Presets tab](docs/screenshots/presets-tab.png)

**Queue tab — batch conversion of multiple files with the FFmpeg queue**

![FFBuilder Queue tab](docs/screenshots/queue-tab.png)

## Installation

FFBuilder is distributed as a ready-to-use installer on the [GitHub Releases](https://github.com/plexlevi/FFBuilder/releases) page. FFmpeg does **not** need to be installed manually: on first start FFBuilder detects that FFmpeg is missing and automatically installs it for you.

### Windows — step by step

1. Open the [latest release](https://github.com/plexlevi/FFBuilder/releases/latest) and download **`FFBuilder-<version>-windows-setup.exe`**.
2. Run the downloaded `.exe`. If Windows SmartScreen shows a warning (the installer is not code-signed yet), click **More info** → **Run anyway**.
3. Follow the installer wizard: choose the destination folder (default: `C:\Program Files\FFBuilder`), optionally enable the desktop icon, then click **Install**.
4. At the end of the wizard, click **Finish** (with “Launch FFBuilder” enabled FFBuilder starts immediately).
5. **FFmpeg installation on first start:** if FFmpeg/FFprobe is not found, FFBuilder opens the **FFmpeg installer** dialog and starts the installation automatically — no Start button needed.
   - It first tries the system package manager (`winget install Gyan.FFmpeg`, then Chocolatey / Scoop).
   - If that is not available, it downloads and extracts the FFmpeg binaries to:
     `C:\Users\<username>\Documents\FFBuilder\binaries\windows\ffmpeg.exe` and `ffprobe.exe`.
   - When the installation finishes, click **OK** in the success message; the installer dialog closes automatically and FFBuilder is ready to use.
6. Updates: when a new version is available, click **Download** in the update dialog. FFBuilder downloads the new setup EXE with a progress bar, launches it, and closes itself so the installer can update the files.

**Uninstall:** open *Settings → Apps → Installed apps* (or Start menu → *Uninstall FFBuilder*), select FFBuilder and click Uninstall.

**Notes:**
- Windows 11 on ARM is supported (the x64 build runs with Windows' built-in x64 emulation; the installer accepts both x64 and ARM64 Windows 11).
- If you prefer, you can install FFmpeg yourself with `winget install Gyan.FFmpeg`; FFBuilder will find it automatically.

### macOS — step by step

1. Open the [latest release](https://github.com/plexlevi/FFBuilder/releases/latest) and download **`FFBuilder-<version>-macos.dmg`** (Apple Silicon / arm64 build).
2. Double-click the `.dmg` to open it.
3. Drag **FFBuilder.app** onto the **Applications** folder shortcut in the DMG window.
4. Eject the DMG, then open **FFBuilder** from *Applications*.
5. If macOS Gatekeeper blocks the first launch:
   - Open *System Settings → Privacy & Security*, scroll down and click **Open Anyway** for FFBuilder, or
   - Right-click FFBuilder.app in Finder and choose **Open**, or
   - Run in Terminal once:
     ```bash
     xattr -dr com.apple.quarantine /Applications/FFBuilder.app
     ```
6. **FFmpeg installation on first start:** if FFmpeg/FFprobe is not found, the **FFmpeg installer** dialog opens and starts automatically.
   - It first tries Homebrew (`brew install ffmpeg`) if available, then downloads the FFmpeg/FFprobe binaries to:
     `~/Documents/FFBuilder/binaries/macos/`
   - When it finishes, click **OK**; the installer dialog closes automatically.
   - If you prefer, install FFmpeg manually with `brew install ffmpeg` — FFBuilder finds it in Homebrew's paths automatically.
7. Updates: in the update dialog click **Download**. FFBuilder downloads the DMG with a progress bar, copies the new app to `/Applications` and relaunches automatically.

### Developer run (from source)

FFBuilder needs **FFmpeg** and **FFprobe** (available in `PATH`, or via Homebrew / the app's built-in FFmpeg installer).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

- macOS: `brew install ffmpeg` (optional, FFBuilder can also download it).
- Windows: `winget install Gyan.FFmpeg` (optional, FFBuilder can also install/download it).

Requirements: Python 3.10+ and PySide6 (see `requirements.txt`).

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
RELEASE_AUTOMATION=off VERSION=1.5.12 bash installers/build_macos.sh
```

The result is `dist/FFBuilder.app` and `dist/FFBuilder-1.5.12-macos.dmg`.

### Windows

Requirements: Python 3.10+ and [Inno Setup 6](https://jrsoftware.org/isdl.php). The build script tries to install Inno Setup automatically via `winget` / `choco` if `ISCC.exe` is not found, otherwise it prints the download link.

From `cmd.exe` (or by double-clicking `build_windows.bat`):

```bat
cd FFBuilder
installers\build_windows.bat
```

The script reads the version from `app/shared/version.py` (or the `VERSION` environment variable), installs the Python dependencies and PyInstaller, builds the application with its icon and version info, then compiles the Inno Setup installer:

- `dist\FFBuilder\FFBuilder.exe` — application folder
- `dist\FFBuilder-1.5.12-windows-setup.exe` — installer

You can also run the **Build Windows Installer (manual)** GitHub Actions workflow to build the installer in CI and download it as an artifact. Release tags (`v*`) build both the macOS DMG and the Windows installer and attach them to the GitHub Release.

## Planned

- Linux installer
- More presets
- Additional batch operations
