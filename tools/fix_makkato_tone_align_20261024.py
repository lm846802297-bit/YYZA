# -*- coding: utf-8 -*-
"""麦卡托鲇表情差分 02~08 —— 亮度对齐到 01（方案 A，主人 2026-10-24 拍板）

═══ 诊断结论（本轮实测，全部可复核） ═══
① **01 就是原画、未被调色**：01 与源基准 `麦卡托鲇_01_玄关扶帽檐.png` 同尺寸(953×1400)，
   两图都实心的 668758 px 上 luma 差 **mean=+0.00 / std=0.04**、分位差全 0.0
   ⇒ 那 46.1% 的「像素不同」全部落在 alpha=0 的不可见区（PNG 编码层差异）。
② **02~08 是 AI 重画**：与 01 上半身掩膜 IoU 仅 0.81~0.93（重出图会重画脸，非位移）。
③ **差异是纯亮度**：Lab 空间 L 相差 +12~16，而 a/b 差异 **<2**（色相/饱和度没跑偏）。
④ **系统性**：全库 24 组表情差分，11 组 02~08 比 01 亮 >10%，麦卡托 1.334 最严重。
   ⇒ 这是「AI 生成表情差分」的通病，不是本组个例。
⑤ 高光区 chroma/暖度与 01 一致（01=25.0/24.8，其余 18.9~24.8）⇒ 只是被拉亮，不是画了别的东西。

═══ 修法（方案 A · 主人选定） ═══
在 **CIELAB 的 L 通道**上做 CDF 直方图匹配，把 02~08 的不透明区 luma 分布映射到 01 的分布。
- ⛔ 只动 L：a/b 一位不动 ⇒ 色相/饱和度零改动（这是「对齐亮度」的最小侵入做法）
- ⛔ 只动 alpha>=1 的像素；alpha 通道**一位不动**
- 目标分布＝01 的 alpha>=250 像素 luma（原始未加工值）

═══ 已排除的错误做法（记下来免得重走） ═══
· 「按 13×13 窗口取参照色」⇒ 跨部位取样，修出方块色斑
· 「梯度能量下降 = 细节损失」⇒ **误报**。梯度是绝对 luma 单位，压暗 22% 必然掉 22%；
  改用**归一化对比度**(grad/mean、local std/mean) 复测，留存 **92~105%** ⇒ 实际无损失。
  ⭐ 这正是 35rg 的方法论：判据必须在「无损伤」情形下恒为常数。
· 「按部位框分区统计」⇒ 首版部位框框错了位置（画出来才发现），结论作废，改用配对法。

用法：
  python tools/fix_makkato_tone_align_20261024.py            # dry-run
  python tools/fix_makkato_tone_align_20261024.py --apply    # 真落盘
"""
import hashlib
import os
import shutil
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "美术", "透明底人物立绘", "本轮成果-麦卡托-香月", "表情差分_麦卡托鲇")
E = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")
OUT = os.path.join(ROOT, "tools", "_dbg_tone_align")
TAG = ".bak_tonealign_20261024"
def _verify_written(path, expect_size, expect_mode="RGBA", prev_md5=None):
    """写后自检（check_write_guard 要求）：读回复核尺寸/模式/md5。"""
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

# (美术侧, 游戏侧)；01 是基准，不作目标
PAIRS = [
    ("02_微笑_去背.png", "spr_makkato_01_sm.png"),
    ("03_惊讶_去背.png", "spr_makkato_01_su.png"),
    ("04_愤怒_去背.png", "spr_makkato_01_an.png"),
    ("05_困惑_去背.png", "spr_makkato_01_co.png"),
    ("06_傲慢_去背.png", "spr_makkato_01_mk.png"),
    ("07_自信_去背.png", "spr_makkato_01_de.png"),
    ("08_冷静_去背.png", "spr_makkato_01_cl.png"),
]
BASE = ("01_普通_去背.png", "spr_makkato_01_ne.png")


def load(p):
    return np.array(Image.open(p).convert("RGBA"))


def luma(rgb):
    return rgb[..., 0] * .299 + rgb[..., 1] * .587 + rgb[..., 2] * .114


def target_luma_from_base(base_rgba):
    """目标分布 = 01 的 alpha>=250 像素 luma（原始值）"""
    m = base_rgba[:, :, 3] >= 250
    return luma(base_rgba[:, :, :3][m].astype(np.float32))


def cdf_lut(src, dst, n=256):
    """CDF 匹配查表：使 src 的分布变成 dst 的分布，再 5 点平滑去阶梯"""
    sh, _ = np.histogram(src, bins=n, range=(0, 256))
    dh, _ = np.histogram(dst, bins=n, range=(0, 256))
    sc = np.cumsum(sh).astype(float); sc /= max(sc[-1], 1)
    dc = np.cumsum(dh).astype(float); dc /= max(dc[-1], 1)
    lut = np.array([min(np.searchsorted(dc, sc[i]), n - 1) for i in range(n)], float)
    k = np.array([1, 2, 3, 2, 1], float); k /= k.sum()
    return np.convolve(np.pad(lut, 2, mode="edge"), k, mode="valid")


