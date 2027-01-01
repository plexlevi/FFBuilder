# Installation & Updates

## Windows

1. Download **`FFBuilder-<version>-windows-setup.exe`** from the [latest release](https://github.com/plexlevi/FFBuilder/releases).
2. Run the installer. If SmartScreen shows *Windows protected your PC*, click **More info → Run anyway** (the installer is not code-signed).
3. On first launch, if FFmpeg/FFprobe is not found, the **FFmpeg installer** opens automatically and offers to install a full build.
4. To uninstall: **Settings → Apps → Installed apps → FFBuilder → Uninstall** (or Start menu → *Uninstall FFBuilder*).

> Windows 11 on ARM is supported: the x64 build runs under Windows x64 emulation and the installer accepts x64 and ARM64 Windows 11.

### Windows FFmpeg build

The fallback download uses the **BtbN full GPL** static build (includes `libass`, `zimg/zscale`, `drawtext/libfreetype` and hardware encoders). Package-manager installations use `winget` (`Gyan.FFmpeg`), Chocolatey (`ffmpeg-full`) or Scoop (`ffmpeg`).

## macOS

1. Download **`FFBuilder-<version>-macos.dmg`** from the latest release (Apple Silicon / arm64).
2. Open the DMG and drag **FFBuilder.app** into **Applications**.
3. On first launch macOS Gatekeeper may block the app:
   - **System Settings → Privacy & Security → Open Anyway**, or
   - right-click the app → **Open**, or run:
     ```bash
     xattr -dr com.apple.quarantine /Applications/FFBuilder.app
     ```

### macOS FFmpeg build (arm64 / amd64)

From **Tools → Install full FFmpeg build...** FFBuilder downloads a native full build from [Martin Riedl's FFmpeg Build Server](https://ffmpeg.martin-riedl.de/) (`arm64` on Apple Silicon, `amd64` on Intel) into:

```text
~/Documents/FFBuilder/binaries/macos/
```

This build includes `libass` (subtitle burn-in), `zimg/zscale` (HDR → SDR), `drawtext/libfreetype` (timecode), plus VideoToolbox/AudioToolbox. On Apple Silicon an Intel-only (`x86_64`) FFmpeg binary is ignored automatically, so FFBuilder won't trigger the macOS 28 Rosetta warning.

Older FFmpeg downloads (e.g. evermeet.cx) were Intel-only. If you have such binaries in `~/Documents/FFBuilder/binaries/macos/`, run **Tools → Install full FFmpeg build...** to replace them, or delete those two files.

### FFmpeg build checks

- **Tools → FFmpeg build information...** shows the active `ffmpeg` path, version, architecture and whether the optional filters are available:
  - `zscale` — HDR → SDR tone-mapping preset
  - `subtitles / libass` — subtitle burn-in preset
  - `drawtext` — timecode burn-in preset
- **Tools → Install full FFmpeg build...** always downloads a full native build into FFBuilder's own binaries folder and switches to it immediately.
- Binaries in `~/Documents/FFBuilder/binaries/<platform>/` take priority over system FFmpeg. If a package-manager FFmpeg lacks required filters, FFBuilder detects it and offers/falls back to the full static download.

## Updates

- **Automatic update check:** enabled by default; can be disabled in **Settings → Updates**.
- When a newer version is found, the dialog offers **Download**, **Later** or **Skip this version**.
  - On macOS the DMG is downloaded and the updated app is installed to `/Applications`, then relaunched.
  - On Windows the installer is downloaded and opened.
- Manual check: **Settings → Check now**, or **Tools → Check for updates...**.

## Requirements

- **Windows:** Windows 10/11 x64 (Windows 11 ARM via x64 emulation).
- **macOS:** Apple Silicon (arm64); Intel Macs can use the `amd64` full FFmpeg build via the manager.
- **FFmpeg/FFprobe** — installed automatically if missing; otherwise an existing installation on `PATH` or standard locations is used.
- **Internet connection** only for installation/update checks and FFmpeg download.

## Where FFBuilder stores its data

| Path | Contents |
|---|---|
| `~/Documents/FFBuilder/ffbuilder_settings.json` | All settings, recent files, saved queue, window layout |
| `~/Documents/FFBuilder/Templates/<Category>/*.json` | User presets and seeded built-in presets |
| `~/Documents/FFBuilder/binaries/<platform>/` | FFmpeg/FFprobe downloaded by FFBuilder |
| `~/Documents/FFBuilder/conversions.log` | Conversion history (JSON Lines) |
| `~/Documents/FFBuilder/debug.log` | Debug log written by frozen app builds |
| `~/Documents/FFBuilder/watermark.png` | Optional custom watermark PNG |
