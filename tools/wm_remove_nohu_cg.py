# -*- coding: utf-8 -*-
"""wm_remove_nohu_cg.py —— 《鸦》DLC B 类人物特写 CG 的「元宝 AI生成」角标去除。

来历（2026-10-14）
----------------------------------------------------------------------------
《鸦》DLC 外发 AI 出图交付 175 件，落位后体检发现 **9 张 1057x1400 的 B 类人物
特写 CG 右下角带「元宝／AI生成」半透明角标**（同一批的 1920x1080 全屏图与全部
立绘 PNG 都干净——出图方对宽幅做了去水印、对竖幅特写漏了）。

水印几何（跨 9 张取交实测，判据：位置固定）
    角窗内总 bbox = (189,141)-(235,185) 于 300x220 角窗
    ⇒ 绝对坐标 (946,1321)-(992,1365)，约 47x45 px，距右 64 / 距下 34
    ⇒ 跨图交集 need>=8 得 671 px 纯水印像素（真实内容因逐图不同而互相抵消）
    ⭐ 另有一圈柔光亮晕（外扩约 60 px）——单掩字形会留白团（见下「判据」）

做法
----------------------------------------------------------------------------
① 掩码＝**水印足迹圆盘**（圆心＝上面 bbox 中心，半径 RF＝半高＋光晕余量）：
    ⛔ 不是只掩字形——实测只掩字形会留下一圈柔光亮斑（字形区残留 +10.5，
      目检可见白团）⇒ 水印是固定图形且含外发光，必须连光晕一起掩；
    ⛔ 也不掩整块 ROI——skill 的 full 模式虽干净，但会填掉 137x119 真实画面。
② cv2.inpaint(mask, Telea) 修复；原图先备份（不可逆操作）。
③ 逐张复验：角窗亮像素数必须降到 ≈0。

判据（承 35hw：三处一起看，只看字形会漏判光晕残留）
----------------------------------------------------------------------------
  字形(r<=22) / 晕(24..50) / 远场(78..96)，均相对本图远场取偏移：
    · 源            字形 +45.0   晕 −1.8
    · 只掩字形      +10.5（❌ 白团残留）
    · 整块 ROI      −4.4（✅ 但误伤 137x119 画面）
    · 本方案圆盘      −0.0（✅✅ 双清、远场零偏移、9 张目检无破坏）

用法
----------------------------------------------------------------------------
    <wm env python> tools/wm_remove_nohu_cg.py --scan    # 水印几何＋合理性
    <wm env python> tools/wm_remove_nohu_cg.py --dry     # 写到 _tmp_wm_out/ 供目检
    <wm env python> tools/wm_remove_nohu_cg.py --apply   # 覆盖原文件（先备份）
    <wm env python> tools/wm_remove_nohu_cg.py --verify  # 只报角窗亮像素读数

⚠️ 本机 cv2 在 **WorkBuddy 的 wm env** 里（判据 35hx），⛔ 别用 C:\\Python314 跑本器：
    C:\\Users\\84680\\.workbuddy\\binaries\\python\\envs\\wm\\Scripts\\python.exe
"""
from __future__ import annotations
import argparse
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CG_DIR = os.path.join(ROOT, "YYZA", "game", "images", "cg")
TMP_OUT = os.path.join(ROOT, "_tmp_wm_out")
BAK_DIR = os.path.join(ROOT, "tools", "_archive_bak_20261014")

FILES = [
    "cg_nohu_semiko_rabbit.jpg",
    "cg_nohu_doll_vs_semiko.jpg",
    "cg_nohu_semiko_pale.jpg",
    "cg_nohu_mercator.jpg",
    "cg_nohu_matsumushi_moon.jpg",
    "cg_nohu_doll_candle.jpg",
    "cg_nohu_kiss.jpg",
    "cg_nohu_kimono_sleeve.jpg",
    "cg_nohu_toi_entry.jpg",
]

