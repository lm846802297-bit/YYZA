# -*- coding: utf-8 -*-
"""rim_white_fix_safe.py —— 选项 A 执行器：只修「非在途」白边残留（74 张）。

为什么不用 fix_sprite_rim_white.py 直接跑目录：它走 iter_png 目录遍历，会连
**在途 37 张**（与并行会话 11-01 未提交改动重叠）一起改 ⇒ 归属污染。
本器读 tools/_rim_white_game.json 的 safe_hit 清单，**逐文件定点处理**，
每张：copy2 备份(.bak_sprfix20261106) → flag_mask 算 todo → bfs_fill 只回填 RGB
（alpha 零改动，判据 35rb）→ save。修后用检查器 scan 复扫应归零。

用法：python tools/rim_white_fix_safe.py [--apply] [--sample 5]
  默认干跑（只列出将处理清单）；--apply 才写盘。
"""
import os
import sys
import json
import shutil

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_sprite_rim_white as C
import fix_sprite_rim_white as F

MANIFEST = os.path.join(ROOT, "tools", "_rim_white_game.json")
TAG = "sprfix20261106"


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="实写（默认干跑）")
    ap.add_argument("--sample", type=int, default=0,
                    help="top N 生成前后对照图")
    ap.add_argument("--crops-out",
                    default=os.path.join(os.environ.get("TEMP", "/tmp"),
                                         "sprfix_safe_crops"))
    args = ap.parse_args()

    data = json.load(open(MANIFEST, encoding="utf-8"))
    safe = data["safe_hit"]           # {relpath: px}
    files = sorted(safe.items(), key=lambda x: -x[1])
    print("=" * 70)
    print("rim_white_fix_safe —— 选项A：只修非在途白边（%d 张 / %d px）"
          % (len(files), sum(px for _, px in files)))
    print("=" * 70)

    if args.apply:
        os.makedirs(args.crops_out, exist_ok=True)
        fixed, skipped = 0, 0
        sampled = 0
        for rel, px in files:
            p = os.path.join(ROOT, rel.replace("/", os.sep))
            if not os.path.exists(p):
                print("  MISSING", rel)
                skipped += 1
                continue
            arr = F.load(p)
            if arr is None or arr.ndim != 3 or arr.shape[2] != 4:
                skipped += 1
                continue
            todo, (px2, nblk) = F.flag_mask(arr)
            if todo is None:
                skipped += 1
                continue
            shutil.copy2(p, p + ".bak_" + TAG)
            out, nfix = F.bfs_fill(arr, todo)
            if nfix == 0:
                skipped += 1
                continue
            arr2 = arr.copy()
            arr2[:, :, :3] = out.astype(arr.dtype)
            F.save(p, arr2)
            fixed += 1
            if sampled < args.sample:
                F.emit_sample(p, arr, arr2, todo, args.crops_out,
                              os.path.join(ROOT, "YYZA", "game", "images"))
                sampled += 1
        print("\n实写完成：%d/%d（跳过 %d ｜ 备份 tag=%s）"
              % (fixed, len(files), skipped, TAG))
        if sampled:
            print("对照图 %d 张 → %s" % (sampled, args.crops_out))
        return 0

    # 干跑：列清单
    print("将处理（top 20）：")
    for rel, px in files[:20]:
        print("   %6d px  %s" % (px, rel))
    print("\n（干跑，未写盘；加 --apply 实写）")
    return 1 if files else 0


if __name__ == "__main__":
    sys.exit(main())
