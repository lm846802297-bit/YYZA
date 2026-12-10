#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_bg_stock_dangling.py —— 门禁：**库存 bg 悬挂引用**（判据 35pj 机器化）

🔴 为什么需要它（2026-10-21 立）：
   388 张零引用 bg 已迁出到 `美术/有翼之暗_BG/库存未上屏_20261021/`，游戏目录只留在用的
   118 张。迁出时同步删了 `YYZA/game/images_bg.rpy` 里 388 行 1:1 声明 —— 但**两类回退**
   没有任何东西会当场发现，只会在运行时炸（Ren'Py 找不到图 ⇒ 静默 Solid 或报错）：

     ① **有人把库存图删了/移了，但剧本还 `scene bg_x`**（或删了图没删引用）；
     ② **有人搬回图片却漏补声明行**（`images_bg.rpy` 少一行）⇒ `scene bg_x` 找不到；
     ③ 反向：**声明行留着、文件却在库存里**（迁出时漏删声明）。

   `renpy lint` 只报「引用了一个全库未定义的 image tag」，抓不到「文件在但不在游戏目录」
   与「声明指向库存文件」这两种中间态。本门禁把这三态做成**每次回归可见的红灯**。

判据（＝35pj 原文，⛔ 改动须先改判据）：
   · **引用面**：`scene`/`show` 的第一个名字（`bg_*`）＋ 非声明 .rpy 里的 `"bg_*"` 字面量
     ＋ `images/bg/X.ext` 路径字面量。
   · **别名面**：`image X = "images/bg/Y.ext"`（全 `YYZA/game/**/*.rpy`）。
   · **在位面**：`YYZA/game/images/` 下任一子目录（`""`/`cg/`/`bg/`/`spr/`/`ui/`）的同名文件
     —— 对齐 `declare_image()` 的 `_ASSET_DIRS`，⛔ 只看 `bg/` 会漏掉经别名转接的图。
   · **库存面**：`美术/有翼之暗_BG/库存未上屏_*/` 下的文件。

   ❌ 违规（FAIL，rc=1）＝「引用/声明指向的图**只在库存里**」：
       V1 剧本 `scene/show bg_x` ⇒ 游戏侧无此图、库存有
       V2 `image bg_x = "images/bg/bg_x.jpg"` ⇒ 该文件只在库存
       （V3「别名指向的文件两边都没有」＝死声明，**不在本门禁射程**：实测仓库已有 17 条
        历史遗留（`images_diagrams.rpy` 等，属「图未产出先声明」）⇒ 若纳入会恒红；
        该形态另立门禁处理，本门禁只报计数。）
   ✅ 不算违规：名字两边都没有（可能由 `declare_image(..., fallback=Solid)` 兜底，
      本门禁不重复 lint 的射程）；见 `%% 射程外` 计数行。

退出码（门禁语义 · 判据 35pd：⛔ 别把「不知道」读成「没问题」）：
   0＝无悬挂引用 ｜ 1＝有悬挂引用（或射程自检失败，见下） ｜ 2＝**射程自检失败**（判红）
   射程自检：库存目录缺失、`YYZA/game/images/` 不存在、可解析 .rpy < 50 个 ⇒ rc=2。
   ⚠️ 若将来库存整体复用完（目录被删/改名），**应显式改本门禁**（改 STOCK_GLOBS 或退役），
      ⛔ 不要靠「目录不在就跳过」把红灯糊成绿灯（35ny 一族）。

用法：
    python tools/check_bg_stock_dangling.py            # 正常跑（仓库根＝tools/ 的上级）
    python tools/check_bg_stock_dangling.py --root DIR  # 指定根（阳性对照沙箱用）
    python tools/check_bg_stock_dangling.py --verbose   # 打印射程明细与外红样本
