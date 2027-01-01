# Troubleshooting

## FFmpeg is missing / conversion doesn't start

- On first launch if FFmpeg/FFprobe is absent, FFBuilder opens its **FFmpeg installer** automatically.
- Run **Tools → Install full FFmpeg build...** to download a full static build into `~/Documents/FFBuilder/binaries/<platform>/`.
- Check the active binary path with **Tools → FFmpeg build information...**.
- If you already have FFmpeg, ensure `ffmpeg` and `ffprobe` are on `PATH` or in a standard location.

## "Missing zscale / subtitles / drawtext" in build information

Your current FFmpeg build lacks optional filters needed by some presets:

- `zscale` → HDR / Dolby Vision → SDR preset
- `subtitles` (libass) → subtitle burn-in
- `drawtext` (libfreetype) → timecode burn-in

Use **Tools → Install full FFmpeg build...** — it downloads a full build and FFBuilder switches to it immediately. Alternatively install a full build manually and put it in the FFBuilder binaries folder.

## macOS: "App Update Required — includes a component that will not open in macOS 28"

This is macOS's Rosetta deprecation warning, triggered when a process uses an **Intel-only (`x86_64`)** component.

- Cause: an old Intel-only FFmpeg binary (e.g. evermeet.cx build) was downloaded into `~/Documents/FFBuilder/binaries/macos/`, and FFBuilder launched it via Rosetta.
- Fix: update FFBuilder (it now downloads the native arm64 full build and ignores Intel binaries on Apple Silicon), then use **Tools → Install full FFmpeg build...** to overwrite the old binaries with native arm64 ones.
- Alternatively delete:
  ```bash
  rm ~/Documents/FFBuilder/binaries/macos/ffmpeg ~/Documents/FFBuilder/binaries/macos/ffprobe
  ```
- Verify in Terminal:
  ```bash
  lipo -archs ~/Documents/FFBuilder/binaries/macos/ffmpeg
  ```
  Expected: `arm64`.

## macOS: app won't open ("damaged" / unidentified developer)

The app is not notarized/code-signed with an Apple Developer ID. Allow it:

- **System Settings → Privacy & Security → Open Anyway**, or right-click app → **Open**, or:
  ```bash
  xattr -dr com.apple.quarantine /Applications/FFBuilder.app
  ```

## Windows: SmartScreen warning

The installer is not code-signed. Click **More info → Run anyway**.

## Conversion fails / wrong command

- Open the **Log** tab, double-click the failed entry to read the full FFmpeg output.
- Enable **Settings → Show FFmpeg console output** to see live FFmpeg stderr.
- Validate placeholders: unresolved `{...}` shows *The command has unresolved placeholders*.
- Check paths with spaces/quotes: FFBuilder quotes automatically, but manual commands with unusual shell syntax may need explicit quoting.
- If the output path equals the input path, FFBuilder refuses to silently overwrite the source in automatic naming; use a different suffix/format.

## Queue item is "Deferred"

The output file already exists. Start the queue again and choose:
- **Overwrite**,
- **Create new name** (auto-numbered),
- **Skip**.

## Queue doesn't start automatically

Enable **Settings → Queue → Start queue automatically when a conversion is running**. When enabled, adding files to the queue while a single conversion is running schedules the queue to start after it finishes.

## Russian/Unicode or special characters in paths

Paths are quoted for FFmpeg automatically. For `subtitles` burn-in and filter paths, FFBuilder escapes filtergraph-sensitive characters (`:`, `'`, backslashes) when expanding `{burn_subtitles}`; check the Log if a custom path still fails and copy the subtitle next to the video with a matching basename.

## Sudden layout/settings issue

- **Settings → Reset layout** restores the default window size and splitters.
- Delete `~/Documents/FFBuilder/ffbuilder_settings.json` to reset all settings (templates/binaries/logs remain).
- Settings from older versions are migrated once to default Easy mode and new defaults; custom layouts are preserved.

## Presets missing / outdated

Built-in presets are seeded to `~/Documents/FFBuilder/Templates/`. FFBuilder updates unmodified built-in presets automatically on startup; user-modified or deleted ones are preserved. To force a clean re-seed of a category, delete the category folder and the `.seeded_default_templates` marker in `~/Documents/FFBuilder/Templates/` and restart.

## Finding logs

- Conversion history: `~/Documents/FFBuilder/conversions.log` (JSON Lines; newest entries shown first in Log tab).
- Frozen app debug log: `~/Documents/FFBuilder/debug.log`.
- Run from source with `python main.py --log-level DEBUG` for terminal debug output.

## Enabling debug logging in source

```bash
python main.py --log-level DEBUG
```

`--fake-version 0.1.0` simulates an outdated version to test the update dialog without publishing a release.