# 角窗（相对右下角）——须完整覆盖水印 bbox 且留出 inpaint 的邻域素材
CW, CH = 300, 220
# 亮且低饱和＝白色半透明水印像素
BRIGHT_MIN = 120
SAT_MAX = 55
# 🔴 交集阈值：9 张里至少这么多张同时命中 ⇒ 判为水印本体。
#   ⛔ 不能取小值（need=3 时亮背景图之间也会互相命中 ⇒ 掩码涨到 209x187，
#   把真实内容一起 inpaint 掉）；need>=8 实测得 671 px / 43x44，与目检的水印
#   字形范围吻合。这正是「位置固定」这一先验的用法（承 35hl 扫描器三防）。
INTERSECT_NEED = 8
# 掩码合理性上界（角窗内）：足迹圆盘约 117x115，留出余量
MASK_W_MAX, MASK_H_MAX = 125, 125
# 足迹圆盘：半径＝水印 bbox 半高＋光晕余量。实测 r58 最优（见「判据」节）。
#   ⛔ 只掩字形 ⇒ 白团残留；⛔ 掩整块 ROI(137x119) ⇒ 误伤真实画面。
#   ⭐ 光晕实测外扩约 60 px（字形半高 22 + 38）⇒ 半高 +38 得 r≈58-60。
#   ⚠️ 别改成「半高+DISC_PAD 的 DISC_PAD=1x」这种近身值：实测 r34 仍有 +6.3 白团。
DISC_PAD = 38
INPAINT_RADIUS = 6
JPEG_Q = 95


def imread(p):
    """CJK 路径安全读。"""
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite(p, img, quality=JPEG_Q):
    """CJK 路径安全写（JPEG）。"""
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise RuntimeError("encode failed: " + p)
    buf.tofile(p)


def bright_mask(roi_bgr):
    """角窗内「亮且低饱和」像素掩码（uint8 0/1）。"""
    b, g, r = (roi_bgr[:, :, i].astype(int) for i in range(3))
    mn = np.minimum(np.minimum(b, g), r)
    mx = np.maximum(np.maximum(b, g), r)
    return ((mn > BRIGHT_MIN) & ((mx - mn) < SAT_MAX)).astype(np.uint8)


def build_shared_mask(paths):
    """跨图取交 → 水印**足迹**掩码（角窗坐标系）：字形 ∪ 圆形光晕。

    两步：
      1) 跨 9 张取交集 ⇒ 水印字形本体（真实内容逐图不同 ⇒ 相互抵消）；
      2) 以字形 bbox 中心为圆心、半径 RF 画圆盘 ⇒ 覆盖外发光。

    ⚠️ 交集需要**水印仍在**才成立 ⇒ 首次构建后缓存到 `_tmp_wm_out/`，
    之后 `verify` 复用缓存（否则清理完再 verify 会得到空掩码＝假绿）。
    缓存两份：mask.npy ＋ mask_bbox.npy（供 scan 报告与合理性检查）。

    返回 (mask, bbox)。
    """
    cache = os.path.join(TMP_OUT, "mask.npy")
    cache_bb = os.path.join(TMP_OUT, "mask_bbox.npy")
    if os.path.isfile(cache) and os.path.isfile(cache_bb) and not _NO_CACHE:
        return np.load(cache), tuple(int(v) for v in np.load(cache_bb))

    acc = None
    for p in paths:
        img = imread(p)
        if img is None:
            raise RuntimeError("读不到: " + p)
        h, w = img.shape[:2]
        roi = img[h - CH:h, w - CW:w]
        m = bright_mask(roi)
        acc = m if acc is None else acc + m
    glyph = (acc >= INTERSECT_NEED).astype(np.uint8)
    ys, xs = np.nonzero(glyph)
    if len(xs) == 0:
        raise RuntimeError("交集为空 ⇒ 水印已清掉或 FILES 不符；删 _tmp_wm_out/ 重试")
    bb = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
    cx = (bb[0] + bb[2]) // 2
    cy = (bb[1] + bb[3]) // 2
    rf = max(bb[3] - bb[1], bb[2] - bb[0]) // 2 + DISC_PAD
    yy, xx = np.mgrid[0:CH, 0:CW]
    disc = (np.maximum(np.abs(xx - cx), np.abs(yy - cy)) <= rf).astype(np.uint8)
    shared = np.clip(glyph + disc, 0, 1).astype(np.uint8)
    try:
        os.makedirs(TMP_OUT, exist_ok=True)
        np.save(cache, shared)
        np.save(cache_bb, np.array(bb))
    except OSError:
        pass
    return shared, bb


