# -*- coding: utf-8 -*-
"""AI 直出图去水印 · 产线统一入口（2026-10-29 收编 · 原名 wm_fix_lake_boat_scene_v2.py）。

## 为什么需要它（旧工具的两个硬限制）

1. **固定框**：`tools/wm_remove.py` 把水印框写死成 2048×1152 的
   `(1927,1064)-(2016,1116)`。实测新图水印落在 **x[1947,2023] y[1105,1127]**
   （偏出旧框右下 7px、字高只有 22px）⇒ 旧框套不住，**残字留在图上**。
2. **掩码只圈亮笔画**：水印是「白笔画 ＋ 深色描边 ＋ 阴影」三层，只圈亮笔画
   会把描边留在原地，修完形成断续暗痕＋横条暗带（视觉目检直接判「未去除」）。

## 本工具的做法

- **实测定位**（不假定固定框）：右下 ROI 内按「min-channel > 阈值」找笔画 bbox；
- **实心矩形掩码**（含描边与外扩 padding）：整块覆盖，⛔ 不逐笔画圈；
- **cv2.inpaint(Telea)** 修复（产线专用解释器 `envs\\wm` 带 cv2）；
  无 cv2 时回退到**精确解 Laplace**（spsolve），⛔ 不用迭代近似
  —— 曾因 Jacobi 迭代不足把中心修成纯黑块，两次被目检抓出；
- **原图先备份**，⛔ 不覆盖原始直出文件。

## 用法（产线标准三步）

    # ① 诊断：打印检出 bbox，人工核对该位置确实是水印
    python tools/wm_remove_auto.py IMAGE --diag

    # ② 试跑：输出到 _tmp_wm_out/，不覆盖
    python tools/wm_remove_auto.py IMAGE --dry

    # ③ 落盘：覆盖原图（自动备份为 <name>.bak_wm_<时间戳>）
    python tools/wm_remove_auto.py IMAGE --apply

可选：`--roi 0.90,0.92,1.00,1.00`（搜索区归一化）、`--th 100`（min-channel 阈值）、
`--pad 6`（掩码外扩 px）、`--method telea|ns|laplace`。

## 自测（判据 35oh：探针必须先证明能报 FAIL）

    python tools/wm_remove_auto.py --selftest

三条断言，任一不成立即 rc=1：
  ① 合成「带水印」图 ⇒ 修复后残留亮像素 = 0；
  ② 合成「干净」图 ⇒ 修复前后逐像素一致（不误伤）；
  ③ 均匀场挖一块 ⇒ 修复后均值 ≈ 原值（防「把洞修成黑洞」，本轮实测抓过两次）。

## 退出码

0 ＝ 成功 / 自测通过；1 ＝ 自测失败或修复后仍有残留；2 ＝ 未检出（可能已干净）／参数缺失；3 ＝ 环境不满足。
"""
from __future__ import annotations

import argparse
import json
import datetime as dt
import os
import shutil
import sys

import numpy as np
from PIL import Image

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                    # pragma: no cover
    pass

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_OUT = os.path.join(BASE, "_tmp_wm_out")

ROI = (0.90, 0.92, 1.00, 1.00)   # 右下角搜索区（归一化 x0,y0,x1,y1）
MIN_CH_TH = 100                  # min-channel 阈值：水印笔画 ≥100，暗部背景 ≈50
PADDING = 6
ITERS = 400
MIN_SIDE = 1280      # 上屏图最小**宽**（art-bible §1.3 实装 ≥1920；留 1280 容差）


# ----------------------------------------------------------------------
# 定位
# ----------------------------------------------------------------------
def find_bbox(img, roi=ROI, th=MIN_CH_TH):
    """在 ROI 内按 min-channel 阈值找水印笔画；返回 (x0,y0,x1,y1,n) 或 None。"""
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    h, w, _ = a.shape
    rx0, ry0 = int(roi[0] * w), int(roi[1] * h)
    rx1, ry1 = int(roi[2] * w), int(roi[3] * h)
    sub = a[ry0:ry1, rx0:rx1]
    mn = sub.min(axis=2)
    ys, xs = np.nonzero(mn > th)
    if len(xs) == 0:
        return None
    return (rx0 + int(xs.min()), ry0 + int(ys.min()),
            rx0 + int(xs.max()), ry0 + int(ys.max()), len(xs))


