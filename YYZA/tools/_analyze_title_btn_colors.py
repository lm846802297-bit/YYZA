# -*- coding: utf-8 -*-
"""标题画面按钮颜色像素分析 v2（2026-09-18）—— hover 命中版。

探针已按窗口缩放 warp 光标到「开始游戏」按钮（日志 set_pos(99,357)，scale=0.9056）。
本脚本验证：
  1. hover 帧按钮 1 区域出现 #f3e2bc 暖白文字像素（idle 帧同区没有）；
  2. idle 帧按钮列整体呈 #9a8f7a 暗金褐；
  3. 差分 bbox 落在按钮 1 文字处。
"""
from PIL import Image
import numpy as np
from pathlib import Path

BASE = Path(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\tools")
mm    = np.array(Image.open(BASE / "_shot_mm.png").convert("RGB")).astype(int)
mm2   = np.array(Image.open(BASE / "_shot_mm2.png").convert("RGB")).astype(int)
hover = np.array(Image.open(BASE / "_shot_mm_hover.png").convert("RGB")).astype(int)
H, W = mm.shape[0], mm.shape[1]
S = 978 / 1080.0  # 实测 scale（探针日志 0.9056）
print(f"截图: {W}x{H}，design→physical scale={S:.4f}")

def phys(dx, dy):
    return int(dx * S), int(dy * S)

IDLE = np.array([154, 143, 122])   # #9a8f7a
HOV  = np.array([243, 226, 188])   # #f3e2bc

def match(img, target, tol):
    d = np.sqrt(((img - target.reshape(1, 1, 3)) ** 2).sum(axis=2))
    return d < tol

# ---- 按钮 1 区域：design (95,360)-(430,430) ----
x0, y0 = phys(95, 360)
x1, y1 = phys(430, 430)
print(f"\n按钮1 区域 physical: ({x0},{y0})-({x1},{y1})")
b_mm    = mm[y0:y1, x0:x1]
b_hov   = hover[y0:y1, x0:x1]
n_idle_mm   = match(b_mm, IDLE, 42).sum()
n_idle_hov  = match(b_hov, IDLE, 42).sum()
n_warm_mm   = match(b_mm, HOV, 42).sum()
n_warm_hov  = match(b_hov, HOV, 42).sum()
print(f"  idle 帧: 暗金褐像素={n_idle_mm}  暖白像素={n_warm_mm}")
print(f"  hover 帧: 暗金褐像素={n_idle_hov}  暖白像素={n_warm_hov}")
verdict1 = (n_warm_hov > 200) and (n_idle_hov < n_idle_mm) and (n_idle_mm > 200)
print(f"  → hover 命中且文字变暖白: {'✅ 是' if verdict1 else '❌ 否'}")

# ---- 差分 bbox（hover vs mm，排除浮尘：用 mm/mm2 差分做噪声掩码）----
noise = np.abs(mm - mm2).mean(axis=2) > 25        # 浮尘区
diff  = (hover - mm).mean(axis=2)                  # hover 变亮为正
bright = (diff > 25) & (~noise)
ys, xs = np.where(bright)
print(f"\n[hover 变亮且非浮尘] 像素: {len(ys)} 个")
if len(ys):
    # 聚类：只保留最大连通倾向的左侧导航区
    sel = xs < 500
    ys2, xs2 = ys[sel], xs[sel]
    if len(ys2):
        bx0, by0, bx1, by1 = int(xs2.min()), int(ys2.min()), int(xs2.max()), int(ys2.max())
        print(f"  导航列变亮区 bbox: ({bx0},{by0})-({bx1},{by1})（{len(ys2)} px）")
        print(f"  预期按钮1文字区: ({x0},{y0})-({x1},{y1})")
        inside = ((xs2 >= x0) & (xs2 <= x1) & (ys2 >= y0) & (ys2 <= y1)).mean()
        print(f"  落在按钮1区域内的比例: {inside*100:.1f}%")

# ---- 全列 idle 暗金褐统计 ----
col = mm[:, :500]
n_all_idle = match(col, IDLE, 40).sum()
ys3, xs3 = np.where(match(col, IDLE, 40))
if len(ys3):
    avg = col[ys3, xs3].mean(axis=0)
    print(f"\n[idle 帧] 导航列 #9a8f7a 族像素: {n_all_idle} 个，平均色=({avg[0]:.0f},{avg[1]:.0f},{avg[2]:.0f})（目标 154,143,122）")

# ---- 对比图（按钮1特写）----
cx0, cy0 = phys(80, 350)
cx1, cy1 = phys(450, 445)
mm_c = Image.open(BASE / "_shot_mm.png").convert("RGB").crop((cx0, cy0, cx1, cy1))
hov_c = Image.open(BASE / "_shot_mm_hover.png").convert("RGB").crop((cx0, cy0, cx1, cy1))
w, h = mm_c.size
combo = Image.new("RGB", (w * 2 + 12, h), (20, 20, 20))
combo.paste(mm_c, (0, 0))
combo.paste(hov_c, (w + 12, 0))
combo.save(BASE / "_title_btn1_idle_vs_hover.png")
print(f"\n[产出] 按钮1 idle/hover 特写对比图 → tools/_title_btn1_idle_vs_hover.png ({w*2+12}x{h})")
