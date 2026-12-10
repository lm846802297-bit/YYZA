# -*- coding: utf-8 -*-
"""03 / 07 双端定基：以美术成果包为准覆盖游戏侧（主人 2026-10-24 裁定）。

覆盖前：游戏侧先备份（wb_io.backup，tag=dualbase_20261024）。
覆盖后：校验 md5 一致、尺寸不变、bbox 不变（bbox 变了要重算 spr 元数据）。
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import wb_io  # noqa: E402

from PIL import Image  # noqa: E402

ART = os.path.join(ROOT, "美术", "透明底人物立绘", "夕颜_透明底_成果包", "表情差分")
GAME = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")

PAIRS = [
    ("03_悲伤_去背.png", "spr_yugao_01_sa.png"),
    ("07_恐惧_去背.png", "spr_yugao_01_fe.png"),
]
TAG = "dualbase_20261024"


def geom(p):
    im = Image.open(p).convert("RGBA")
    a = im.getchannel("A")
    bb = a.point(lambda v: 255 if v >= 10 else 0).getbbox()
    opaque = sum(1 for v in a.getdata() if v >= 128)
    return im.size, bb, opaque


def main():
    apply = "--apply" in sys.argv
    for art, game in PAIRS:
        pa = os.path.join(ART, art)
        pg = os.path.join(GAME, game)
        sa, ba, oa = geom(pa)
        sg, bg_, og = geom(pg)
        print("=" * 78)
        print("%s  ->  %s" % (art, game))
        print("  美术侧 %s bbox=%s 不透明=%d" % (sa, ba, oa))
        print("  游戏侧 %s bbox=%s 不透明=%d" % (sg, bg_, og))
        if ba != bg_:
            print("  ⚠️ bbox 不同 ⇒ 覆盖后必须重算 spr 元数据！")
        else:
            print("  ✅ bbox 一致 ⇒ spr 元数据无需改动")
        if not apply:
            continue
        wb_io.backup(pg, TAG)
        with open(pa, "rb") as f:
            data = f.read()
        tmp = pg + ".tmp_wb"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, pg)
        import hashlib
        ha = hashlib.md5(open(pa, "rb").read()).hexdigest()
        hg = hashlib.md5(open(pg, "rb").read()).hexdigest()
        print("  写入后 md5：美术 %s ｜ 游戏 %s ｜ %s"
              % (ha, hg, "一致 ✅" if ha == hg else "不一致 ❌"))
    if not apply:
        print("\n[dry-run] 加 --apply 才写盘")
    return 0


if __name__ == "__main__":
    sys.exit(main())