def apply_lut_L(rgba, lut):
    """只改 L 通道；alpha 与 a/b 完全不动"""
    bgr = rgba[:, :, :3][:, :, ::-1].copy()
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    L = lab[:, :, 0].astype(np.float64)
    lab[:, :, 0] = np.clip(np.interp(L, np.arange(256), lut), 0, 255).astype(np.uint8)
    out = rgba.copy()
    out[:, :, :3] = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)[:, :, ::-1]
    # alpha=0 处保持原样（避免在不可见区产生假色）
    out[rgba[:, :, 3] == 0] = rgba[rgba[:, :, 3] == 0]
    return out


def norm_contrast(rgba):
    """归一化对比度：grad/mean 与 local_std/mean（35rg 口径：无损伤时应守恒）"""
    m = rgba[:, :, 3] >= 250
    L = luma(rgba[:, :, :3].astype(np.float32))
    mean = float(L[m].mean())
    g = cv2.cvtColor(rgba[:, :, :3][:, :, ::-1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    grad = float(np.sqrt(gx ** 2 + gy ** 2).mean())
    mf = cv2.blur(L, (9, 9)); L2 = cv2.blur(L * L, (9, 9))
    sd = np.sqrt(np.maximum(L2 - mf * mf, 0))
    lc = float((sd / np.maximum(mf, 1.0))[m].mean())
    return grad / max(mean, 1e-6), lc


def p50(rgba):
    m = rgba[:, :, 3] >= 250
    return float(np.percentile(luma(rgba[:, :, :3][m].astype(np.float32)), 50))


def main():
    os.makedirs(OUT, exist_ok=True)
    base = load(os.path.join(D, BASE[0]))
    tgt = target_luma_from_base(base)
    print("目标分布（01 原画，未加工）：p50=%.1f p95=%.1f p99=%.1f"
          % (np.percentile(tgt, 50), np.percentile(tgt, 95), np.percentile(tgt, 99)))
    print("模式: %s" % ("APPLY" if APPLY else "DRY-RUN"))
    print("=" * 104)

    tiles = []
    for art, game in PAIRS:
        for base_dir, fn in ((D, art), (E, game)):
            p = os.path.join(base_dir, fn)
            arr = load(p)
            m = arr[:, :, 3] >= 250
            src = luma(arr[:, :, :3][m].astype(np.float32))
            lut = cdf_lut(src, tgt)
            fixed = apply_lut_L(arr, lut)

            n0, c0 = norm_contrast(arr)
            n1, c1 = norm_contrast(fixed)
            d_a = (fixed[:, :, 3] != arr[:, :, 3]).sum()
            print("  %-22s p50 %5.1f → %5.1f ｜ 归一化对比度 %.3f→%.3f (%.0f%%) "
                  "局部对比度 %.3f→%.3f (%.0f%%) ｜ alpha 改动 %d"
                  % (fn, p50(arr), p50(fixed), n0, n1, n1 / max(n0, 1e-9) * 100,
                     c0, c1, c1 / max(c0, 1e-9) * 100, d_a))
            if base_dir == D:
                tiles.append((fn, arr, fixed))

            if APPLY:
                bak = p + TAG
                if not os.path.exists(bak):
                    shutil.copy2(p, bak)
                tmp = p + ".tmp_write"
                Image.fromarray(fixed, "RGBA").save(tmp, "PNG")
                prev = hashlib.md5(open(p, "rb").read()).hexdigest()
                os.replace(tmp, p)
                _verify_written(p, fixed.shape[1::-1], "RGBA", prev)
        print("-" * 104)

    # 交付对照图：01 基准 + 7 张「修前/修后」
    print("生成对照图 ...")
    base_img = Image.fromarray(base, "RGBA")
    bg = Image.new("RGB", base_img.size, (32, 34, 40)); bg.paste(base_img, (0, 0), base_img)
    ref = bg.resize((base_img.width // 6, base_img.height // 6), Image.LANCZOS)

    rows = []
    for fn, arr0, arr1 in tiles:
        pair = []
        for a in (arr0, arr1):
            im = Image.fromarray(a, "RGBA")
            b = Image.new("RGB", im.size, (32, 34, 40)); b.paste(im, (0, 0), im)
            pair.append(b.resize((im.width // 6, im.height // 6), Image.LANCZOS))
        rows.append(pair)
    w, h = ref.size
    canvas = Image.new("RGB", (w * 3 + 24, h * 8 + 8), (118, 118, 122))
    for i in range(8):
        canvas.paste(ref, (0, i * h))
    for i, (a0, a1) in enumerate(rows):
        canvas.paste(a0, (w + 12, i * h))
        canvas.paste(a1, (2 * w + 24, i * h))
    canvas.save(os.path.join(OUT, "tone_8rows.png"))
    print("  左=01基准(目标) 中=修前 右=修后 -> tools/_dbg_tone_align/tone_8rows.png")
    print("DONE" if APPLY else "DRY-RUN 完成，加 --apply 才真写")


if __name__ == "__main__":
    main()
