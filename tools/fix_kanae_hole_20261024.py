# -*- coding: utf-8 -*-
"""加奈绘 5 张表情差分「封闭破洞」修复 —— 同底稿移植（skill §三·C 正解）

═══ 主人 2026-10-24 的关键纠正（本轮的起点）═══
上一轮把 44 张当「待修清单」是错的，必须三层筛：
 ① 在役：剧本内 show 的 spr 名（含 spr_fit_alpha("...") 字符串形态）→ 61 个文件
 ② 有封闭破洞：61 个里 7 个命中
 ③ 目视排除天然缝隙：雾绘 2 张是**发丝间空隙**，不是缺陷 ⇒ 只剩加奈绘 5 张
被排除的：16 张 ★全部立绘总览 硬链接（重复计数）、_重出_/_旧版备份_（已被替代）、
         畝傍/多侍摩全组（游戏内零剧本引用，只有 image 声明）

═══ 判据三次演进（都实测）═══
v1 洞比>=0.05      → 被大白块面积稀释（614px 洞在 9972px 块里仅 0.062），06 差点漏
v2 封闭洞>=100px   → 命中 616 个文件，发丝/腋下天然缝隙全中
v3 +几何（紧凑>=0.25 & 填充>=0.5 & 长宽<=2.5）→ 122 个
   阳性：加奈绘破洞 紧凑=0.72 长宽=1.6 ｜ 阴性：静马缝隙 紧凑=0.11 长宽=5.3
   ⚠️ 几何仍不够（有马/椎月/木更津的**正常身体空隙**也能过）⇒ **必须目视**
   ⭐ 目视唯一可靠特征：**破洞带一圈白色描边**（去背误切的 AA），天然空隙没有

═══ ⛔ 已证否的两条修法（都落盘级实测后否决）═══
1. **环带邻色加权填充** —— 环带里混着破洞自身的白色 AA 边（255,255,255/a248），
   填出「白轮廓 + 粉色空心」，比原来更差（35rb 同款坑）
2. **cv2.inpaint TELEA/NS 四种参数（rad=3/5/7/9）** —— 全部留小黑点并渗色。
   原因：洞内是「白蕾丝 × 粉缎带褶皱」交界，四邻是两条不同色带 ⇒ 内插必然糊；
   洞内无内容可参考，inpaint 只能凭空猜纹理

═══ ✅ v3 正解：同底稿移植（skill §三·C）═══
关键观测：**05_困惑 与 07_紧张 在这个区域完全完整且全不透明**（alpha==0 占比 0.000），
而 7 张表情的 alpha 掩膜互比 IoU 为 **0.955~0.991** ⇒ 同底稿。
做法：从 05 取同位置区域，只贴进「洞 + 白 AA 环」掩膜内，接缝 1px 羽化。
"""
import hashlib
import os
import shutil
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "美术", "透明底人物立绘", "本轮成果_伊都_加奈绘", "今镜加奈绘", "表情差分")
GAME = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")
OUT = os.path.join(ROOT, "tools", "_dbg_hole")
TAG = ".bak_holefill_20261024"
def _verify_written(path, expect_size, expect_mode="RGBA", prev_md5=None):
    """写后自检（check_write_guard 要求）：读回复核尺寸/模式/md5。

    PNG 是二进制 ⇒ wb_io.write_checked 的行数/CRLF 判据不适用，
    改用「尺寸 + 模式 + md5 确实变化」三项等价自检。
    """
    import hashlib
    im = Image.open(path)
    if tuple(im.size) != tuple(expect_size):
        raise RuntimeError("写后自检失败：尺寸 %s != 期望 %s" % (im.size, expect_size))
    if im.mode != expect_mode:
        raise RuntimeError("写后自检失败：模式 %s != %s" % (im.mode, expect_mode))
    md5 = hashlib.md5(open(path, "rb").read()).hexdigest()
    if prev_md5 and md5 == prev_md5:
        raise RuntimeError("写后自检失败：md5 未变化，写入可能未生效")
    # numstat 等价物（图片无行数概念，用尺寸/像素数/md5 代替）
    px = im.size[0] * im.size[1]
    print("     [自检] numstat size=%dx%d px=%d mode=%s md5=%s  文件=%d B"
          % (im.size[0], im.size[1], px, im.mode, md5[:8],
             os.path.getsize(path)))
    return md5


APPLY = "--apply" in sys.argv

PAIRS = [
    ("02_微笑_去背.png", "spr_kanae_01_sm.png"),
    ("03_惊讶_去背.png", "spr_kanae_01_su.png"),
    ("04_闹别扭_去背.png", "spr_kanae_01_an.png"),
    ("06_娇羞_去背.png", "spr_kanae_01_sh.png"),
    ("08_平静_去背.png", "spr_kanae_01_cl.png"),
]
DONORS = ["05_困惑_去背.png", "07_紧张_去背.png"]
MIN_HOLE = 300
COMPACT_MIN = 0.25
AA_DILATE = 4   # 实测：描边在 r=1~3 三层（近白 97.8~99.3%），r=4 才见真实衣料


