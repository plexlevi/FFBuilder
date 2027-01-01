# FFBuilder Wiki

Welcome to the **FFBuilder** manual — a desktop FFmpeg GUI for Windows and macOS.

FFBuilder combines a friendly **Easy mode** with a full **Normal mode** editor, a persistent conversion queue, a built-in preset library, audio analysis/swap tools and GPU-aware encoding.

![FFBuilder — Easy mode](../screenshots/easy-mode.png)

## Getting started

1. [Installation & Updates](Installation-and-Updates.md) — install on Windows/macOS, first launch, full FFmpeg builds, updates.
2. [Easy Mode](Easy-Mode.md) — the quick converter view (default startup mode).
3. [Normal Mode](Normal-Mode.md) — conversion tab, metadata, command preview, visual editor, presets, log.
4. [Queue](Queue.md) — batch conversions, reordering, collisions, persistence.
5. [Presets](Presets.md) — built-in categories and managing your own presets.
6. [Images](Images.md) — image conversion, formats, scaling and quality.
7. [Overlays: Timecode, Subtitles, Watermark](Overlays.md) — burn-in tools.
8. [Audio Tools](Audio-Tools.md) — loudness/audio analysis and the audio swap dialog.
9. [Advanced: Commands & Placeholders](Advanced-Commands.md) — custom FFmpeg commands and template macros.
10. [Hardware & FFmpeg](Hardware-and-FFmpeg.md) — GPU acceleration, `{codec}`, full FFmpeg builds and Rosetta.
11. [Settings](Settings.md) — every option in the Settings dialog and where data is stored.
12. [Menu & Shortcuts](Menu-and-Shortcuts.md) — complete menu reference and keyboard shortcuts.
13. [Building from Source](Building-from-Source.md) — macOS/Windows builds, release automation, tests.
14. [Content Aspect Ratio Detection](Content-Aspect-Ratio.md) — detect real AR / crop filter for pillarbox/letterbox videos.
15. [Troubleshooting](Troubleshooting.md) — common problems and fixes.
16. [FAQ](FAQ.md) — quick answers.

## Key concepts

- **Preset / template**: a named FFmpeg command with placeholders (`{input}`, `{output}`, …). Presets live in `~/Documents/FFBuilder/Templates/<Category>/*.json`.
- **Normal mode**: full editor with editable command preview. **Easy mode**: curated format tiles and inspector plus the full preset selector.
- **Queue**: a list of conversion jobs that survives app restarts; jobs can be edited, reordered, moved to another output folder or deleted.
- **FFmpeg build**: FFBuilder can use an existing system FFmpeg or download a full static build into `~/Documents/FFBuilder/binaries/` (which has priority over system installations).
- **Data folder**: everything FFBuilder stores — settings, templates, downloaded binaries, logs, optional custom watermark — lives under `~/Documents/FFBuilder/`.
