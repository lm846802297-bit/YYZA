#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""模板：素材「换版／入册」前的一次性迁移脚本（判据 35ta ＋ 35ti · 双向校验）

⛔ 这不是检查器（不进 `tools/checkers.json`）；它是**给人拷去改**的骨架：
   cp tools/template_asset_migrate.py tools/_oneshot_<任务>_<日期>.py
   改 `CONFIG` 段 → 干跑看表 → `--apply` 落盘

为什么要有它（2026-10-25 实证，判据 35ti）：
  「与同族最像图的像素差」只能回答「像不像」，⛔ 不能回答「该不该进库」。
  36 张被分档为「真需求」的素材，落点核对后 **36/36 目标名已存在**、
  **33/36 源件比在库更旧** —— 照计划「加」＝用旧画盖新画，而 lint／门禁全绿。
  所以入库前必须过**两道闸门**：
    ① 35ta 这道图是**真透明**吗？（bbox 整幅 ＝ 白底，不能进 images/spr）
    ② 35ti 这个落点**已经有图了吗**？已有的话**谁更新**？（源更旧 ⇒ 不采用）
  ＋ 附带版式闸门：立绘必须是**竖图**（1024×1400/1408 族；实测混进过 1920×1084 的 CG 横图）。

用法：
    python tools/_oneshot_xxx.py                 # 干跑（只打表，零写盘）
    python tools/_oneshot_xxx.py --apply         # 真正复制（仅对 verdict=采用 的行）
    python tools/_oneshot_xxx.py --selftest      # 自检：临时造图验证四类判定

退出码：0 正常（含「全部不采用」）；2 参数／输入错误；3 --apply 时有行被闸门拦下
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

# ─────────────────────────── CONFIG（拷走后改这里） ───────────────────────────

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 游戏侧图片根（按落点族给全；`find_in_library()` 会全部扫一遍）
LIB_DIRS = [
    os.path.join(ROOT, "YYZA", "game", "images", "spr"),
    os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr"),
    os.path.join(ROOT, "YYZA", "game", "images", "spr", "cl"),
]

# 目标落点目录（--apply 时复制到这里；按需改）
DST_DIR = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")

# 候选清单：[(源文件绝对/相对路径, 目标文件名)] —— 真实任务里通常从清单 md 解析
CANDIDATES: list[tuple[str, str]] = [
    # (r"美术/透明底人物立绘/.../xx.png", "spr_kanae_01_sm.png"),
]

# 立绘版式闸门（宽高比范围；竖图）
SPEC_VERTICAL = True          # 立绘必须竖图
SPEC_RATIO_MIN = 0.60         # w/h 下限（1024/1408 ≈ 0.727）
SPEC_RATIO_MAX = 0.85         # w/h 上限

# ─────────────────────────────── 闸门实现 ───────────────────────────────


def alpha_report(path: str) -> dict:
    """35ta：透明通道体检。返回 dict(ok, alpha0, opaque, bbox, size, why)。"""
    from PIL import Image

    im = Image.open(path).convert("RGBA")
    a = im.getchannel("A")
    h = a.histogram()
    n = im.width * im.height
    a0 = 100.0 * h[0] / n
    opaque = 100.0 * sum(h[250:]) / n
    bbox = a.getbbox()
    full = bbox == (0, 0, im.width, im.height) or bbox is None
    ok = (not full) and a0 > 1.0
    why = ""
    if full:
        why = "整幅无透明区域（白底）"
    elif a0 <= 1.0:
        why = "透明像素 <1%"
    return dict(ok=ok, alpha0=a0, opaque=opaque, bbox=bbox,
                size=(im.width, im.height), why=why)


def spec_report(size: tuple[int, int]) -> dict:
    """版式闸门：立绘必须竖图，且在允许的宽高比带内。"""
    w, h = size
    ratio = w / float(h)
    ok = True
    why = ""
    if SPEC_VERTICAL and w >= h:
        ok, why = False, "横图（w>=h）不是立绘版式"
    elif not (SPEC_RATIO_MIN <= ratio <= SPEC_RATIO_MAX):
        ok, why = False, "宽高比 %.3f 超出 [%.2f, %.2f]" % (ratio, SPEC_RATIO_MIN, SPEC_RATIO_MAX)
    return dict(ok=ok, ratio=ratio, why=why)


def find_in_library(name: str) -> str | None:
    """35ti 第一问：这个游戏内文件名**已经在库**了吗？"""
    for d in LIB_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


def decide(src: str, name: str) -> dict:
    """两道闸门 ＋ 版式闸门 ⇒ verdict。"""
    row = dict(src=os.path.basename(src), name=name, verdict="采用", why=[])
    if not os.path.exists(src):
        row["verdict"] = "不采用"
        row["why"].append("源件不存在")
        return row

    ar = alpha_report(src)
    sr = spec_report(ar["size"])
    row["size"] = "%dx%d" % ar["size"]
    row["alpha0"] = "%.1f%%" % ar["alpha0"]
    row["bbox"] = str(ar["bbox"])

    hit = find_in_library(name)
    if hit:
        row["in_library_at"] = os.path.relpath(hit, ROOT).replace("\\", "/")
        row["lib_mtime"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(hit)))
        row["src_mtime"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(src)))
        row["verdict"] = "不采用"
        row["why"].append("目标名已存在（不是缺口）")
        if os.path.getmtime(src) <= os.path.getmtime(hit):
            row["why"].append("源件不比在库新（旧版覆盖风险）")
        else:
            row["why"].append("源件更新 ⇒ 若确要换版，走「换版」流程而非「补缺口」")

    if not ar["ok"]:
        row["verdict"] = "不采用"
        row["why"].append("35ta 未过：" + ar["why"])
    if not sr["ok"]:
        row["verdict"] = "不采用"
        row["why"].append("版式未过：" + sr["why"])
    return row


