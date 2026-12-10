#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_image_defined.py —— `show/scene <image_tag>` 未定义 image 校验（判据 35fm 族·renpy image not found）

为什么会崩
----------------------------------------------------------------------------
Ren'Py 里 `show bg bedroom` / `scene black` 引用的 image tag 若既无显式
`image` 定义、也无 `game/images/` 目录自动加载文件、也无 `layeredimage`，
运行到该显示语句会 **renpy 报 "image not found"** 崩。lint 不校验 image 引用。

Ren'Py 自动图规则（必须镜像，否则 3243 个文件全误报）
----------------------------------------------------------------------------
`game/images/` 下任意文件自动成为 image：tag = 相对路径（去扩展名，`/`→空格）。
例 `game/images/bg/bedroom.png` → `bg bedroom`；`game/images/spr/yamabe_02.png` → `spr yamabe_02`。

做法
----------------------------------------------------------------------------
① 收集「已定义 image」：
   - 显式 `image <name> = ...`（name 可含属性空格）
   - 自动图：遍历 game/images/ 推导 tag
   - layeredimage <name>（本项目 0 个，仍收集）
② 收集 show/scene 引用 tag（剥字符串/注释，遇 as/at/with/onlayer/... 止）
③ 判据：
   - 完整 tag 命中显式/自动 → OK
   - 仅 base tag 命中 → 弱（属性组合无法静态验，但 base 存在）
   - base tag 完全未命中 → 强候选（几乎必定 image not found）
④ 跳过：`show expression` / `show layer` / `show none` / `scene`(空) / `$` python 行

⚠️ 静态局限（判据 35gd/35bm）：
   - `show expression <动态>` 跳过（⛔ 假阳性）
   - `layeredimage` 属性组合无法验证
   - 仅 base 命中时不验证属性是否真实存在（弱候选需 triage）
   - 自动图 tag 大小写按文件名（Windows 不敏感，Linux 敏感——本机 Windows）

退出码：0=零强候选 / 1=有强候选（需修） / 2=仅弱候选（需 triage）
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
IMGDIR = os.path.join(GAME, "images")

# ① 显式 image 定义：name 可含属性空格，取到首个 `=`
# ⚠️ 必须 re.M（`image` 行在项目中多半缩进/非文件首行，`^` 非多行只锚文件头 → 全漏）
IMAGE_DEF_RE = re.compile(r'^\s*image\s+([A-Za-z_][A-Za-z0-9_ ]*?)\s*=', re.M)
LAYERED_RE = re.compile(r'^\s*layeredimage\s+([A-Za-z_]\w*)', re.M)

# 动态定义（renpy.image / declare_image 在 init python 里声明；正则静态抓不到 → 漏报）
DECLARE_LIT_RE = re.compile(r'declare_image\(\s*["\']([^"\']+)["\']')
RENPY_IMG_LIT_RE = re.compile(r'renpy\.image\(\s*["\']([^"\']+)["\']')
# `for _name in ( "a", "b", ... ):` 元组（images.rpy 的声明清单）
FOR_TUPLE_RE = re.compile(r'for\s+\w+\s+in\s*\((.*?)\)\s*:', re.S)
STR_LIT_RE = re.compile(r'["\']([^"\']+)["\']')
# CG 动态生成（stage.rpy）：declare_cg_fit(src_name, fit_name=None, **kw)
#    fit_name=None ⇒ 注册 "fit_"+src_name；fit_name 显式传入 ⇒ **替代**默认（stage.rpy:715-717）
#    declare_cg_frame 同款（第二参 fit_name 覆盖 "frame_"+src_name，stage.rpy:775-776）
#    ⇒ 须捕获可选第二参字符串字面量；未提供才回退默认推导（否则漏报 _echo 等显式名变体）。
CG_DECL_FIT_RE = re.compile(r'declare_cg_fit\(\s*["\']([^"\']+)["\']\s*(?:,\s*["\']([^"\']+)["\'])?')
CG_DECL_FRAME_RE = re.compile(r'declare_cg_frame\(\s*["\']([^"\']+)["\']\s*(?:,\s*["\']([^"\']+)["\'])?')
# 主 CG 注册表循环（images_cg_spr.rpy: for _base, _code in [("cg_x", "char"), ...]）
# 对每个 _base 注册 fit_/frame_/frame_.._at_<变体> —— 变量循环，字面量收集漏
CG_MASTER_RE = re.compile(r'_base,\s*_code\s+in\s*\[(.*?)\]', re.S)
# 🔴 2026-10-25：别名后缀**从 stage.rpy 的 `_FRAME_VARIANTS` 真值读**，⛔ 不再写死 ("ash","gold")。
#   原因：写死 ⇒ 扩变体时本器静默漏报（本轮加 frost/dusk/moss/ember/ink 后 4 处新别名被判「未定义」）。
#   读不到时回退到最小集（保持旧行为，⛔ 不静默变成 0 个别名）。
FRAME_VARIANTS_RE = re.compile(r'_FRAME_VARIANTS\s*=\s*\((.*?)\)', re.S)
DEFAULT_FRAME_VARIANTS = ("ash", "gold")


