#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan_undeclared_art.py —— spr/ui 命名空间「盘上有图、盘上无声明」只读筛查器

为什么要有这个器
----------------------------------------------------------------------------
`tools/check_art_binding.py` 覆盖 bg/ 与 cg/ 两个命名空间；`images/spr/`（788 张）与
`images/ui/`（158 张）是它的盲区。本仓已发生过一次同型事故：`bg_darkroom.jpg`
（2026-11-01 §一千零四十二处置）「盘上有图、无声明、库存同 md5 副本」——若事故发生
在 spr/ui 侧，现有门禁一枪都打不红。本器只补盲区、⛔ 不重复 art_binding 的职责。

判定口径（只读，⛔ 不改任何文件）
----------------------------------------------------------------------------
1. 盘上集：`images/spr/**` 与 `images/ui/**` 下 jpg/jpeg/png/webp；
   路径任一段含 `_bak`/`_tmp`/`_archive`/`.trash`/`thumbs` ⇒ 剔除（与 art_binding 豁免 1/2 同理由）。
2. 声明/认领集（五种形态全部实测在仓，⛔ 别凭单一写法收窄；首跑 135 候选逐族证伪后定型的）：
   A. 路径字面量：任何 .rpy 里出现的 `"images/spr/…"`（含 `Transform("…")` / `Composite` /
      `renpy.image(…)`）——按「RHS 里的图片路径」认领文件（art_binding 形态 B 同哲学）；
   B. `declare_image("<stem>")`：stem 精确等于文件 stem ⇒ 认领（images.rpy `_ASSET_DIRS`
      按名字搜索；同名多扩展时对同 stem 全部扩展名放行，宁漏报勿假红）；
   C. `_SPR_SIZE["<stem>"]`（images_spr_png.rpy 的尺寸登记表）与 `_BBOX_*["<stem>"]`：
      是 spr 摆放管线的登记源 ⇒ 认领同 stem；
   D. 动态拼名模板（2026-11-01 首跑实证：8 个族全部动态引用 ⇒ 不加此形态=135 假红）：
      字面量含 `{}` / `%s` / `%d` / `%0Nd` 者转成正则（占位符→`[a-z0-9_]*`/`[0-9]*`），
      fullmatch 候选相对路径。实测族：`ui_graph_node_d{}_…`（notebook_3d.rpy:1978 .format）、
      `journal_node_day{}.png`（:1931）、`icon_nohu_%s.png % pid`（nohu_map_screen.rpy:53）、
      `icon_estate_%s.png % pid`（estate_map_screen.rpy:52）、
      `frame_panel_%s_%s.png`（stage.rpy:823 FRAME_PANEL）、`vfx_noise_%02d.png`（vfx.rpy:51）、
      `images/spr/expr/%s.png % _n`（images_nohu_spr.rpy:134）；
   E. 裸名认领：无路径分隔的 `"xxx.png"`（例：systems/characters.rpy CHARACTER_CATALOG 里
      `"spr_kisarazu_01_outline.png"` ⇒ outline/ 17 张全靠它认领）或裸 stem 字面量
      （例：images_nohu_spr.rpy `_NOHU_SPR` 元组 `"spr_nohu_akuta_01_an"` ⇒ 经
      `_SPR_SIZE[_n]`＋动态路径落位）⇒ 认领同名/同 stem 文件。
3. 候选两类：
   - `UNDECLARED`：盘上有图，路径字面量与 stem 都零认领 ⇒ 真盲区候选；
   - `SIBLING`：stem 已被认领、但当前扩展名不在字面量集里（如 `spr_x.jpg` 在盘、
     声明只指 `spr_x.png`）——多为「换格式旧图漏迁」，人工判（⛔ 本器不裁去留）。
4. 声明零引用（art_binding 类 ②）不在本器射程——bg/cg 已有器管，spr/ui 若要管
   须先立「show expression spr_fit_alpha("…")」这类字符串引用形态的实测基线，另行立项。

退出码：0＝零候选 ｜ 1＝有候选（人工复核，登记表 review_rc=[1]）
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(ROOT, "YYZA", "game")
NS_DIRS = ("spr", "ui")
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")
SKIP_TOKENS = ("_bak", "_tmp", "_archive", ".trash", "thumbs")

