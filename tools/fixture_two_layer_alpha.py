#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""fixture_two_layer_alpha.py —— 「双层叠加 ＋ alpha 渐变带」通用夹具模板（2026-10-27）

用途
----
任何「底下一层纹理，上面一层内容，两者之间用一条 alpha 渐变带衔接」的界面
（本仓实证：`cg_frame` 的左右 `variant` 面板 ＋ 中央 CG 槽 ＋ `cg_gap_mask_{l,r}.png` 缝），
写**验收夹具**时都不必再各写一份 `_seam()`／`_panel_texture()`。本模块只依赖 PIL。

三个反误报要点（2026-10-27 实跑踩出来的，⛔ 别退化回去）
------------------------------------------------------
1. **alpha 剖面必须照抄真机 mask**，⛔ 别用线性斜坡 `(i+1)/GAP`：真 mask 外端前 ~3 列 α≈0、
   前 8 列均值仅 6.3%；线性斜坡第 1–8 列就有 2%–18%，会把「外端淡入的是底层面板色」这层
   语义冲掉 ⇒ 深色但合法的帧（CG 边缘极暗那一类）在「外端 vs 面板」判据上假红（实测 Δ−10.0）。
2. **右缝方向 ＝ 反转列序**（`cols[::-1]`），⛔ 不是反转单列的 y 像素——后者等于把渐变竖向装反。
3. **几何必须参数化**：槽左界／槽宽／面板宽／缝宽四个数决定一切，⛔ 别写死 555/810/45；
   本模块自带 `--self-test`，用**两套不同几何**验证同一套代码都能生成正确剖面。

接口
----
    from fixture_two_layer_alpha import TwoLayerAlpha
    fix = TwoLayerAlpha(vw=1920, vh=1080, slot_left=555, slot_w=810,
                        panel_w=555, gap=45,
                        masks=(mask_l_png, mask_r_png))      # masks 可省（用实测回退剖面）
    frame = fix.render(back=panel_img, front=content_img,
                       seam_mode="feather")                   # 返回整帧 RGB
    # 缺陷注入：seam_mode ∈ feather / black / groove / flat / fade_to_black / dip
    #           更自由时传 seam_transform=lambda i, a, col_img: col_img（返回 PIL 列图）

  python tools/fixture_two_layer_alpha.py --self-test   # 自检（秒级，无需游戏）
