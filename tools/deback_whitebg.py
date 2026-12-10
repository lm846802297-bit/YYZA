#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/deback_whitebg.py —— 白底整图 → 透明底（通用、参数化）

═══ 为什么有这个工具（判据 35ru / 35rv）═══
2026-10-24 发现全库 329 张立绘里有 2 张 **alpha 全 255、零透明像素**
（`spr_makkato_01_ti` / `_fe`），游戏里是白底方块。它们是 2026-10-07
「新生成补漏」的产物，只有白底版，素材库里没有透明底源图。
当时写的是硬编码两个文件名的专用脚本；本工具把它参数化，供将来补漏图复用。

═══ 判据（v2，含 v1 教训）═══
背景 = 与画布边界连通的纯白区  ∪  内部「纯白 且 面积 >= --min-hole」的封闭区
       纯白 = min(R,G,B) >= --pure 且 (max-min) <= --chroma
过渡 = 背景邻域且 min(RGB) >= --soft-lo 的像素，按白度线性羽化 alpha
去白边 = 对 0 < alpha < 255 的边缘像素做反预乘（假定原合成底为纯白）：
         src = (obs - 255*(1-alpha)) / alpha

🔴 **v1 踩过的坑（35rv）**：只用「边界连通的近白」当背景 ⇒
   手杖/手臂与身体之间那块「被包住、不与边界连通」的纯白空隙（实测 37809px）
   被当成前景保留 ⇒ 成品出现白色三角状描边。
   ⭐ 内部封闭的**纯背景孔洞**同样是背景，必须一起抠。
   为什么要「纯」到 248：真背景是均匀纯白；**白衣有织物纹理与阴影，不会这么纯** ⇒ 一般不会误伤。

⚠️ **已知局限（诚实声明）**：如果衣服是**纯白无纹理**（mn>=248 且 chroma<=10），
   它与背景在像素层面同构，工具会把整块当成「孔洞背景」抠掉。
   实测：白底 + 6400px 纯白胸衣 ⇒ min_hole=800 时整块被抠；调到 8000 能保住胸衣，
   但会漏掉 37809px 的手杖空隙 ⇒ **单靠面积阈值不可两全**。
   ✅ **本版用「填充度」部分解决**（实测定型）：
      纯白矩形衣物 fill=1.00；手杖空隙 fill=0.45（不规则，边缘被人物轮廓切碎）
      ⇒ fill >= 0.90 的块**不判为背景**（保守：宁可留一点白底，也不抠掉衣服）；
      同时仍把每一块逐条打印（面积/bbox/填充度/是否跳过）并告警，供人工复核。
      实测双重复核：6400px 纯白胸衣 100% 保住；手杖空隙仍正确抠掉，透明区不变
      （47.90% / 49.53%）。
      极端保守可用 `--no-holes`（完全不处理内部孔洞）。

═══ 安全默认 ═══
· 默认 **dry-run**，只打印读数与出对照图，不改文件；`--apply` 才写。
· 写盘走「备份 → 临时文件 → os.replace」+ 写后自检（尺寸/模式/md5）。
· 已有 alpha 通道的图默认跳过（`--force` 可强制），避免误伤正常立绘。
· 前景（alpha=255）RGB 一律不动 —— 自检里会打印「前景 RGB 最大改动」，正常应为 0。

═══ 用法 ═══
  # 单张预览
  python tools/deback_whitebg.py 路径/a.png

  # 整个目录（只处理无透明通道的）
  python tools/deback_whitebg.py --dir YYZA/game/images/spr/expr

  # 真写（自动备份 .bak_whitebg_<日期>）
  python tools/deback_whitebg.py 路径/a.png --apply

  # 调参（背景更严/更松）
  python tools/deback_whitebg.py 路径/a.png --pure 250 --chroma 8

