# -*- coding: utf-8 -*-
"""夕颜表情差分白边修复 v2（2026-10-24 · 放宽阈值 + 深色反污染）。

## 为什么需要 v2
v1（`fix_yugao_whiteedge_20261024.py`）三重收紧导致漏修：
  ① `min(r,g,b) >= 195`  ② 块 < 15px 直接丢  ③ 整块中位 min >= 200
⇒ 实测 8 张仍残留 5,256px 白边（01 独占 3,981px），全部落在 178~195 这档"灰白"。
v2 阈值放到 172，块面积下限降到 4px，chroma 上限放到 16。

## 修法（6 版实测，⛔ 别重走）
| 版 | 做法 | 结果 |
|---|---|---|
| A | 纯 RGB 邻色回填（源＝非白＋不透明） | 取到浅灰过渡 (162,141,129) ⇒ 回填后仍是浅灰白 ❌ |
| B | 只清 alpha | RGB 还是白的，羽化一抬 alpha ⇒ 灰白竖纹 ❌ |
| C | 深色回填＋清 alpha＋羽化 | 发丝区很好，裙摆留 1px 虚点 ❌ |
| D | C ＋ 无条件外扩 1px | 虚点消失但**发丝变细**（吃到真实头发）❌ |
| E | C ＋ MIN_AREA=4 | 虚点仍在（虚点不是独立小块，是块外 1px 环）❌ |
| **G（定稿）** | C ＋ **条件外扩**（外圈只吃 luma>=160 的浅色像素） | 白 3877→400px、刺眼白 3810→377px；不透明像素仅 −0.64% ✅ |

## 判据
- 白带形态实测：`alpha=255` 纯白 `(255,255,255)`，宽 2~8px，贴在轮廓外侧；
  外侧隔 1px 半透明头发色（alpha≈124）才是 alpha=0 的透明区
  ⇒ 邻接判据必须放到 **3px**，只取 1px 会漏判（外围中位 alpha 仍是 255）。
- 清 alpha **必须同时改 RGB**（否则羽化抬起的 alpha 会露出白，判据 35rb 的反向坑）。
- 填色取「块外 2px 环内最暗 20% 的中位 RGB」⇒ 融入暗部，不发明亮色。
- 迭代收敛：第 2 轮 0 块（剩余 400px 不属封闭块）⇒ 不需要多轮。

## 双端
美术侧与游戏侧**各自独立处理**（⛔ 不互相覆盖）——`03_悲伤`/`07_恐惧` 两端 RGB 本就不一致，
等待主人裁定；此处只清白边，不动两端的既有差异。

默认 dry-run；`--apply` 才写盘；`--preview` 出前后对比图。
"""
import io
import os
import sys
from collections import deque

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "美术", "透明底人物立绘", "夕颜_透明底_成果包", "表情差分")
ART_PKG = os.path.join(ROOT, "美术", "透明底人物立绘", "夕颜_透明底_成果包")
GAMEROOT = os.path.join(ROOT, "YYZA", "game")

# (美术侧绝对路径, 游戏侧相对 YYZA/game 的路径)
PAIRS = [(os.path.join(ART, a), "images/spr/expr/%s" % g) for a, g in [
    ("01_普通_去背.png", "spr_yugao_01_ne.png"),
    ("02_微笑_去背.png", "spr_yugao_01_sm.png"),
    ("03_悲伤_去背.png", "spr_yugao_01_sa.png"),
    ("04_愤怒_去背.png", "spr_yugao_01_an.png"),
    ("05_惊讶_去背.png", "spr_yugao_01_su.png"),
    ("06_娇羞_去背.png", "spr_yugao_01_sh.png"),
    ("07_恐惧_去背.png", "spr_yugao_01_fe.png"),
    ("08_冷静_去背.png", "spr_yugao_01_cl.png"),
]]
# 场景立绘（不在表情差分目录，游戏侧也不在 expr/）
PAIRS.append((os.path.join(ART_PKG, "今镜夕颜_03_长桌冷眼旁观.png"),
              "images/spr/spr_yugao_03.png"))

WHITE_MIN = 172       # v1 是 195；白边实测落在 178~195
MED_CHROMA = 16       # v1 是 8；浅灰白带 chroma 实测 2~16（棕色头发 ≥60，安全）
MIN_AREA = 4          # v1 是 15
EXTRA_LUMA = 160      # 条件外扩：外圈只吃比这更亮的像素（真实头发 luma 50~145）
FEATHER = 0.65        # 羽化半径（只作用于受影响区域）
TAG = "whiteedge2_20261024"


def _dilate(mask, n=1):
    r = mask.copy()
    for _ in range(n):
        nx = r.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx:
                    nx = nx | np.roll(np.roll(r, dy, axis=0), dx, axis=1)
        r = nx
    return r


def _label(mask):
    h, w = mask.shape
    lab = np.zeros((h, w), dtype=np.int32)
    n = 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if lab[y0, x0]:
            continue
        n += 1
        lab[y0, x0] = n
        st = [(y0, x0)]
        while st:
            y, x = st.pop()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = n
                    st.append((ny, nx))
    return lab, n