# ----------------------------------------------------------------------
# 修复
# ----------------------------------------------------------------------
def _inpaint_laplace(arr, mask, iters=ITERS):
    """精确解 Laplace（调和插值）：解差分方程组，与迭代次数无关。

    🔴 为什么不用 Jacobi 迭代：掩码 ~94×40 时每轮只传播一格，需上万轮；
    实测 400 轮后中心**完全没变**（残留亮像素 1600/1600），且早期版本因
    邻居计数把掩码内像素（初值 0）算进去，结果被往 0 拉 ⇒ 留下**纯黑矩形块**。
    """
    out = arr.astype(np.float32).copy()
    h, w = mask.shape
    ys, xs = np.nonzero(mask)
    n = len(ys)
    if n == 0:
        return np.clip(out, 0, 255).astype(np.uint8)
    try:
        from scipy.sparse import coo_matrix
        from scipy.sparse.linalg import spsolve
    except Exception:                                # pragma: no cover
        # 退化：足量 Jacobi
        need = max(iters, 4 * max(h, w))
        for _ in range(need):
            acc = np.zeros((n, 3), np.float32)
            cnt = np.zeros(n, np.float32)
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = ys + dy, xs + dx
                ok = (ny >= 0) & (ny < h) & (nx >= 0) & (nx < w)
                nyc, nxc = np.clip(ny, 0, h - 1), np.clip(nx, 0, w - 1)
                ins = mask[nyc, nxc] | (~ok)
                acc += out[nyc, nxc] * (~ins)[:, None]
                cnt += (~ins).astype(np.float32)
            good = cnt > 0
            out[ys[good], xs[good]] = acc[good] / cnt[good][:, None]
        return np.clip(out, 0, 255).astype(np.uint8)

    idx = -np.ones((h, w), np.int64)
    idx[ys, xs] = np.arange(n)
    rows, cols, vals = [], [], []
    rhs = np.zeros((n, 3), np.float32)
    for k in range(n):
        y, x = ys[k], xs[k]
        deg = 0
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if ny < 0 or ny >= h or nx < 0 or nx >= w:
                continue
            deg += 1
            if mask[ny, nx]:
                rows.append(k); cols.append(int(idx[ny, nx])); vals.append(-1.0)
            else:
                rhs[k] += out[ny, nx]
        rows.append(k); cols.append(k); vals.append(float(deg))
    A = coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()
    for c in range(3):
        out[ys, xs, c] = np.asarray(spsolve(A, rhs[:, c].astype(np.float64)), np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)


def inpaint(arr, mask, method="telea"):
    if method in ("telea", "ns"):
        try:
            import cv2
            flag = cv2.INPAINT_TELEA if method == "telea" else cv2.INPAINT_NS
            return cv2.inpaint(arr, (mask * 255).astype(np.uint8), 3, flag)
        except Exception:
            pass                                     # 无 cv2 ⇒ 回落
    return _inpaint_laplace(arr, mask)


def repair(img, pad=PADDING, roi=ROI, th=MIN_CH_TH, method="telea", solid=True):
    bb = find_bbox(img, roi, th)
    if bb is None:
        return img, None
    x0, y0, x1, y1, _ = bb
    arr = np.asarray(img.convert("RGB")).astype(np.uint8)
    h, w = arr.shape[:2]
    mask = np.zeros((h, w), bool)
    if solid:
        # 实心矩形：水印＝白笔画＋深描边＋阴影，只圈笔画会留描边暗痕
        sx0, sx1 = max(0, x0 - pad - 2), min(w, x1 + 1 + pad + 3)
        sy0, sy1 = max(0, y0 - pad - 2), min(h, y1 + 1 + pad + 3)
        mask[sy0:sy1, sx0:sx1] = True
    else:
        mn = arr[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad].min(axis=2)
        mask[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad] = mn > (th - 40)
    return Image.fromarray(inpaint(arr, mask, method)), bb


# ----------------------------------------------------------------------
# 自测
# ----------------------------------------------------------------------
def selftest() -> int:
    """🔴 参数一律显式传，⛔ 不靠改全局 ROI/TH ——
    曾因在函数内给 `ROI` 赋值，Python 把它判成本地变量 ⇒ `old_roi = ROI` 直接
    UnboundLocalError（自测当场崩，比逻辑错更难查）。"""
    ok = True
    FULL = (0.0, 0.0, 1.0, 1.0)      # 自测用全域 ROI
    # ① 阳性
    base = np.full((200, 300, 3), 50, np.uint8)
    pos = base.copy(); pos[150:170, 200:280] = 240
    fixed, bb = repair(Image.fromarray(pos), roi=FULL, th=MIN_CH_TH)
    left = int((np.asarray(fixed)[150:170, 200:280].min(axis=2) > 150).sum())
    print("[① 阳性对照] 检出 bbox=%s ｜ 修复后残留亮像素=%d（须 0）" % (bb, left))
    if left != 0:
        ok = False
    # ② 阴性
    neg = Image.fromarray(base)
    f2, bb2 = repair(neg, roi=FULL, th=MIN_CH_TH)
    same = np.array_equal(np.asarray(neg), np.asarray(f2))
    print("[② 阴性对照] 检出 bbox=%s ｜ 逐像素一致=%s（须 True）" % (bb2, same))
    if not same:
        ok = False
    # ③ 修复收敛（防空洞/暗块）
    flat = np.full((60, 120, 3), 50, np.uint8)
    m3 = np.zeros((60, 120), bool); m3[10:50, 20:115] = True
    r3 = _inpaint_laplace(flat, m3, 500)
    mean3 = float(r3[m3].mean())
    print("[③ 修复收敛] 均匀场(50) 修复后掩码内均值=%.2f（须≈50）" % mean3)
    if abs(mean3 - 50.0) > 1.0:
        ok = False
    print("自测结论：%s" % ("✅ 通过" if ok else "❌ 失败"))
    return 0 if ok else 1


