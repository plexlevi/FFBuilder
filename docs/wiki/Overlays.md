# Overlays: Timecode, Subtitles, Watermark

FFBuilder includes built-in overlay presets that keep the source video bitrate and automatically use the available GPU encoder (`{codec}`) unless the manual command says otherwise.

All three groups encode video at the **source video bitrate** with `-b:v {bitrate}` instead of `-crf`, so adding a timecode/subtitle/watermark does not silently change the target bitrate. Audio is encoded as AAC 192k, 48 kHz, MP4 faststart.

## Timecode

Category: **Timecode**

| Preset | Position |
|---|---|
| Burn timecode — top left | `x=24, y=24` |
| Burn timecode — top center | `x=(w-text_w)/2, y=24` |
| Burn timecode — top right | `x=w-text_w-24, y=24` |

Design:
- Running **HH:MM:SS:FF** timecode using FFmpeg `drawtext`'s `timecode` option — frame-accurate relative to the source frame rate.
- Font: bundled `assets/Tuffy-Regular.ttf` (portable, no system font dependency).
- Size: **48 px**, white text, **no text border**.
- Background: translucent black box `boxcolor=black@0.3` with 10 px padding.
- Frame rate: probed from the first video stream (e.g. `25/1`, `30000/1001`), fallback 25 fps.
- Start value: the source stream/format `timecode` tag when present (e.g. `01:02:03:04`), otherwise `00:00:00:00`. Drop-frame `;` is passed through if present.
- Colour metadata/rotation: drawtext is applied after FFmpeg's automatic orientation handling.

Macro used in commands:

```text
ffmpeg -y -i {input} {burn_timecode:top-center} -c:v {codec} -b:v {bitrate} -pix_fmt yuv420p -c:a aac -b:a 192k -ar 48000 -movflags +faststart {output}
```

`{burn_timecode}` without an argument defaults to `top-center`. Supported position values: `top-left`, `top-center`, `top-right` (legacy `bottom-center`/`bottom-right` also work in custom commands).

Requires an FFmpeg build with `drawtext`/libfreetype — included in the full builds downloaded by FFBuilder.

## Subtitles

Category: **Subtitles**

### Burn sidecar subtitles (MP4)

Burns a subtitle file with the **same basename** as the input into the video. Supported sidecar extensions (case-insensitive): `.srt`, `.ass`, `.ssa`, `.vtt`, `.sub`.

Example:

```text
video.mp4 + video.srt  →  video_subbed.mp4 (subtitles burned in)
```

If no sidecar is found, the macro expands to nothing and the video is processed without subtitles. The filter uses the `subtitles=...` filter; paths are escaped for the filtergraph (including Windows drive colons). Requires an FFmpeg build with **libass** — included in FFBuilder's full builds. (The local minimal Homebrew `ffmpeg` may lack it; use **Tools → Install full FFmpeg build...**.)

### Embed subtitles as mov_text (MP4)

Copies video and audio without re-encoding and converts all embedded subtitle tracks to `mov_text`, suitable for MP4:

```bash
ffmpeg -y -i {input} -map 0:v:0? -map 0:a? -map 0:s? -c:v copy -c:a copy -c:s mov_text -movflags +faststart {output}
```

Works without libass.

### Extract first subtitle to SRT

Extracts the first embedded subtitle track as a separate `.srt` file:

```bash
ffmpeg -y -i {input} -vn -map 0:s:0? -c:s srt {output}
```

Works without libass.

## Watermark (macro)

Watermark overlay is available through the `{watermark_image}` placeholder for custom presets (the current default preset list does not include a dedicated Watermark category):

```text
ffmpeg -y -i {input} -i {watermark_image} -filter_complex "[1:v]scale=200:-1[wm];[0:v][wm]overlay=W-w-24:H-h-24[outv]" -map "[outv]" -map 0:a? -c:v {codec} -b:v {bitrate} -pix_fmt yuv420p -c:a aac -b:a 192k -ar 48000 -movflags +faststart {output}
```

The watermark image is resolved by `{watermark_image}`:

1. `~/Documents/FFBuilder/watermark.png` if present (custom logo),
2. otherwise the bundled `assets/watermark.png` (semi-transparent "FFBuilder" pill, 480×160).

The preset scales the watermark to 200 px wide (`scale=200:-1`), then overlays it on the main video and maps the main audio (`-map 0:a?`). Video is encoded with `{codec}` and `-b:v {bitrate}`.

To customize the watermark further, duplicate the preset and edit `scale=...` or the `overlay=...` offsets in the command.

## Required FFmpeg filters

| Feature | Filter | Included in full builds? |
|---|---|---|
| Timecode | `drawtext` (libfreetype) | yes |
| Subtitle burn-in | `subtitles` (libass) | yes |
| HDR → SDR | `zscale` (zimg) | yes |
| Watermark | `overlay` (built-in) | yes |

Check with **Tools → FFmpeg build information...**; missing filters are listed there. Use **Tools → Install full FFmpeg build...** to download/overwrite with the native full build.
