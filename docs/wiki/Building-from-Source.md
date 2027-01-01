# Building from Source

## Requirements

- **Python 3.10+** (CI uses Python 3.12)
- Install runtime dependencies:
  ```bash
  pip install -r requirements.txt       # PySide6
  pip install -r requirements-dev.txt   # pytest / dev tools
  ```
- **Windows:** [Inno Setup 6](https://jrsoftware.org/isdl.php) (`ISCC.exe`) for the installer build.
- **macOS:** Xcode command line tools (for codesign/packaging); optional `CODESIGN_IDENTITY` for signing.

## Run from source

```bash
python main.py
python main.py --easy
python main.py --log-level DEBUG
python main.py --fake-version 0.1.0    # simulate update check dialog
```

## Tests

```bash
python -m pytest -q
```

Tests cover bump version logic, macros/cache, command size estimator, Easy presets, parsing/queue, settings/i18n, template repository, update checker, README link updates, video concat, default presets and FFmpeg manager capabilities.

## macOS build

```bash
cd FFBuilder
RELEASE_AUTOMATION=off VERSION=1.8.0-beta bash installers/build_macos.sh
```

Outputs:
- `dist/FFBuilder.app`
- `dist/FFBuilder-<version>-macos.dmg`

### macOS env vars

| Variable | Default | Meaning |
|---|---|---|
| `VERSION` | current date / bumped version | Version put into the DMG filename / Info.plist |
| `TARGET_ARCH` | host arch (`arm64` on Apple Silicon, `x86_64` on Intel) | PyInstaller target architecture; `universal2` possible if dependencies are fat |
| `MIN_MACOS` | `10.13` | `MACOSX_DEPLOYMENT_TARGET` |
| `LEGACY_MACOS` | `0` | `1` sets older `10.12` / `x86_64` legacy defaults |
| `CODESIGN_IDENTITY` | `-` (ad-hoc; auto-detect identity if valid) | Code signing identity |
| `NOTARIZE` | `0` | `1` notarizes the app (requires credentials) |
| `RELEASE_AUTOMATION` | `ask` | `ask` / `on` / `off` — bump version, update README links, commit/tag/push |
| `BUMP_PART` | inferred/`patch` | `patch` / `minor` / `major` for bump |
| `RELEASE_CHANNEL` | inferred/`alpha` | `stable` / `alpha` / `beta` |
| `PUSH_RELEASE` | prompt in ask mode | `1` / `0` whether to push release commit+tag |

`RELEASE_AUTOMATION=on`:
1. requires a clean git worktree;
2. runs `tools/bump_version.py` to bump `app/shared/version.py`;
3. runs `tools/update_readme_links.py --tag v<version>` to update README download links;
4. commits `version.py` + `README.md` as `chore(release): v<version>`, creates tag `v<version>`;
5. optionally pushes HEAD and tag.

`tools/bump_version.py` follows semantic versioning with stable/alpha/beta channels (no numeric alpha/beta suffix; `rc` unsupported).

## Windows build

```bat
cd FFBuilder
installers\build_windows.bat
```

The batch file invokes `installers/windows/build_installer.py`, which:
1. reads `VERSION` or `app/shared/version.py`;
2. installs requirements + PyInstaller (unless `SKIP_PIP=1`);
3. builds the app with PyInstaller (`.spec` + assets/templates/UI data);
4. generates the `.ico` from iconset if needed;
5. compiles the Inno Setup installer;
6. on local (non-CI) builds updates README download links, commits them as `docs: update download links to vX` and pushes (unless `SKIP_README_UPDATE=1`; skipped automatically in CI via `CI`/`GITHUB_ACTIONS`).

### Windows env vars

| Variable | Meaning |
|---|---|
| `VERSION` | Override app version |
| `APP_NAME` | Override app name (default FFBuilder) |
| `PYTHON_EXE` | Python executable for PyInstaller |
| `SKIP_PIP=1` | Skip pip install |
| `AUTO_INSTALL_INNO=1` | Auto-install Inno Setup via winget/choco if missing |
| `ISCC` | Explicit path to `ISCC.exe` |
| `SKIP_README_UPDATE=1` | Don't update/commit/push README links after build |

Output: `dist/FFBuilder-<version>-windows-setup.exe`.

## Optional Windows build script notes

`FFBuilder.spec` is a fallback PyInstaller spec in the repo; the macOS/Windows build scripts generate/use their own spec with data files:
- `assets/`
- `app/gui_qt/ui/`
- `app/templates/default_templates/`

## CI / Release workflows

- `.github/workflows/release.yml` — triggered by tag `v*` (or manual tag input): builds macOS (macos-15 arm64) and Windows, creates the GitHub Release, attaches artifacts, verifies version matches tag, and has a README link update fallback step.
- `.github/workflows/cut-release.yml` — manual release cutter: bumps version via `tools/bump_version.py`, updates README links, commits and pushes, creating the release tag flow.

## Project layout

```text
app/
  domain/         # command parsing, macros, size estimator, file types, default command
  gui_qt/         # Qt MainWindow + mixins, Easy page, dialogs, UI files
  services/       # ffmpeg manager/binary download, metadata, hardware detector, updates
  shared/         # settings, i18n, theme, version, conversion log, utils
  templates/      # TemplateManager + default_templates/<Category>/*.json
assets/           # icons, styles, fonts, sounds, watermark, locales
installers/       # build_macos.sh, build_windows.bat, windows/build_installer.py
tools/            # bump_version.py, update_readme_links.py
docs/             # screenshots, badges, wiki
tests/            # pytest suite
main.py           # app entry point
```
