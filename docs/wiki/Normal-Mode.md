# Normal Mode

Normal mode is the full editor. Switch to it with the **Normal** button in the top bar or `Ctrl+2` (`Cmd+2` on macOS).

![FFBuilder — Normal mode](../screenshots/normal-mode.png)

## Conversion tab

The Conversion tab is the main workspace. Its vertical splitter separates the **Files + File metadata** area from the **Command preview + Output** area; drag the splitter grip to resize.

### Files list

- Add files with **Open** (`Ctrl+O`), drag & drop, or the file context menu.
- Each row is a rich card with thumbnail, filename, codec/resolution/FPS metadata, file size and **Estimated out** size.
- Click a row to load its metadata and command; multiple files can be selected.
- Drag rows to reorder the list.
- Right-click a file for:
  - **Add to queue** — adds selected file(s) to the queue using the active preset/command.
  - **Concatenate selected videos → Keep originals / Delete originals after concatenation** — stream-copy concatenation of two or more selected videos into a `_concat` file; the concatenation list file is cleaned up when the queue item is removed.
  - **Audio swap...** — open the audio replacement dialog for selected video(s).
  - **Play** — open the file in the default system player.
  - **Open folder** — open the source folder.
  - **Audio analysis** — analyze loudness/audio for the selected file(s).
  - **Save chart** — save loudness graph PNG(s).
  - **Delete selected** — remove from the list (does not delete source files).
  - **Clear all** — clear the whole list.

### File metadata

The table displays the selected file's metadata in two side-by-side columns:
- Left: Path, Size, Duration, Title, Date, Encoder, Comment, Resolution, Video bitrate, and other stream fields.
- Right: Audio codec, bitrate, sample rate, bit depth, channels, layout, language, title, LUFS etc.
- Right-click the table for **Copy** and **Save file info as TXT**.
- When a file is analyzed, loudness values are patched into the metadata.

### Presets dropdown

The **Presets** button in the files header opens the category → preset menu of all built-in and user presets. Choosing a preset:
- sets it as active (bold command preview with accent border),
- updates output container/extension and output path,
- remembers it as last used preset (when *Automatically apply last used preset* is enabled).

Right next to the preset button is **Recalculate**: it re-applies/rebuilds the selected preset for the currently selected video, re-probing `{bitrate}` and re-detecting `{codec}` (and updates the output path). If no preset is active but the command was edited manually, it resolves any placeholders in that command for the selected video.

You can also select presets in the **Presets** tab and double-click one to apply it.

### Command preview

The editable command preview shows the exact FFmpeg command for the selected input, output and preset. It is always the ground truth.

- **Automatic mode:** while a preset is active and not manually edited, changing input/output paths updates the command automatically.
- **Manual editing:** typing directly in the preview switches to manual mode — the command becomes primary; changing the selected file/output remaps only the input and output paths inside your edited command.
- **Visual editor...** opens the visual parameter editor (see below).
- **Default state** resets the command to `ffmpeg -y -hwaccel auto -i {input} -c:v {codec} {output}` (with actual input/output paths when a file is selected). The same command is used when no preset is active, e.g. when **Automatically apply last used preset** is disabled.
- Right-click the preview for Undo/Redo/Cut/Copy/Paste/Clear and **Copy command** (`Ctrl+Shift+C`).
- Invalid/empty commands are caught by validation before running.

### Visual editor

![FFBuilder — Visual editor](../screenshots/visual-editor.png)

The Visual editor builds an FFmpeg command from parameter rows grouped by sections. Tick a parameter to enable it, set its value, and the command preview updates live. Press the `?` button next to a parameter for built-in help/examples; **Default state** resets the editor.

**FFBuilder variables in the Visual editor:**
- In the **`-c:v`** codec dropdown, the top options are `{codec}`, `{codec:hevc}`, `{codec:av1}`, `{codec:prores}`, `{codec:dnxhd}` and `{codec:cpu}`. They are kept as variables in the generated command, so the actual encoder is chosen automatically from the active FFmpeg build when running (GPU encoder if available, otherwise software fallback).
- In bitrate fields (**`-b:v`**, `-maxrate`, `-bufsize`, `-minrate`), the `{bitrate}` example chip/placeholder inserts the source video's bitrate — resolved separately for each input file at run/queue time.
- Clicking a `{codec...}` / `{bitrate}` example chip in the `?` help dialog fills the field with the variable.
- Any other explicit codec value already present in a command is preserved in the dropdown instead of being lost when opening the editor.

You can open the Visual editor:
- from the Conversion tab button, or
- inside the preset editor (to generate a command and save it as a preset).

### Interactive crop editor

The **Crop** button right next to **Visual editor...** opens an interactive crop view of the selected video/image:

