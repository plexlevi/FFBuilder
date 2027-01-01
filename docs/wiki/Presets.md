# Presets

A **preset** (also called a template) is a named FFmpeg command with placeholders, an output suffix and an output extension. Presets are grouped into category folders.

![FFBuilder — Presets tab](../screenshots/presets-tab.png)

## Presets tab

- **Categories** list on the left; selecting a category lists its presets on the right. Presets are listed **alphabetically** within each category (case-insensitive), categories are alphabetical too.
- Selecting a preset shows its **description** and **FFmpeg command** preview below.
- Double-click a preset to apply it.
- **New template** creates a new preset in the current category.
- Right-click a preset: **Edit**, **Duplicate**, **Move to folder...**, **Export**, **Delete**.
- Right-click a category: **New folder**, **Rename**, **Delete** (only empty folders can be deleted).
- Drag & drop presets between categories. New/edited presets are re-sorted alphabetically within their category.
- Presets are stored as JSON:
  ```text
  ~/Documents/FFBuilder/Templates/<Category>/<file>.json
  ```
  Fields: `name`, `desc`, `cmd`, `output_suffix`, `output_extension`, `order`.

## Using presets

- **Normal mode:** **Presets** button in the files header, or Presets tab double-click.
- **Easy mode:** **Presets** dropdown at the top of the Easy page; selecting a custom preset drives the command and locks the Easy inspector controls.
- **Recalculate** button right next to the preset selector re-evaluates the active preset for the currently selected video (fresh `{codec}` / `{bitrate}` values, custom template expansion and Easy bitrate model).
- The last used preset is remembered; enable/disable auto-apply in **Settings → Preset behavior → Automatically apply last used preset**.

## Preset editor

The preset editor dialog edits:
- **Name**
- **Description**
- **Command** (with `{input}`, `{output}` and macros — see [Advanced: Commands & Placeholders](Advanced-Commands.md))
- **Output suffix** — appended to the input stem (e.g. `_conv`)
- **Output extension** — e.g. `mp4`, `mp3`
- **Visual editor...** opens the Visual editor to build a command; saving/inserting it fills the command field.

## Import / Export

- **Export:** right-click one or more presets → **Export** writes an XML file (`<ffmpeg_templates><template>...`).
- **Import:** **Presets → Import presets...** (`Ctrl+Alt+I`) reads an FFBuilder XML export and adds the presets to the currently selected category (or `Általános`). Duplicate names get unique filenames automatically.
- Menu shortcuts: **New preset...** (`Ctrl+N`), **Export selected preset...** (`Ctrl+Shift+E`).

## Built-in categories

The built-in presets are seeded into `~/Documents/FFBuilder/Templates/` on first run. New built-in presets are copied into existing installations automatically; unmodified built-in presets are updated when their defaults change, while user-modified or deleted presets are preserved.

### Basic Video
Everyday conversions:
- **Web 1080p (H.264/AAC)** — scale to max 1080p, H.264 CRF 23, AAC 160k, faststart.
- **Web 720p (H.264/AAC)** — max 720p, CRF 26, AAC 128k.
- **H.264 1080p High Quality** — max 1080p, CRF 18 slow, AAC 256k.
- **HEVC 4K 10-bit (H.265)** — max 2160p, libx265 10-bit CRF 24, hvc1 tag, AAC 256k.
- **Vertical 9:16 (1080x1920)** — crop-fill vertical social video.
- **Square 1:1 (1080x1080)** — crop-fill square social video.
- **Vertical 9:16 blurred background** — full sharp frame centered over a blurred zoomed background.
- **Remux to MP4 (copy)** — remux video/audio without re-encoding, faststart.
- **GIF from video (480px, 15 fps)** — palette-generated animated GIF.
- Existing Mac-oriented presets **3M 720p keep aspect H264**, **MP4 Medium**, **HDR Mov**, **MP4 Basic FullHD** (VideoToolbox / loudnorm).

### Basic Audio
- **MP3 192 kbps** / **MP3 320 kbps** — libmp3lame 44.1 kHz stereo.
- **M4A AAC 256 kbps** — AAC 48 kHz stereo.
- **WAV 48 kHz 24-bit Stereo** — PCM s24le.
- **Opus 160 kbps (OGG)** — libopus 48 kHz stereo.
- **FLAC (lossless)** — FLAC compression level 5.
- Existing **Mp3**, **Wav** presets.

### Professional
- **ProRes 422 HQ 1080p** — prores_ks profile 3, 10-bit 4:2:2, PCM 48k/24, MOV.
- **ProRes 422 LT Proxy 720p** — profile 1, max 720p, PCM 48k/24.
- **ProRes 4444 (alpha)** — profile 4, `yuva444p10le`, PCM audio.
- **DNxHR HQX 1080p** — dnxhd profile `dnxhr_hqx`, 10-bit 4:2:2, PCM 48k/24, MOV.
- **DNxHR LB Proxy 720p** — low-bandwidth proxy, PCM 48k/24.
- **HEVC 10-bit Master (H.265)** — libx265 CRF 18 slow, 10-bit, AAC 320k, faststart.
- **HDR10 HEVC 10-bit (HDR master)** — BT.2020/PQ signalling, HDR10 x265 params, hvc1, AAC 320k.
- **HDR / Dolby Vision → SDR 1080p (tone map)** — explicit zscale BT.2020/PQ → linear → tonemap (hable) → BT.709, H.264 CRF 20; requires `zscale`.
- **H.264 4K High Quality** — max 2160p, CRF 19 slow, AAC 256k.
- **XDCAM HD422 50 Mbps (MXF)** — MPEG-2 4:2:2 50 Mbps 1920x1080 25p, PCM 48k/24 stereo, MXF.

