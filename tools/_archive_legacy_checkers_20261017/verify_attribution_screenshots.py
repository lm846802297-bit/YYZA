# -*- coding: utf-8 -*-
"""校验关系图自动截图探针输出。"""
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
    "_shot_attribution_matrix_unlocked.png",
    "_shot_attribution_matrix_locked.png",
    "_shot_attribution_matrix_filter.png",
)]
missing = [str(p) for p in files if not p.exists() or p.stat().st_size < 1000]
if missing:
    print("SCREENSHOT VERIFY FAIL: missing/empty: " + ", ".join(missing))
    raise SystemExit(1)
if Image:
    sizes = {Image.open(p).size for p in files}
    if len(sizes) != 1:
        print("SCREENSHOT VERIFY FAIL: inconsistent sizes", sizes)
        raise SystemExit(1)
    print("SCREENSHOT VERIFY PASS: %d files, size=%s" % (len(files), next(iter(sizes))))
else:
    print("SCREENSHOT VERIFY PASS: %d files (Pillow unavailable; size skipped)" % len(files))
