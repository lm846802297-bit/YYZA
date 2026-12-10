# -*- coding: utf-8 -*-
"""生成 cg_frame「缝填充」用的 alpha 渐变蒙版（可重跑，产物入 images/ui/）。

背景：`cg_frame` 在源图按高适配宽 < 中央槽宽时，两侧会留纯黑缝（如 933×1400 → 720，
缝 45px）。2026-10-27 主人 m02385 选定「方案 C：边缘像素延展 + 向外渐隐」，
需要两张 alpha 蒙版把延展条从「CG 边」向「画框」渐隐掉。

⭐ 2026-10-27 下午（主人 m02923 第 1 条 · 「羽化 ×1.3」）：
   曲线由**线性**改为 **smoothstep（3t²−2t³）+ 羽化系数**。
   理由：线性蒙版在**两端都有不为零的斜率** ⇒ 与 CG 相接处、与黑底相接处各留一道「斜率突变」，
   视觉评审把 CG 侧那道读成「纹理截断感／明暗极微小不连续」。smoothstep 两端斜率都为 0，
   相当于把渐隐在几何不变（仍是 45px 缝）的前提下「拉长」 ⇒ 同一条缝里过渡更缓。
   `FEATHER` 再给中间段加权（`smoothstep**(1/FEATHER)`，>1 ＝越靠 CG 一侧保持越亮）。
   实测（逐列亮度台阶，4 张 gap=45 的 CG）：线性 ⇒ 0.45~1.19；本曲线 ⇒ 见重跑输出。

产物（均为 256×8 灰度白、只有 alpha 渐变；运行时按目标尺寸拉伸）：
  · cg_gap_mask_l.png —— alpha 0→255（左→右）：用于**左侧**缝，CG 在右，alpha 在最右最强
  · cg_gap_mask_r.png —— alpha 255→0（左→右）：用于**右侧**缝，CG 在左，alpha 在最左最强

用法（stage.rpy 内）：
    AlphaMask(Transform(src, crop=..., xysize=(w, fg_h), matrixcolor=...),
              Transform("images/ui/cg_gap_mask_l.png", xysize=(w, fg_h)))

⛔ 宽度只做 256：蒙版是纯函数渐变，拉伸到 1~60px 都不会出现色阶台阶（实测缝宽 45px）。
⛔ 别再改回线性：线性两端斜率突变是「接缝可见」的根因（判据：接缝问题的正解是改曲线，不是压暗）。
"""
import sys

from PIL import Image

OUT_L = "YYZA/game/images/ui/cg_gap_mask_l.png"
OUT_R = "YYZA/game/images/ui/cg_gap_mask_r.png"
W, H = 256, 8
FEATHER = 1.3          # 主人 m02923 第 1 条点名的「羽化 ×1.3」


def smoothstep(t):
    return t * t * (3.0 - 2.0 * t)


def curve(t, feather=FEATHER):
    """t：距**外侧（黑底端）**的归一化距离 0→1（1＝贴 CG）。返回 0~1 的 alpha 权重。"""
    v = smoothstep(t)
    if feather and feather != 1.0:
        v = v ** (1.0 / feather)
    return max(0.0, min(1.0, v))


def make(reverse, feather=FEATHER):
    img = Image.new("LA", (W, H), (255, 0))
    px = img.load()
    for x in range(W):
        t = x / float(W - 1)                 # 0 → 1（左 → 右）
        tt = (1.0 - t) if reverse else t     # 换算成「距黑底端」
        a = int(round(255 * curve(tt, feather)))
        for y in range(H):
            px[x, y] = (255, a)
    return img.convert("RGBA")


if __name__ == "__main__":
    feather = FEATHER
    for i, a in enumerate(sys.argv):
        if a == "--feather" and i + 1 < len(sys.argv):
            feather = float(sys.argv[i + 1])
    make(False, feather).save(OUT_L)
    make(True, feather).save(OUT_R)
    for p in (OUT_L, OUT_R):
        im = Image.open(p)
        row = [im.getpixel((x, 0))[3] for x in (0, 1, 64, 128, 192, 255)]
        print("%s %dx%d feather=%.2f alpha@[0,1,64,128,192,255]=%s" % (p, im.size[0], im.size[1], feather, row))
