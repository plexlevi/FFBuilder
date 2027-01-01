# Hardware & FFmpeg

## GPU acceleration

FFBuilder detects the GPU once at startup and shows it in the top bar (e.g. `Apple M5 Pro -> Apple VideoToolbox` or `... -> CPU encoding`).

| Platform | GPU | Encoder |
|---|---|---|
| macOS | Apple Silicon / Intel | VideoToolbox (`h264_videotoolbox`, `hevc_videotoolbox`, `prores_videotoolbox`) |
| Windows | NVIDIA | NVENC (`h264_nvenc`, `hevc_nvenc`, `av1_nvenc`) |
| Windows | Intel | QuickSync (`h264_qsv`, `hevc_qsv`, `av1_qsv`) |
| Windows | AMD | AMF (`h264_amf`, `hevc_amf`, `av1_amf`) |
| Any | no GPU / unsupported | CPU (`libx264`, `libx265`, `libsvtav1`, …) |

- **Easy mode** uses the detected hardware profile for its Video codec selection and shows the GPU status in the footer.
- **Presets/custom commands** can use the `{codec}` / `{codec:hevc}` / `{codec:av1}` placeholders to map automatically to a GPU encoder or CPU fallback; `{codec:libx264}` forces a specific encoder.
- Hardware detection is cached and verified against `ffmpeg -encoders`, so FFBuilder never selects an encoder the active FFmpeg build does not have.
- On macOS, AudioToolbox's `aac_at` is used for AAC when available.

## FFmpeg builds

FFBuilder can use:
1. Its own binaries in `~/Documents/FFBuilder/binaries/<platform>/` (highest priority, if runnable on this CPU architecture),
2. FFmpeg/FFprobe on `PATH` or standard locations (Homebrew, WinGet, Chocolatey, Scoop, `/usr/local`, `/opt/homebrew`, …).

### Full build vs minimal/system build

Some presets need optional filters/libraries:

| Filter / feature | Used by | Library |
|---|---|---|
| `zscale` | HDR / Dolby Vision → SDR tone mapping | zimg |
| `subtitles` | Subtitle burn-in | libass |
| `drawtext` | Timecode burn-in | libfreetype |
| `overlay` | Watermark | built-in |

A **full FFmpeg build** includes all of them. FFBuilder's fallback downloads:

- **macOS:** [Martin Riedl's FFmpeg Build Server](https://ffmpeg.martin-riedl.de/) latest release — native **arm64** on Apple Silicon / **amd64** on Intel; static build with libass, zimg, freetype, fontconfig, harfbuzz, x264/x265, VideoToolbox/AudioToolbox and more.
- **Windows:** [BtbN FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds/releases) full GPL static zip (`ffmpeg-master-latest-win64-gpl.zip`) — includes libass, zimg, freetype, hardware encoders. Windows package managers: `winget Gyan.FFmpeg`, `choco ffmpeg-full`, `scoop ffmpeg`.
- **Linux:** johnvansickle static amd64 build.

If a package-manager FFmpeg lacks `zscale`/`subtitles`/`drawtext`, FFBuilder detects it and falls back to downloading the full static build into its own binaries folder.

### Why native arm64 matters (macOS 28 / Rosetta)

Apple is removing general Rosetta 2 translation in **macOS 28**. macOS 26.4+ shows *"App Update Required — includes a component that will not open in macOS 28"* when an app runs an Intel-only (`x86_64`) helper through Rosetta.

- FFBuilder's app itself is built for arm64.
- Old evermeet.cx static FFmpeg builds were Intel-only and caused this warning when FFBuilder launched them.
- FFBuilder now downloads the native arm64 Martin Riedl build and **ignores Intel-only binaries on Apple Silicon**. The macOS FFmpeg installer still works, but existing Intel binaries in `~/Documents/FFBuilder/binaries/macos/` should be replaced via **Tools → Install full FFmpeg build...**.

### Tools menu functions

- **FFmpeg build information...** — shows the active path, version, architecture (`arm64`/`x86_64`), and ✓/✗ for `zscale`, `subtitles/libass`, `drawtext`; warns if the binary is Intel-only under Rosetta or missing filters.
- **Install full FFmpeg build...** — opens the installer in full-build mode, downloads the native full build into FFBuilder's binaries folder, overwrites old binaries and refreshes the app's active binary paths immediately.

### Verifying manually

```bash
ffmpeg -hide_banner -version
ffmpeg -hide_banner -filters | grep -E "zscale|subtitles|drawtext"
ffmpeg -hide_banner -encoders | grep -E "videotoolbox|nvenc|qsv|amf"
```

Windows PowerShell equivalent:

```powershell
ffmpeg -hide_banner -filters | Select-String "zscale|subtitles|drawtext"
```

### Hardware encoder notes

- `-b:v {bitrate}` works across software and hardware H.264/HEVC/AV1 encoders; libx264-specific options (`-preset medium`, `-crf`, `-x264-params`) are not portable to all hardware encoders.
- GPU encoders trade a bit of compression efficiency for speed — if you need maximum quality at a specific bitrate/CRF, force `{codec:libx264}` in a custom preset.
- VAAPI on Linux is not auto-substituted by `{codec}` because it needs a hwupload/device filter chain; it falls back to software.