### Video sound
- **EBU R128** — video copy, AAC 256k, loudnorm `I=-23`.
- **Apple / Chromecast compatible audio** — `{compat_audio}` + `{compat_subs}`, copies video.
- **Web / Streaming -14 LUFS** — video copy; all audio tracks AAC 256k stereo with loudnorm `I=-14:TP=-1.0:LRA=11`.
- **Dialogue / Social -18 LUFS** — video copy; AAC 192k stereo, `I=-18:TP=-1.5:LRA=11`.
- **Podcast / Web -16 LUFS** — video copy; AAC 192k stereo, `I=-16:TP=-1.0:LRA=11`.
- **Broadcast EBU R128 -23 LUFS WAV** — first audio track to 48k/24 stereo WAV, `I=-23:TP=-1.3:LRA=18`.
- **Broadcast ATSC A/85 -24 LKFS** — video copy; AAC 256k stereo, `I=-24:TP=-2.0:LRA=7`.
- **Broadcast -24 LKFS stereo WAV** — first audio track normalized to `-24 LKFS`, 48k/24 WAV.
- **Dialogue mono WAV (48k/24)** — first audio track to mono PCM WAV.
- **Strip audio (mute video)** — copy video, remove all audio.
- **Surround AC3 5.1 (640k)** — first audio track to AC3 5.1 640 kbps 48 kHz.

### DAW
- **5.1 to Stereo**, **720p Nuendo**, **Estract Stereo Wav**, **Extract all audio to mono WAVs**, **Convert audio to AAC (keep video)**, **ProTools** — original presets.
- **WAV 48k 24-bit Stereo / Mono** — first audio track to PCM WAV.
- **WAV 48k 32-bit Float Stereo** — `pcm_f32le`.
- **WAV 48k 24-bit (keep channels)** — keeps source channel layout (e.g. 5.1).
- **5.1 → Stereo ITU stem (48k/24 WAV)** — ITU-R BS.775 downmix matrix (`FL+0.707*FC+0.707*BL`, LFE omitted).
- **All audio streams to stereo WAVs (48k/24)** — `{map_streams}` separate WAV per audio stream.
- **Video copy + PCM 48k/24 audio (MOV)** — copies video, `{recode_audio}` converts every audio track to 48k/24 PCM in MOV.
- **ProRes 422 LT Guide 720p** — low-res guide picture with 48k/24 PCM audio.
- **FLAC 48k 24-bit Stereo** — lossless FLAC 48k/24 stereo.

### Subtitles
- **Burn sidecar subtitles (MP4)** — burns a same-named `.srt`/`.ass`/`.ssa`/`.vtt` file with `{burn_subtitles}`; video encoded at source bitrate with `{codec}` hardware encoder, AAC 192k. Requires `libass`.
- **Embed subtitles as mov_text (MP4)** — copies video/audio, converts embedded subtitle tracks to `mov_text`.
- **Extract first subtitle to SRT** — extracts first subtitle stream to `.srt`.

### Timecode
- **Burn timecode — top left / top center / top right** — burns a running `HH:MM:SS:FF` timecode with `{burn_timecode:...}`: bundled Tuffy font, 48 px, no text border, `boxcolor=black@0.3` background box. Uses source start timecode/fps when available (otherwise `00:00:00:00`, 25 fps). Video encoded at source bitrate with `{codec}`. Requires `drawtext`/libfreetype.

### Review Proxy
- **Review Proxy H.264 720p** — 720p max, veryfast, CRF 28, AAC 128k.
- **Review Proxy H.264 540p** — 540p max, veryfast, CRF 30, AAC 96k.
- **ProRes 422 Proxy 720p** — ProRes 422 Proxy (profile 0), 720p max, PCM 48k/24.

### Images
- **JPG (High quality)** — `-frames:v 1 -q:v 2`.
- **JPG (Compact)** — `-q:v 5`.
- **PNG (Lossless)** — `-c:v png`.
- **GIF**, **BMP**, **TIFF** — single-frame conversions.

### !Levi
- **Extract all audio to mono WAVs** — `{map_channel}` split to mono 48 kHz/24-bit WAVs.
- **Fix corrupt H264** — recodes broken captures with aggressive error detection; useful for files that were not stopped properly (glitches/long seeking).
- **ProTools** — H.264 production settings at 15 Mbps with 720p scaling and AAC 320k (`.mov`).

## Custom watermark

Create the folder/file:

```text
~/Documents/FFBuilder/watermark.png
```

A transparent PNG is recommended (the bundled default is 480×160, typically rendered at 200 px wide). To create a watermark preset, use the `{watermark_image}` placeholder and edit the `scale` / `overlay` filter in your custom preset (see [Overlays](Overlays.md)).