_NO_CACHE = False


def common_bright(paths):
    """跨图共同亮像素计数（水印存在时的判据量）。

    ⭐ 为什么用它而不是「字形区亮像素数」：inpaint 是用**邻域**填充的，
    亮背景图（烛光／白瓷砖）填出来本来就亮 ⇒ 按「字形区亮像素」判残留会把
    **正确结果**报成残留（假红，同 35hw：判据比被测对象宽）。
    水印是**固定位置**的 ⇒ 跨 9 张取交时真实内容互相抵消、只有水印留下；
    去掉水印后交集自然塌到 ≈0。这才是与「位置固定」先验一致的判据。
    """
    acc = None
    for p in paths:
        img = imread(p)
        if img is None:
            raise RuntimeError("读不到: " + p)
        h, w = img.shape[:2]
        m = bright_mask(img[h - CH:h, w - CW:w])
        acc = m if acc is None else acc + m
    return int((acc >= INTERSECT_NEED).sum()), acc


def glyph_region(paths):
    """水印字形 bbox（跨 9 图交集）。

    ⚠️ 必须在**水印仍在**时调用；清完后交集为空。
    """
    acc = None
    for p in paths:
        img = imread(p)
        h, w = img.shape[:2]
        m = bright_mask(img[h - CH:h, w - CW:w])
        acc = m if acc is None else acc + m
    ys, xs = np.nonzero(acc >= INTERSECT_NEED)
    if len(xs) == 0:
        raise RuntimeError("交集为空 ⇒ 水印已清掉")
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))


def cmd_scan(args):
    paths = [os.path.join(CG_DIR, f) for f in FILES]
    shared, bb = build_shared_mask(paths)
    gx0, gy0, gx1, gy1 = bb
    mw, mh = gx1 - gx0 + 1, gy1 - gy0 + 1
    cx = (gx0 + gx1) // 2
    cy = (gy0 + gy1) // 2
    rf = max(mh, mw) // 2 + DISC_PAD
    n_common, _ = common_bright(paths)
    print("水印字形（跨 9 图交集）：%d px  bbox(角窗) (%d,%d)-(%d,%d)  %dx%d"
          % (int(((shared > 0).sum())), gx0, gy0, gx1, gy1, mw, mh))
    print("足迹圆盘：圆心 (%d,%d)  半径 %d ⇒ 掩码 %d px"
          % (cx, cy, rf, int(shared.sum())))
    ok_mask = (2 * rf + 1 <= MASK_W_MAX and 2 * rf + 1 <= MASK_H_MAX)
    print("掩码合理性：%s（上界 %dx%d；整块 ROI 137x119 判过宽）"
          % ("✅" if ok_mask else "🔴 过宽，会误伤真实内容", MASK_W_MAX, MASK_H_MAX))
    print("跨图共同亮像素（水印存在时应 >0）：%d" % n_common)
    print("（角窗 %dx%d；绝对坐标 = 右下角回推）" % (CW, CH))
    print()
    print("%-34s %10s" % ("文件", "角窗亮像素"))
    for f, p in zip(FILES, paths):
        img = imread(p)
        print("%-34s %10d"
              % (f, int(bright_mask(img[img.shape[0] - CH:, img.shape[1] - CW:]).sum())))
    return 0 if ok_mask else 1


