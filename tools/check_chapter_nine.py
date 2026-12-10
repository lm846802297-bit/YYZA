# -*- coding: utf-8 -*-
"""章名卡片九章回归基线（check_chapter_nine）

用法：
    python tools/check_chapter_nine.py            # 跑探针 + 与基线比对（约 15-20s）
    python tools/check_chapter_nine.py --no-run   # 直接用上次探针产物比对
    python tools/check_chapter_nine.py --update   # 用上次产物重建基线（人工确认后才做）

rc：0=通过；1=有差异/缺字；3=环境不满足（缺 PIL/numpy 或 Ren'Py SDK）
"""
import json
import os
import subprocess
import sys
from pathlib import Path

try:                                   # 编码护栏（判据 35hk：须早于首个非 GBK 输出）
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
PROBE = ROOT / "tools" / "run_chapter_bg_shot.py"
OUT = ROOT / "tools" / "_chapter_bg_shot" / "tools" / "nine"
BASE = ROOT / "tools" / "baselines" / "chapter_nine"
MANIFEST = BASE / "manifest.json"
SDK = Path(r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe")

FILES = [
    "01_prologue.png", "02_d1_arrival.png", "03_d2_encounter.png",
    "04_d3_amine.png", "05_d4_sizuma.png", "06_d5_makkato.png",
    "07_d6_kagamigi.png", "08_d7_church.png", "09_epilogue.png",
]
BAND = (380, 700)          # 正文所在纵向区间
MIN_BRIGHT = 3000          # 低于此值视为「缺字」
DIFF_RATIO_MAX = 0.001     # 允许 ≤0.1% 像素差异（抗 AA 抖动）


def _deps():
    try:
        import numpy as np
        from PIL import Image
        return np, Image
    except Exception:
        return None, None


def _measure(path, np, Image):
    a = np.array(Image.open(path).convert("RGB"))
    band = a[BAND[0]:BAND[1]]
    bright = int((band.mean(axis=2) > 100).sum())
    return a, bright


def build_baseline(np, Image):
    BASE.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in FILES:
        src = OUT / name
        if not src.exists():
            print("❌ 缺产物：%s" % src)
            return 1
        _, bright = _measure(src, np, Image)
        (BASE / name).write_bytes(src.read_bytes())
        rows.append({"file": name, "bright": bright})
    MANIFEST.write_text(json.dumps(
        {"generated": "2026-11-18", "probe": "run_chapter_bg_shot.py --variant nine",
         "band": list(BAND), "files": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("✅ 基线已重建：%d 张 → %s" % (len(rows), BASE))
    return 0


def main():
    np, Image = _deps()
    if np is None:
        print("ENV：缺 numpy/Pillow（用 default env 的解释器跑）")
        return 3

    if "--update" in sys.argv:
        return build_baseline(np, Image)

    if not MANIFEST.exists():
        print("ENV：基线不存在（先跑一次 --update，并人工确认九张图正确）")
        return 3
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))

    if "--no-run" not in sys.argv:
        if not SDK.exists():
            print("ENV：缺 Ren'Py SDK")
            return 3
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        r = subprocess.run([sys.executable, str(PROBE), "--variant", "nine"],
                           cwd=str(ROOT), timeout=300, env=env)
        if r.returncode != 0:
            print("❌ 探针失败 rc=%s" % r.returncode)
            return 1

    base_rows = {x["file"]: x for x in man["files"]}
    bad = 0
    for name in FILES:
        cur = OUT / name
        ref = BASE / name
        if not cur.exists():
            print("FAIL %-22s 缺产物" % name)
            bad += 1
            continue
        a, bright = _measure(cur, np, Image)
        b, _ = _measure(ref, np, Image)
        if a.shape != b.shape:
            print("FAIL %-22s 尺寸 %s ≠ 基线 %s" % (name, a.shape, b.shape))
            bad += 1
            continue
        diff = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2)
        ratio = float((diff > 8).mean())
        base_bright = base_rows.get(name, {}).get("bright", 0)
        flag = "PASS"
        if bright < MIN_BRIGHT or bright < 0.6 * base_bright:
            flag = "FAIL 缺字(bright=%d, 基线=%d)" % (bright, base_bright)
        elif ratio > DIFF_RATIO_MAX:
            flag = "FAIL diff=%.3f%%" % (ratio * 100)
        if flag != "PASS":
            bad += 1
        print("%-4s %-22s bright=%-6d diff=%.3f%%  %s" %
              (flag[:4], name, bright, ratio * 100, "" if flag == "PASS" else flag))

    if bad:
        print("❌ %d/%d 张与基线不符 ⇒ 人工目视复核（基线=%s）" % (bad, len(FILES), BASE))
        return 1
    print("✅ 九章章名卡片与基线一致（%d 张）" % len(FILES))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
