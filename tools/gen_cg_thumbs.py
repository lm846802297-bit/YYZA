# -*- coding: utf-8 -*-
"""批量生成 CG 缩略图（96×88，与原图同名同扩展名）。

背景（2026-11-21）：`images/cg/thumbs/` 只有 5 张缩略图，而 CG 有 687 张。
`cg_gallery` 屏为每个 CG 建缩略项，缺 thumb 时回退**原图**（2.8MB/张）⇒
682 张 ≈ 1.9GB 解码量，探针 4 次 200s 超时（玩家打开鉴赏同样会卡死）。

本脚本把每张原图等比缩到 fit 96×88 内，写入 `images/cg/thumbs/`：
  · 命名规则与 `gallery.rpy:CG_THUMB` 一致 —— "images/cg/thumbs/" + 原图文件名
  · 已存在的跳过（不覆盖既有 5 张）
  · 用 LANCZOS 重采样，PNG/JPEG 按原扩展名保存
"""
import os
import sys
import glob

try:
    from PIL import Image
except ImportError:
    print("❌ 需要 PIL：请用 default env 解释器运行本脚本")
    sys.exit(3)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CG_DIR = os.path.join(ROOT, "YYZA", "game", "images", "cg")
THUMB_DIR = os.path.join(CG_DIR, "thumbs")

MAX_W, MAX_H = 96, 88


def main():
    os.makedirs(THUMB_DIR, exist_ok=True)
    srcs = []
    for ext in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
        srcs += glob.glob(os.path.join(CG_DIR, ext))
    srcs.sort()
    made = skipped = failed = 0
    fails = []
    for src in srcs:
        name = os.path.basename(src)
        stem, ext = os.path.splitext(name)
        out = os.path.join(THUMB_DIR, name)   # 同名同扩展名
        if os.path.exists(out):
            skipped += 1
            continue
        try:
            with Image.open(src) as im:
                im = im.convert("RGB") if ext.lower() in (".jpg", ".jpeg") else im.convert("RGBA")
                im.thumbnail((MAX_W, MAX_H), Image.LANCZOS)
                if ext.lower() in (".jpg", ".jpeg"):
                    im.save(out, "JPEG", quality=82, optimize=True)
                elif ext.lower() == ".webp":
                    im.save(out, "PNG", optimize=True)
                else:
                    im.save(out, "PNG", optimize=True)
            made += 1
            if made % 50 == 0:
                print("  ... %d 张" % made)
        except Exception as e:
            failed += 1
            fails.append((name, repr(e)))
    print("生成 %d ｜ 跳过（已存在）%d ｜ 失败 %d" % (made, skipped, failed))
    for n, e in fails[:10]:
        print("  FAIL %s -> %s" % (n, e))
    # 统计体积
    tot = sum(os.path.getsize(os.path.join(THUMB_DIR, f)) for f in os.listdir(THUMB_DIR))
    print("thumbs 目录：%d 个文件，共 %.1f MB" % (len(os.listdir(THUMB_DIR)), tot / 1048576.0))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
