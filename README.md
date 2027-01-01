# FFBuilder

**A fast, friendly FFmpeg GUI for Windows & macOS — simple enough for everyday conversions, powerful enough for professional post-production.**

Convert video, audio and images with ready-made presets, drag & drop a whole batch into the queue, or fine-tune the exact FFmpeg command yourself. FFBuilder is not a black box: the command preview is always visible and editable.

<p align="center">
  <a href="https://github.com/plexlevi/FFBuilder/releases/download/v1.8.12/FFBuilder-1.8.12-windows-setup.exe">
    <img src="docs/badges/download-windows.png" width="220" height="28" alt="Download for Windows">
  </a>
  <br><br>
  <a href="https://github.com/plexlevi/FFBuilder/releases/download/v1.8.12/FFBuilder-1.8.12-macos.dmg">
    <img src="docs/badges/download-macos.png" width="220" height="28" alt="Download for macOS (Apple Silicon)">
  </a>
  <br><br>
  <a href="https://github.com/plexlevi/FFBuilder/releases">
    <img src="docs/badges/all-releases.png" width="220" height="28" alt="All releases">
  </a>
</p>

![FFBuilder — Easy mode](docs/screenshots/easy-mode.png)

## Why FFBuilder?

- **Easy mode first** — start up and convert in a few clicks: pick a format tile, adjust quality/resolution/audio, press **Convert**.
- **One preset selector in both modes** — every built-in and user preset is available in Easy and Normal mode, organized by category.
- **Professional presets included** — ProRes, DNxHR, HDR10, XDCAM HD422, EBU R128 / ATSC loudness, DAW stems, proxies, subtitles and timecode burn-in.
- **Real FFmpeg queue** — add multiple files, reorder, edit commands, handle existing outputs, stop/restart, and keep the queue across restarts.
- **GPU acceleration** — uses VideoToolbox, NVENC, QuickTime/QuickSync or AMF when available, with automatic CPU fallback.
- **Image conversion** — JPG, PNG, GIF, BMP and TIFF, with Easy-mode format switching, JPG quality and 10–400% aspect-preserving scaling.
- **Not a black box** — edit the command preview directly or generate commands with the Visual editor.
- **English & Magyar UI** — switch language instantly from the menu.

## Quick start

1. **Download** the installer for your platform (buttons above).
2. **Load files** — drag & drop videos, audio or images onto the window, or use **Choose files** / **Open**.
3. **Pick a format tile or a preset** — or stay in Normal mode and edit the FFmpeg command yourself.
4. **Convert / Run** — the output is written next to the source file using the current naming settings.

## Two modes, one app

### Easy
Built for speed: format tiles for MP4, MOV, MKV, WebM, MP3, WAV, FLAC and **Image**, plus a full preset selector. The inspector shows the selected file's metadata next to each option and estimates the output size live.

### Normal
The full editor: file list with thumbnails and detailed metadata, editable command preview, Visual editor, output format, queue, preset manager and conversion log.

![FFBuilder — Normal mode](docs/screenshots/normal-mode.png)

### Queue
Drop in a batch, reorder jobs by drag & drop, edit a single command, change output folders, and let FFBuilder process everything one after another.

![FFBuilder — Queue](docs/screenshots/queue-tab.png)

## Built-in presets

| Category | What's inside |
|---|---|
| **Basic Video** | Web 1080p/720p H.264, vertical/square social crops, blurred-background 9:16, remux copy, high quality H.264, 4K HEVC 10-bit, GIF |
| **Basic Audio** | MP3 192/320, M4A AAC 256, WAV 48k/24, Opus, FLAC |
| **Professional** | ProRes 422 HQ / LT proxy / 4444 alpha, DNxHR HQX / LB proxy, HEVC 10-bit master, HDR10 HEVC, HDR/DV → SDR tone map, H.264 4K, XDCAM HD422 MXF |
| **Video sound** | Loudness normalization (-14 / -16 / -18 LUFS), EBU R128 -23 LUFS, ATSC A/85 -24 LKFS, dialogue mono WAV, mute, AC3 5.1 |
| **DAW** | WAV 48k/24 stereo/mono/32-bit float, all streams to WAVs, 5.1 → stereo ITU stem, video copy + PCM MOV, ProRes guide, FLAC 48k/24 |
| **Subtitles** | Burn sidecar .srt/.ass, embed as mov_text, extract first subtitle to SRT |
| **Timecode** | Burn running HH:MM:SS:FF timecode — top left, top center or top right |
| **Review Proxy** | H.264 720p / 540p review copies, ProRes 422 Proxy 720p |
| **Images** | JPG, PNG, GIF, BMP, TIFF conversions |
| **!Levi** | Personal favourites: Extract all audio to mono WAVs, Fix corrupt H264, ProTools |