def process_one(path, roi, th, pad, method, mode):
    """处理单张。返回 (rc, info)。

    rc: 0=已处理/已检出 2=跳过（干净／非水印／图幅过小／不存在） 1=修复后仍有残留
    info: **结构化 dict**（2026-10-29 加 `--json` 时改；⛔ 别让调用方去正则解析人读文案）
      键：path / name / rc / reason / bbox / bbox_w / bbox_h / ratio_w / ratio_h /
          residual / out（dry 时）/ backup（apply 时）
    """
    info = {"path": path, "name": os.path.basename(path), "rc": 2, "reason": "",
            "bbox": None, "bbox_w": None, "bbox_h": None,
            "ratio_w": None, "ratio_h": None, "residual": None,
            "out": None, "backup": None}
    if not os.path.exists(path):
        info["reason"] = "文件不存在"
        return 2, info
    img = Image.open(path).convert("RGB")
    bb = find_bbox(img, roi, th)
    if bb is None:
        info["reason"] = "未检出（可能已干净）"
        return 2, info
    info["bbox"] = list(bb[:4])
    info["bbox_w"] = bb[2] - bb[0] + 1
    info["bbox_h"] = bb[3] - bb[1] + 1
    bw, bh = info["bbox_w"], info["bbox_h"]
    wr = bw / float(img.width)
    hr = bh / float(img.height)
    info["ratio_w"], info["ratio_h"] = round(wr, 4), round(hr, 4)
    # 🔴 形状合理性校验（2026-10-29 批量实测）：水印尺寸**随图幅缩放**，必须按比例
    if img.width < MIN_SIDE:
        info["reason"] = "图幅过小（宽 %d < %d，非上屏图）" % (img.width, MIN_SIDE)
        return 2, info
    if not (0.020 <= wr <= 0.060 and 0.010 <= hr <= 0.040):
        info["reason"] = ("疑似非水印（宽比 %.4f 高比 %.4f，不符实测 0.0376／0.0200）"
                          % (wr, hr))
        return 2, info
    if mode == "diag":
        info["reason"] = "检出"
        info["rc"] = 0            # ⚠️ 必须同步 info["rc"]：否则 JSON 里 rc 恒为初值 2（实测踩过）
        return 0, info

    fixed, _ = repair(img, pad, roi, th, method)
    sub = np.asarray(fixed).astype(np.int16)[bb[1]:bb[3] + 1, bb[0]:bb[2] + 1]
    left = int((sub.min(axis=2) > th).sum())
    info["residual"] = left
    if mode == "dry":
        os.makedirs(TMP_OUT, exist_ok=True)
        out = os.path.join(TMP_OUT, os.path.basename(path))
        fixed.save(out, quality=95)
        info["out"] = out
        info["reason"] = "dry"
        info["rc"] = 0 if left == 0 else 1
        return info["rc"], info
    if mode == "apply":
        tag = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(path, path + ".bak_wm_" + tag)
        fixed.save(path, quality=95)
        info["backup"] = path + ".bak_wm_" + tag
        info["reason"] = "apply"
        info["rc"] = 0 if left == 0 else 1
        return info["rc"], info
    info["reason"] = "未指定模式"
    return 2, info


