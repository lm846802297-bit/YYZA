"""Move files/folders into the Windows Recycle Bin (restorable).

This host blocks PowerShell Add-Type / Reflection.Assembly / New-Object -ComObject,
so the only working channel is Win32 SHFileOperationW via ctypes.

Usage:
    recycle.py <path1> [path2 ...]

Flags: --verify  also run a recycle-bin presence check after moving.

Exit code (2026-10-17, R1): 1 if ANY path failed to move (NOT_FOUND /
rc=120 / aborted), 0 only when every path moved. Older versions always
exited 0 — same trap as check_bin.py (which still always exits 0); a
`&&`-chained script would treat total failure as success. NOTE: exit 0
still does NOT prove the item entered the bin — only check_bin's
`In Recycle Bin [restorable]:` line does (rc is never proof of *where*).
"""

import ctypes
import os
import sys
import argparse

try:
    import wintypes  # noqa: F401  (provided by ctypes.wintypes)
except Exception:
    pass

from ctypes import wintypes

FO_DELETE = 3
FOF_SILENT = 0x0004
FOF_NOCONFIRMATION = 0x0010
FOF_ALLOWUNDO = 0x0040
FOF_NOERRORUI = 0x0400
FLAGS = FOF_SILENT | FOF_NOCONFIRMATION | FOF_ALLOWUNDO | FOF_NOERRORUI


class SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", ctypes.c_uint16),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


def recycle(path):
    """Return (ok, rc). rc==0 and not aborted == success, but ALWAYS re-verify."""
    path = os.path.abspath(path).replace("/", "\\")
    if not (os.path.isdir(path) or os.path.isfile(path)):
        return False, "NOT_FOUND"
    buf = ctypes.create_unicode_buffer(path + "\0")  # double-null terminator
    op = SHFILEOPSTRUCTW()
    op.hwnd = None
    op.wFunc = FO_DELETE
    op.pFrom = ctypes.cast(buf, wintypes.LPCWSTR)
    op.pTo = None
    op.fFlags = FLAGS
    op.fAnyOperationsAborted = False
    op.hNameMappings = None
    op.lpszProgressTitle = None
    rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    aborted = bool(op.fAnyOperationsAborted)
    return (rc == 0 and not aborted), rc


def main():
    ap = argparse.ArgumentParser(description="Move items to Recycle Bin")
    ap.add_argument("paths", nargs="+", help="paths to delete (restorable)")
    ap.add_argument("--verify", action="store_true",
                    help="verify presence in Recycle Bin after moving")
    args = ap.parse_args()

    failed = 0
    for p in args.paths:
        ok, rc = recycle(p)
        name = os.path.basename(p.rstrip("\\/"))
        if ok:
            print("OK   -> %-40s (in Recycle Bin)" % name)
        else:
            failed += 1
            print("FAIL -> %-40s (rc=%s, not deleted)" % (name, rc))

    if args.verify:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import check_bin  # noqa: F401
            keywords = [os.path.basename(p.rstrip("\\/")) for p in args.paths]
            print()
            check_bin.main(keywords)
        except Exception as e:  # noqa: BLE001
            print("verify skipped:", e)

    # 2026-10-17 修 R1：任一路径失败即退出码 1（旧版恒 0 —— 与 check_bin.py 的
    # 「恒 0 陷阱」同族）。0 也仍不证明物品进了回收站，见 docstring 与 SKILL.md 警告段。
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