def find_blocks(arr):
    A = arr[..., 3].astype(np.int16)
    rgb = arr[..., :3].astype(np.int16)
    mn = rgb.min(axis=2)
    chroma = rgb.max(axis=2) - mn
    white = (A >= 150) & (mn >= WHITE_MIN) & (chroma <= MED_CHROMA)
    if not white.any():
        return []
    lab, n = _label(white)
    border = set()
    for edge in (lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]):
        border |= {int(v) for v in np.unique(edge) if v}
    out = []
    for i in range(1, n + 1):
        if i in border:      # 与画布四边连通 = 真背景
            continue
        m = lab == i
        area = int(m.sum())
        if area < MIN_AREA:
            continue
        if int(np.median(chroma[m])) > MED_CHROMA or int(np.median(mn[m])) < WHITE_MIN:
            continue
        out.append(m)
    return out


def darkest_fill_color(block, arr, radius=2, frac=0.2):
    """块外 radius 环内最暗 frac 比例像素的 RGB 中位（融入暗部，不发明亮色）。"""
    ring = _dilate(block, radius) & ~block
    A = arr[..., 3]
    sel = ring & (A >= 150)
    if not sel.any():
        return None
    rgb = arr[..., :3][sel].astype(np.float32)
    lum = rgb.mean(axis=1)
    k = max(1, int(len(lum) * frac))
    idx = np.argsort(lum)[:k]
    return np.median(rgb[idx], axis=0)


def process_array(arr):
    """返回 (work, info)。arr 不被修改。"""
    work = arr.copy()
    luma = work[..., :3].astype(np.float32).mean(axis=2)
    blocks = find_blocks(arr)
    touched = np.zeros(arr.shape[:2], dtype=bool)
    px = extra_px = 0
    for b in blocks:
        px += int(b.sum())
        c = darkest_fill_color(b, arr)
        ring = _dilate(b, 1) & ~b
        extra = ring & (luma >= EXTRA_LUMA)     # 条件外扩：只吃外圈的浅色残留
        extra_px += int(extra.sum())
        clr = b | extra
        if c is not None:
            work[..., :3][clr] = c.astype(np.uint8)
        work[..., 3][clr] = 0
        touched |= _dilate(b, 1)

    if touched.any():
        im = Image.fromarray(work, mode="RGBA")
        a = np.asarray(im.split()[3].copy()).astype(np.float32)
        blur = np.asarray(im.split()[3].filter(ImageFilter.GaussianBlur(FEATHER))).astype(np.float32)
        a[touched] = blur[touched]
        work[..., 3] = a.astype(np.uint8)
    return work, dict(blocks=len(blocks), px=px, extra=extra_px)


def white_stat(arr):
    A = arr[..., 3].astype(np.int16)
    rgb = arr[..., :3].astype(np.int16)
    mn = rgb.min(axis=2)
    ch = rgb.max(axis=2) - mn
    lum = rgb.mean(axis=2)
    return (int(((A >= 150) & (mn >= 178) & (ch <= 12)).sum()),
            int(((A >= 150) & (lum >= 200) & (ch <= 20)).sum()))


def _write_png(path, data):
    """二进制写盘：备份 → 临时文件 → os.replace（判据 30c / 35oe）。"""
    wb_io.backup(path, TAG)
    tmp = path + ".tmp_wb"
    with io.open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def handle(path, apply):
    im = Image.open(path).convert("RGBA")
    arr = np.asarray(im).copy()
    work, info = process_array(arr)
    s0, v0 = white_stat(arr)
    s1, v1 = white_stat(work)
    if apply and info["blocks"]:
        buf = io.BytesIO()
        Image.fromarray(work, mode="RGBA").save(buf, format="PNG", optimize=True)
        _write_png(path, buf.getvalue())
    opaque0 = int((arr[..., 3] >= 128).sum())
    opaque1 = int((work[..., 3] >= 128).sum())
    return dict(path=path, info=info, s0=s0, v0=v0, s1=s1, v1=v1,
                op0=opaque0, op1=opaque1)


def main():
    apply = "--apply" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    print("=" * 112)
    print("白边修复 v2 ｜ min>=%d chroma<=%d 块>=%dpx ｜ %s"
          % (WHITE_MIN, MED_CHROMA, MIN_AREA, "APPLY" if apply else "dry-run"))
    print("=" * 112)
    print("%-30s %5s %6s %6s %9s %9s %8s"
          % ("文件", "块", "清除px", "外扩px", "严格白 前→后", "刺眼白 前→后", "不透明Δ"))
    print("-" * 112)
    for art, rel in PAIRS:
        if only and os.path.basename(art) not in only:
            continue
        for p in (art, os.path.join(GAMEROOT, rel.replace("/", os.sep))):
            if not os.path.exists(p):
                print("%-30s ⛔ 不存在" % os.path.basename(p))
                continue
            r = handle(p, apply)
            i = r["info"]
            print("%-30s %5d %6d %6d  %4d→%-4d %4d→%-4d %+7.2f%%"
                  % (os.path.basename(p), i["blocks"], i["px"], i["extra"],
                     r["s0"], r["s1"], r["v0"], r["v1"],
                     100.0 * (r["op1"] - r["op0"]) / max(1, r["op0"])))
    if not apply:
        print("\n[dry-run] 加 --apply 才写盘")
    return 0


if __name__ == "__main__":
    sys.exit(main())