def _process(args, write_dir=None, backup=False):
    paths = [os.path.join(CG_DIR, f) for f in FILES]
    shared, bb = build_shared_mask(paths)
    gx0, gy0, gx1, gy1 = bb
    rf = max(gy1 - gy0, gx1 - gx0) // 2 + DISC_PAD
    if 2 * rf + 1 > MASK_W_MAX or 2 * rf + 1 > MASK_H_MAX:
        print("🔴 掩码过宽（直径 %d > 上界 %d）⇒ 拒绝执行，先调 DISC_PAD"
              % (2 * rf + 1, MASK_W_MAX))
        return 1
    if write_dir:
        os.makedirs(write_dir, exist_ok=True)
    if backup:
        os.makedirs(BAK_DIR, exist_ok=True)

    before_common, _ = common_bright(paths)
    print("掩码：%d px（字形 ∪ 圆盘 r%d）" % (int(shared.sum()), rf))
    print("处理前：跨图共同亮像素 = %d（水印本体量）\n" % before_common)

    out_paths = []
    for f, p in zip(FILES, paths):
        img = imread(p)
        if img is None:
            print("  ❌ 读不到 %s" % f)
            continue
        h, w = img.shape[:2]
        # 把角窗掩码贴回全图坐标
        full = np.zeros((h, w), np.uint8)
        full[h - CH:h, w - CW:w] = shared
        out = cv2.inpaint(img, full, INPAINT_RADIUS, cv2.INPAINT_TELEA)

        if write_dir:
            dst = os.path.join(write_dir, f)
        else:
            dst = p
            if backup:
                shutil.copy2(p, os.path.join(BAK_DIR, f + ".bak_wmfix_20261014"))
        imwrite(dst, out)
        out_paths.append(dst)
        print("  ✅ %-34s 已修复" % f)

    # ⭐ 判据＝处理后重算**跨图交集**（水印固定位置 ⇒ 清干净则交集塌到 ≈0）
    #    ⚠️ 必须读**输出**路径：dry 模式写 TMP_OUT，读源目录会得到「没变」的假红。
    after_common, _ = common_bright(out_paths)
    print("\n处理后：跨图共同亮像素 = %d" % after_common)
    ok = after_common == 0
    print("[%s] %s（%d → %d）"
          % ("dry" if write_dir else "apply",
             "✅ 全部清理干净" if ok else "⚠️ 仍有共同残留", before_common, after_common))
    if write_dir:
        print("输出目录（供目检）:", write_dir)
    if backup:
        print("备份目录:", BAK_DIR)
    return 0 if ok else 1


def cmd_dry(args):
    return _process(args, write_dir=TMP_OUT, backup=False)


def cmd_apply(args):
    return _process(args, write_dir=None, backup=True)


def cmd_verify(args):
    """独立复验：不看掩码，直接重算**跨图共同亮像素**。

    ⭐ 这是最干净的判据——水印固定位置 ⇒ 清干净后 9 张的交集必然塌到 0；
    它不依赖任何缓存掩码，也不受「inpaint 填出来亮不亮」影响。
    """
    paths = [os.path.join(CG_DIR, f) for f in FILES]
    n_common, acc = common_bright(paths)
    print("%-34s %10s" % ("文件", "角窗亮像素"))
    for f, p in zip(FILES, paths):
        img = imread(p)
        h, w = img.shape[:2]
        print("%-34s %10d" % (f, int(bright_mask(img[h - CH:h, w - CW:w]).sum())))
    print("\n跨图共同亮像素 = %d  %s"
          % (n_common, "✅ 水印已清除" if n_common == 0 else "⚠️ 仍有共同残留"))
    if n_common:
        ys, xs = np.nonzero(acc >= INTERSECT_NEED)
        print("  残留 bbox(角窗) (%d,%d)-(%d,%d)" % (xs.min(), ys.min(), xs.max(), ys.max()))
    return 0 if n_common == 0 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "dry", "apply", "verify"])
    ap.add_argument("--rebuild", action="store_true",
                    help="强制重建掩码（verify 默认复用缓存）")
    args = ap.parse_args()
    global _NO_CACHE
    # scan/dry/apply 都在水印仍在时跑 ⇒ 强制重建，避免用到陈旧缓存
    if args.cmd != "verify" or args.rebuild:
        _NO_CACHE = True
    return {"scan": cmd_scan, "dry": cmd_dry,
            "apply": cmd_apply, "verify": cmd_verify}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
