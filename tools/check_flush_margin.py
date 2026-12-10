#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_flush_margin.py —— 绝对 `xpos` 站位（flush 档）的「边距够不够」护栏。

背景（2026-10-27 · 判据 35sn / 主人 m02711）：
    `cg_frame` 方案 B 的中央槽固定 x∈[555,1365]，左右装饰边条各 555 宽。
    `transform sprite_frame_right`（xalign 0.978）对**窄画布**立绘够用，但宽画布会压槽；
    于是引入了绝对坐标档 `sprite_frame_right_flush: xpos 1365`（贴槽界）。
    ⚠️ 绝对档的风险与 `xalign` 档不同：它把画布**左沿**钉死在槽界，于是
    「画布宽 + 1365 是否 > 1920」变成一道**硬边界**——超出的部分直接被屏幕裁掉。
    当时我以为「该立绘右侧有 168px 透明边距，够遮」——**实测证伪**：
    引擎对**有 bbox 数据**的立绘会先裁到人物包围盒再缩放（images_spr_bbox.rpy:894-911），
    显示画布 **＝人物本身**，右侧透明边距 **＝0** ⇒ 超屏 22px 就是**人物右侧 22px 被裁**。
    ⇒ 本器把这条「够不够」做成机器判据。

判据（与引擎 `spr_fit_alpha_bbox` 同源，⛔ 不是估计）：
    ① 有 `_SPR_FIG` 且同系列有 `_SPR_SERIES_DISP_H` ⇒ 引擎走 bbox 分支 ⇒ **显示画布＝人物包围盒**
       ⇒ 左右透明边距 **都是 0**（超屏 1px 即裁 1px 人物）。
    ② 否则引擎回落「整张画布缩放」⇒ 显示画布含源图透明边距
       ⇒ 边距按 `源图 alpha 边距 × (显示宽 / 源画布宽)` 折算。
    超屏量 = `xpos + xoffset + 显示宽 − 1920`（右侧）／`− (xpos + xoffset)`（左侧）；
    **超屏量 > 该侧透明边距 + 0.5px ⇒ 违规**（rc=1）。

豁免：同一行或前 3 行内 `# flush-ok <理由>`（注释段首词匹配，⛔ 不许散文复述命中）。

退出码：
    0 = 通过（含「没有 flush 档」的空扫）
    1 = 有违规（会裁到人物本体）
    2 = 盲区（该 flush 行找不到源图/无法量 alpha ⇒ 明说不知道，⛔ 不假装通过）

用法：
    python tools/check_flush_margin.py [--root <仓库根>] [--verbose]