# 声明形态 A：字符串里的图片路径（单/双引号，含 images/ 前缀或裸 spr|ui 相对路径）
RE_PATH_LIT = re.compile(
    r'''["'](?:images[/\\])?(spr|ui)([/\\][^"']+?\.(?:jpg|jpeg|png|webp))["']''', re.I)
# 声明形态 B：declare_image("<stem>")
RE_DECLARE = re.compile(r'''declare_image\(\s*["']([A-Za-z0-9_]+)["']''')
# 声明形态 C：_SPR_SIZE["<stem>"] / _BBOX_<X>["<stem>"] 登记表
RE_REGISTRY = re.compile(r'''_[A-Z0-9_]*(?:SIZE|BBOX)[A-Z0-9_]*\[\s*["']([A-Za-z0-9_]+)["']''')
RE_IMAGE_DEF = re.compile(r'''^\s*image\s+([A-Za-z0-9_]+)\s*=''')
# 通用字符串字面量提取（配对同型引号、支持 \ 转义）。
# 🔴 2026-11-01 教训（两次）：
#   ① 首版 `["']([^"'\n]{4,140})["']` 的 {4,} 最小长度让短串（"名侦探" 3 字）配不上
#      ⇒ 引擎把上一串的**收引号**当下一串的**开引号**错位配对 ⇒ 后面的真字面量
#      （spr_kisarazu_01_outline.png）全部被吞。
#   ② 二版 backreference 写法 `(["\'])...(?!\1)...\1` 在 Python 3.14 直接
#      PatternError（cannot refer to an open group）⇒ 整个提取静默归零（动态模板/裸名
#      全 0、候选暴涨到 135）。⇒ 定稿：双引号/单引号两条显式分支、内容 0+、无反向引用。
RE_STRLIT = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'')
RE_HAS_FMT = re.compile(r'(\{\}|%[s0-9]*[sd])')
IMG_EXT_RE = re.compile(r'\.(?:jpg|jpeg|png|webp)$')


def _tmpl_to_re(lit):
    """'images/ui/ui_graph_node_d{}_idle.png' → fullmatch 用正则（占位符→通配）。

    🔴 模板与候选同一归一：剥掉可选的 `images/` 前缀（候选 rel 是 images/ 之后的部分，
       2026-11-01 首跑就是这个前缀没剥，8 个动态族全数漏认领）。
    ⛔ 守卫：剥占位符后，字面剩余部分必须 ≥8 字符、含 `/`、且以图片扩展名结尾——
       否则 `"%s/%s"` 这类万能模板会把全库通吃（假绿比假红更糟）。
    """
    low = lit.replace("\\", "/").lower()
    if low.startswith("images/"):
        low = low[len("images/"):]
    parts = re.split(r'(\{\}|%[s0-9]*[sd])', low)
    lit_len, out, last_ext = 0, [], False
    for p in parts:
        if p in ("{}",) or re.fullmatch(r'%[s0-9]*[sd]', p):
            out.append(r'[a-z0-9_]*' if p in ("{}", "%s") else r'[0-9]*')
        else:
            lit_len += len(p)
            out.append(re.escape(p))
            if IMG_EXT_RE.search(p):
                last_ext = True
    if lit_len < 8 or "/" not in low or not last_ext:
        return None
    return re.compile(r'^' + "".join(out) + r'$')


def norm(rel):
    """'spr\\x.png' / 'spr/x.png' → 'spr/x.png'（小写、正斜杠）。"""
    return rel.replace("\\", "/").lower()


def collect():
    on_disk, skipped = {}, 0
    for ns in NS_DIRS:
        base = os.path.join(GAME, "images", ns)
        for dirpath, _dirnames, filenames in os.walk(base):
            low_dir = dirpath.lower()
            if any(tok in low_dir for tok in SKIP_TOKENS):
                skipped += len(filenames)
                continue
            for fn in filenames:
                low = fn.lower()
                if not low.endswith(IMG_EXT):
                    continue
                rel = norm(os.path.relpath(os.path.join(dirpath, fn), os.path.join(GAME, "images")))
                if any(tok in rel for tok in SKIP_TOKENS):
                    skipped += 1
                    continue
                on_disk[rel] = os.path.getsize(os.path.join(dirpath, fn))
    return on_disk, skipped