def _frame_variants():
    """从 systems/stage.rpy 读 `_FRAME_VARIANTS` 元组；⛔ 读不到则回退最小集。"""
    p = os.path.join(GAME, "systems", "stage.rpy")
    try:
        txt = io.open(p, "rb").read().decode("utf-8", "replace")
    except Exception:
        return DEFAULT_FRAME_VARIANTS
    m = FRAME_VARIANTS_RE.search(txt)
    if not m:
        return DEFAULT_FRAME_VARIANTS
    got = tuple(x for x in STR_LIT_RE.findall(m.group(1)) if x)
    return got or DEFAULT_FRAME_VARIANTS

# show / scene
SHOW_RE = re.compile(r'^\s*(show|scene)\s+(.*)$')

# 字符串 / 注释（剥，防 prose 误判）
STRIP_STR = re.compile(
    r'"""[^"]*"""|\'\'\'[^\']*\'\'\'|"[^"]*"|\'[^\']*\'|"""[^"]*|\'\'\'[^\']*')
# 多行三引号文档串（跨行；替换为等长空格以保留行号对齐）
STRIP_STR_MULTI = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'', re.S)
STRIP_COMMENT = re.compile(r'#.*$')

# 引用 tag 收集时遇到的「非 tag」停顿词
TAG_STOP = {"as", "at", "with", "onlayer", "behind", "zorder", "pause",
            "using", "on", "at_", "expression"}

# 🔴 2026-12-10（9 处假真实证）：`show text "…" as chalk1` 是 Ren'Py 内建 Text
#   displayable（d7_church 的粉笔词演出），`show screen/layer` 也不是 image 语句 ⇒
#   首 token 命中这些词的**不是 image tag**，⛔ 不许算「未定义 image」。
NON_IMAGE_HEADS = {"text", "solid", "frame", "fixed", "vbox", "hbox",
                   "grid", "null", "screen", "layer", "expression", "none"}
ID_RE = re.compile(r'^[A-Za-z_][\w]*$')


def collect_defined():
    # 🔴 变体表从 stage.rpy 真值读（⛔ 写死 ⇒ 扩变体即静默漏报，本轮实测 4 处假红）
    _variants = _frame_variants()
    """返回 (full_set, base_set)"""
    full = set()
    layered = set()
    # 显式 image + 动态声明（declare_image / renpy.image / for 元组）
    for dirpath, dirnames, filenames in os.walk(GAME):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "cache", "saves", "tl")]
        for fn in filenames:
            if not fn.endswith(".rpy") or ".bak" in fn:
                continue
            fp = os.path.join(dirpath, fn)
            try:
                txt = io.open(fp, "rb").read().decode("utf-8", "replace")
            except Exception:
                continue
            for m in IMAGE_DEF_RE.finditer(txt):
                full.add(m.group(1).strip())
            for m in LAYERED_RE.finditer(txt):
                layered.add(m.group(1))
            for m in DECLARE_LIT_RE.finditer(txt):
                full.add(m.group(1))
            for m in RENPY_IMG_LIT_RE.finditer(txt):
                full.add(m.group(1))
            for fm in FOR_TUPLE_RE.finditer(txt):
                for sm in STR_LIT_RE.finditer(fm.group(1)):
                    full.add(sm.group(1))
            # CG 动态生成：fit_/frame_ 前缀（stage.rpy:716/776）；第二参 fit_name 显式传入则**替代**默认
            for m in CG_DECL_FIT_RE.finditer(txt):
                _src, _fit = m.group(1), m.group(2)
                full.add(_fit if _fit else "fit_" + _src)
            for m in CG_DECL_FRAME_RE.finditer(txt):
                _src, _fit = m.group(1), m.group(2)
                full.add(_fit if _fit else "frame_" + _src)
            # 主 CG 注册表循环：对每个 _base 注册 fit_ + frame_ + 每个变体别名
            #   ⚠️ crimson 是 plain 名（frame_cg_x 本身）⇒ 不产生 _at_crimson
            for mm in CG_MASTER_RE.finditer(txt):
                for sm in STR_LIT_RE.finditer(mm.group(1)):
                    b = sm.group(1)
                    if b.startswith("cg_"):
                        full.add("fit_" + b)
                        full.add("frame_" + b)
                        for _v in _variants:
                            if _v == "crimson":
                                continue
                            full.add("frame_" + b + "_at_" + _v)
    # 自动图
    if os.path.isdir(IMGDIR):
        for dirpath, dirnames, filenames in os.walk(IMGDIR):
            for fn in filenames:
                if fn.startswith(".") or fn.endswith(".bak"):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, fn), IMGDIR)
                tag = os.path.splitext(rel)[0].replace(os.sep, " ").replace("/", " ")
                full.add(tag)
    for nm in layered:
        full.add(nm)
    base = set(t.split()[0] for t in full if t.split())
    return full, base