"""
import os
import sys

from PIL import Image

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MASK_L = os.path.join(ROOT, "YYZA", "game", "images", "ui", "cg_gap_mask_l.png")
MASK_R = os.path.join(ROOT, "YYZA", "game", "images", "ui", "cg_gap_mask_r.png")

# 真机 mask 的 alpha 剖面（`cg_gap_mask_l.png` 256 列按 45 列重采样，2026-10-27 实测）。
# 只在真图读不到时当回退；⚠️ 与真图一致的前提是 gap=45（别的缝宽由 mask_alpha 重采样）。
ALPHA_FALLBACK_45 = [
    0, 3, 6, 11, 16, 22, 28, 34, 41, 48, 56, 63, 70, 78, 86, 94, 102, 110,
    118, 126, 134, 141, 150, 158, 165, 172, 180, 186, 193, 200, 206, 212,
    218, 223, 228, 232, 237, 240, 244, 247, 250, 252, 254, 254, 255,
]


def _resample(vals, n):
    """把任意长度的 0..255 序列线性重采样到 n 列。"""
    if n <= 0:
        raise ValueError("n 必须为正")
    if len(vals) == n:
        return [float(v) for v in vals]
    out = []
    m = len(vals)
    for i in range(n):
        t = (i + 0.5) * m / n - 0.5
        lo = int(t)
        frac = t - lo
        a = vals[max(0, min(m - 1, lo))]
        b = vals[max(0, min(m - 1, lo + 1))]
        out.append(a * (1.0 - frac) + b * frac)
    return out


def mask_alpha(n, side="l", mask_path=None):
    """返回长度 n 的 alpha 序列（0..1），**按绘制顺序给出（左→右）**。

    · 找到了该侧的真机 mask 文件（默认 `cg_gap_mask_l/_r.png`）⇒ **原样使用**：
      两张文件各自已经是「按绘制顺序」的正确朝向（左图 α 左小右大；右图 α 左大右小），
      ⛔ 不要再反转一次——2026-10-27 抽模板时正是多反了一次，右侧缝外端降到内容色
      （阳性对照 ⑤⑦⑨ 立刻假红：右 Δ−69.4／+28.2／+10.6）。
    · 只有回退剖面（`ALPHA_FALLBACK_45`，取自**左**图）时，side="r" 才需要反转。
    """
    vals = None
    from_file = False
    path = mask_path
    if path is None:
        path = MASK_L if side == "l" else MASK_R
    if path and os.path.isfile(path):
        try:
            im = Image.open(path)
            if im.mode not in ("RGBA", "LA"):
                im = im.convert("RGBA")
            w, h = im.size
            a = im.getchannel("A")
            if h > 1:
                a = a.resize((w, 1), Image.BOX)
            vals = list(a.tobytes())
            from_file = True
        except Exception:
            vals = None
    if vals is None:
        vals = list(ALPHA_FALLBACK_45)
    seq = _resample(vals, n)
    if side == "r" and not from_file:
        seq = seq[::-1]
    return [max(0.0, min(1.0, v / 255.0)) for v in seq]


class TwoLayerAlpha(object):
    """双层叠加 ＋ 两侧 alpha 渐变带的夹具生成器（几何全参数化）。"""

    MODES = ("feather", "black", "groove", "flat", "fade_to_black", "dip", "opaque")

    def __init__(self, vw=1920, vh=1080, slot_left=555, slot_w=810,
                 panel_w=555, gap=45, masks=None,
                 groove_scale=0.5, flat_value=90, dip_range=(14, 26), dip_scale=0.25):
        self.vw, self.vh = int(vw), int(vh)
        self.slot_left, self.slot_w = float(slot_left), float(slot_w)
        self.panel_w, self.gap = int(panel_w), int(gap)
        self.masks = masks or (None, None)
        self.groove_scale = float(groove_scale)
        self.flat_value = int(flat_value)
        self.dip_range = tuple(dip_range)
        self.dip_scale = float(dip_scale)
        self.content_w = self.slot_w - 2 * self.gap
        if self.content_w <= 0:
            raise ValueError("槽宽 %.0f 放不下 2×缝宽 %d" % (self.slot_w, self.gap))

    # --- alpha ---------------------------------------------------------
    def alpha(self, side="l"):
        p = self.masks[0] if side == "l" else self.masks[1]
        return mask_alpha(self.gap, side=side, mask_path=p)

    # --- 单侧缝 --------------------------------------------------------
    def _apply_mode(self, col, i, a, mode, seam_kwargs, front_col=None):
        if mode == "feather":
            return col
        if mode == "black":
            return Image.new(col.mode, col.size, 0)
        if mode == "groove":
            return col.point(lambda v: int(max(0, min(255, round(v * self.groove_scale)))))
        if mode == "flat":
            return Image.new(col.mode, col.size, self.flat_value)
        if mode == "fade_to_black":
            return col.point(lambda v: int(max(0, min(255, round(v * a)))))
        if mode == "opaque":
            # 渐隐完全没生效：整条缝都等于内容色（外端本该 ≈ 相邻面/黑底）⇒ C5 必红。
            # 对照 ⑯ 用；⛔ 不对应任何真机实现，纯缺陷造型。
            base = (front_col if front_col is not None else col).convert("RGB")
            return Image.new("RGB", col.size, base.getpixel((0, 0)))
        if mode == "dip":
            lo, hi = self.dip_range
            if lo <= i <= hi:
                k = self.dip_scale
                return col.point(lambda v: int(max(0, min(255, round(v * k)))))
            return col
        if callable(seam_kwargs.get("transform")):
            return seam_kwargs["transform"](i, a, col)
        raise ValueError("未知 seam_mode: %r（可用：%s）" % (mode, "/".join(self.MODES)))

    def seam_strip(self, back_col, front_col, side="l", mode="feather", **seam_kwargs):
        """生成一条 gap×vh 的缝（外端＝back_col，内端＝front_col）。"""
        alphas = self.alpha(side)
        mode = mode or "feather"
        if mode not in self.MODES and not callable(seam_kwargs.get("transform")):
            raise ValueError("未知 seam_mode: %r" % (mode,))
        out = Image.new(back_col.mode, (self.gap, self.vh))
        for i, a in enumerate(alphas):
            mask = Image.new("L", (1, self.vh), int(round(255 * a)))
            col = Image.composite(front_col, back_col, mask)
            col = self._apply_mode(col, i, a, mode, seam_kwargs, front_col)
            out.paste(col, (i, 0))
        return out

    # --- 整帧 ----------------------------------------------------------
    def render(self, back, front, front_seam=None, mode="feather", bright=0,
               back_r=None, **seam_kwargs):
        """back: 面板纹理（panel_w×vh）；front: 内容（content_w×vh）。

        返回 vw×vh 的整帧：背板 → 左面板 → 右面板 → 内容 → 左右缝。
        front_seam：造缝时取边缘结构的图（默认＝front；`seam_bright` 一类场景用）。
        back_r：右侧面板纹理（默认＝back ⇒ 左右对称）。真引擎 `_FRAME_PANEL % (variant,
        "l"/"r")` 本来就是**左右两张不同素材**（frost 实测面板内侧左 111~124／右 54~74），
        模板必须能造「左右异色」帧，C5 的「左缝对左面板／右缝对右面板」才有非平凡对照。
        """
        back = back.convert("RGB")
        if back_r is None:
            back_r = back
        back_r = back_r.convert("RGB")
        front = front.convert("RGB")
        if bright:
            front = front.point(lambda v: min(255, v + bright))
        seam_src = (front_seam or front).convert("RGB")
        if back.size != (self.panel_w, self.vh):
            back = back.resize((self.panel_w, self.vh))
        if back_r.size != (self.panel_w, self.vh):
            back_r = back_r.resize((self.panel_w, self.vh))
        cw = int(round(self.content_w))
        if front.size != (cw, self.vh):
            front = front.resize((cw, self.vh))
            seam_src = seam_src.resize((cw, self.vh))

        img = Image.new("RGB", (self.vw, self.vh), (90, 90, 90))
        img.paste(back, (0, 0))
        img.paste(back_r, (int(round(self.slot_left + self.slot_w)), 0))
        img.paste(front, (int(round(self.slot_left + self.gap)), 0))

        strip_l = self.seam_strip(back.crop((self.panel_w - 1, 0, self.panel_w, self.vh)),
                                  seam_src.crop((0, 0, 1, self.vh)), "l", mode, **seam_kwargs)
        img.paste(strip_l, (int(round(self.slot_left)), 0))
        strip_r = self.seam_strip(back_r.crop((0, 0, 1, self.vh)),
                                  seam_src.crop((cw - 1, 0, cw, self.vh)), "r", mode, **seam_kwargs)
        img.paste(strip_r, (int(round(self.slot_left + self.slot_w - self.gap)), 0))
        return img


# --- 自检 ---------------------------------------------------------------
def _texture(w, h, seed=0, base=60, span=70):
    data = bytes(min(255, max(0, base + (y * span) // max(1, h) + (x * 37 + y * 11 + seed) % 13))
                 for y in range(h) for x in range(w))
    return Image.frombytes("L", (w, h), data).convert("RGB")


def _col_mean(img, x0, x1):
    box = img.crop((x0, 0, x1, img.height)).convert("L")
    row = box.resize((1, 1), Image.BOX)
    return float(row.tobytes()[0])


def self_test():
    """两套几何各自验证：外端≈背板、内端≈内容、右缝是左缝的镜像。"""
    ok = 0
    fail = []
    geoms = [
        dict(vw=1920, vh=1080, slot_left=555, slot_w=810, panel_w=555, gap=45),
        dict(vw=1280, vh=720, slot_left=300, slot_w=400, panel_w=300, gap=20),
    ]
    for g in geoms:
        tag = "%dx%d slot=%d+%d gap=%d" % (g["vw"], g["vh"], g["slot_left"], g["slot_w"], g["gap"])
        fix = TwoLayerAlpha(**g)
        back = _texture(g["panel_w"], g["vh"], base=90, span=6)
        front = _texture(int(fix.content_w), g["vh"], base=60, span=70)
        frame = fix.render(back, front)
        sl = g["slot_left"]
        sw = g["slot_w"]
        gp = g["gap"]
        # 外端：缝第 1 列 ≈ 背板内侧末列
        pan_l = _col_mean(frame, sl - 1, sl)
        sea_l = _col_mean(frame, sl, sl + 1)
        if abs(sea_l - pan_l) <= 3.0:
            ok += 1
        else:
            fail.append("%s 左缝外端 %.1f 未收敛到背板 %.1f" % (tag, sea_l, pan_l))
        # 内端：缝最后一列 ≈ 内容首列
        cont_l = _col_mean(frame, sl + gp, sl + gp + 1)
        sea_in = _col_mean(frame, sl + gp - 1, sl + gp)
        if abs(sea_in - cont_l) <= 4.0:
            ok += 1
        else:
            fail.append("%s 左缝内端 %.1f 未收敛到内容 %.1f" % (tag, sea_in, cont_l))
        # 右缝是左缝镜像（同宽同剖面）
        pan_r = _col_mean(frame, sl + sw, sl + sw + 1)
        sea_r = _col_mean(frame, sl + sw - 1, sl + sw)
        if abs(sea_r - pan_r) <= 3.0:
            ok += 1
        else:
            fail.append("%s 右缝外端 %.1f 未收敛到背板 %.1f" % (tag, sea_r, pan_r))
        # 缺陷注入：fade_to_black 必须让外端显著低于背板（否则夹具抓不到 C5 型缺陷）
        bad = fix.render(back, front, mode="fade_to_black")
        sea_bad = _col_mean(bad, sl, sl + 1)
        if pan_l - sea_bad > 8.0:
            ok += 1
        else:
            fail.append("%s fade_to_black 未把外端拉低（%.1f vs 背板 %.1f）" % (tag, sea_bad, pan_l))
        # alpha 剖面：外端必须≈0、内端必须≈1（⛔ 线性斜坡也会过这一条，但它外端不是 0）
        a = fix.alpha("l")
        if a[0] <= 0.02 and a[-1] >= 0.98:
            ok += 1
        else:
            fail.append("%s alpha 剖面外端 %.3f / 内端 %.3f 不符合真机 mask" % (tag, a[0], a[-1]))
        # 右缝剖面必须是「左→右 = 内端亮→外端暗」：α 起于大、终于小
        ar = fix.alpha("r")
        if ar[0] >= 0.98 and ar[-1] <= 0.02:
            ok += 1
        else:
            fail.append("%s 右缝 α 剖面朝向错误（首列 %.3f / 末列 %.3f，应 1→0）"
                        % (tag, ar[0], ar[-1]))
        # 左右异色面板（back_r）：右缝外端必须收敛到 back_r 的内侧边缘（⛔ 不是 back 的）
        #   真引擎左右面板是两张素材（frost 左 111~124／右 54~74）⇒ 造缝源的"侧"必须跟面板走。
        back_r = _texture(g["panel_w"], g["vh"], base=28, span=6)
        fasym = fix.render(back, front, back_r=back_r)
        pan_r_asym = _col_mean(fasym, sl + sw, sl + sw + 1)
        sea_r_asym = _col_mean(fasym, sl + sw - 1, sl + sw)
        if abs(sea_r_asym - pan_r_asym) <= 3.0 and abs(pan_r_asym - pan_r) > 20.0:
            ok += 1
        else:
            fail.append("%s 异色右面板：外端 %.1f 未收敛到 back_r %.1f（或两侧面板无差 %.1f/%.1f）"
                        % (tag, sea_r_asym, pan_r_asym, pan_r, pan_r_asym))
    total = 7 * len(geoms)
    for f in fail:
        print("❌ " + f)
    print("=" * 60)
    if ok == total:
        print("✅ 双层叠加夹具模板自检通过（%d/%d，几何 %d 套）" % (ok, total, len(geoms)))
        return 0
    print("❌ 自检未通过 %d/%d" % (ok, total))
    return 1


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    print(__doc__)