def declared_sources():
    path_lits, stems = set(), set()
    image_names = set()
    tmpl_res, bare_files, bare_stems = [], set(), set()
    for dirpath, _dirnames, filenames in os.walk(GAME):
        if any(tok in dirpath.lower() for tok in SKIP_TOKENS):
            continue
        for fn in filenames:
            if not fn.lower().endswith(".rpy"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                text = io.open(p, "r", encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            for m in RE_PATH_LIT.finditer(text):
                path_lits.add(norm(m.group(1) + m.group(2)))
            for m in RE_DECLARE.finditer(text):
                stems.add(m.group(1))
            for m in RE_REGISTRY.finditer(text):
                stems.add(m.group(1))
            for m in RE_IMAGE_DEF.finditer(text):
                image_names.add(m.group(1))
            for m in RE_STRLIT.finditer(text):
                lit = m.group(0)[1:-1]   # 新 RE_STRLIT 无捕获组 ⇒ 整条含引号，剥掉首尾引号
                                         # 🔴 2026-11-01 教训：曾直接用 group(0)，引号混进字面量
                                         #   ⇒ startswith("images/")／endswith(IMG_EXT) 全断，
                                         #   动态模板/裸名静默归零（读数 0 但不报错＝假绿）
                low = lit.replace("\\", "/").lower()
                if RE_HAS_FMT.search(lit) and "/" in low:
                    _t = _tmpl_to_re(low)   # 守卫不过（万能模板/字面剩余过短）→ None，跳过
                    if _t:
                        tmpl_res.append(_t)
                elif "/" not in lit and low.endswith(IMG_EXT):
                    bare_files.add(low)
                elif "/" not in lit and re.fullmatch(r'[a-z][a-z0-9_]{3,}', low):
                    bare_stems.add(low)
    return path_lits, stems, image_names, tmpl_res, bare_files, bare_stems


def main():
    on_disk, skipped = collect()
    path_lits, stems, image_names, tmpl_res, bare_files, bare_stems = declared_sources()
    undeclared, sibling = [], []
    for rel in sorted(on_disk):
        d, stem = rel.rsplit("/", 1)
        base = stem.rsplit(".", 1)[0]
        if rel in path_lits or stem in bare_files or base in bare_stems:
            continue                                    # 形态 A / E（裸文件名·裸 stem）
        if any(t.fullmatch(rel) for t in tmpl_res):
            continue                                    # 形态 D（动态拼名模板）
        if base in stems or base in image_names:
            sibling.append(rel)      # 同 stem 他扩展名未声明
            continue
        undeclared.append(rel)       # 全零认领
    print("=" * 70)
    print("spr/ui 盘上有图无声明 筛查（只读 · tools/scan_undeclared_art.py）")
    print("=" * 70)
    print(f"盘上扫描：spr+ui 共 {len(on_disk)} 张（剔除临时/归档 {skipped} 个文件）")
    print(f"认领：路径字面量 {len(path_lits)} ｜ stem {len(stems)} ｜ image名 {len(image_names)}"
          f" ｜ 动态模板 {len(tmpl_res)} ｜ 裸文件名 {len(bare_files)} ｜ 裸stem {len(bare_stems)}")
    if undeclared:
        print(f"\n[UNDECLARED] 全零认领 {len(undeclared)} 张：")
        for rel in undeclared:
            print(f"  - images/{rel}  ({on_disk[rel]:,} B)")
    if sibling:
        print(f"\n[SIBLING] stem 已认领、本扩展名未声明 {len(sibling)} 张：")
        for rel in sibling:
            print(f"  - images/{rel}  ({on_disk[rel]:,} B)")
    if not undeclared and not sibling:
        print("\n✅ 零候选")
    total = len(undeclared) + len(sibling)
    print(f"\n候选合计 {total}（UNDECLARED {len(undeclared)} ＋ SIBLING {len(sibling)}）"
          f"｜退出码 {1 if total else 0}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
