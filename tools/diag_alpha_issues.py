# -*- coding: utf-8 -*-
"""
透明底立绘问题全景诊断（只读，不改任何文件）。
检测三类问题：
  A. 假透明底 / 全不透明：alpha 基本全 255，角落为均匀浅灰（AI 假透明）或其他不透明场景
  B. 内部背景残留：真透明图中，被人物包围的不透明、均匀浅灰块（flood fill 从边缘到不了）
  C. 边缘灰边：半透明边缘像素的"隐含背景色"被反推为浅灰（unmultiply 不彻底）
另测：中心 60% 全透明占比（破洞指标）、半透明像素占比（去背不彻底的灰雾指标）。
用法：python diag_alpha_issues.py <立绘根目录> [--csv out.csv]
"""


import sys, os, csv, argparse
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image

SKIP_DIRS = {"_checks", "_修复前备份", "__pycache__"}


def corner_stats(arr, s=24):
    h, w = arr.shape[:2]
    s = min(s, h // 4, w // 4)
    corners = np.concatenate([
        arr[:s, :s, :3].reshape(-1, 3),
        arr[:s, -s:, :3].reshape(-1, 3),
        arr[-s:, :s, :3].reshape(-1, 3),
        arr[-s:, -s:, :3].reshape(-1, 3),
    ]).astype(np.float32)
    med = np.median(corners, axis=0)
    return med, corners.std(axis=0).mean()


def flood_from_border(mask):
    """mask=True 的像素中，与图像边缘连通的部分。"""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    stack = []
    for x in range(w):
        for y in (0, h - 1):
            if mask[y, x] and not seen[y, x]:
                seen[y, x] = True; stack.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if mask[y, x] and not seen[y, x]:
                seen[y, x] = True; stack.append((y, x))
    while stack:
        y, x = stack.pop()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True; stack.append((ny, nx))
    return seen


def largest_components(mask, min_area):
    """返回 mask 中各连通区域面积列表（>=min_area），降序。迭代实现避免递归限制。"""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    areas = []
    ys, xs = np.nonzero(mask)
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if seen[sy, sx]:
            continue
        seen[sy, sx] = True
        stack = [(sy, sx)]; cnt = 0
        while stack:
            y, x = stack.pop(); cnt += 1
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True; stack.append((ny, nx))
        if cnt >= min_area:
            areas.append(cnt)
    areas.sort(reverse=True)
    return areas


def dilate_reference(rgb, opaque, iters=4):
    """用不透明内部像素向半透明带扩散，估计每个边缘像素的"物体本色"。"""
    ref = rgb.astype(np.float32).copy()
    valid = opaque.copy()
    ref[~valid] = 0
    cnt = valid.astype(np.float32)
    for _ in range(iters):
        new_valid = valid.copy()
        acc_r = np.zeros_like(ref); acc_c = np.zeros_like(cnt)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            shifted_v = np.roll(np.roll(valid, dy, 0), dx, 1)
            acc_r += np.roll(np.roll(ref, dy, 0), dx, 1) * shifted_v[..., None]
            acc_c += shifted_v
        fill = acc_c > 0
        take = fill & ~new_valid
        ref[take] = acc_r[take] / acc_c[take][..., None]
        cnt[take] = 1
        valid = fill
        if valid.all():
            break
    return ref


def diagnose(fp):
    img = Image.open(fp)
    orig_mode = img.mode
    rgba = np.array(img.convert("RGBA"))
    h, w = rgba.shape[:2]
    total = h * w
    rgb = rgba[..., :3].astype(np.float32)
    a = rgba[..., 3].astype(np.float32)

    p0 = float((a == 0).sum()) / total
    p255 = float((a == 255).sum()) / total
    psemi = float(((a > 8) & (a < 245)).sum()) / total
    cmed, cstd = corner_stats(rgba)

    row = {
        "file": os.path.relpath(fp, ROOT), "mode": orig_mode,
        "w": w, "h": h,
        "transp_pct": round(100 * p0, 2),
        "opaque_pct": round(100 * p255, 2),
        "semi_pct": round(100 * psemi, 3),
        "corner_med": f"{cmed[0]:.0f},{cmed[1]:.0f},{cmed[2]:.0f}",
        "corner_std": round(float(cstd), 2),
        "center_transp_pct": "", "residue_px": "", "residue_max": "",
        "fringe_gray_pct": "", "fringe_meanV": "", "status": "", "note": "",
    }

    # ---- A. 基本全不透明 ----
    if p0 < 0.005:
        v = float(cmed.mean()); spread = float(cmed.max() - cmed.min())
        if v >= 185 and spread <= 22 and cstd < 12:
            row["status"] = "FAKE_BG"          # 假透明浅灰底，需完整去背
            row["note"] = f"全不透明+浅灰角({v:.0f})"
        else:
            row["status"] = "OPAQUE_OTHER"     # 不透明但非浅灰，需人工看
            row["note"] = f"全不透明,角{v:.0f}/spread{spread:.0f}"
        return row

    # ---- 中心 60% 透明占比 ----
    y0, y1 = int(h * 0.2), int(h * 0.8)
    x0, x1 = int(w * 0.2), int(w * 0.8)
    center = a[y0:y1, x0:x1]
    row["center_transp_pct"] = round(100 * float((center == 0).sum()) / center.size, 2)

    # ---- B. 内部背景残留：不透明 + 浅灰均匀 + 不与边缘连通 ----
    v = rgb.mean(axis=2)
    spread = rgb.max(axis=2) - rgb.min(axis=2)
    light_gray = (a > 240) & (v > 195) & (spread < 18)
    border_conn = flood_from_border(light_gray)
    enclosed = light_gray & ~border_conn
    res_px = int(enclosed.sum())
    if res_px >= 500:
        areas = largest_components(enclosed, 500)
        row["residue_px"] = res_px
        row["residue_max"] = max(areas) if areas else 0

    # ---- C. 边缘灰边：反推半透明像素隐含背景色 ----
    semi = (a > 12) & (a < 240)
    fg = fringe_gray = None
    if semi.sum() > 300:
        opaque = a > 240
        ref = dilate_reference(rgb, opaque, iters=4)
        an = a / 255.0
        denom = (1 - an)[..., None]
        implied = np.where(denom > 0.06,
                           (rgb - ref * an[..., None]) / np.maximum(denom, 0.06),
                           np.nan)
        iv = implied.mean(axis=2)
        isp = implied.max(axis=2) - implied.min(axis=2)
        cand = semi & (iv > 180) & (isp < 30)
        fg = float(cand.sum()) / float(semi.sum())
        row["fringe_gray_pct"] = round(100 * fg, 1)
        valid = semi & (iv > 0) & (iv < 255)
        row["fringe_meanV"] = round(float(iv[valid].mean()), 1) if valid.any() else ""

    # ---- 汇总状态 ----
    issues = []
    if res_px >= 500 and row["residue_max"] and row["residue_max"] >= 500:
        issues.append("RESIDUE")
    if fg is not None and fg > 0.35 and psemi > 0.004:
        issues.append("FRINGE")
    if psemi > 0.08:
        issues.append("SEMIFOG")
    if isinstance(row["center_transp_pct"], float) and row["center_transp_pct"] > 45:
        issues.append("CENTER_HOLE?")
    row["status"] = "+".join(issues) if issues else "OK"
    return row


def main():
    global ROOT
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--csv", default=None)
    args = ap.parse_args()
    ROOT = args.root

    files = []
    for r, dirs, names in os.walk(args.root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            if n.lower().endswith(".png"):
                files.append(os.path.join(r, n))
    files.sort()
    print(f"共 {len(files)} 张 PNG 待诊断")

    rows = []
    for i, fp in enumerate(files, 1):
        try:
            rows.append(diagnose(fp))
        except Exception as e:
            rows.append({"file": os.path.relpath(fp, ROOT), "status": "ERROR", "note": str(e)[:120]})
        if i % 40 == 0:
            print(f"  {i}/{len(files)}")

    cols = ["status", "file", "mode", "w", "h", "transp_pct", "opaque_pct", "semi_pct",
            "corner_med", "corner_std", "center_transp_pct", "residue_px", "residue_max",
            "fringe_gray_pct", "fringe_meanV", "note"]
    out_csv = args.csv or os.path.join(os.path.dirname(os.path.abspath(__file__)), "_diag_alpha_out.csv")
    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        for r in rows:
            wr.writerow({k: r.get(k, "") for k in cols})

    # 控制台汇总
    from collections import Counter
    c = Counter(r["status"] for r in rows)
    print("\n==== 状态汇总 ====")
    for k, v in sorted(c.items(), key=lambda x: -x[1]):
        print(f"  {k:16s} {v}")
    print("\n==== 非 OK 明细 ====")
    for r in rows:
        if r["status"] != "OK":
            print(f"[{r['status']:14s}] {r['file']}  "
                  f"t={r.get('transp_pct')} semi={r.get('semi_pct')} "
                  f"cen={r.get('center_transp_pct')} res={r.get('residue_px')}/{r.get('residue_max')} "
                  f"frg={r.get('fringe_gray_pct')}/{r.get('fringe_meanV')} {r.get('note','')}")
    print(f"\nCSV: {out_csv}")


if __name__ == "__main__":
    main()
