# Easy Mode

Easy mode is the default startup view: a focused converter with format tiles, live metadata, and an inspector that only shows relevant controls.

![FFBuilder Easy mode](../screenshots/easy-mode.png)

## Layout

- **Presets selector** (top) — choose any built-in or user preset by category (same list as Normal mode); the **Recalculate** button next to it recomputes the preset values for the selected video.
- **Format tiles** — MP4 (H.264), MP4 (H.265), MOV (ProRes), MKV (H.264), WebM (VP9), MP3, WAV, FLAC and **Image**.
- **Files panel** — drag & drop files, **Choose files**, **Delete**. Rows show thumbnail, filename, size, resolution, codec and duration.
- **Inspector** — collapsible sections: Video, Audio, Time / Trim, Output.
- **Footer** — progress bar, status, estimated output size, GPU status, **Open folder** and **Convert**.

## Loading files and selecting

Drag & drop supported files (video, audio, images) anywhere on the window or click **Choose files**. Files are appended to the list and the newly added files are selected. Click a row to load its metadata; the inspector labels show values in parentheses, e.g. `Codec (H264)`, `Resolution (1280x720)`, `FPS (25)`, `Bitrate (5491 kb/s)`. The list supports multi-selection, deletion and drag reordering.

## Format tiles

| Tile | Output | Notes |
|---|---|---|
| MP4 — H.264 / H.265 | `.mp4` | Hardware encoder selected automatically when available |
| MOV — ProRes | `.mov` | ProRes 422 master |
| MKV — H.264 | `.mkv` | Matroska container |
| WebM — VP9 | `.webm` | WebM with VP9 |
| MP3 / WAV / FLAC | `.mp3` / `.wav` / `.flac` | Audio-only output |
| Image | JPG / PNG / GIF / BMP / TIFF | One tile; output format is selected in the **Codec** row |

### Image tile

![FFBuilder Easy mode — Image](../screenshots/easy-mode-image.png)

With the **Image** tile selected:

- **Codec** switches the output format: JPG, PNG, GIF, BMP, TIFF.
- **Resolution** becomes a percentage **10%–400%** (default **100%**), preserving aspect ratio (`scale=trunc(iw*factor/2)*2:-2`).
- **Quality** adjusts JPEG `-q:v` (2–31); it is disabled for lossless formats.
- Audio and Time / Trim sections are collapsed/inactive.
- Output suffix follows the chosen format (`_jpg`, `_png`, `_gif`, `_bmp`, `_tiff`).

## Video section

- **Codec** — codec choices for the selected container; hardware-capable encoders are labelled (e.g. `H.264 (Apple VideoToolbox)`).
- **Resolution** — Original, 2160p (4K), 1080p, 720p, 480p, 360p. Smaller values shrink large videos but never upscale.
- **FPS** — Original, 23.976, 24, 25, 30, 50, 60.
- **Quality** — 0–100% slider linked to **Target bitrate**: moving the slider updates the bitrate in kbps; entering a numeric target bitrate moves the slider to the matching position.
- **Target bitrate** — Auto or fixed values from 1000 to 24000 kbps (custom values supported).
- **Speed** — Auto / Fast / Balanced / Slow.
- **Profile** — H.264: Auto / High / Main / Baseline; H.265: Auto / Main.

## Audio section

- **Audio codec** — depends on the preset: AAC, AC3, MP3, Opus, PCM, FLAC, No audio, etc.
- **Bitrate** — Auto or 128–320 kbps (available for lossy encoders).
- **Channels** — Original / Stereo / Mono.
- **Sample rate** — Original / 48 kHz / 44.1 kHz.
- **Volume** — `-18 LUFS normalization` checkbox (`loudnorm=I=-18:TP=-1.5:LRA=11`).
- **Audio tracks** — All / First track (video presets).

## Time / Trim section

- **Trim start** / **Trim end** — `HH:MM:SS`, `MM:SS` or seconds.
- **Duration** — Full length checkbox; when checked trimming is disabled.

## Output section

- **File path** — editable output path; **Browse** opens a save dialog. Editing the folder keeps the filename logic.
- **Filename** — explains the active naming mode: template suffix, custom suffix, or numbering (`_001`, `_002`, …).
- **Options** — Fast start (`-movflags +faststart`) for MP4/MOV.

## Estimated size and GPU status

- The footer estimates the output size from resolution, quality/bitrate, frame rate and duration. For custom presets it parses the generated command.
- The top bar shows detected hardware; Easy uses it to pick the GPU encoder. The footer shows `GPU acceleration active: ...` or `CPU encoding (no GPU acceleration)`. For image conversions it shows `Image conversion (CPU)`.

## Using the Presets selector in Easy mode

The **Presets** dropdown at the top lists all categories and presets. Picking a preset:

- runs that preset's FFmpeg command directly for the loaded files;
- clears the selected format tile;
- disables the Easy inspector controls (the preset controls the command);
- updates the output path/extension, filename pattern and estimated size;
- shows `Custom preset: <name>` in the footer.

Click any format tile to return to the Easy built-in settings.

**Recalculate** next to the Presets button re-evaluates the active preset for the current selected video:
- custom presets: re-expands their command/placeholders (`{codec}`, `{bitrate}`, etc.) and refreshes output path and estimated size;
- built-in Easy presets: recomputes the quality-derived target bitrate from the selected video's resolution/FPS and rebuilds the command/estimate.

## Converting

Press **Convert** (or `F5`). All loaded files are queued with the current settings and processed one after another; **Stop** cancels the running job. **Open folder** opens the output folder after completion. Progress and status appear in the footer.

Easy mode uses the same naming settings, queue engine and conversion log as Normal mode. Settings changed in Easy are persisted and shared with Normal mode.
