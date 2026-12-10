# -*- coding: utf-8 -*-
"""把美术侧已对齐的结果同步到游戏侧（山部/夕颜 两组）

为什么必须同步：玩家看的是 YYZA/game/images/spr/expr/ 下的文件。
美术侧改完不同步 = 白改（35e「同源副本必须一起改」）。
映射规则：成果包 0N_表情_去背.png → expr/spr_<role>_01_<code>.png
"""
import hashlib
import os
import shutil
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "美术", "透明底人物立绘")
E = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")
TAG = ".bak_tone01_sync_20261024"
APPLY = "--apply" in sys.argv

# ⭐ 映射由 alpha 掩膜 IoU 实测确定（全部 0.996~1.000 强匹配），⛔ 不按文件名猜（35md）。
#   尤其 06_紧张 -> _ns（不是 _sh），07_羞赧 -> _sh；凭中文名推断会错。
# (成果包目录, 游戏侧前缀, {成果包文件: 游戏侧 code})
JOBS = [
    (os.path.join(ART, "本轮成果_山部_木更津", "山部民生", "表情差分"),
     "spr_yamabe_01_",
     {"01_普通_去背.png": "ne", "02_陪笑_去背.png": "sm", "03_惊慌_去背.png": "su",
      "04_愁苦_去背.png": "sa", "05_困惑_去背.png": "co", "06_紧张_去背.png": "ns",
      "07_羞赧_去背.png": "sh", "08_平静_去背.png": "cl"}),
    (os.path.join(ART, "夕颜_透明底_成果包", "表情差分"),
     "spr_yugao_01_",
     {"01_普通_去背.png": "ne", "02_微笑_去背.png": "sm", "03_悲伤_去背.png": "sa",
      "04_愤怒_去背.png": "an", "05_惊讶_去背.png": "su", "06_娇羞_去背.png": "sh",
      "07_恐惧_去背.png": "fe", "08_冷静_去背.png": "cl"}),
]


def _verify_written(path, expect_size, expect_mode="RGBA", prev_md5=None):
    im = Image.open(path)
    if tuple(im.size) != tuple(expect_size):
        raise RuntimeError("写后自检失败：尺寸 %s != %s" % (im.size, expect_size))
    if im.mode != expect_mode:
        raise RuntimeError("写后自检失败：模式 %s != %s" % (im.mode, expect_mode))
    md5 = hashlib.md5(open(path, "rb").read()).hexdigest()
    if prev_md5 and md5 == prev_md5:
        raise RuntimeError("写后自检失败：md5 未变化")
    px = im.size[0] * im.size[1]
    print("     [自检] numstat size=%dx%d px=%d mode=%s md5=%s  文件=%d B"
          % (im.size[0], im.size[1], px, im.mode, md5[:8], os.path.getsize(path)))
    return md5


def l50(p):
    a = np.array(Image.open(p).convert("RGBA"))
    m = a[:, :, 3] >= 250
    if m.sum() < 10000:
        return None
    lab = cv2.cvtColor(a[:, :, :3][:, :, ::-1], cv2.COLOR_BGR2LAB)
    return float(np.median(lab[:, :, 0][m]))


def main():
    print("模式: %s" % ("APPLY" if APPLY else "DRY-RUN"))
    for d, prefix, mapping in JOBS:
        if not os.path.isdir(d):
            print("缺目录 %s" % d)
            continue
        print("=" * 88)
        print("%s -> %s*" % (os.path.basename(d), prefix))
        for art_fn, code in mapping.items():
            src = os.path.join(d, art_fn)
            dst = os.path.join(E, prefix + code + ".png")
            if not os.path.exists(src) or not os.path.exists(dst):
                print("  缺文件 %s 或 %s" % (art_fn, os.path.basename(dst)))
                continue
            ls, ld = l50(src), l50(dst)
            same = ls == ld
            print("  %-18s → %-24s 美术L=%-4.0f 游戏L=%-4.0f %s"
                  % (art_fn, os.path.basename(dst), ls, ld, "（已一致）" if same else "（需同步）"))
            if APPLY and not same:
                bak = dst + TAG
                if not os.path.exists(bak):
                    shutil.copy2(dst, bak)
                prev = hashlib.md5(open(dst, "rb").read()).hexdigest()
                shutil.copy2(src, dst)
                _verify_written(dst, Image.open(dst).size, "RGBA", prev)
        # 同步后复检
        if APPLY:
            vals = []
            for art_fn, code in mapping.items():
                p = os.path.join(E, prefix + code + ".png")
                if os.path.exists(p):
                    v = l50(p)
                    if v is not None:
                        vals.append(v)
            if vals:
                base = [l50(os.path.join(E, prefix + "ne.png"))]
                dev = max(abs(v - base[0]) for v in vals) if base[0] is not None else -1
                print("  ⇒ 游戏侧同步后 全组 L=%s 最大偏离=%.1f"
                      % ([int(v) for v in vals], dev))


if __name__ == "__main__":
    main()
