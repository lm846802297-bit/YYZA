# Host environment constraints (Windows, verified 2026-09-06)

These are the channels that are blocked and the ones that work, on the user's
Windows box. Recorded so future sessions do not waste time rediscovering them.

## Blocked (security policy)

- **PowerShell `Add-Type`** — compiles/runs arbitrary .NET at runtime → blocked.
- **`[Reflection.Assembly]::Load*` / `LoadWithPartialName`** — blocked.
- **`New-Object -ComObject`** (e.g. `Shell.Application`) — blocked.
  Consequence: the usual "move to Recycle Bin" PowerShell one-liners
  (`Microsoft.VisualBasic.FileIO.FileSystem.DeleteDirectory(...,'SendToRecycleBin')`,
  `Shell.Application` `InvokeVerb('delete')`) cannot be used.

## Working

- **Python + ctypes → Win32 `SHFileOperationW`** with `FOF_ALLOWUNDO` is the
  only reliable recycle-bin channel. The bundled scripts are **pure stdlib**
  (`ctypes` + `argparse` + `os` + `glob`), so **any** Python on this host runs
  them — verified 2026-10-15 with the default `C:\Python314\python.exe` (3.14.7,
  rc=0, item confirmed in the bin). The older note naming
  `C:\Users\84680\.workbuddy\binaries\python\versions\3.13.12\python.exe` is
  **not required**; that interpreter still exists but is no longer the documented
  path. Prefer plain `python`.
- **Scanning `$Recycle.Bin\*\*\$I*`** for verification (decode UTF-16LE).
- Moving to a staging backup directory is an acceptable reversible alternative if
  the recycle bin itself is undesirable.

## Where this skill lives (two roots — do not confuse them)

- **Project copy (the one DSH loads)**: `<project>/.dsh/skills/windows-recycle-delete/`
- **WorkBuddy user copy**: `C:\Users\84680\.workbuddy\skills\windows-recycle-delete/`
  (a different tool's skill root; 54 other skills live there too)

The two `SKILL.md` files are **not byte-identical**. ⛔ Do **not** trust any
recorded md5 hex value here — the project copy changes every time this skill is
maintained (the 2026-10-15 note `ae01b0a4…` vs `a47f562f…` was already stale by
2026-10-17). If you need to tell the copies apart, **measure the current md5
yourself** (`md5sum <path>`). When invoking the scripts, resolve the path
relative to whichever copy you are actually reading — never paste a literal
`<skill-dir>` from this document.

## Task/session registry (for workspace cleanup)

The real task list is **not** the automation table. It is a SQLite DB:

- Path: `C:\Users\84680\.workbuddy\workbuddy.db`
- Table: `sessions`
- Key columns:
  - `cwd` — working directory; its basename maps to an on-disk folder.
  - `title` / `custom_title` — task name.
  - `deleted_at` — **NULL = task still listed (keep the folder); non-NULL =
    task deleted (folder is a deletion candidate).**
  - `status` — useless for this purpose (both kept and deleted items are
    overwhelmingly `completed`).
- Other tables: `automations` (scheduled tasks — a subset, not the task list);
  `projects/` (per-session jsonl/meta files; `.meta.json` has NO title, read the
  first `.jsonl` user message for it).

## Operational lessons

- **`SHFileOperationW` return codes are advisory, not proof of *where*.** Measured
  and re-probed 2026-10-15 (raw harness, 9 variants): every successful recycle —
  file, dir, trailing `\`, single-null terminator, forward slashes, any flag
  subset — returned **`rc=0`**; an open handle returns
  `rc=120` (`DE_ACCESSDENIEDSRC`); a missing/already-recycled source returns
  **`rc=2` = `NOT_FOUND`** (⛔ *not* a success code). An earlier note claiming
  "`rc=2` together with success" was a mis-attribution: the 2 came from
  re-running on the path the **first** call had already removed, while the item
  was in the bin *from that first call*. ⇒ Never conclude success or failure
  from rc alone; verify via `$I` metadata (`check_bin.py`). Note `check_bin.py`
  itself **always exits 0**, so read its `In Recycle Bin [restorable]:` lines
  rather than testing `$?`. Since 2026-10-17 `recycle.py` **exits 1 on any
  failed path** (older versions always exited 0); its exit 0 still does not
  prove bin entry — read `check_bin.py` output for that.
- The WorkBuddy automation list/view can transiently disagree with what was
  written via the API; re-issue the update and wait ~60s, then re-verify more
  than once. When an automation's schedule disagrees with the user's UI edit,
  the user's UI is authoritative — ask before overwriting.