All video-encoding presets use the `{codec}` placeholder so they automatically pick the detected GPU encoder (VideoToolbox / NVENC / QuickTime / AMF) with CPU fallback.

See the [Presets wiki page](docs/wiki/Presets.md) for the full list and details.

## Installation

### Windows
1. Download **`FFBuilder-<version>-windows-setup.exe`** from the latest release.
2. Run the installer. If SmartScreen warns, choose **More info → Run anyway** (the build is not code-signed).
3. On first launch, if FFmpeg is missing, FFBuilder opens its **FFmpeg installer** automatically.

### macOS
1. Download **`FFBuilder-<version>-macos.dmg`** (Apple Silicon / arm64).
2. Open the DMG and drag **FFBuilder.app** into **Applications**.
3. If Gatekeeper blocks the first launch, use **System Settings → Privacy & Security → Open Anyway**, or run:
   ```bash
   xattr -dr com.apple.quarantine /Applications/FFBuilder.app
   ```

> FFBuilder works best with a **full FFmpeg build** (native arm64/amd64 on macOS, full GPL on Windows) so subtitles, HDR tone-mapping, timecode drawtext and GPU encoders are available. The installer downloads a full build automatically; an existing system FFmpeg can be checked/replaced from **Tools → FFmpeg build information...** and **Tools → Install full FFmpeg build...**.

## Documentation

The complete manual lives in the **[Wiki](docs/wiki/Home.md)**:

- [Installation & Updates](docs/wiki/Installation-and-Updates.md)
- [Easy Mode](docs/wiki/Easy-Mode.md)
- [Normal Mode](docs/wiki/Normal-Mode.md)
- [Queue](docs/wiki/Queue.md)
- [Presets](docs/wiki/Presets.md)
- [Images](docs/wiki/Images.md)
- [Overlays: Timecode, Subtitles, Watermark](docs/wiki/Overlays.md)
- [Audio Tools](docs/wiki/Audio-Tools.md)
- [Content Aspect Ratio Detection](docs/wiki/Content-Aspect-Ratio.md)
- [Advanced: Commands & Placeholders](docs/wiki/Advanced-Commands.md)
- [Hardware & FFmpeg](docs/wiki/Hardware-and-FFmpeg.md)
- [Settings](docs/wiki/Settings.md)
- [Menu & Shortcuts](docs/wiki/Menu-and-Shortcuts.md)
- [Building from Source](docs/wiki/Building-from-Source.md)
- [Troubleshooting](docs/wiki/Troubleshooting.md)
- [FAQ](docs/wiki/FAQ.md)

## Shortcuts at a glance

| Action | Shortcut |
|---|---|
| Open files | `Ctrl+O` (macOS: `Cmd+O`) |
| Settings | `Ctrl+,` |
| Easy / Normal mode | `Ctrl+1` / `Ctrl+2` |
| Conversion / Queue / Presets / Log tab | `Ctrl+3` / `Ctrl+4` / `Ctrl+5` / `Ctrl+6` |
| Run / Convert | `F5` |
| Start queue | `Shift+F5` |
| Stop | `Ctrl+Shift+X` |

[Full menu & shortcut reference →](docs/wiki/Menu-and-Shortcuts.md)

## Building from source

```bash
# macOS
cd FFBuilder
RELEASE_AUTOMATION=off VERSION=1.8.0-beta bash installers/build_macos.sh

# Windows
cd FFBuilder
installers\build_windows.bat
```

Requires Python 3.10+ and `pip install -r requirements.txt`; Windows also needs [Inno Setup 6](https://jrsoftware.org/isdl.php). See [Building from Source](docs/wiki/Building-from-Source.md) for all options.

---

FFBuilder is a front-end for [FFmpeg](https://ffmpeg.org/). FFmpeg is not bundled with the app; FFBuilder can install a full build for you or use an existing installation.