"""

import glob
import io
import os
import re
import sys

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
STOCK_GLOBS = ["美术/有翼之暗_BG/库存未上屏_*"]
ASSET_DIRS = ("", "cg/", "bg/", "spr/", "ui/")
EXTS = (".jpg", ".jpeg", ".png", ".webp")
MIN_RPY = 50


def _rd(p):
    with io.open(p, encoding="utf-8", errors="replace", newline="") as f:
        return f.read()


def _files_under(d):
    """递归收集 `d` 下所有图片文件的 stem→path（⚠️ 必须递归：实测声明里有
    `images/spr/cl/…`、`images/ui/icons/…` 这类**二级子目录**，只扫一层会造 191 条假死声明）。"""
    out = {}
    if not os.path.isdir(d):
        return out
    for dirpath, _dirs, fnames in os.walk(d):
        for fn in fnames:
            stem, ext = os.path.splitext(fn)
            if ext.lower() in EXTS:
                out.setdefault(stem, os.path.join(dirpath, fn))
    return out


def collect(root):
    game = os.path.join(root, "YYZA", "game")
    images = os.path.join(game, "images")
    img = {}
    for sub in ASSET_DIRS:
        for stem, p in _files_under(os.path.join(images, sub)).items():
            img.setdefault(stem, p)
    stock = {}
    for g in STOCK_GLOBS:
        for d in sorted(glob.glob(os.path.join(root, g))):
            for stem, p in _files_under(d).items():
                stock.setdefault(stem, p)
    rpy = sorted(glob.glob(os.path.join(game, "**", "*.rpy"), recursive=True))
    return game, images, img, stock, rpy


def parse(rpy):
    """返回 (refs: {name: [src]}, aliases: [(alias, target_stem, src)], rpy_count)。"""
    refs, aliases = {}, []
    decl_alias = re.compile(r'^\s*image\s+([A-Za-z_][\w.]*)\s*=\s*"([^"]+)"', re.M)
    scene_re = re.compile(r'^\s*(?:scene|show)\s+(?:expression\s+)?([A-Za-z_][\w.]*)', re.M)
    for p in rpy:
        try:
            t = _rd(p)
        except OSError:
            continue
        base = os.path.basename(p)
        for m in decl_alias.finditer(t):
            tgt = m.group(2).replace("\\", "/")
            if "/images/" in ("/" + tgt):
                aliases.append((m.group(1), os.path.splitext(os.path.basename(tgt))[0], p))
        is_images_file = base.startswith("images")
        lines = []
        for ln in t.splitlines():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            if re.match(r"image\s", s):
                continue
            if "declare_image(" in s or "add_image(" in s:
                continue
            lines.append(s)
        body = "\n".join(lines)
        for m in scene_re.finditer(body):
            n = m.group(1)
            if n.startswith("bg_"):
                refs.setdefault(n, []).append(p)
        if not is_images_file:
            # 🔴 2026-10-24 修（假阳实证）：`data/audio_map.rpy` 的 MUSIC/SFX 表用
            #   `"bg_darkroom": "bgm_dark_abyss.mp3"` 这类**音频键**，键名恰好与背景图同名
            #   ⇒ 第 134 行的通用字符串扫描会把它当背景引用，导致「bg_darkroom 迁库存后
            #   仍有引用」的假红。判据：**值不是图片扩展名 ⇒ 不是背景引用**。
            #   ⛔ 不按文件名硬编码豁免（那会让真正的漏改藏进豁免名单）。
            _IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")
            for m in re.finditer(r'"\s*(bg_[A-Za-z0-9_]+)\s*"\s*:\s*"([^"]*)"', body):
                val = m.group(2).lower()
                if val.endswith(_IMG_EXT):
                    refs.setdefault(m.group(1), []).append(p)
                else:
                    continue          # 音频/文本键，⛔ 不算背景引用
            # 其余形态（列表值、"bg_x" 作为参数等）仍按字面量算
            for m in re.finditer(r'"\s*(bg_[A-Za-z0-9_]+)\s*"(?!\s*:)', body):
                refs.setdefault(m.group(1), []).append(p)
            for m in re.finditer(r"images/(?:bg|cg|spr|ui)/([A-Za-z0-9_]+)\.(?:jpg|jpeg|png|webp)", body):
                refs.setdefault(m.group(1), []).append(p)
    return refs, aliases, len(rpy)


def main():
    argv = sys.argv[1:]
    root = ROOT
    if "--root" in argv:
        root = os.path.abspath(argv[argv.index("--root") + 1])
    verbose = "--verbose" in argv

    game, images, img, stock, rpy = collect(root)
    print("=" * 92)
    print("门禁：库存 bg 悬挂引用（判据 35pj）｜根目录：%s" % root)
    print("=" * 92)

    # ── 射程自检（fail-closed）──
    checks = [
        ("库存目录存在", bool(stock), "未找到 %s（若已整体复用完，请显式退役本门禁）" % STOCK_GLOBS[0]),
        ("游戏 images 目录存在", os.path.isdir(images), images),
        ("可解析 .rpy ≥ %d" % MIN_RPY, len(rpy) >= MIN_RPY, "实得 %d 个" % len(rpy)),
    ]
    bad = [(k, why) for k, ok, why in checks if not ok]
    if bad:
        print("⛔ 射程自检失败（判红 · 35pd：不知道 ≠ 没问题）：")
        for k, why in bad:
            print("   - %s：%s" % (k, why))
        print("RESULT: FAIL(射程)")
        return 2

    refs, aliases, n_rpy = parse(rpy)
    print("射程：.rpy %d 个 ｜ 在位图 %d ｜ 库存图 %d ｜ 引用名 %d ｜ 别名 %d"
          % (n_rpy, len(img), len(stock), len(refs), len(aliases)))

    fails = []      # (类型, 名字, 证据)
    dead_decl = []  # 声明指向两边都没有的文件（射程外，只计数）
    for name, srcs in sorted(refs.items()):
        if name in img:
            continue
        if name in stock:
            fails.append(("V1 引用指向库存", name, "%s（库存：%s）" % (
                os.path.relpath(srcs[0], root), os.path.relpath(stock[name], root))))
    for alias, tgt, src in aliases:
        rel = os.path.relpath(src, root)
        if tgt in img:
            continue
        if tgt in stock:
            fails.append(("V2 声明指向库存", tgt, "%s: image %s = …" % (rel, alias)))
        else:
            dead_decl.append((tgt, rel, alias))

    out_of_scope = sum(1 for n in refs if n not in img and n not in stock)
    print("射程外（引用名两边都没有 ⇒ 可能由 declare_image 的 Solid 兜底，本门禁不判）：%d 个" % out_of_scope)
    print("射程外（声明指向两边都没有的文件＝死声明，历史遗留，另立门禁）：%d 条" % len(dead_decl))
    if verbose and dead_decl:
        print("   样本：%s" % "、".join(sorted({d[0] for d in dead_decl})[:8]))
    if verbose and out_of_scope:
        print("   样本：%s" % "、".join(sorted(n for n in refs if n not in img and n not in stock)[:10]))

    if fails:
        print("")
        print("═" * 92)
        for kind, name, ev in fails:
            print("FAIL %s | %s | %s" % (kind, name, ev))
        print("═" * 92)
        print("SUMMARY: FAIL=%d（V1 引用指向库存=%d ｜ V2 声明指向库存=%d）｜ 在位 %d ｜ 库存 %d"
              % (len(fails),
                 sum(1 for f in fails if f[0].startswith("V1")),
                 sum(1 for f in fails if f[0].startswith("V2")),
                 len(img), len(stock)))
        print("⇒ 修法：① 引用方（剧本/别名）搬回图片 ② 或删掉引用/声明行（库存不再上屏）")
        print("RESULT: FAIL")
        return 1

    print("")
    print("✅ 无悬挂引用：%d 个引用名、%d 条声明全部指向在位图" % (len(refs), len(aliases)))
    print("SUMMARY: SUSPECT=0 ｜ 在位 %d ｜ 库存 %d" % (len(img), len(stock)))
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
