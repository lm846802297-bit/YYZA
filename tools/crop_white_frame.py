#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""crop_white_frame.py —— CG「四周纯白框」修法器（判据 35sb③ 落地）

⚠️ 与 check_cg_white_frame.py 配套：门禁判红后本器去修。
原理：按 4 边**非近白像素**（min(R,G,B) < 248）求最小外接矩形，裁掉外圈白框。
  - 只有门禁「4 边全近白>95%」判红的图才会被裁（⛔ 不误裁白墙/雪景的合法单边白）
  - 全白图（无内容）裁不出框 ⇒ 跳过并告警（不裁成 0 像素）
  - 裁后尺寸会变：若该 CG 在 stage.rpy 有固定尺寸元组，须**同步重出或改元组**
    （本器只裁图，不改 .rpy——那是 35rr 两端同步的另一半）。

判据（与门禁一致）：每边带宽 = min(宽,高)×2%；近白 min(R,G,B)>=248。
  4 边近白率**全部**>95% ⇒ 判「四周白框」，本器才处理。

用法（默认 dry-run，⛔ 不写）：
  python tools/crop_white_frame.py            # 自动扫 cg/ 顶层，列出可裁的白框图（不写）
  python tools/crop_white_frame.py --apply    # 真裁（写前 .bak + 写后自检）
  python tools/crop_white_frame.py 路径1 路径2  # 显式指定文件（跳过自动扫描）

