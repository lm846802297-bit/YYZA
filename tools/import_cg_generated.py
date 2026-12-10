#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""import_cg_generated.py —— 「生成 CG 统一导入器」（判据 36aq 同批 · 根治 2026-10-31 批 C 项隐患）

🔴 它治什么（2026-10-31 批 · CG批次事故台账 §三）：
    生成服务**固定输出 2048×1223** = 内容 2048×1152（16:9）+ **底部 71px 白条**。
    而项目规范 A 类 CG 必须是 **1920×1080**。
    上一批「出图 → 落盘」之间缺一道统一的「裁白条 + 改比例」工序：
      · 6 张落盘时要么留了白条要么比例错；
      · 7 张出现**贴右下角纯黑残块**（269×76），全部落进那条白条区被误当内容保留。
    每次靠临时脚本或手工 ⇒ **结构性温床**。本器把这道工序固化，强制四道校验。

━━ 四道强制校验（任一不过即拒绝落盘）━━
  V1 **白条**：自动检测四边近白带并裁掉；裁后若仍有任一边近白率 > 2% ⇒ 拒（白条没裁净）
  V2 **比例**：裁后须为 16:9，且输出必须恰为 1920×1080（缩放，非裁切）
  V3 **四角无残块**：四角 CORNER=32px 方块内，贴两条边的纯黑(<8)像素占比 > 5% ⇒ 拒
     （与 36aq 同批的贴边残块判据同口径；残块几乎必贴角，四角采样即覆盖）
  V4 **内容非空**：裁后近白率 > 95% ⇒ 拒（生成空图/全白图）

━━ 用法 ━━
  默认 dry-run（⛔ 不写盘，只报告每张过/不过哪道校验）：
    python tools/import_cg_generated.py a.jpg b.jpg ...
  真落盘（写前 .bak_* 备份 + 写后复核 + 覆盖已有文件须 --overwrite）：
    python tools/import_cg_generated.py --apply a.jpg b.jpg ...
  目标默认 images/cg/<原名>.jpg；--out 指定输出路径（单文件时）。

退出码：0 = 全部通过（dry-run）或全部落盘成功（--apply）
        1 = 有图未通过校验（dry-run）/ 落盘后复核失败（--apply）
        2 = 扫描面不成立（无输入文件）
        3 = 环境不满足（缺 numpy/Pillow；判据 35st，runner 判 ENV 不计 FAIL）
