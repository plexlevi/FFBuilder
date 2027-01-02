# Queue

The **Queue** tab converts multiple files one after another using the active preset/command or individually edited commands. It is the same queue engine used by Easy mode's **Convert** and by audio swap / concatenation jobs.

![FFBuilder — Queue](../screenshots/queue-tab.png)

## Adding jobs

- Select one or more files in the Conversation tab's file list and right-click → **Add to queue** (or press `Ctrl+Alt+Q`).
- In Easy mode, clicking **Convert** creates queue jobs for all loaded files and starts the queue.
- **Audio swap...** adds conversion jobs for its configured target videos.
- **Concatenate selected videos** adds a concat job (and optional original-deletion flag).

For each file, the output path and expanded command are captured at add time — so later changes to preset/input/output do not silently alter existing queue jobs.

## Queue table

Columns: **File**, **Output path**, **Status**.

Statuses include:
- **Waiting** — ready to run
- **Running** — currently processing
- **Done** — finished successfully
- **Error: …** — FFmpeg failed
- **Invalid command** — validation failed
- **Deferred** — output file exists; waiting for a decision
- **Skipped** — skipped in the collision dialog

## Controls

- **Start** (`Shift+F5`) — start processing waiting/deferred items.
- **Stop** (`Ctrl+Shift+X`) — kill the running FFmpeg process; the job is marked stopped.
- **Delete** — delete selected queue row(s).
- **Clear done** — remove Done/Skipped rows.
- **Clear all** (context menu) — remove all queue items when nothing is running.

## Editing and context menu

- **Drag & drop** rows to reorder them (disabled while a job is running).
- **Double-click** a row or right-click → **Edit** to edit the exact command in a dialog. Editing is disabled for the currently running item.
- Right-click → **Change output path...** chooses a new output folder for selected item(s); the path inside the command is updated too.
- Right-click → **Open folder** opens the source file's folder.
- Right-click → **Delete selected** / **Clear all**.
- `Delete` or `Backspace` removes selected rows.

## Existing output files

When a job's output already exists, it is marked **Deferred** and the collision dialog asks:

- **Overwrite** — replace the existing file;
- **Create new name** — choose/auto-number a new output path (`_001` → `_002`, …);
- **Skip** — mark the item Skipped.

The chosen output path is updated in both the queue item and its command.

## Automatic queue start

If a conversion is running and you add files to the queue, the queue can start automatically when the current conversion finishes — controlled by **Settings → Queue → Start queue automatically when a conversion is running** (default: on).

## Persistence

The queue is saved in `~/Documents/FFBuilder/ffbuilder_settings.json` (`conversion_queue_items`) whenever it changes or the app closes, and restored on the next start. A job that was Running when the app closed is restored as Waiting.

## Concatenation jobs

Queueing **Concatenate selected videos**:

1. Creates a temporary concat list file next to the first input.
2. Builds a stream-copy concat command using FFmpeg's `concat` demuxer.
3. Chooses a safe `_concat` output name (never colliding with an input).
4. Optionally deletes the original input files after a successful **Done** status (only when **Delete originals after concatenation** was chosen); failures are reported safely.
5. The concat list file is automatically removed when the queue item is removed/cleared.

## Progress, sounds and log

- Progress and ETA are parsed from FFmpeg's output for the active job; the footer/status bar updates live.
- If **Settings → Queue → Delete original after conversion** is enabled, completed queue items collect delete confirmations; after the queue becomes idle they are shown one-by-one (with **Yes to all** / **No to all** when multiple are waiting).
- Success/error notification sounds can be toggled in **Settings → Sound notification**.
- Every finished job is appended to the **Log** tab / `conversions.log`.
