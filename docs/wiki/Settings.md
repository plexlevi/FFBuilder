# Settings

Open the Settings dialog with the **Settings** button in the top bar, **File → Settings...**, or `Ctrl+,` (`Cmd+,` on macOS). The dialog opens embedded in the dimmed app window with the same rounded modal backdrop and top-left close **X** as the Crop/Settings-style dialogs. Its content scrolls on smaller windows. Changes are saved immediately.

![FFBuilder — Settings](../screenshots/settings.png)

## Interface language

- **Language:** English / Magyar. Changing it applies immediately to the current windows (and rebuilds the menu bar). Saved in `language` and `language_user_set`.

## Updates

- **Automatic update check on startup** (default: on) — checks GitHub releases shortly after startup.
- **Check now** — manual update check (also available via **Tools → Check for updates...**).
- Update dialog choices: **Download**, **Later**, **Skip this version**.

## Window layout

- **Save pane and window sizes** (default: on) — remembers window size and splitter positions (including while Easy mode is active, where only the window size is saved).
- **Reset layout** — restores the factory default window size and splitter sizes:
  - window `1107×866`
  - conversion vertical splitter `520,320`
  - files/metadata splitter `260,260`
  - main splitters and template splitter defaults
- The **View** menu switches Easy/Normal mode (`Ctrl+1`/`Ctrl+2`); the chosen mode is saved as `ui_mode`.

## Preset behavior

- **Automatically apply last used preset** (default: on) — on startup applies the last used preset from settings (`last_used_preset_name`). When off, no preset is auto-applied; the default visual command is generated for the current input/output.

## Queue

- **Start queue automatically when a conversion is running** (default: on) — if a single conversion is running and you add files to the queue, the queue starts when the current conversion completes.
- **Delete original after conversion** (default: off) — after **every** successful conversion (direct **Run** and queue/Easy conversions alike), FFBuilder asks **Delete original file?** with **Yes** / **No**. The converted output is checked first and only a valid, different output allows deleting the source. If multiple conversions finish (e.g. a queue run), confirmations are stacked and processed one after another after the queue becomes idle; each can be answered individually, and when more completed conversions are waiting the dialog also shows **Yes to all** / **No to all** at the bottom. Deleted source files are also removed from the loaded file list. Failed conversions never offer deletion. Settings key: `delete_original_after_conversion`.

## Sound notification

- **On conversion complete** (default: on)
- **On conversion error** (default: on)

Plays `assets/sounds/success.wav` / `fail.wav` (macOS/Windows system audio via Qt/sound utils).

## Analysis

- **Automatic EBU analysis on file load** (default: off) — runs background loudness analysis for loaded files and patches loudness metadata (Integrated LUFS, LRA, true peak, etc.). Manual analysis is always available from the context menu / Tools.
- **Show FFmpeg console output** (default: off) — shows the optional console pane inside the Conversion tab with the live FFmpeg stderr/stdout (capped at 5000 blocks in the widget).

## Output filename

Choose the naming mode for outputs:

1. **Template suffix** (default) — uses the suffix defined by the active preset/template (e.g. `_conv`, `_720p`, `_jpg`). Empty template suffix falls back to safe `_converted` if it would overwrite the input.
2. **Custom suffix** — a fixed suffix you enter (default `_converted`; example label updates live).
3. **Numbering** — `video_001.mp4`, `video_002.mp4`, … increments automatically when files exist.

Each option shows a live example. Also stored in `output_naming_mode` / `custom_suffix`.

## Log

- **Automatically delete old log entries** (default: on) — purges conversion log entries older than the retention period at startup.
- **Delete entries older than [N] days** (default: 30; spinbox enabled only when auto-delete is checked).
- Manual management is in the **Log** tab: select + Delete, context menu **Clear all**, double-click for full FFmpeg output.

## Settings file and reset

Settings live in:

```text
~/Documents/FFBuilder/ffbuilder_settings.json
```

If the file is missing, defaults are written. Older settings are migrated once: default view becomes Easy and factory default layout values are upgraded while custom user layouts are kept. Invalid/corrupt JSON falls back to defaults. Queue state, recent files, language, Easy options and window layout are all stored here.

## Easy-mode remembered options

Easy mode saves its own selections in the settings file:
`easy_last_preset`, `easy_last_image_format`, `easy_image_scale`, `easy_resolution`, `easy_quality`, `easy_fps`, `easy_video_bitrate`, `easy_speed`, `easy_profile`, `easy_audio_codec`, `easy_audio_bitrate`, `easy_channels`, `easy_sample_rate`, `easy_loudnorm`, `easy_audio_tracks`, `easy_full_length`, `easy_trim_start`, `easy_trim_end`, `easy_faststart`.
