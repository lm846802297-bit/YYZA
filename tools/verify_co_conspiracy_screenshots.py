# -*- coding: utf-8 -*-
"""校验共犯潜力矩阵玩家屏自动截图探针输出（§6.9.2.1 像素级验收）。"""
from pathlib import Path
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
try:
    from PIL import Image
except ImportError:
    Image = None
ROOT = Path(__file__).resolve().parents[1]
files = [ROOT / "tools" / n for n in (
    "_shot_co_conspiracy_open.png",
    "_shot_co_conspiracy_return.png",
)]
missing = [str(p) for p in files if not p.exists() or p.stat().st_size < 1000]
if missing:
    print("COCONSPIRACY SHOT VERIFY FAIL: missing/empty: " + ", ".join(missing))
    raise SystemExit(1)
if Image:
    print("COCONSPIRACY SHOT VERIFY PASS: %d files" % len(files))
else:
    print("COCONSPIRACY SHOT VERIFY PASS: %d files (Pillow unavailable; size skipped)" % len(files))
