# FFBuilder — User Manual

FFBuilder is a desktop **FFmpeg GUI** for Windows and macOS with a built-in **FFmpeg queue** for converting **multiple files** at once.
It has two modes: a simple converter (**Easy**) and a full editor with presets, command preview and queue (**Normal**).

## Contents

1. [Installation](#installation)
2. [Easy mode](#easy-mode)
3. [Normal mode](#normal-mode)
4. [Advanced — building your own FFmpeg commands](#advanced--building-your-own-ffmpeg-commands)
5. [Hardware acceleration](#hardware-acceleration)
6. [Menu bar and shortcuts](#menu-bar-and-shortcuts)
7. [Command line options](#command-line-options)
8. [Building from source](#building-from-source)
9. [FAQ](#faq)

## Installation

<p align="center">
  <a href="https://github.com/plexlevi/FFBuilder/releases/download/v1.8.10/FFBuilder-1.8.10-windows-setup.exe">
    <img src="docs/badges/download-windows.png" width="220" height="28" alt="Download for Windows">
  </a>
  <br><br>
  <a href="https://github.com/plexlevi/FFBuilder/releases/download/v1.8.10/FFBuilder-1.8.10-macos.dmg">
    <img src="docs/badges/download-macos.png" width="220" height="28" alt="Download for macOS (Apple Silicon)">
  </a>
  <br><br>
  <a href="https://github.com/plexlevi/FFBuilder/releases">
    <img src="docs/badges/all-releases.png" width="220" height="28" alt="All releases">
  </a>
</p>

### Windows

1. Download **`FFBuilder-<version>-windows-setup.exe`** from the latest release.
2. Run the installer. If SmartScreen warns (*Windows protected your PC*), click **More info → Run anyway** (the installer is not code-signed).
3. On first launch, if FFmpeg is missing, the **FFmpeg installer** opens and starts automatically
4. **Uninstall:** *Settings → Apps → Installed apps* → FFBuilder → Uninstall (or Start menu → *Uninstall FFBuilder*).

> Windows 11 on ARM is supported: the x64 build runs with Windows x64 emulation and the installer accepts both x64 and ARM64 Windows 11.

> **FFmpeg build:** FFBuilder prefers a full static FFmpeg build so optional features such as `libass` (burning in subtitles), `zimg`/`zscale` (HDR → SDR tone mapping) and `drawtext`/libfreetype (burning in timecode) work out of the box. The fallback downloader uses the native arm64/amd64 full build from Martin Riedl's FFmpeg Build Server on macOS (so it never runs through Rosetta) and the BtbN full GPL build on Windows. If a system FFmpeg is missing these filters, open **Tools → FFmpeg build information...** to check it, or **Tools → Install full FFmpeg build...** to download a full build into FFBuilder's own binaries folder (`~/Documents/FFBuilder/binaries/`), which takes priority over the system installation.

### macOS

1. Download **`FFBuilder-<version>-macos.dmg`** from the latest release (Apple Silicon / arm64).
2. Open the DMG and drag **FFBuilder.app** into **Applications**.
3. On first launch macOS Gatekeeper may block the app:
   - *System Settings → Privacy & Security → Open Anyway*, or right-click the app → **Open**, or run once:
     ```bash
     xattr -dr com.apple.quarantine /Applications/FFBuilder.app
     ```
1. **Updates:** click **Download** in the update dialog — FFBuilder downloads the DMG, installs the new app to `/Applications` and relaunches automatically.

## Easy mode

![FFBuilder Easy mode](docs/screenshots/easy-mode.png)

Easy mode is a simple converter view. FFBuilder starts in **Easy** mode by default; click **Normal** in the top bar whenever you need the full editor (the settings are shared between both modes).

- **Presets** selector at the top of the page lists every built-in and user preset by category. Picking a preset runs its FFmpeg command directly and locks the Easy inspector controls; click any format tile to return to the built-in Easy settings.
1. **Load files** — drag & drop videos, audio or images anywhere onto the window, or click **Choose files**. Select a file in the list to load its metadata.
2. **Pick a format tile** — MP4 (H.264), MP4 (H.265), MOV (ProRes), MKV, WebM (VP9), MP3, WAV, FLAC or Image.
   - **Image** outputs JPG/PNG/GIF/BMP/TIFF: choose the format in the **Codec** selector, adjust **Quality** (JPG) and scale the resolution between **10% and 400%** (100% by default, aspect ratio is always preserved). Audio and trimming are inactive for images.
3. **Adjust settings** in the right inspector. Labels show the opened file's metadata in parentheses, e.g. `Codec (H264)`, `Resolution (1280x720)`, `FPS (25)`, `Target bitrate (504 kb/s)`, `Audio codec (AAC)`, `Sample rate (48000 Hz)`.
   - **Video:** Codec, Resolution (Original / 4K / 1080p / 720p / 480p / 360p), FPS, Quality slider, Target bitrate, Speed, Profile.
   - **Audio:** Audio codec, Bitrate, Channels, Sample rate, Volume (-18 LUFS normalization), Audio tracks.
   - **Time / Trim:** start, end, full length.
   - **Output:** file path, filename pattern, faststart.
   - The quality slider and target bitrate are linked: moving the slider updates the target bitrate in kbps; choosing a target bitrate moves the slider.
   - The estimated output size takes resolution, FPS and bitrate into account.
   - Irrelevant controls are disabled and visually muted; for audio-only formats the Video section is collapsed and inactive.
4. Press **Convert**. All loaded files are converted with these settings; **Stop** cancels the running conversion and **Open folder** opens the output folder after completion.

![FFBuilder Easy mode audio only](docs/screenshots/easy-mode-audio.png)

## Normal mode

![FFBuilder Normal mode](docs/screenshots/normal-mode.png)

Click **Normal** in the top bar to use the full editor. The tabs are:

### Conversion tab

- **Files** and **File metadata** — load files with **Open** or drag & drop. Right-click a file for **Add to queue**, **Audio swap...**, **Play**, **Open folder**, **Audio analysis**, **Save chart**, **Delete**.
- **Presets** dropdown — pick a preset from the header (or choose one in the Presets tab and double-click it).
- **Command preview (editable)** — the exact FFmpeg command for the selected file and preset. You can edit it directly; after manual editing the command becomes the primary source and input/output path changes are remapped.
- **Visual editor...** — configure FFmpeg parameters with controls and generate a command.
- **Default state** — restore the visual editor's default command.
- **Output** — output file path and container format; **Run** starts the conversion.

### Queue tab — FFmpeg queue for multiple files

![FFBuilder Queue tab](docs/screenshots/queue-tab.png)

The queue converts multiple files one after another with the active preset or custom command:

- Select multiple files in the file list and right-click → **Add to queue** (or use the current file).
- Queue rows show file, output path and status; drag rows to reorder, double-click a row to edit its command, use the context menu to change output path / open folder / delete.
- **Clear**, **Clear done**, **Start** and **Stop** control the queue.
- If the output file already exists, a dialog offers **Overwrite**, **Create new name** (automatic numbering: `_001` → `_002`) or **Skip**.
- **Settings → Queue → “Start queue automatically when a conversion is running”**: if you start a conversion and add more files to the queue while it runs, the queue starts automatically when the current conversion finishes.

### Presets tab

![FFBuilder Presets tab](docs/screenshots/presets-tab.png)

- Presets are grouped into categories (folders). Selecting a preset shows its **description** and FFmpeg **command** preview.
- **New template** creates a preset; right-click a preset for **Edit**, **Duplicate**, **Move to folder...**, **Export** and **Delete**.
- Right-click a category folder to create, rename or delete a category; presets can be dragged between categories.
- Built-in **Images** presets convert JPG (high/compact), PNG, GIF, BMP and TIFF files (JPG, PNG, WebP, BMP and TIFF are also available as output formats).
- Built-in preset categories:
  - **Basic Video** / **Basic Audio** — everyday conversions: web 1080p/720p, vertical/square social crops, vertical 9:16 blurred background, remux copy, high quality 1080p, 4K HEVC 10-bit, GIF; MP3 192/320, M4A AAC, WAV 48k/24, Opus, FLAC.
  - **Professional** — ProRes 422 HQ / LT proxy / 4444 alpha, DNxHR HQX / LB proxy, HEVC 10-bit master, HDR10 HEVC 10-bit master, HDR / Dolby Vision → SDR 1080p tone map (requires zimg/zscale), H.264 4K high quality, XDCAM HD422 50 Mbps MXF.
  - **Video sound** — loudness normalization to -14 / -16 / -18 LUFS (video copied), EBU R128 -23 LUFS WAV, ATSC A/85 -24 LKFS MP4/WAV, dialogue mono WAV, mute/strip audio, AC3 5.1, Apple/Chromecast compatible audio.
  - **DAW** — stereo/mono 48k 24-bit WAV, 32-bit float WAV, all audio streams to WAVs, 5.1 → stereo ITU stem, video copy + PCM MOV, ProRes guide, channel-layout preserving WAV, FLAC 48k/24.
  - **Subtitles** — burn sidecar .srt/.ass onto video (requires libass), embed internal subtitles as mov_text in MP4, extract first subtitle to SRT.
  - **Watermark** — bottom-right / top-left overlay using `~/Documents/FFBuilder/watermark.png` if present, otherwise the bundled FFBuilder watermark.
  - **Timecode** — burn a running HH:MM:SS:FF timecode into the video at the top left, top center or top right (48 px, no text border). Uses the source start timecode and frame rate when available, otherwise `00:00:00:00` and 25 fps. Requires FFmpeg with `drawtext`/libfreetype.
  - **Review Proxy** — lightweight H.264 720p/540p review copies and ProRes 422 Proxy 720p.
  - **Images** and **Fixes**.
- Presets are stored in `~/Documents/FFBuilder/Templates/<Category>/*.json`. Newly added built-in presets are copied into existing installations automatically; deleted presets are not re-added. Use **Presets → Import presets...** to import an exported XML file.

### Log tab

Conversion history with time, file, output, status; entries can be cleared, and the log file can be opened from the context menu.

## Advanced — building your own FFmpeg commands

FFBuilder does not hide FFmpeg — the command preview is always visible and editable. You can build commands in three ways:

1. **Edit the command preview directly** on the Conversion tab. The preview text becomes the active command; changing the input/output file updates the paths inside it.
2. **Use the Visual editor...** button on the Conversion tab (or in the preset editor) to generate a command from parameter controls, then fine-tune the result in the preview.
3. **Create/modify a preset** in the Presets tab (`New template`), which is then available in the preset dropdown and for queue jobs.

![FFBuilder Visual editor](docs/screenshots/visual-editor.png)

**Visual editor in short:** tick a parameter on the left (for example *Video codec*, *Quality (CRF)*, *Encode preset*), set its value, and the FFmpeg command preview at the bottom updates live. The `?` button next to each row opens its help/documentation; **Default state** resets all parameters. Copy the generated command into the preset editor or edit it directly on the Conversion tab.

**Assemble a command step by step:**

1. Start with the skeleton: `ffmpeg -i {input} ... {output}` — `{input}` and `{output}` are replaced with the real file paths.
2. Add video options, e.g. `-c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p`.
3. Add audio options, e.g. `-c:a aac -b:a 192k`.
4. Add container flags, e.g. `-movflags +faststart` for MP4, or `-c:v copy` to keep the video stream untouched.
5. Paste it into **Command preview** or into a new preset, pick an input file and press **Run**.

### Preset fields

- **Name** — appears in the preset list/dropdown.
- **Description** — shown under the preset list.
- **Command** — the FFmpeg command with placeholders (below). FFBuilder automatically adds `-y` for overwrite.
- **Output suffix** — appended to the input file name (e.g. `_conv`); empty uses the output naming setting.
- **Output extension** — e.g. `mp4`, `mp3` (used for the output path and format).

### Placeholders

| Placeholder | Meaning |
|---|---|
| `{input}` | Input file path (automatically quoted when needed) |
| `{output}` | Output file path including the selected extension (e.g. `..._conv.mp4`) |
| `{output}.mp4` | Same as `{output}`; an explicit extension in the placeholder is replaced by the computed output path |
| `{recode_audio: -c:a aac -b:a 256k -ar 48000}` | Re-encode every audio track of the input to the given parameters (video stays untouched) |
| `{map_streams: -c:a aac -b:a 192k}` | Create one output file per audio stream, preserving channel layouts; extension is inferred from `-c:a` |
| `{map_channel: -c:a pcm_s24le -ar 48000}` | Split every audio channel into a separate mono WAV file |
| `{compat_audio}` | Convert all audio tracks to Apple/Chromecast-compatible formats (AAC stereo + AC3 surround, track titles/languages) |
| `{compat_subs}` | Convert all subtitle tracks to `mov_text` with title/language metadata |
| `{bitrate}` | Original video bitrate of the input (e.g. `-b:v {bitrate}` → `-b:v 4665k`); falls back to `5000k` if unavailable |
| `{codec}` | H.264 encoder: GPU encoder when available (`h264_videotoolbox`, `h264_nvenc`, `h264_qsv`, `h264_amf`), otherwise `libx264` |
| `{codec:hevc}` | HEVC encoder: GPU encoder when available (`hevc_*`), otherwise `libx265` |
| `{codec:av1}` | AV1 encoder: GPU encoder when available (`av1_*`), otherwise `libsvtav1` |
| `{codec:libx264}` | Explicit encoder name (no GPU substitution); any FFmpeg encoder name can be used |
| `{burn_timecode[:position]}` | Burn a running HH:MM:SS:FF timecode (`top-left`, `top-center`, `top-right`) using the bundled font |
| `{burn_subtitles}` | Burn a sidecar `.srt`/`.ass`/`.vtt` subtitle file with the same name into the video |
| `{watermark_image}` | Path to the watermark PNG (`~/Documents/FFBuilder/watermark.png` or bundled default) |

The **Timecode**, **Subtitle burn** and **Watermark** presets use `-c:v {codec} -b:v {bitrate}` so they keep the source video bitrate and automatically use the detected GPU encoder when possible (and fall back to `libx264` otherwise).

**Example custom template:** convert to H.264/AAC MP4:

```text
ffmpeg -i {input} -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart {output}
```

**Example: replace audio with an external file and keep video untouched:**

```text
ffmpeg -i {input} -i "/path/to/new_audio.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k {output}
```

Notes:

- The command is split into arguments with shell-like syntax; paths with spaces are automatically quoted. Manual edits to a queued item are saved into that queue item, and new files added to the queue capture the current preset/command with their own input/output paths.
- Easy mode has its own curated format tiles/settings plus the **Presets** selector for any built-in or user preset; custom commands are edited in Normal mode.

## Menu bar and shortcuts

The application menu bar is shown in the system menu bar on macOS and at the top of the window on Windows. Actions are enabled/disabled according to the current state (loaded files, queue, running conversion). The **File** menu keeps a **Recent files** list, **Presets** can be imported/exported as XML, and **View → Language** switches between English and Magyar immediately.

| Action | Shortcut |
|---|---|
| Open files | `Ctrl+O` (macOS: `Cmd+O`) |
| Settings | `Ctrl+,` |
| Quit | `Ctrl+Q` |
| Copy command | `Ctrl+Shift+C` |
| Easy mode / Normal mode | `Ctrl+1` / `Ctrl+2` |
| Conversion / Queue / Presets / Log tab | `Ctrl+3` / `Ctrl+4` / `Ctrl+5` / `Ctrl+6` |
| New preset | `Ctrl+N` |
| Import presets | `Ctrl+Alt+I` |
| Export selected preset | `Ctrl+Shift+E` |
| Run / Convert | `F5` |
| Add selected files to queue | `Ctrl+Alt+Q` |
| Start queue | `Shift+F5` |
| Stop | `Ctrl+Shift+X` |
| Audio analysis | `Ctrl+Shift+L` |
| Audio swap | `Ctrl+Alt+S` |
| Visual editor | `Ctrl+Alt+V` |

## Hardware acceleration

FFBuilder detects the GPU once at startup and automatically selects the best encoder; if no GPU is available it falls back to CPU (`libx264` / `libx265`).

| Platform | GPU | Encoder |
|---|---|---|
| macOS | Apple Silicon / Intel | VideoToolbox (`h264_videotoolbox`, `hevc_videotoolbox`) |
| Windows | NVIDIA | NVENC (`h264_nvenc`, `hevc_nvenc`, `av1_nvenc`) |
| Windows | Intel | QuickSync (`h264_qsv`, `hevc_qsv`, `av1_qsv`) |
| Windows | AMD | AMF (`h264_amf`, `hevc_amf`, `av1_amf`) |
| Any | no GPU | CPU (`libx264`, `libx265`, …) |

The detected hardware is shown in the top bar. On macOS `aac_at` is used for AAC when available.

## Command line options

| Option | Description |
|---|---|
| `--easy` | Start in Easy mode |
| `--log-level LEVEL` | Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR` (default: `WARNING`) |
| `--fake-version VER` | Pretend the app is this version for the update check |

## Building from source

### macOS

```bash
cd FFBuilder
RELEASE_AUTOMATION=off VERSION=1.8.0-beta bash installers/build_macos.sh
```

Result: `dist/FFBuilder.app` and `dist/FFBuilder-1.8.0-beta-macos.dmg`.

### Windows

Requires Python 3.10+ and [Inno Setup 6](https://jrsoftware.org/isdl.php) (the build script tries to install it via `winget` / `choco` if `ISCC.exe` is not found).

```bat
cd FFBuilder
installers\build_windows.bat
```

Result: `dist\FFBuilder\FFBuilder.exe` and `dist\FFBuilder-1.8.0-beta-windows-setup.exe` (the version comes from `app/shared/version.py`; set the `VERSION` environment variable to override it).

Release tags (`v*`) run GitHub Actions to build both the macOS DMG and the Windows installer and attach them to the GitHub Release. The **Build Windows Installer (manual)** workflow builds the Windows installer on demand.

## FAQ

**Is FFBuilder an FFmpeg GUI?** Yes — it is a desktop FFmpeg GUI for Windows and macOS with presets, a visual editor, editable command preview and a conversion queue.

**How do I convert multiple files with FFmpeg?** Load them in FFBuilder, choose a preset (or Easy mode settings), add them to the **FFmpeg queue** (or press Convert in Easy mode), and FFBuilder runs FFmpeg on each file in sequence.

**Does FFBuilder have an FFmpeg queue?** Yes — see the [Queue tab](#queue-tab--ffmpeg-queue-for-multiple-files), including automatic queue start, reordering and collision handling.