def _ref_tag(rest):
    """从 show/scene 之后片段提取 image tag（遇停顿词止）。"""
    rest = STRIP_STR.sub("", rest)
    rest = STRIP_COMMENT.sub("", rest)
    tokens = rest.split()
    if not tokens:
        return None
    first = tokens[0]
    if first in ("expression", "layer", "none", "screen"):
        return None  # `show screen X` 是显示 screen，非 image
    tag = []
    for t in tokens:
        if t in TAG_STOP:
            break
        if not ID_RE.match(t):
            break
        tag.append(t)
    if not tag:
        return None
    return " ".join(tag)


def main():
    full, base = collect_defined()

    strong = []   # base 完全未定义
    weak = []     # base 存在但完整 tag 缺失
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(GAME):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "cache", "saves", "tl")]
        for fn in sorted(filenames):
            if not fn.endswith(".rpy") or ".bak" in fn:
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME)
            try:
                raw_txt = io.open(fp, "rb").read().decode("utf-8", "replace")
            except Exception:
                continue
            # 剥多行三引号文档串（等长空格替换，保留行号）
            raw_txt = STRIP_STR_MULTI.sub(lambda m: " " * len(m.group(0)), raw_txt)
            lines = raw_txt.splitlines()
            for ln, raw in enumerate(lines, 1):
                s = raw.lstrip()
                if not s or s.startswith("#") or s.startswith("$"):
                    continue
                m = SHOW_RE.match(raw)
                if not m:
                    continue
                tag = _ref_tag(m.group(2))
                if not tag:
                    continue
                if tag.split()[0] in NON_IMAGE_HEADS:
                    continue          # 内建 displayable / screen/layer 语句，非 image
                scanned += 1
                if tag in full:
                    continue
                bt = tag.split()[0]
                if bt in base:
                    weak.append((rel, ln, tag))
                else:
                    strong.append((rel, ln, tag))

    print("=" * 80)
    print("show/scene <image_tag> 未定义校验（判据 35fm 族·image not found）")
    print("=" * 80)
    print("  已定义 image（显式+自动图+layered）：%d" % len(full))
    print("  扫描 show/scene 引用：%d 处" % scanned)
    print("  强候选（base 完全未定义）：%d" % len(strong))
    print("  弱候选（base 在但属性组合可能缺失）：%d" % len(weak))

    def dump(title, items):
        if not items:
            return
        by = {}
        for rel, ln, tag in items:
            by.setdefault(tag, []).append((rel, ln))
        print("\n=== %s ===" % title)
        for tag in sorted(by):
            locs = by[tag]
            sample = ", ".join("%s:%d" % (r, l) for r, l in locs[:4])
            more = " …" if len(locs) > 4 else ""
            print("\n  [%s]  %d 处" % (tag, len(locs)))
            print("      e.g. %s%s" % (sample, more))

    dump("强候选（几乎必定 image not found，必须修）", strong)
    dump("弱候选（base 存在，属性组合需 triage）", weak)

    if strong:
        return 1
    if weak:
        return 2
    print("  ✅ 零强候选 / 零弱候选")
    return 0


if __name__ == "__main__":
    sys.exit(main())
