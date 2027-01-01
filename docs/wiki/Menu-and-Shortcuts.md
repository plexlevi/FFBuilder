# Menu & Shortcuts

The menu bar appears in the macOS system menu bar at the top of the screen and at the top of the window on Windows (Qt native menu bar). Menu items enable/disable automatically based on loaded files, queue contents and whether a conversion is running.

## File

| Item | Shortcut | Description |
|---|---|---|
| Open files... | `Ctrl+O` / `Cmd+O` | Choose video/audio/image files to add |
| Recent files ▸ | — | Up to 10 recently loaded files; click to reopen, missing files warn and are removed; **Clear recent files** |
| Clear file list | — | Remove all files from the list (files on disk are untouched) |
| Settings... | `Ctrl+,` | Open Settings dialog (on macOS available in app menu via Preferences role) |
| Quit | `Ctrl+Q` | Close FFBuilder (saves layout/queue) |

## Edit

| Item | Shortcut | Description |
|---|---|---|
| Copy command | `Ctrl+Shift+C` | Copy the current FFmpeg command (with `-y`) to the clipboard |
| Delete selected file | — | Remove selected file(s) from the list |

## View

| Item | Shortcut | Description |
|---|---|---|
| Easy mode | `Ctrl+1` | Switch to Easy mode |
| Normal mode | `Ctrl+2` | Switch to Normal mode |
| Conversion tab | `Ctrl+3` | Show Conversion tab (switches to Normal if needed) |
| Queue tab | `Ctrl+4` | Show Queue tab |
| Presets tab | `Ctrl+5` | Show Presets tab |
| Log tab | `Ctrl+6` | Show Log tab |
| Language ▸ | — | English / Magyar — switches UI language immediately, rebuilds menu bar |

## Presets

| Item | Shortcut | Description |
|---|---|---|
| New preset... | `Ctrl+N` | Create a new template in the current category |
| Import presets... | `Ctrl+Alt+I` | Import FFBuilder XML export into the current category |
| Export selected preset... | `Ctrl+Shift+E` | Export selected preset(s) to XML |

## Queue

| Item | Shortcut | Description |
|---|---|---|
| Run / Convert | `F5` | Easy mode: Convert; Normal mode: Run command; toggles Stop while running |
| Add selected files to queue | `Ctrl+Alt+Q` | Queue selected/current files with the active preset/command and show Queue tab |
| Start queue | `Shift+F5` | Start processing waiting queue items |
| Stop | `Ctrl+Shift+X` | Stop the running conversion/queue job |
| Clear queue | — | Remove all queue items (when not running) |
| Clear finished items | — | Remove Done/Skipped items |

## Tools

| Item | Shortcut | Description |
|---|---|---|
| Audio analysis | `Ctrl+Shift+L` | Analyze selected file(s) or open analysis dialog |
| Audio swap... | `Ctrl+Alt+S` | Open Audio swap dialog for selected video(s) |
| Visual editor... | `Ctrl+Alt+V` | Open visual FFmpeg parameter editor |
| Detect content aspect ratio... | — | Detect visible content rectangle/real aspect ratio of selected video(s) with black or blurred bars |
| FFmpeg build information... | — | Show active FFmpeg path/version/architecture + filter availability (`zscale`, `subtitles`, `drawtext`) |
| Install full FFmpeg build... | — | Download/install a full native FFmpeg build into `~/Documents/FFBuilder/binaries/` |
| Check for updates... | — | Manual update check |

## Help

| Item | Description |
|---|---|
| User manual | Open README on GitHub |
| GitHub releases | Open the releases page |
| About FFBuilder | Version/about dialog with GitHub link |

## Editor shortcuts

Standard text editing keys work in the command preview and all text fields (`Ctrl+C/V/X/Z/Y`, etc.), including the context menu in the command preview (Undo/Redo/Cut/Copy/Paste/Clear/Copy command). In file and queue lists, `Delete`/`Backspace` removes selected rows. `Delete` in the Log tab removes selected log entries.

On macOS, `Ctrl` shortcuts map to the Command (`⌘`) key.
