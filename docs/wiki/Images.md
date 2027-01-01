# Images

FFBuilder converts common image formats both from the built-in **Images** presets (Normal mode) and from the **Image** tile in Easy mode.

Supported inputs (files picker/DnD): `.jpg`, `.jpeg`, `.jpe`, `.png`, `.webp`, `.bmp`, `.tif`, `.tiff`, `.gif`.

## Easy mode — Image tile

![FFBuilder Easy mode — Image](../screenshots/easy-mode-image.png)

1. Load one or more images (or even a video — the first frame can be extracted).
2. Click the **Image** tile.
3. Choose the output format in **Codec**: `JPG`, `PNG`, `GIF`, `BMP`, `TIFF`.
4. Adjust:
   - **Resolution** — percentage scale from **10% to 400%**, default **100%**. Aspect ratio is always preserved (`scale=trunc(iw*factor/2)*2:-2`). 100% means no scaling filter.
   - **Quality** — JPEG quality only: slider 0–100% mapped to FFmpeg `-q:v` 2 (best) … 31 (smallest).
5. Output file gets a format suffix: `_jpg`, `_png`, `_gif`, `_bmp`, `_tiff`.

For images, the Audio and Time / Trim sections are inactive; only the Video section (Codec, Resolution, Quality) and Output are usable. The estimated output size updates per format and scale percentage.

The selected image format/scale (`easy_image_scale`) is remembered between sessions; the last selected image format is restored when switching back to the Image tile.

## Normal mode — Images presets

Select the **Images** category in the Presets tab:

| Preset | Command behaviour | Output |
|---|---|---|
| JPG (High quality) | `-frames:v 1 -q:v 2` | `_jpg.jpg` |
| JPG (Compact) | `-frames:v 1 -q:v 5` | `_jpg.jpg` |
| PNG (Lossless) | `-frames:v 1 -c:v png` | `_png.png` |
| GIF | `-frames:v 1` | `_gif.gif` |
| BMP | `-frames:v 1` | `_bmp.bmp` |
| TIFF | `-frames:v 1` | `_tiff.tiff` |

You can also choose image containers (`jpg`, `png`, `webp`, `bmp`, `tiff`, `gif`) in the Normal mode output format selector. WebP requires an FFmpeg build with `libwebp`; if your build lacks it, FFmpeg reports the encoder error in the log/console.

## Metadata and estimates

- Images show codec (`JPEG` / `MJPEG`, `PNG`, `BMP`, `GIF`, `TIFF`, `WebP`), resolution and file size; meaningless video fields like FPS, duration and audio are hidden/empty.
- Output size estimation understands image formats: JPEG uses `-q:v`/quality, PNG/GIF/BMP/TIFF use per-pixel formulas, scaling adjusts pixel count. For matching format/scale it reuses the source size.
- Both Easy and Normal estimates take image outputs into account (Normal uses `command_size_estimator`).

## Notes

- An image input has no audio; audio options are ignored.
- `-frames:v 1` writes a single frame; selecting a video file with an image preset extracts its first frame.
- For animated GIF conversion from a video use the **Basic Video → GIF from video** preset (palette-based, 15 fps, 480 px wide).