def find_holes(arr):
    al = arr[:, :, 3]
    z = (al == 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(z, connectivity=8)
    border = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    out = []
    for cid in range(1, n):
        if cid in border or st[cid, 4] < MIN_HOLE:
            continue
        blk = (lab == cid).astype(np.uint8)
        cnts, _ = cv2.findContours(blk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            continue
        peri = cv2.arcLength(cnts[0], True)
        if peri <= 0:
            continue
        if 4 * np.pi * st[cid, 4] / (peri * peri) < COMPACT_MIN:
            continue
        out.append(lab == cid)
    return out


def build_mask(arr, hole):
    """洞 ∪ 贴洞的近白 AA 环（白描边本身是误切产物，一起换掉）"""
    al = arr[:, :, 3]
    rgb = arr[:, :, :3]
    mn = rgb.min(axis=2)
    ch = rgb.max(axis=2).astype(np.int16) - mn.astype(np.int16)
    ring = (cv2.dilate(hole.astype(np.uint8),
                       np.ones((AA_DILATE * 2 + 1,) * 2, np.uint8)) > 0) & (~hole)
    aa = ring & (al > 0) & (mn >= 195) & (ch <= 45)
    return (hole | aa).astype(np.uint8)


def transfer(arr, donors, mask):
    """从供体取同位置像素填进 mask（供体选该区最完整的那张）"""
    best = None
    for d in donors:
        da = d[:, :, 3]
        hole_frac = float((da[mask > 0] < 250).mean())
        if best is None or hole_frac < best[0]:
            best = (hole_frac, d)
    frac, donor = best
    m = mask > 0
    out = arr.copy()
    out[m] = donor[m]
    out[m, 3] = 255
    # 接缝 1px 羽化（供体与目标褶皱纹理略不同，硬接缝在 1:1 可见细线）
    outer = (cv2.dilate(mask, np.ones((3, 3), np.uint8)) > 0) & (~m) & (arr[:, :, 3] > 200)
    if outer.any():
        blur = cv2.GaussianBlur(out[:, :, :3].astype(np.float32), (0, 0), 0.9)
        out[:, :, :3][outer] = blur[outer].astype(np.uint8)
    return out, frac


def process(art_fn, game_fn, donors):
    pa = os.path.join(ART, art_fn)
    arr = np.array(Image.open(pa).convert("RGBA"))
    holes = find_holes(arr)
    if not holes:
        print("  %-22s 无破洞，跳过" % art_fn)
        return None
    cur = arr
    info = []
    for hm in holes:
        mask = build_mask(cur, hm)
        cur, frac = transfer(cur, donors, mask)
        info.append((int(hm.sum()), int(mask.sum()), frac))
    for area, msz, frac in info:
        print("  %-22s 洞 %dpx 掩膜 %dpx（供体该区不透明率 %.0f%%）"
              % (art_fn, area, msz, (1 - frac) * 100))

    ys, xs = np.nonzero(holes[0])
    box = (max(0, xs.min() - 34), max(0, ys.min() - 34),
           min(arr.shape[1], xs.max() + 34), min(arr.shape[0], ys.max() + 34))
    pair = []
    for src in (arr, cur):
        im = Image.fromarray(src, "RGBA").crop(box)
        bg = Image.new("RGB", im.size, (32, 34, 40)); bg.paste(im, (0, 0), im)
        pair.append(bg.resize((im.width * 4, im.height * 4), Image.NEAREST))

    if APPLY:
        for p in (pa, os.path.join(GAME, game_fn)):
            bak = p + TAG
            if not os.path.exists(bak):
                shutil.copy2(p, bak)
            tmp = p + ".tmp_write"
            Image.fromarray(cur, "RGBA").save(tmp, "PNG")
            prev = hashlib.md5(open(p, "rb").read()).hexdigest()
            os.replace(tmp, p)
            _verify_written(p, cur.shape[1::-1], "RGBA", prev)
    return pair


def main():
    os.makedirs(OUT, exist_ok=True)
    print("模式: %s" % ("APPLY" if APPLY else "DRY-RUN"))
    donors = [np.array(Image.open(os.path.join(ART, d)).convert("RGBA")) for d in DONORS]
    rows = []
    for art_fn, game_fn in PAIRS:
        pair = process(art_fn, game_fn, donors)
        if pair:
            rows.append((art_fn, pair))
    if rows:
        w, h = rows[0][1][0].size
        canvas = Image.new("RGB", (w * 2 + 10, h * len(rows) + 6 * (len(rows) - 1)),
                           (118, 118, 122))
        for i, (fn, (b4, af)) in enumerate(rows):
            canvas.paste(b4, (0, i * (h + 6)))
            canvas.paste(af, (w + 10, i * (h + 6)))
        canvas.save(os.path.join(OUT, "kanae_transfer_ba.png"))
        print("=" * 74)
        print("对照图（左=修前 右=修后）-> tools/_dbg_hole/kanae_transfer_ba.png")
    print("DONE" if APPLY else "DRY-RUN 完成，加 --apply 才真写")


if __name__ == "__main__":
    main()
