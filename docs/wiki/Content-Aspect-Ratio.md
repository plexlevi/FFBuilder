# Content Aspect Ratio Detection

Videos are often stored in a larger canvas with black or blurred pillarbox/letterbox bars. The *real/visible* aspect ratio is the aspect ratio of the sharp content rectangle, not the stored frame size.

FFBuilder can detect it automatically for videos with:

- **black bars** (pillarbox left/right or letterbox top/bottom),
- **blurred/extended side or top/bottom backgrounds** (the boundary between sharp content and blurred background is detected via strong edge lines).

## From the app

1. Load one or more video files.
2. Select the file(s) in the list.
3. Open **Tools → Detect content aspect ratio...**

The analysis runs in the background (the UI stays responsive and the status bar shows progress for multiple files). The result dialog shows for each video:

```text
filename.mp4
  Source: 1280x720
  Content: 405x720 at x=438 y=0
  Bars: L438 R437 T0 B0 (black-bars)
  Real AR: 0.5625  (9:16)
  Crop filter: crop=405:720:438:0
```

The text is selectable so you can copy the crop filter or numbers directly.

Click **Insert crop** next to **OK** to insert the crop automatically into the current command preview:
- If the command has no video filter yet, `-vf "crop=w:h:x:y"` is inserted before the output path.
- If it already has a `-vf` chain, the crop is prepended to it (installed `crop=` is replaced).
- If it uses a `-filter_complex` chain starting with `[0:v]`, crop is added at the start of that chain.
- If the command uses `-c:v copy` / `-c copy`, video copy is replaced by the detected `{codec}` (or `libx264`), audio stays copied, so the crop can actually be rendered.
- In Easy mode the app switches to Normal mode so you can see/edit/run the modified command.

## From the command line

A standalone helper is included:

```bash
python tools/detect_content_aspect.py video1.mp4 video2.mp4
python tools/detect_content_aspect.py --json video.mp4
```

Example output:

```text
video.mp4: 1280x720 -> content 405x720 at x=438 y=0 | AR 0.5625 (9:16) | bars L438 R437 T0 B0 | crop=405:720:438:0 | black-bars
```

Optional explicit binaries: `--ffmpeg /path/to/ffmpeg --ffprobe /path/to/ffprobe`.

## How it works

1. Probes width/height/duration/rotation of the first video stream (ffprobe).
2. Samples 5 frames (10%, 30%, 50%, 70%, 90% of duration) scaled to 320 px wide grayscale.
3. Computes per-column and per-row average luminance and detail energy (horizontal/vertical gradients).
4. **Black bars:** columns/rows with near-black average luminance are trimmed.
5. **Blurred bars:** looks for a symmetric pair of strong straight edge peaks around the center — the sharp-content/blurred-background boundary — separately for horizontal and vertical bars. Flat/blurred rows/columns without such boundary lines are kept full size.
6. Maps the detected rectangle back to source pixels and computes:
   - decimal AR = `content_width / content_height`
   - simplified ratio (and common-ratio label like `9:16`, `3:4`, `16:9` when within 1.5%)
   - a ready-to-use FFmpeg `crop=w:h:x:y` filter.

## Notes and limitations

- Results can be off by a few pixels due to frame scaling/rounding; the common ratio label helps identify intended formats (9:16, 3:4, 4:5, 2:3, 1:1, 16:9, …).
- Content is assumed to be mostly centered (typical for pillarbox/letterbox). Unusual off-center layouts or heavily moving/transitional scenes may need manual verification.
- Rotation metadata is accounted for; videos with changing aspect or picture-in-picture may need checking multiple scenes.
- The resulting `crop=...` filter can be pasted into a custom command preview or preset, e.g.:
  ```text
  ffmpeg -y -i {input} -vf "crop=405:720:438:0" -c:v {codec} -b:v {bitrate} -c:a copy {output}
  ```