def main() -> int:
    ap = argparse.ArgumentParser(description="AI 直出图去水印（产线统一入口）")
    ap.add_argument("image", nargs="?", help="待处理图片路径（单张模式）")
    ap.add_argument("--glob", dest="glob_pat",
                    help="批量模式：按 glob 收图，如 'YYZA/game/images/cg/*.jpg'")
    ap.add_argument("--diag", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--roi", default="0.90,0.92,1.00,1.00")
    ap.add_argument("--th", type=int, default=MIN_CH_TH)
    ap.add_argument("--pad", type=int, default=PADDING)
    ap.add_argument("--method", default="telea", choices=["telea", "ns", "laplace"])
    ap.add_argument("--json", action="store_true",
                    help="机器可读输出（走 stdout；人类可读行改走 stderr，⛔ 不污染 stdout）")
    ap.add_argument("--skip-clean", action="store_true",
                    help="批量模式：未检出的直接略过（默认会列出，便于确认新图是否真干净）")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    roi = tuple(float(v) for v in args.roi.split(","))
    mode = "diag" if args.diag else ("dry" if args.dry else ("apply" if args.apply else None))
    if mode is None:
        print("未指定 --diag / --dry / --apply")
        return 2

    # ---------------- 批量模式 ----------------
    # 🔴 --json 时：**人类可读行一律走 stderr**，stdout 只吐一个 JSON 对象。
    #   否则管道里 `python ... --json | jq .` 会因为前面混了「批量模式：31 张…」而崩。
    def _say(s, end="\n"):
        (sys.stderr if args.json else sys.stdout).write(s + end)

    def _emit(obj):
        sys.stdout.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")

    if args.glob_pat:
        import glob as _glob
        files = sorted(_glob.glob(args.glob_pat))
        if not files:
            _say("❌ glob 无命中：%s" % args.glob_pat)
            if args.json:
                _emit({"schema": "wm_remove_auto/1", "mode": mode, "error": "glob 无命中",
                       "glob": args.glob_pat, "files": [], "summary": {}})
            return 2
        _say("批量模式：%d 张 ｜ 模式=%s ｜ ROI=%s 阈值=%d\n" % (len(files), mode, roi, args.th))
        recs = []
        for f in files:
            rc, info = process_one(f, roi, args.th, args.pad, args.method, mode)
            recs.append(info)
            tag = "✅" if rc == 0 else ("⚠️" if rc == 2 else "❌")
            _say("  %s %-52s %s" % (tag, os.path.basename(f)[:52],
                                    info.get("reason") or info.get("out") or ""))
        n_ok = sum(1 for r in recs if r["rc"] == 0)
        n_skip = sum(1 for r in recs if r["rc"] == 2)
        n_left = sum(1 for r in recs if r["rc"] == 1)
        _say("\n汇总：处理 %d ｜ 未检出 %d ｜ 有残留 %d ／ 共 %d"
             % (n_ok, n_skip, n_left, len(files)))
        clean = [r["name"] for r in recs if r["rc"] == 2]
        if clean and not args.skip_clean:
            _say("未检出清单（⚠️ 新图在此列表里就说明它本来干净，别当成「处理过了」）：")
            for c in clean[:30]:
                _say("   - %s" % c)
            if len(clean) > 30:
                _say("   ...（其余 %d 张略）" % (len(clean) - 30))
        if args.json:
            _emit({
                "schema": "wm_remove_auto/1",
                "mode": mode,
                "roi": list(roi),
                "th": args.th,
                "pad": args.pad,
                "method": args.method,
                "files": recs,
                "summary": {"processed": n_ok, "skipped": n_skip,
                            "residual": n_left, "total": len(files)},
            })
        return 1 if n_left else 0

    # ---------------- 单张模式 ----------------
    if not args.image:
        print("用法：python tools/wm_remove_auto.py IMAGE [--diag|--dry|--apply]")
        print("      python tools/wm_remove_auto.py --glob 'dir/*.jpg' [--diag|--dry|--apply]")
        return 2
    img = Image.open(args.image).convert("RGB") if os.path.exists(args.image) else None
    if img is None:
        print("❌ 文件不存在：%s" % args.image)
        return 2
    # ⛔ --json 时不许 print 到 stdout（否则 `| jq .` 直接崩）
    _o = sys.stderr if args.json else sys.stdout
    _o.write("源图：%s  %dx%d\n" % (args.image, img.width, img.height))
    rc, info = process_one(args.image, roi, args.th, args.pad, args.method, mode)
    if args.json:
        sys.stdout.write(json.dumps(dict(info, schema="wm_remove_auto/1", mode=mode),
                                    ensure_ascii=False, indent=2) + "\n")
    else:
        # 人读模式要把 bbox 印出来（--diag 的全部意义就是看这个位置对不对）
        _r = info.get("reason") or ""
        if info.get("bbox"):
            _r += "  bbox=%s  %dx%d 宽比%.4f 高比%.4f" % (
                tuple(info["bbox"]), info["bbox_w"], info["bbox_h"],
                info["ratio_w"], info["ratio_h"])
        if info.get("residual") is not None:
            _r += "｜残留 %d" % info["residual"]
        if info.get("out"):
            _r += "｜%s" % info["out"]
        if info.get("backup"):
            _r += "｜备份 %s" % info["backup"]
        print(_r)
    return rc if mode != "diag" else (0 if rc == 0 else 2)
if __name__ == "__main__":
    sys.exit(main())
