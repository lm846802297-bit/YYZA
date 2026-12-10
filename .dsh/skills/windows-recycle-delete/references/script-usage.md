# Windows Recycle Bin script usage

Commands are relative to this Skill directory.

## Scripts

### scripts/recycle.py

Moves one or more paths to the Recycle Bin. **Pure stdlib** (`ctypes` + `argparse`),
so any Python on this host runs it — including the default `python`
(`C:\Python314\python.exe`, verified 2026-10-15, rc=0). No special interpreter needed.

```bash
# run from the skill directory (works in both roots: <project>/.dsh/skills/ and
# $HOME/.workbuddy/skills/); <skill-dir> below means "wherever THIS skill lives"
python "<skill-dir>/scripts/recycle.py" "C:/path/to/folder1" "C:/path/to/folder2"

# add --verify to run the Recycle Bin presence check in the same call:
python "<skill-dir>/scripts/recycle.py" --verify "C:/path/to/folder1"
```

⚠️ **Find your own skill dir, do not copy a literal path.** This skill exists in two
roots on this host: the project copy `<project>/.dsh/skills/windows-recycle-delete/`
and the WorkBuddy user copy `$HOME/.workbuddy/skills/windows-recycle-delete/`. The
two `SKILL.md` files are **not identical** (different md5) — the project copy is the
one DSH loads. `--verify` prints `$I metadata files: <N>` plus the per-keyword
`In Recycle Bin [restorable]: ...` line.

⚠️ **`recycle.py` exit code (2026-10-17 补 · 与 check_bin.py 对称的另一半警告)**：
旧版**无论成败恒退出 0** —— 与下一节「check_bin 恒 0」同族的陷阱，`&&` 串联会把
**全失败当成功**。现已改为：**任一路径失败即 `sys.exit(1)`**（`FAIL -> …(rc=NOT_FOUND…)`、
`rc=120` 打开句柄等都会拉到 1），全部移动才 0，可直接用于 `&&` / CI。
⚠️ 但反向也成立：**退出码 0 仍不证明物品进了回收站**——它只证明「离开了源路径」；
在箱确认永远是 `--verify` 或 `check_bin.py` 打出的 `In Recycle Bin [restorable]:` 行
（那个脚本自身恒 0，见下节）。⇒ **两条 exit-code 规则合记：recycle 看 rc、check_bin 读行。**

Key implementation details (already handled in the script):

- Use `ctypes.create_unicode_buffer(path + "\0")` then `cast` to `LPCWSTR`.
  Assigning `path + "\0\0"` directly to the `pFrom` field truncates at the first
  null and FAILS.
- `FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI` must all be
  set so deletion goes to the bin and does not prompt.
- Treat `rc == 0 and not fAnyOperationsAborted` as success, but ALWAYS confirm
  via check_bin.py — rc is unreliable.

### scripts/check_bin.py

Verifies an item is in the Recycle Bin by scanning `$I` metadata files
(decode UTF-16LE for the original path). COM enumeration is unavailable here.
Pure stdlib — same interpreter note as above.

```bash
python "<skill-dir>/scripts/check_bin.py" "folder-name-or-part-of-path"
```

⚠️ **`check_bin.py` exits 0 either way** — it has no `sys.exit()`, so a
`NOT in Recycle Bin` line is **not** a non-zero rc. Workflow step 5 ("stop on any
verification miss") therefore **cannot be enforced by the shell**: you must read
stdout and match `In Recycle Bin [restorable]:` yourself. If you script around it,
grep the output instead of testing `$?`.
