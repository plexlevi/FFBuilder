# FAQ

### Is FFBuilder an FFmpeg GUI?
Yes — it is a desktop FFmpeg front-end for Windows and macOS with presets, an editable command preview, a visual parameter editor and a persistent conversion queue.

### Does FFBuilder bundle FFmpeg?
No. FFBuilder can find an existing FFmpeg/FFprobe installation or download a full static build into `~/Documents/FFBuilder/binaries/`. The full build is recommended because it includes `libass`, `zimg/zscale` and `drawtext` needed by subtitle, HDR and timecode presets.

### Which mode starts by default?
**Easy mode**. Switch to **Normal mode** with the top-bar toggle or `Ctrl+2` (`Cmd+2` on macOS). The last chosen mode is remembered after switching.

### Can I use Easy mode with my own presets?
Yes. Easy mode has a **Presets** selector at the top listing all built-in and user presets by category. Selecting a custom preset runs its command directly and locks the Easy inspector; click a format tile to return to Easy built-in settings.

### How do I convert multiple files?
Load them in Easy mode and press **Convert**, or in Normal mode select files → right-click → **Add to queue** → **Start** (or `Shift+F5`). Queue items can be reordered, edited and persisted across restarts.

### How do I keep the original video bitrate when adding a timecode/watermark/subtitle?
Use the built-in **Timecode**, **Watermark** and **Subtitle burn** presets — they use `-c:v {codec} -b:v {bitrate}`. `{bitrate}` reads the source video bitrate and `{codec}` chooses the GPU encoder when available (fallback `libx264`).

### How does `{codec}` work?
`{codec}` / `{codec:h264}` maps to a GPU H.264 encoder (`h264_videotoolbox`, `h264_nvenc`, `h264_qsv`, `h264_amf`) if detected and present in the active FFmpeg build, otherwise `libx264`. `{codec:hevc}` and `{codec:av1}` map similarly; `{codec:libx264}` forces software.

### Which timecode positions exist?
**Top left**, **Top center** and **Top right** (Timecode presets). Timecode uses the bundled Tuffy font at 48 px, no text border, with a `black@0.3` background box. It reads the source start timecode and frame rate when available.

### How do I burn subtitles?
Name the subtitle file the same as the video (e.g. `clip.mp4` + `clip.srt`) and use **Subtitles → Burn sidecar subtitles (MP4)**. It requires an FFmpeg build with libass (`Tools → Install full FFmpeg build...`). For embedding existing subtitle tracks without re-encoding, use **Embed subtitles as mov_text (MP4)**.

### Can I change the watermark?
Yes — place your transparent PNG at `~/Documents/FFBuilder/watermark.png`; the Watermark presets use it instead of the bundled FFBuilder logo. To change size/position, duplicate a Watermark preset and edit its `scale`/`overlay` filter.

### How do I convert images?
Use the **Image** tile in Easy mode (select format in **Codec**, JPG quality, scale 10–400%). Or use the **Images** presets in Normal mode. Supported input formats: JPG/JPEG, PNG, WebP, BMP, TIF/TIFF, GIF.

### Why does image scaling use percentages?
Easy mode's Image tile scales proportionally 10–400% with aspect ratio always preserved; 100% = original size. JPG quality maps to `-q:v`; lossless formats disable the quality slider.

### How do I use hardware acceleration in my own preset?
Write `-c:v {codec}` (or `{codec:hevc}` / `{codec:av1}`). Pair it with bitrate-based encoding (e.g. `-b:v {bitrate}`) for portability across encoders.

### Why does a preset fail with "Unrecognized option" or missing filter?
Some presets require options/filters only available in full FFmpeg builds, or hardware encoders that don't support libx264-specific flags like `-crf`/`-preset`. Use the full build from **Tools → Install full FFmpeg build...**, and check **Tools → FFmpeg build information...**. For custom macros, use `{codec:libx264}` when you need libx264-specific options.

### Where are presets/settings/logs stored?
Everything is under `~/Documents/FFBuilder/`:
- `ffbuilder_settings.json` — settings, recent files, queue state, layout
- `Templates/<Category>/*.json` — presets
- `binaries/<platform>/` — downloaded FFmpeg/FFprobe
- `conversions.log` — conversion history
- `debug.log` — frozen app debug log
- `watermark.png` — optional custom watermark

### Why did FFBuilder warn about macOS 28 / Rosetta?
An Intel-only (`x86_64`) FFmpeg binary was used. FFBuilder now downloads native arm64/amd64 full builds and ignores Intel binaries on Apple Silicon. Replace old binaries with **Tools → Install full FFmpeg build...**.

### How do I update FFBuilder?
Use the update dialog (downloads/install the new version), or manually download the latest installer from GitHub Releases. Automatic update checks can be disabled in Settings.

### Can I run FFBuilder with command-line options?
Yes:
- `--easy` — start in Easy mode
- `--log-level DEBUG|INFO|WARNING|ERROR` — logging level (default WARNING)
- `--fake-version <ver>` — simulate a version for update-check testing

### Is there a command-line/batch converter?
FFBuilder is a GUI app; conversions run through its queue and use FFmpeg underneath. You can edit/copy any generated command from the preview and run it directly with FFmpeg if needed.