退出码：0 = 正常 ｜ 3 = 环境不满足（缺 numpy/Pillow；判据 35st 统一口径，runner 判 ENV 不计 FAIL）
"""
import argparse
import hashlib
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)

BAND = 0.02          # 每边带宽 = 短边 × 2%
NEAR = 248           # 近白阈值：min(R,G,B) >= 248
ALL4_WL = 0.95       # 4 边全近白才判白框（与门禁 check_cg_white_frame 一致）
MIN_CONTENT = 0.1    # 裁后内容区 < 全图 10%（≈白框 >34%）⇒ 判全白/异常，⛔ 不裁（防裁没）
                    # 真全白图本就被 content_bbox 返回 None 拦，此处仅双保险。

try:
    import numpy as np
    from PIL import Image
except Exception as e:      # pragma: no cover
    print("环境不满足：缺少 numpy/Pillow（%s）" % e)
    sys.exit(3)          # 判据 35st：环境不满足 ⇒ 3（runner 判 ENV，⛔ 不计 FAIL）


def cg_dir():
    return os.path.join(WS, "YYZA", "game", "images", "cg")


def edge_white_ratios(arr):
    h, w = arr.shape[:2]
    band = max(1, int(round(min(h, w) * BAND)))
    band = min(band, h // 2, w // 2)
    near = arr.min(axis=2) >= NEAR
    return (float(near[0:band, :].mean()), float(near[-band:, :].mean()),
            float(near[:, 0:band].mean()), float(near[:, -band:].mean()))


def content_bbox(arr):
    """返回 (top, bottom, left, right)＝非近白像素的最小外接矩形（含边界）。"""
    nonwhite = arr.min(axis=2) < NEAR
    rows = np.any(nonwhite, axis=1)
    cols = np.any(nonwhite, axis=0)
    if not rows.any() or not cols.any():
        return None                     # 全近白 ⇒ 无内容，⛔ 不可裁
    rmin, rmax = int(np.argmax(rows)), int(len(rows) - 1 - np.argmax(rows[::-1]))
    cmin, cmax = int(np.argmax(cols)), int(len(cols) - 1 - np.argmax(cols[::-1]))
    return rmin, rmax, cmin, cmax


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def is_white_frame(arr):
    t, b, l, r = edge_white_ratios(arr)
    return (t > ALL4_WL and b > ALL4_WL and l > ALL4_WL and r > ALL4_WL)


def discover():
    """自动扫 cg/ 顶层（⛔ 不递归，与门禁同射程），返回判「四周白框」的文件。"""
    base = cg_dir()
    if not os.path.isdir(base):
        return []
    hits = []
    for fn in sorted(os.listdir(base)):
        p = os.path.join(base, fn)
        if not (os.path.isfile(p) and fn.lower().endswith((".jpg", ".jpeg", ".png"))):
            continue
        try:
            arr = np.array(Image.open(p).convert("RGB"))
        except Exception:
            continue
        if arr.ndim != 3:
            continue
        if is_white_frame(arr):
            hits.append(p)
    return hits


def crop_one(p, apply, force=False):
    """按非白像素外接矩形裁白框。返回 (ok, msg)。

    🔴 闸门：默认只裁「4 边全近白>95%」的白框图（与门禁 check_cg_white_frame 同判据），
    ⛔ 白墙/雪景的合法单边白**不裁**。force=True（--force）才无视 4 边判定强裁。
    """
    im = Image.open(p).convert("RGB")
    arr = np.array(im)
    if not force and not is_white_frame(arr):
        return False, "非 4 边全白（白墙/雪景等合法边），⛔ 不裁；确要裁加 --force"
    box = content_bbox(arr)
    if box is None:
        return False, "全近白无内容，⛔ 不裁（需人工）"
    top, bottom, left, right = box
    h, w = arr.shape[:2]
    content_area = (bottom - top + 1) * (right - left + 1)
    if content_area < MIN_CONTENT * h * w:
        return False, "内容仅 %.1f%% 全图，疑似全白/异常，⛔ 不裁" % (100.0 * content_area / (h * w))
    new_w, new_h = right - left + 1, bottom - top + 1
    crop = arr[top:bottom + 1, left:right + 1]
    if not apply:
        return True, "DRY  裁 %dx%d → %dx%d（去白框 上%d/下%d/左%d/右%d）" % (
            w, h, new_w, new_h, top, h - 1 - bottom, left, w - 1 - right)
    # 备份 → 临时写 → os.replace → 写后自检（check_write_guard 范式）
    bak = p + ".bak_cropframe"
    if not os.path.exists(bak):
        with open(bak, "wb") as f:
            f.write(open(p, "rb").read())
    ext = os.path.splitext(p)[1].lower()
    fmt = "PNG" if ext == ".png" else "JPEG"
    out = Image.fromarray(crop, "RGB")
    tmp = p + ".tmp_crop"
    out.save(tmp, fmt, quality=95)
    prev = md5(p)
    os.replace(tmp, p)
    # 写后自检（判据 35rd：备份回滚 os.replace(bak) ⛔ 不抛——占用时降级 best-effort）
    chk = Image.open(p)
    if tuple(chk.size) != (new_w, new_h):
        _rollback(bak, p)
        return False, "写后自检尺寸不符（%s），已回滚" % (chk.size,)
    if md5(p) == prev:
        _rollback(bak, p)
        return False, "写后自检 md5 未变，已回滚"
    # 写后 numstat 自检（判据 write_guard：写盘脚本必须看 git diff --numstat）
    numstat = _git_numstat(p)
    return True, ("OK   裁 %dx%d → %dx%d  备份=%s  新md5=%s  numstat=%s"
                  % (w, h, new_w, new_h, os.path.basename(bak), md5(p)[:8],
                     numstat or "(无变化/非 git 文件)"))


def _rollback(bak, p):
    """自检失败回滚：备份搬回原位（判据 35rd——⛔ 不许让「回滚没做成」反噬主流程）。"""
    try:
        os.replace(bak, p)
    except OSError:
        print("  ⚠️ 回滚失败（备份 %s 占用），请手工恢复" % os.path.basename(bak))


def _git_numstat(p):
    """写盘后 git diff --numstat 自检（信息性，同 tools/wb_io.write_checked 范式）。"""
    import subprocess
    try:
        pr = subprocess.run(["git", "diff", "--numstat", "--", p],
                            capture_output=True, timeout=30, cwd=WS)
        return pr.stdout.decode("utf-8", "replace").strip()
    except Exception:
        return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*", help="显式指定文件；缺省则自动扫 cg/ 顶层")
    ap.add_argument("--apply", action="store_true", help="真裁（默认 dry-run）")
    ap.add_argument("--force", action="store_true",
                    help="无视 4 边全白判定强裁（⛔ 慎用，会把白墙/雪景边也裁掉）")
    a = ap.parse_args()

    if a.files:
        for f in a.files:
            if not os.path.isfile(f):
                print("  ⛔ 不存在 %s" % f)
        targets = [os.path.abspath(f) for f in a.files if os.path.isfile(f)]
        if not a.force:
            print("（显式文件同样须 4 边全近白>95%% 才裁；白墙/雪景单边白不会裁，确要裁加 --force）")
    else:
        targets = discover()
        print("自动扫 cg/ 顶层「4 边全近白>95%%」的白框图：%d 张" % len(targets))

    apply = a.apply
    done, skipped = 0, 0
    for p in targets:
        try:
            ok, msg = crop_one(p, apply, force=a.force)
        except Exception as e:
            print("  ❌ 处理失败 %s: %s" % (os.path.relpath(p, WS), e))
            skipped += 1
            continue
        tag = "OK" if ok else "--"
        print("  [%s] %-52s %s" % (tag, os.path.relpath(p, WS), msg))
        done += 1 if ok else 0
        skipped += 0 if ok else 1

    print("-" * 74)
    print("%s：%d 处理 / %d 跳过" % ("APPLY" if apply else "DRY-RUN", done, skipped))
    if not apply and done:
        print("加 --apply 才真写（写前 .bak_cropframe + 写后自检）")
    sys.exit(0)


if __name__ == "__main__":
    main()
