# Advanced: Commands & Placeholders

FFBuilder never hides FFmpeg. You can edit the command preview directly, build commands with the Visual editor, or save reusable presets with placeholders.

## Three ways to build commands

1. **Edit the command preview** on the Conversion tab. As soon as you type, the command becomes manual/primary; changing selected input/output remaps only the file paths in your command.
2. **Visual editor** — tick parameters (video/audio codec, CRF, preset, bitrate, filters, container flags, …), set values and copy the generated command.
3. **Presets** — create/edit a preset in the Presets tab or preset editor; it becomes available in both Easy and Normal mode and in the queue.

## Command syntax

Commands are split with shell-like quoting. FFBuilder automatically quotes `{input}`/`{output}` paths when they contain spaces/special characters and automatically ensures the overwrite flag `-y` after the executable name.

Example skeleton:

```text
ffmpeg -i {input} -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart {output}
```

## Placeholders reference

| Placeholder | Meaning |
|---|---|
| `{input}` | Input file path (quoted when needed) |
| `{output}` | Computed output file path including the selected extension |
| `{output}.mp4` | `{output}` with the explicit extension replaced by the computed output path |
| `{bitrate}` | Source video bitrate as an FFmpeg value (e.g. `4665k`); fallback `5000k`. Uses stream bitrate, otherwise format bitrate minus audio, otherwise size/duration |
| `{codec}` / `{codec:h264}` | H.264 encoder — GPU encoder if detected and available (`h264_videotoolbox`, `h264_nvenc`, `h264_qsv`, `h264_amf`), else `libx264` |
| `{codec:hevc}` | HEVC — `hevc_*` GPU encoder if available, else `libx265` |
| `{codec:av1}` | AV1 — `av1_*` GPU encoder if available, else `libsvtav1` |
| `{codec:libx264}` etc. | Explicit encoder name — no GPU substitution (any FFmpeg encoder name is passed through) |
| `{codec:cpu}` | Force software `libx264` |
| `{burn_timecode[:position]}` | Burn running `HH:MM:SS:FF` timecode (`top-left`, `top-center`, `top-right`; default `top-center`) — 48 px bundled Tuffy font, no text border, `black@0.3` box |
| `{burn_subtitles}` | Burn same-named sidecar subtitle (`.srt`/`.ass`/`.ssa`/`.vtt`/`.sub`) with `subtitles` filter; empty if none found |
| `{watermark_image}` | Quoted PNG path: `~/Documents/FFBuilder/watermark.png` if present, else bundled `assets/watermark.png` |
| `{recode_audio: -c:a aac -b:a 256k -ar 48000}` | Re-encode every audio track of the input (video untouched). Each track gets explicit `-map 0:a:N` + per-stream `-c:a:N` codec |
| `{map_streams: -c:a aac -b:a 192k}` | Create one output file per audio stream, preserving channel layouts. Output extension inferred from `-c:a` (`aac`/`mp3`/`flac`/`wav`/…) |
| `{map_channel: -c:a pcm_s24le -ar 48000}` | Split every audio channel into a separate mono WAV using `channelsplit` + `-map` |
| `{compat_audio}` | Convert all audio tracks to Apple/Chromecast-compatible formats: AAC stereo (uses `aac_at` on macOS when available) + AC3 surround, with explicit maps/titles/languages/dispositions |
| `{compat_subs}` | Convert all subtitle tracks to `mov_text` with per-track title and language metadata |

### `{bitrate}` in detail

FFBuilder runs:

```bash
ffprobe -v error -show_entries stream=codec_type,bit_rate:format=bit_rate,size,duration -of json <input>
```

- First video stream bitrate is used if present.
- Otherwise format bitrate minus sum of audio bitrates, or `size*8/duration - audio`.
- Result is rounded to kbps and written as e.g. `4665k`; if nothing is available it becomes `5000k`.
- Cached per file path + mtime + size.

### `{codec}` in detail

Hardware detection is performed once per FFmpeg binary (cached by path + mtime):

- OS/GPU detection via `HardwareDetector` (Windows registry/WMI, macOS `sysctl`/`system_profiler`, Linux `lspci`).
- Available encoders are probed from `ffmpeg -encoders`.
- Priority: NVENC (`cuda`) → VideoToolbox (macOS) → AMF (`d3d11va`) → QuickSync (`qsv`). VAAPI is not auto-selected because it requires an explicit hwupload filter chain; it falls back to software.
- Only encoders actually present in the active FFmpeg build are chosen.
- If no GPU encoder is available, defaults are: `libx264`, `libx265`, `libsvtav1`.

The active `ffmpeg` binary path is passed to expansion from the app (Normal/Easy/queue); the Visual/Preset editor uses the same active binary. Use `{codec:libx264}` when you explicitly want software encoding.

In the Visual editor, `{codec}` / `{codec:hevc}` / `{codec:av1}` / `{codec:prores}` / `{codec:dnxhd}` / `{codec:cpu}` are selectable in the `-c:v` dropdown, and `{bitrate}` is available as an example chip in `-b:v` (and the other bitrate fields). Commands containing these variables are resolved per input file when they are run or added to the queue.

> Hardware encoders use `-b:v`/bitrate-oriented controls, not libx264-specific `-crf`/`-preset` flags. The overlay presets use `-b:v {bitrate}` so they work with both software and GPU encoders.

## Examples

### H.264/AAC MP4 at source bitrate with hardware encoder

```text
ffmpeg -y -i {input} -c:v {codec} -b:v {bitrate} -pix_fmt yuv420p -c:a aac -b:a 192k -ar 48000 -movflags +faststart {output}
```

### Replace audio with an external file, keep video untouched

```text
ffmpeg -i {input} -i "/path/to/new_audio.wav" -map 0:v -map 0:a? -map 1:a:0 -c:v copy -c:a aac -b:a 256k {output}
```

### Re-encode all audio tracks to AAC while copying video

```text
ffmpeg -y -i {input} -map 0:v -c:v copy {recode_audio: -c:a aac -b:a 256k -ar 48000} -movflags +faststart {output}
```

### Extract all audio streams into separate WAVs

```text
ffmpeg -y -i {input} -vn {map_streams: -c:a pcm_s24le -ar 48000 -ac 2}
```

### Time-constrained transcode

```text
ffmpeg -y -ss 00:00:10 -i {input} -t 30 -c:v libx264 -preset medium -crf 21 -pix_fmt yuv420p -c:a aac -b:a 160k {output}
```

## Naming and output rules

- Output naming mode (**Settings → Output filename**):
  - **Template suffix** (default) — the preset's `output_suffix` is appended (e.g. `video_conv.mp4`).
  - **Custom suffix** — your own suffix (default `_converted`).
  - **Numbering** — `video_001.mp4`, `video_002.mp4`, … (increments to avoid overwriting).
- An empty suffix never overwrites the input itself; FFBuilder adds `_converted`.
- Existing outputs trigger the Overwrite / Create new name / Skip dialog (single run and queue).
- Queue items capture the expanded command/output at add time; editing a queue item edits its own command.
