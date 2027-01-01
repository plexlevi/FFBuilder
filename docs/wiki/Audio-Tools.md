# Audio Tools

Besides conversions, FFBuilder provides loudness/audio analysis and an audio swap dialog.

## Audio analysis

Open it by:
- right-clicking file(s) in the Normal mode file list → **Audio analysis** (works on multiple selected files in background),
- double-clicking a file in the file list (background analysis for that file),
- menu **Tools → Audio analysis** (`Ctrl+Shift+L`).

The analysis dialog shows:
- **File Information** — sample rate, bit depth, codec, channels, bit rate.
- **Loudness Analysis** — Integrated LUFS, loudness gate, true peak max, momentary max, short-term max, short-term, loudness range (LRA).
- **Loudness over time** graph — short-term, momentary, integrated curves and EBU R128 -23 dashed reference line.
- If the file has multiple audio tracks, an **Audio track:** selector switches between the analysis results.
- **Save chart** exports the current graph as a high-resolution A4 landscape PNG (3508×2481 px, 300 DPI) to a chosen path.
- The dialog has a left-side close button (consistent with the macOS/embedded dialog style) and opens embedded over a modal backdrop.

Analysis results are cached per file path + modification time (bounded LRU cache) so reopening the dialog or queueing doesn't re-run FFmpeg unnecessarily. When automatic EBU analysis is enabled in Settings, loading a file also starts a background loudness analysis; loudness fields are patched into file metadata.

**Auto analysis toggle:** **Settings → Analysis → Automatic EBU analysis on file load** (default: off). Background analysis is also used by **Save chart** and appears in the metadata table.

### Reading the loudness values

| Value | Meaning |
|---|---|
| **Integrated** | Overall average loudness (LUFS) over the whole program |
| **LRA** | Loudness range (LU) — difference between quiet and loud passages |
| **True peak max** | Maximum inter-sample peak (dBTP) |
| **Momentary / Short-term** | 400 ms / 3 s loudness windows |
| **Loudness gate** | Gating threshold used for integrated loudness |

Common targets used by FFBuilder presets:
- **EBU R128 / broadcast** — `-23 LUFS`, TP `-1.3 dB`, LRA `18` (with `I=-23:TP=-1.3:LRA=18`).
- **ATSC A/85 (US)** — `-24 LKFS`, TP `-2 dB`, LRA `7`.
- **Web/streaming (YouTube, Spotify, social)** — `-14 LUFS`, TP `-1 dB`.
- **Podcast/web** — `-16 LUFS`, TP `-1 dB`.
- **Dialogue/social** — `-18 LUFS`, TP `-1.5 dB`.

FFBuilder implements normalization with FFmpeg's `loudnorm` filter in the corresponding Video sound presets.

## Audio swap

Right-click video(s) → **Audio swap...** (or **Tools → Audio swap...**, `Ctrl+Alt+S`).

The dialog lets you build a new audio track layout per target video:

- **Target videos** list (only video files can be targets; invalid files are skipped with a message).
- **Output audio tracks** list with **Add audio...**, **Original track**, **Remove**, **▲ Move up**, **▼ Move down** and drag & drop audio files onto the target.
- **Track settings** for the selected slot:
  - Source, **Codec**, **Bitrate**, **Channels**, **Sample rate**
  - **Loudness normalization (EBU R128, -18 LUFS)**
  - **Language**, **Title**
  - **Default track**
- **Video and output**:
  - **Copy video (no re-encode)** or **Convert video**
  - Output format (`mp4`, `mkv`, `mov`)
  - **Fit audio to video length**
  - **Keep subtitles**
- Summary text shows target count and audio track count. Errors (missing audio stream, invalid jobs, duplicate output paths) are shown before queuing.
- **Add to queue** creates one or more conversion jobs and adds them to the Queue using the current naming settings. Output files are written next to the source video.

The dialog is embedded in the modal backdrop like the other custom dialogs and supports dragging audio files directly onto the target list.