"""
import io
import os
import re
import sys

# 编码护栏（check_encoding_guard 核 B 要求：输出含非 GBK 字符必须显式 reconfigure）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_sprite_frame_overlap as base  # 三表/站位解析/扫描 复用同一份实现

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCREEN_W = 1920
EPS = 0.5
EXEMPT = "# flush-ok"

RE_BBOX = re.compile(
    r'_SPR_BBOX\["([^"]+)"\]\s*=\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\)')
RE_IMAGE_DECL = re.compile(r'^\s*image\s+([A-Za-z_][\w]*)\s*=\s*"([^"]+)"')
RE_EXEMPT = re.compile(r"#\s*flush-ok\b")
FALLBACK_DIRS = ("images/spr", "images/nohu_spr")


# ---------------------------------------------------------------- 数据表
def load_bbox(game_dir):
    """解析 `_SPR_BBOX[name] = (x0, y0, x1, y1)`。"""
    out = {}
    for fn in ("images_spr_bbox.rpy", "images_spr_png.rpy", "images_nohu_spr.rpy"):
        p = os.path.join(game_dir, fn)
        if not os.path.isfile(p):
            continue
        txt = io.open(p, encoding="utf-8", errors="replace").read()
        for name, x0, y0, x1, y1 in RE_BBOX.findall(txt):
            out[name] = (int(x0), int(y0), int(x1), int(y1))
    return out


def load_image_paths(game_dir):
    """`image <name> = "<路径>"` ⇒ {name: 相对 game/ 的路径}。"""
    out = {}
    for path in base.iter_rpy(game_dir):
        try:
            lines = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
        except OSError:
            continue
        for line in lines:
            m = RE_IMAGE_DECL.match(line)
            if m:
                out.setdefault(m.group(1), m.group(2))
    return out


_ALPHA_CACHE = {}


def alpha_margins(png_path):
    """源图左右透明边距（像素）；读不到就返回 None（盲区）。"""
    key = os.path.abspath(png_path)
    if key in _ALPHA_CACHE:
        return _ALPHA_CACHE[key]
    val = None
    try:
        from PIL import Image
        im = Image.open(key)
        im = im.convert("RGBA")
        bb = im.split()[-1].getbbox()
        if bb:
            w = im.size[0]
            val = (float(bb[0]), float(w - bb[2]), float(w))
    except Exception:
        val = None
    _ALPHA_CACHE[key] = val
    return val


# ---------------------------------------------------------------- 几何
def engine_uses_bbox(img, tables):
    """复刻 `spr_fit_alpha_bbox` 的分支判断：有 FIG 且同系列有基准高 ⇒ 裁到 bbox。"""
    size, fig, disp = tables
    if not fig.get(img):
        return False
    return bool(disp.get(base.series_of(img)))


def flush_transforms(transforms):
    """只认**带绝对 xpos** 的站位（xalign 档不算——它由引擎按 1920−w 算，天生不超屏）。"""
    return {k: v for k, v in transforms.items() if v[3] is not None}


def flush_geom(img, tables, bbox, image_paths, game_dir, tf):
    """返回 (显示宽, 右侧可容超屏, 左侧可容超屏) 或 None（盲区）。"""
    xalign, xoffset, zoom, xpos = tf
    w = base.disp_width(img, tables) * zoom
    if w <= 0:
        return None
    if engine_uses_bbox(img, tables):
        # 显示画布 ＝ 人物包围盒 ⇒ 透明边距 0
        return (w, 0.0, 0.0, xpos + xoffset)
    rel = image_paths.get(img)
    cand = [os.path.join(game_dir, rel)] if rel else []
    for d in FALLBACK_DIRS:
        cand.append(os.path.join(game_dir, d.replace("/", os.sep), img + ".png"))
    for p in cand:
        if p and os.path.isfile(p):
            am = alpha_margins(p)
            if not am:
                return None
            ml_src, mr_src, w_src = am
            scale = w / w_src
            return (w, mr_src * scale, ml_src * scale, xpos + xoffset)
    return None


# ---------------------------------------------------------------- 扫描
def is_exempt(lines, idx):
    for i in range(max(0, idx - 3), idx + 1):
        if RE_EXEMPT.search(lines[i]) and lines[i].split("#", 1)[1].strip().startswith("flush-ok"):
            return True
    return False


def scan(game_dir, verbose=False):
    tables = base.load_tables(game_dir)
    bbox = load_bbox(game_dir)
    image_paths = load_image_paths(game_dir)
    flush = flush_transforms(base.load_transforms(game_dir))
    viol, blind, seen = [], [], 0

    for path in base.iter_rpy(game_dir):
        rel = os.path.relpath(path, game_dir).replace(os.sep, "/")
        try:
            lines = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
        except OSError:
            continue
        for idx, line in enumerate(lines):
            if not line.lstrip().startswith("show "):
                continue
            toks = base.at_tokens(line)
            hit = [t for t in toks if t in flush]
            if not hit:
                continue
            seen += 1
            img = base.sprite_of(line)
            if not img:
                blind.append((rel, idx + 1, "取不到图像名"))
                continue
            g = flush_geom(img, tables, bbox, image_paths, game_dir, flush[hit[0]])
            if g is None:
                blind.append((rel, idx + 1, "量不到源图 alpha（%s）" % img))
                continue
            w, mr, ml, x = g
            over_r = x + w - SCREEN_W
            over_l = -x
            bad = []
            if over_r > mr + EPS:
                bad.append("右超屏 %.1fpx > 透明边距 %.1fpx（画布 %.1f 宽 @x=%.1f，裁到人物本体）"
                           % (over_r, mr, w, x))
            if over_l > ml + EPS:
                bad.append("左超屏 %.1fpx > 透明边距 %.1fpx" % (over_l, ml))
            if verbose:
                print("  %s:%d  %s  x=%.1f w=%.1f  右容 %.1f  左容 %.1f  %s"
                      % (rel, idx + 1, img, x, w, mr, ml,
                         "⚠ " + "；".join(bad) if bad and not is_exempt(lines, idx) else "ok"))
            if bad and not is_exempt(lines, idx):
                viol.append((rel, idx + 1, img, bad))
    return seen, viol, blind


def main(argv):
    root = ROOT
    verbose = "--verbose" in argv
    if "--root" in argv:
        root = argv[argv.index("--root") + 1]
    game_dir = os.path.join(root, "YYZA", "game")
    if not os.path.isdir(game_dir):
        game_dir = os.path.join(root, "game")
    if not os.path.isdir(game_dir):
        print("⛔ 找不到 game/ 目录（试过 %s 与 %s）" % (root, game_dir))
        return 2

    seen, viol, blind = scan(game_dir, verbose)
    print("=" * 74)
    print("flush 站位扫描：%d 处 show 使用绝对 xpos 档" % seen)
    for rel, ln, img, bad in viol:
        print("  ❌ %s:%d  %s" % (rel, ln, img))
        for b in bad:
            print("       %s" % b)
    for rel, ln, why in blind:
        print("  🟡 盲区 %s:%d  %s" % (rel, ln, why))
    print("-" * 74)
    if viol:
        print("❌ 违规 %d 处（会裁到人物本体；改 `xpos`/加 `zoom`，或写 `# flush-ok <理由>` 说明为何可接受）"
              % len(viol))
        print("=" * 74)
        return 1
    if blind:
        print("🟡 盲区 %d 处（⛔ 不算通过，请人工确认）" % len(blind))
        print("=" * 74)
        return 2
    print("✅ 通过：%d 处 flush 站位的超屏量都在透明边距内（或零超屏）" % seen)
    print("=" * 74)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