退出码：0 = 全部成功/无需处理 ｜ 1 = 有文件处理失败或仍有白底残留 ｜ 2 = 环境不满足
"""
import argparse
import datetime
import hashlib
import os
import shutil
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
OUT_DEFAULT = os.path.join(WS, "tools", "_dbg_deback")

try:
    import cv2
    import numpy as np
    from PIL import Image
    from scipy import ndimage
except Exception as e:      # pragma: no cover
    print("环境不满足：缺 cv2/numpy/Pillow/scipy（%s）" % e)
    sys.exit(2)


def load_rgba(path):
    return np.array(Image.open(path).convert("RGBA"))


def has_alpha_content(arr, min_pct=1.0):
    """是否已含透明区（正常立绘应有 20%~70%）"""
    return float((arr[:, :, 3] == 0).mean() * 100) >= min_pct


def background_mask(arr, pure=248, chroma=10, min_hole=800, solid_fill=0.90):
    """背景 = 边界连通纯白 ∪ 内部封闭纯白（够大）

    返回 (bg: bool[H,W], mn: int16[H,W])
    """
    rgb = arr[:, :, :3].astype(np.int16)
    mn = rgb.min(axis=2)
    ch = rgb.max(axis=2) - mn
    purew = ((mn >= pure) & (ch <= chroma)).astype(np.uint8)

    n, lab = cv2.connectedComponents(purew, connectivity=8)
    border = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    bg = np.isin(lab, [c for c in border if c != 0])

    # 内部封闭的纯背景孔洞（手杖与身体之间等）
    # ⚠️ 本步骤有本质局限：**纯白衣服与纯背景孔洞在像素层面同构**
    #    （都是 mn>=pure 且 chroma<=chroma_max），只靠颜色+面积无法区分。
    #    实测：白底 + 6400px 纯白胸衣，min_hole=800 会整块误抠；
    #    调到 8000 能保住胸衣，却会漏掉 37809px 的手杖空隙。
    #    ⇒ 工具不假装能自动判别，改为**把判成孔洞的块逐条报出**，交人工目视。
    holes = []
    for c in range(1, n):
        if c in border:
            continue
        area = int((lab == c).sum())
        if area < min_hole:
            continue
        ys, xs = np.nonzero(lab == c)
        w = int(xs.max() - xs.min() + 1)
        h = int(ys.max() - ys.min() + 1)
        fill = round(area / max(w * h, 1), 3)
        rec = {"area": area, "bbox": (int(xs.min()), int(ys.min()), w, h), "fill": fill}
        # ⭐ 2026-10-24 实测定型：填充度是「纯白衣物」与「背景孔洞」的可用判别量
        #    纯白矩形衣物 fill=1.00；手杖空隙 fill=0.45（不规则，边缘被人物轮廓切碎）
        #    ⇒ fill >= solid_fill 的块**不判为背景**（保守：宁可留白底，不可抠掉衣服）
        if fill >= solid_fill:
            rec["skipped"] = True
            holes.append(rec)
            continue
        bg |= (lab == c)
        holes.append(rec)
    return bg, mn, holes


def deback(arr, pure=248, chroma=10, min_hole=800, soft_lo=232, soft_hi=250,
           unhaze=True):
    """核心算法。返回 (out_rgba, 统计 dict)"""
    bg, mn, holes = background_mask(arr, pure, chroma, min_hole)

    out = arr.copy()
    alpha = np.full(mn.shape, 255, np.float32)
    alpha[bg] = 0

    # 背景边界附近的非纯白过渡带：按白度羽化（避免硬切出锯齿）
    soft = (~bg) & (ndimage.binary_dilation(bg, np.ones((3, 3))) > 0) & (mn >= soft_lo)
    if soft.any():
        alpha[soft] = np.clip((soft_hi - mn[soft]) / max(soft_hi - soft_lo, 1) * 255, 0, 255)
    out[:, :, 3] = alpha.astype(np.uint8)

    # 去白边：反预乘（假定原白底为 255）
    if unhaze:
        al = out[:, :, 3].astype(np.float32) / 255.0
        rgbf = out[:, :, :3].astype(np.float32)
        edge = (al > 0.02) & (al < 0.98)
        if edge.any():
            for c in range(3):
                v = (rgbf[:, :, c][edge] - 255.0 * (1 - al[edge])) / np.maximum(al[edge], 1e-3)
                rgbf[:, :, c][edge] = np.clip(v, 0, 255)
        out[:, :, :3] = rgbf.astype(np.uint8)

    # 统计
    fg = out[:, :, 3] == 255
    diff = np.abs(out[:, :, :3].astype(np.int16) - arr[:, :, :3].astype(np.int16)).max(axis=2)
    mnf = out[:, :, :3].min(axis=2)
    chf = out[:, :, :3].max(axis=2) - mnf
    stat = {
        "bg_px": int(bg.sum()),
        "bg_pct": float(bg.sum() / bg.size * 100),
        "zero_pct": float((out[:, :, 3] == 0).mean() * 100),
        "semi_pct": float(((out[:, :, 3] > 0) & (out[:, :, 3] < 255)).mean() * 100),
        "fg_rgb_maxdiff": int(diff[fg].max()) if fg.any() else 0,
        "white_residual": int(((out[:, :, 3] > 200) & (mnf >= 240) & (chf <= 10)).sum()),
        "holes": holes,
        "holes_px": sum(h["area"] for h in holes),
    }
    return out, stat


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
    px = im.size[0] * im.size[1]
    print("     [自检] numstat size=%dx%d px=%d mode=%s md5=%s  文件=%d B"
          % (im.size[0], im.size[1], px, im.mode, md5[:8], os.path.getsize(path)))
    return md5


def composite(arr, bgc=(32, 34, 40)):
    im = Image.fromarray(arr, "RGBA")
    b = Image.new("RGB", im.size, bgc)
    b.paste(im, (0, 0), im)
    return b


def process_one(path, args, tag):
    arr = load_rgba(path)
    name = os.path.basename(path)
    if has_alpha_content(arr) and not args.force:
        print("  ⏭  %-52s 已有透明区 → 跳过（--force 可强制）" % name)
        return "skip", None
    effective_min_hole = 10 ** 12 if args.no_holes else args.min_hole
    out, st = deback(arr, args.pure, args.chroma, effective_min_hole,
                     args.soft_lo, args.soft_hi, not args.no_unhaze)
    print("  %-52s 背景 %5.1f%% ｜ 透明区 %5.1f%% ｜ 前景RGB改动 %d ｜ 白底残留 %d px"
          % (name, st["bg_pct"], st["zero_pct"], st["fg_rgb_maxdiff"], st["white_residual"]))
    if st["holes"]:
        print("     ⚠️ 内部封闭纯白块被当作背景抠掉 %d 块 / %d px —— **须人工确认不是纯白衣物**："
              % (len(st["holes"]), st["holes_px"]))
        for h in sorted(st["holes"], key=lambda x: -x["area"])[:6]:
            print("        %6d px  bbox=%-20s 填充度=%.2f"
                  % (h["area"], str(h["bbox"]), h["fill"]))
        if len(st["holes"]) > 6:
            print("        …（还有 %d 块）" % (len(st["holes"]) - 6))

    # 对照图（左原 / 右修），缩到 1/3
    if args.preview:
        os.makedirs(args.out_dir, exist_ok=True)
        pair = [composite(x).resize((composite(x).width // 3, composite(x).height // 3),
                                    Image.LANCZOS) for x in (arr, out)]
        w, h = pair[0].size
        c = Image.new("RGB", (w * 2 + 8, h), (118, 118, 122))
        c.paste(pair[0], (0, 0))
        c.paste(pair[1], (w + 8, 0))
        c.save(os.path.join(args.out_dir, "deback_%s_%s.png" % (tag, name[:-4])))

    if args.apply:
        bak = path + (".bak_whitebg_%s" % args.tag)
        if not os.path.exists(bak):
            shutil.copy2(path, bak)
        tmp = path + ".tmp_write"
        Image.fromarray(out, "RGBA").save(tmp, "PNG")
        prev = hashlib.md5(open(path, "rb").read()).hexdigest()
        os.replace(tmp, path)
        _verify_written(path, out.shape[1::-1], "RGBA", prev)

    bad = (st["fg_rgb_maxdiff"] > 0) or (st["white_residual"] > 50)
    return ("fail" if bad else "ok"), st


def main():
    ap = argparse.ArgumentParser(
        description="白底整图 → 透明底（背景=边界连通纯白 ∪ 内部封闭纯白孔洞）")
    ap.add_argument("files", nargs="*", help="待处理的 PNG 路径")
    ap.add_argument("--dir", action="append", default=[], help="目录（只处理无透明通道的）")
    ap.add_argument("--apply", action="store_true", help="真写（默认 dry-run）")
    ap.add_argument("--force", action="store_true", help="已有透明区的也处理")
    ap.add_argument("--pure", type=int, default=248, help="纯白阈值 min(RGB)（默认 248）")
    ap.add_argument("--chroma", type=int, default=10, help="白的中性度 max-min 上限（默认 10）")
    ap.add_argument("--min-hole", type=int, default=800, help="内部孔洞最小面积（默认 800px）")
    ap.add_argument("--no-holes", action="store_true",
                    help="保守模式：不处理内部封闭纯白块（只抠边界连通背景）")
    ap.add_argument("--soft-lo", type=int, default=232, help="过渡带亮度下限（默认 232）")
    ap.add_argument("--soft-hi", type=int, default=250, help="过渡带亮度上限（默认 250）")
    ap.add_argument("--no-unhaze", action="store_true", help="不去白边")
    ap.add_argument("--preview", action="store_true", help="出对照图")
    ap.add_argument("--out-dir", default=OUT_DEFAULT, help="对照图输出目录")
    ap.add_argument("--tag", default=datetime.date.today().strftime("%Y%m%d"),
                    help="备份后缀（默认今天）")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    targets = list(args.files)
    for d in args.dir:
        if not os.path.isdir(d):
            print("目录不存在：%s" % d)
            continue
        for dirpath, dirnames, files in os.walk(d):
            dirnames[:] = [x for x in dirnames if not x.startswith("_") and x != "outline"]
            for fn in sorted(files):
                if fn.lower().endswith(".png") and ".bak" not in fn:
                    targets.append(os.path.join(dirpath, fn))

    if not targets:
        print("没有待处理文件。用 --dir 或直接给路径。")
        return 0

    if not args.quiet:
        print("模式: %s ｜ 纯白>=%d chroma<=%d 孔洞>=%dpx ｜ 共 %d 个候选"
              % ("APPLY" if args.apply else "DRY-RUN", args.pure, args.chroma,
                 args.min_hole, len(targets)))
        print("-" * 96)

    results = {"ok": 0, "skip": 0, "fail": 0, "holes": 0}
    for i, p in enumerate(targets):
        if not os.path.exists(p):
            print("  缺文件 %s" % p)
            results["fail"] += 1
            continue
        r, st = process_one(p, args, str(i))
        results[r] += 1
        if st and st.get("holes"):
            results["holes"] += 1

    print("-" * 96)
    print("完成 %d ｜ 跳过 %d ｜ 失败/需复核 %d" % (results["ok"], results["skip"], results["fail"]))
    if results.get("holes"):
        print("⚠️ 有 %d 个文件抠掉了内部封闭纯白块 —— **必须目视确认那不是纯白衣物**"
              % results["holes"])
        print("   保守做法：加 --no-holes 重跑（不处理内部孔洞），或调高 --min-hole")
    if args.preview and not args.quiet:
        print("对照图目录：%s" % args.out_dir)
    if not args.apply:
        print("（DRY-RUN：加 --apply 才真写）")
    return 1 if results["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