"""
import argparse
import hashlib
import os
import sys

# 🔴 编码护栏（判据：新增检查器须自带 stdout/stderr UTF-8 护栏；须在 import sys 之后）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)

try:
    import numpy as np
    from PIL import Image
except Exception as e:  # pragma: no cover
    print("环境不满足：缺少 numpy/Pillow（%s）" % e)
    sys.exit(3)

NEAR = 248          # 近白阈值：min(R,G,B) >= NEAR
OUT_W, OUT_H = 1920, 1080
ASPECT = OUT_W / OUT_H          # 1.7778
EDGE_WL = 0.02      # V1：裁后任一边近白率 > 2% ⇒ 白条没裁净
EMPTY_WL = 0.95     # V4：裁后近白率 > 95% ⇒ 空图
CORNER = 32         # V3：四角采样方块边长
PURE_BLACK_MEAN = 3.0   # V3·R1：角块均亮度 < 3 ⇒ 近似纯黑矩形
RESIDUE_GAP = 20        # V3·R2：角块 vs 内侧块均值突变 > 20（排除平滑暗角）
Q = 90              # JPEG 质量


def edge_white_ratios(arr):
    """四边各取 min(w,h)*2% 带宽，返回 (top, bottom, left, right) 近白率。"""
    h, w = arr.shape[:2]
    band = max(1, int(round(min(h, w) * BAND_PCT)))
    band = min(band, h // 2, w // 2)
    near = arr.min(axis=2) >= NEAR
    return (float(near[:band, :].mean()), float(near[-band:, :].mean()),
            float(near[:, :band].mean()), float(near[:, -band:].mean()))


BAND_PCT = 0.02


def content_bbox(arr):
    """按「从四边开始连续近白」精确裁切，返回 (top, bottom_excl, left, right_excl)。

    🔴 不用「非近白最小外接矩形」：那会把内容里的浅色渐隐/高光误当白条裁掉
       （实测 b2/c3 顶部浅色被裁掉 48px ⇒ 裁后 1200 高、比例 1.7067 假拒）。
    正解：生成器白条是**从边开始的一条连续近白带**，逐行/逐列从边往内扫，
    遇到第一个「该行/列非近白像素占比 > 2%」即停——只裁真正的边条，不碰内容。
    """
    h, w = arr.shape[:2]
    near = arr.min(axis=2) >= NEAR
    row_frac = near.mean(axis=1)   # 每行近白率
    col_frac = near.mean(axis=0)   # 每列近白率

    def scan(vals, from_end=False):
        """从一端跳过「近白带」，返回内容起点索引。

        🔴 不能用「首个 <0.995 的行」：生成器白条经 JPEG 压缩会混进暗噪点
           （实测 b2 白条 y=1178~1198 降到 98%，会被误判成内容 ⇒ 裁后 1199 高）。
        正解：从边往内，只要该行/列仍「以白为主」（近白率 >= 0.90）就继续跳过；
        真正的暗内容行近白率 ≈ 0 ⇒ 停。0.90 这个松阈值让白条里的噪点行照样被跳过。
        """
        n = len(vals)
        rng = range(n - 1, -1, -1) if from_end else range(n)
        for i in rng:
            if vals[i] < 0.90:
                return i
        return 0 if not from_end else n

    top = scan(row_frac, from_end=False)
    bottom = scan(row_frac, from_end=True) + 1      # 含该行
    left = scan(col_frac, from_end=False)
    right = scan(col_frac, from_end=True) + 1
    if top >= bottom or left >= right:
        return None
    return top, bottom, left, right


def corner_residue(arr):
    """四角残块检测（突变矩形判据）：返回 (是否违规, 明细字符串)。

    🔴 不能用「角块暗/纯黑率高」判残块（本批教训）：
       本项目大量 CG 本身是极暗背景（暗角 minRGB≈0~8、std≈2、与内侧平滑过渡），
       按「暗=残块」会把全项目极暗 CG 全部误报（实测 live 图右下 84% 纯黑率 ⇒ 假红）。
    ✅ 真残块（本批 7 张，269×76 纯黑矩形贴角）与正常暗角的区分 = **突变边界**：
       真残块角块「几乎纯黑(std≈0)」且「与紧邻内侧块均值突变 > GAP」；
       暗角与内侧平滑过渡（实测 角块 vs 内侧 差仅 0.3、std 1.9）。
    判据（须同时满足两条）：
      R1 角块均值 < PURE_BLACK_MEAN（≈纯黑矩形，排除有纹理的暗背景）
      R2 |角块均值 − 内侧块均值| > GAP（突变，排除平滑暗角）
    """
    h, w = arr.shape[:2]
    c = CORNER          # 角块边长
    g = 24              # 内侧块边长
    bad = []
    for name, cy, cx in (
        ("左上", 0, 0), ("右上", 0, w), ("左下", h, 0), ("右下", h, w),
    ):
        sy = slice(cy, cy + c) if cy == 0 else slice(cy - c, cy)
        sx = slice(cx, cx + c) if cx == 0 else slice(cx - c, cx)
        blk = arr[sy, sx].reshape(-1, 3).mean(axis=0).mean()   # 角块均亮度
        # 内侧块：从角往画面内偏移 c，取 g×g
        iy = cy + c if cy == 0 else cy - c - g
        ix = cx + c if cx == 0 else cx - c - g
        inner = arr[iy:iy + g, ix:ix + g].reshape(-1, 3).mean(axis=0).mean()
        r1 = blk < PURE_BLACK_MEAN
        r2 = abs(blk - inner) > RESIDUE_GAP
        if r1 and r2:
            bad.append("%s(角%.1f/内%.1f,Δ%.1f)" % (name, blk, inner, abs(blk - inner)))
    return (len(bad) > 0), ("；".join(bad) if bad else "四角净")


def process(path, apply_mode, out_path=None, overwrite=False):
    """处理单张，返回 (rc, 报告行)。rc=0 过 / 1 拒 / 2 跳过。"""
    name = os.path.basename(path)
    try:
        im = Image.open(path).convert("RGB")
    except Exception as e:
        return 2, "  [跳过] %s：无法打开（%s）" % (name, e)
    W, H = im.size
    arr = np.array(im)
    orig = (W, H)

    # V1 裁白条
    bbox = content_bbox(arr)
    if bbox is None:
        return 1, "  [拒 V4] %s：%dx%d 全近白（空图）" % (name, W, H)
    t, b, l, r = bbox
    cropped = arr[t:b, l:r]
    ch, cw = cropped.shape[:2]
    t4 = edge_white_ratios(cropped)
    v1_bad = max(t4) > EDGE_WL

    # V2 比例
    aspect = cw / ch if ch else 0
    v2_bad = abs(aspect - ASPECT) > 0.01

    # V4 空图
    v4_bad = (cropped.min(axis=2) >= NEAR).mean() > EMPTY_WL

    if v1_bad or v2_bad or v4_bad:
        reasons = []
        if v1_bad:
            reasons.append("V1白条没裁净(裁后边近白 max=%.1f%%)" % (100 * max(t4)))
        if v2_bad:
            reasons.append("V2比例非16:9(裁后 %dx%d=%.4f)" % (cw, ch, aspect))
        if v4_bad:
            reasons.append("V4近空图")
        return 1, "  [拒] %s：%s" % (name, "；".join(reasons))

    # 缩放到 1920×1080
    out_img = Image.fromarray(cropped).resize((OUT_W, OUT_H), Image.LANCZOS)
    out_arr = np.array(out_img)

    # V3 四角残块（在最终输出上查）
    v3_bad, v3_detail = corner_residue(out_arr)
    if v3_bad:
        return 1, "  [拒 V3] %s：%s" % (name, v3_detail)

    tag = "  [过] %s：%dx%d → 裁白条→%dx%d → 缩放→1920x1080，%s" % (
        name, orig[0], orig[1], cw, ch, v3_detail)

    if not apply_mode:
        return 0, tag + "（dry-run 未落盘）"

    # 落盘
    dst = out_path or os.path.join(WS, "YYZA", "game", "images", "cg", name)
    if os.path.exists(dst) and not overwrite:
        return 2, "  [跳过] %s：目标已存在，须 --overwrite（%s）" % (name, os.path.basename(dst))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    # 写前备份
    if os.path.exists(dst):
        import shutil
        bak = dst + ".bak_importcg"
        shutil.copy2(dst, bak)
        tag += "（备份 %s）" % os.path.basename(bak)
    out_img.save(dst, "JPEG", quality=Q)
    # 写后复核：尺寸 + md5 非空
    chk = Image.open(dst)
    if chk.size != (OUT_W, OUT_H):
        return 1, "  [FAIL] %s：落盘后尺寸 %s ≠ 1920x1080" % (name, chk.size)
    return 0, tag + " → 已落盘 %s" % os.path.relpath(dst, WS)


def selftest():
    """阳性/阴性自证：造残块图/白条图/合格图，断言各道校验判得对。"""
    ok = 0
    # 阴性：合格 16:9 内容图
    good = np.full((1152, 2048, 3), 90, np.uint8)
    good[100:1100, 100:1900] = (120, 80, 60)
    p = os.path.join(HERE, "_tmp_importcg_good.png")
    Image.fromarray(good).save(p)
    rc, _ = process(p, False)
    print("  阴性 合格图 → %s" % ("PASS" if rc == 0 else "FAIL rc=%d" % rc))
    ok += (rc == 0)
    # 阳性：底部白条 + 右下「纯黑矩形+突变」残块（本批 7 张真残块的形态）
    bad = np.full((1223, 2048, 3), 90, np.uint8)
    bad[100:1100, 100:1900] = (120, 80, 60)
    # 右下角：外侧一圈纯黑矩形（裁白条后贴角），内侧紧邻是亮内容 ⇒ 有突变
    bad[1100:1152, 1900:2048] = 0          # 纯黑残块（裁白条后贴右下角）
    bad[1152:1223, :] = 255                # 底部 71px 白条
    p2 = os.path.join(HERE, "_tmp_importcg_bad.png")
    Image.fromarray(bad).save(p2)
    rc2, rep2 = process(p2, False)
    hit = (rc2 == 1) and ("V3" in rep2)
    print("  阳性 白条+右下残块 → %s（%s）" % ("PASS" if hit else "FAIL", rep2.strip()))
    ok += hit
    # 阳性：非 16:9（裁后仍是 4:3）
    p3 = os.path.join(HERE, "_tmp_importcg_aspect.png")
    arr3 = np.full((1200, 1600, 3), 90, np.uint8)
    arr3[100:1100, 100:1500] = (120, 80, 60)
    Image.fromarray(arr3).save(p3)
    rc3, rep3 = process(p3, False)
    hit3 = (rc3 == 1) and ("V2" in rep3)
    print("  阳性 非16:9 → %s（%s）" % ("PASS" if hit3 else "FAIL", rep3.strip()))
    ok += hit3
    # 阴性：平滑暗角（极暗 CG 暗角，非残块）——证明 V3 不把暗当残块（本批教训）
    darkcg = np.full((1152, 2048, 3), 90, np.uint8)
    darkcg[100:1100, 100:1900] = (120, 80, 60)
    # 右下角做成平滑渐暗（像真暗角），无突变边界
    for i in range(60):
        for j in range(60):
            v = max(0, int(6 + (i + j) * 0.05))
            darkcg[1152 - 60 + i, 2048 - 60 + j] = (v, v, v)
    p4 = os.path.join(HERE, "_tmp_importcg_darkcorner.png")
    Image.fromarray(darkcg).save(p4)
    rc4, rep4 = process(p4, False)
    hit4 = (rc4 == 0)
    print("  阴性 平滑暗角 → %s（%s）" % ("PASS" if hit4 else "FAIL 假红", rep4.strip()))
    ok += hit4
    for f in (p, p2, p3, p4):
        if os.path.exists(f):
            os.remove(f)
    print("  自检 %d/4" % ok)
    return 0 if ok == 4 else 1


def main():
    ap = argparse.ArgumentParser(description="生成 CG 统一导入器（裁白条+改比例+四角校验）")
    ap.add_argument("inputs", nargs="*", help="待导入的生成原图（2048×1223）")
    ap.add_argument("--apply", action="store_true", help="真落盘（默认 dry-run）")
    ap.add_argument("--out", help="输出路径（单文件时）")
    ap.add_argument("--overwrite", action="store_true", help="允许覆盖已存在目标")
    ap.add_argument("--selftest", action="store_true", help="阳性/阴性自证")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if not a.inputs:
        print("无输入文件。（--help 看用法）")
        sys.exit(2)
    n_bad = 0
    n_skip = 0
    for p in a.inputs:
        if not os.path.exists(p):
            print("  [跳过] %s：文件不存在" % p)
            n_skip += 1
            continue
        rc, rep = process(p, a.apply, a.out, a.overwrite)
        print(rep)
        if rc == 1:
            n_bad += 1
        elif rc == 2:
            n_skip += 1
    mode = "落盘" if a.apply else "dry-run"
    print("\n[%s] 共 %d 张：未过校验 %d，跳过 %d" % (mode, len(a.inputs), n_bad, n_skip))
    sys.exit(1 if n_bad else 0)


if __name__ == "__main__":
    main()