- **Keep centered** is checked by default: resizing with any handle (or changing Width/Height/Aspect ratio) scales the crop symmetrically and keeps the rectangle in the center of the frame. Dragging inside the box (or drawing a new rectangle) unlocks it and switches to free positioning; checking it again recenters the crop.
- Drag the crop rectangle to move it, drag its corner/edge handles to resize, or click and drag outside it to draw a new rectangle.
- **Aspect ratio** lets you lock `16:9`, `9:16`, `4:3`, `3:4`, `1:1`, **Original** or leave it **Free**.
- `X`, `Y`, **Width** and **Height** spin boxes show/accept exact source-pixel values (width/height stay even for safe yuv420p encoding).
- The **Output preview** panel shows live how the cropped video will look, together with the resulting `crop=w:h:x:y` filter string. Scroll the mouse wheel over it to zoom (up to 16×, anchored at the cursor), drag with the mouse to pan while zoomed, and double-click to reset zoom/pan.
- **Add** inserts or replaces the crop in the command preview (prepends to an existing `-vf` chain, inserts before the output when there is no video filter, and replaces `-c:v copy` with the active `{codec}` so the crop can be rendered). **Cancel** closes without changing the command.

### Simple video cutter

The **Video cut** (**Vágás**) button sits to the left of **Crop** (right of **Visual editor...**) and opens a lightweight cutter for the selected video:

- **Editor-style timeline** with V1 track, top time ruler, playhead and a filmstrip of fixed-width thumbnails — click/drag to seek; the preview frame starts loading immediately while you drag the playhead (fast seek + scaled preview, no need to release the mouse). Thumbnails are generated on demand for the visible timeline range with fast input seeking (and cached from preview frames while scrubbing), so long videos open quickly and zooming in loads more detail instead of stretching a single image.
- **Playhead follow + zoom:** the playhead moves normally across the timeline; when it leaves the visible range (e.g. while shuttling, stepping frames or dragging the playhead past the edge), the view **follows it page-by-page** so it becomes visible again. Dragging the playhead to/beyond the left or right edge auto-scrolls continuously while the mouse button is held. Zoom with the **mouse wheel** or a **touchpad pinch gesture** (up to 64×, anchored at the cursor). Two-finger vertical touchpad scrolling is ignored (it does not zoom); two-finger horizontal swipe can still pan. Use **Shift+scroll**, **middle-mouse drag**, or the horizontal scrollbar to pan the visible range. Zooming fully out resets to the whole video.
- **Split at playhead** cuts the segment under the playhead; the **active segment always follows the playhead** as you scrub, shuttle or step frames. Click a segment on the timeline to select it, drag its edges to trim it individually, and use the compact toolbar **↑ / ↓** buttons to reorder the output sequence or **Delete segment** to remove it.
- **Keyboard shortcuts:** `J` / `K` / `L` = shuttle (rewind / stop / forward; press `J` or `L` again to double the speed up to 8×), **hold `K` + `L` / `J`** = step exactly one frame forward/backward (using the video's FPS), `B` = split at playhead, `X` = delete the selected segment (press `X` again right away to restore it).
- **Precise cut** checkbox (unchecked by default): off = **fast copy** with the FFmpeg concat demuxer and `-c copy` (no re-encode, keyframe-accurate, quickest); on = frame-accurate `trim`/`atrim` + `concat` filters with libx264/AAC re-encoding.
- **Apply** generates the FFmpeg command and inserts it into the normal command preview (manual mode), just like any other conversion — edit the output path/format, then **Run** or add it to the queue normally.

### Output and run

- **Output** — output path with **Browse** and the container format selector (`mp4`, `mkv`, `mov`, `mp3`, `wav`, `jpg`, `png`, …). The format description appears next to it.
- If the output file already exists, FFBuilder asks: **Overwrite**, **Create new name** (automatic numbering `_001`, `_002`, …) or **Skip**.
- **Run** (`F5`) starts the conversion; while running it becomes **Stop** (`Ctrl+Shift+X`). The progress bar and status line show current file, progress, speed and ETA.
- Optional **FFmpeg console** output can be shown via **Settings → Show FFmpeg console output**.
- Completed conversions are added to the conversion log.

## Tabs

- **Conversion** (`Ctrl+3`) — files, metadata, command preview, output, run.
- **Queue** (`Ctrl+4`) — batch queue; see [Queue](Queue.md).
- **Presets** (`Ctrl+5`) — preset library; see [Presets](Presets.md).
- **Log** (`Ctrl+6`) — conversion history.

## Log tab

Shows completed conversion history with timestamp, input, output and status (Success / Error / Stopped), colored by result.

- Double-click a row to open the **FFmpeg output** dialog with the full console output (copy button included).
- Right-click or use **Delete** / **Delete selected** to remove entries; context menu also has **Clear all**.
- Log is persisted to `~/Documents/FFBuilder/conversions.log` (JSON Lines).
- **Settings → Log** controls automatic deletion of entries older than N days (default 30 days).

## Status bar

The bottom status bar shows file count, loudness/EBU progress, current status messages and the **Run** button on the Conversion tab. Hover messages and transient statuses appear next to the progress bar.