def print_table(rows: list[dict]) -> None:
    print("| 源文件 | 目标名 | 尺寸 | alpha0 | bbox | 判定 | 理由 |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        print("| %s | %s | %s | %s | %s | **%s** | %s |" % (
            r["src"], r["name"], r.get("size", "-"), r.get("alpha0", "-"),
            r.get("bbox", "-"), r["verdict"], "；".join(r["why"]) or "-"))


# ─────────────────────────── 自检（阳性对照） ───────────────────────────


def selftest() -> int:
    """造 4 种图，验证四类判定都不误判。"""
    from PIL import Image

    tmp = os.path.join(ROOT, ".workbuddy", "_tmp_cg", "_selftest_migrate")
    os.makedirs(tmp, exist_ok=True)
    ok_cnt = 0

    def mk(path, box, color=(200, 150, 140)):
        im = Image.new("RGBA", (1024, 1400), (0, 0, 0, 0))
        im.paste(Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), color + (255,)), box[:2])
        im.save(path)

    # ① 真透明竖图 + 目标名不存在 ⇒ 采用
    a = os.path.join(tmp, "a_true_alpha.png"); mk(a, (170, 56, 853, 1400))
    global LIB_DIRS
    saved, LIB_DIRS = LIB_DIRS, [tmp + os.sep + "__empty__"]
    os.makedirs(LIB_DIRS[0], exist_ok=True)
    r = decide(a, "spr_selftest_01_ne.png")
    print("① 真透明＋落点空 →", r["verdict"], "|", "; ".join(r["why"]) or "无")
    ok_cnt += r["verdict"] == "采用"

    # ② 整幅白底 ⇒ 35ta 拦
    b = os.path.join(tmp, "b_full_white.png")
    Image.new("RGBA", (1024, 1400), (255, 255, 255, 255)).save(b)
    r = decide(b, "spr_selftest_02_ne.png")
    print("② 整幅白底 →", r["verdict"], "|", "; ".join(r["why"]))
    ok_cnt += r["verdict"] == "不采用" and any("35ta" in w for w in r["why"])

    # ③ 目标名已存在且源更旧 ⇒ 35ti 拦
    lib = os.path.join(tmp, "lib")
    os.makedirs(lib, exist_ok=True)
    libfile = os.path.join(lib, "spr_selftest_03_ne.png"); mk(libfile, (170, 56, 853, 1400))
    old = os.path.join(tmp, "c_old_src.png"); mk(old, (170, 56, 853, 1400))
    os.utime(libfile, (time.time(), time.time()))
    os.utime(old, (time.time() - 86400, time.time() - 86400))
    LIB_DIRS = [lib]
    r = decide(old, "spr_selftest_03_ne.png")
    print("③ 落点已有＋源更旧 →", r["verdict"], "|", "; ".join(r["why"]))
    ok_cnt += r["verdict"] == "不采用" and any("旧版覆盖" in w for w in r["why"])

    # ④ 横图 ⇒ 版式闸门拦
    wide = os.path.join(tmp, "d_wide.png")
    im = Image.new("RGBA", (1920, 1084), (0, 0, 0, 0))
    im.paste(Image.new("RGBA", (600, 900), (10, 10, 10, 255)), (600, 100))
    wide2 = os.path.join(tmp, "d_wide2.png"); im.save(wide2)
    LIB_DIRS = [os.path.join(tmp, "__empty2__")]; os.makedirs(LIB_DIRS[0], exist_ok=True)
    r = decide(wide2, "spr_selftest_04_ne.png")
    print("④ 横图 1920x1084 →", r["verdict"], "|", "; ".join(r["why"]))
    ok_cnt += r["verdict"] == "不采用" and any("版式" in w for w in r["why"])

    LIB_DIRS = saved
    print("\n自检：%d/4 通过" % ok_cnt)
    return 0 if ok_cnt == 4 else 1


# ─────────────────────────────── 主流程 ───────────────────────────────


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="素材迁移双向校验（判据 35ta ＋ 35ti）")
    ap.add_argument("--apply", action="store_true", help="真正复制（默认干跑）")
    ap.add_argument("--selftest", action="store_true", help="自检（阳性对照）")
    ap.add_argument("--force-unsafe", action="store_true", help="⛔ 无视闸门强行复制（仅排障）")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if not CANDIDATES:
        print("⛔ CANDIDATES 为空：这是模板，先拷成 tools/_oneshot_<任务>_<日期>.py 并填清单")
        return 2

    rows = [decide(src, name) for src, name in CANDIDATES]
    print_table(rows)
    adopt = [r for r in rows if r["verdict"] == "采用"]
    block = [r for r in rows if r["verdict"] != "采用"]
    print("\n合计 %d 张：采用 %d ／ 不采用 %d" % (len(rows), len(adopt), len(block)))

    if not args.apply:
        print("[干跑] 未改动任何文件；确认后加 --apply")
        return 0

    os.makedirs(DST_DIR, exist_ok=True)
    for r in adopt:
        src = next(s for s, n in CANDIDATES if n == r["name"])
        dst = os.path.join(DST_DIR, r["name"])
        bak = dst + ".bak_migrate_" + time.strftime("%Y%m%d")
        if os.path.exists(dst):
            shutil.copy2(dst, bak)
        shutil.copy2(src, dst)
        print("  复制 %s → %s" % (r["src"], os.path.relpath(dst, ROOT)))
    print("✅ 已复制 %d 张" % len(adopt))
    if block:
        print("⛔ %d 张被闸门拦下，未复制（见上表「理由」）" % len(block))
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
