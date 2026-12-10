# -*- coding: utf-8 -*-
"""check_spr_hook_refs.py —— 剧本里 `spr_fit_alpha("图名")` 的字面量是否真的注册过。

⭐ 为什么需要本器（2026-10-25 新建 · 补 lint 与既有门禁的盲区）：
   `show expression spr_fit_alpha("spr_yugao_21_su")` 里的图名是**字符串**，
   Ren'Py lint 静态解析不到 ⇒ 名字写错、或新图忘了写 `image` 声明，
   lint 与全部既有门禁都**不会报**，玩家跑到那一行才 image not found（黑屏/缺图）。
   2026-10-25 新增 21 家族 9 张 + 表情差分接线后，引用面已 142 个唯一名 / 350 处，
   这个盲区的暴露面已经大到必须有器兜。

🔴 退出码语义（判据 35pe/35pd，check_gate_controls ⑦ 要求 gate 可红）：
     rc=0 ＝ 零未注册引用（PASS）
     rc=1 ＝ 存在未注册引用（每处即一条违规，明细见 ③ 段）
     rc=2 ＝ 扫描面为空（注册面或引用面读成 0 ⇒ 判「不可信」，⛔ 不许当绿；判据 35ny）

⚠️ 判据口径（都是踩过的坑）：
   ① **必须先剥 `#` 注释与三引号块**再扫引用：`systems/characters.rpy:31` 有一句
      `# 主立绘 id 用于 spr_fit_alpha("<id>")` 的**说明性注释**，不剥必假阳。
   ② 形如 `<id>` / `%s` / `{0}` 的模板占位不是图名 ⇒ 计入「跳过」并单列。
   ③ **「登记了」≠「盘上有图」**：`images.rpy:46 declare_image()` 只搜
      `("", "cg/", "bg/", "spr/", "ui/")`，**不含 `spr/expr/`** ⇒ 表情差分必须显式
      声明。故本器把「盘上无 PNG」只列 WARN（不判红）：动态路径无法静态穷举，
      该口径交给 `check_spr_alpha_present` / 真机探针。
   ④ `spr_fit_alpha(变量)` 属**静态盲区**（`systems/characters.rpy:221`、
      `screens/estate_scene_screen.rpy:35`）⇒ 只计数提示，⛔ 不判红。

⛔ 只读：不写盘、不改任何文件。`--game` 仅用于阳性对照（ctrl 指到沙箱副本）。
"""
import argparse
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GAME = os.path.join(REPO, "YYZA", "game")

# 声明面要读的表文件（判据 35sg：三表拆到 bbox 文件，⛔ 只读一个会读成 0 条 = 假绿）
TABLE_FILES = ("images_spr_png.rpy", "images_spr_bbox.rpy")
NOHU_FILE = "images_nohu_spr.rpy"

RE_CALL = re.compile(r"""spr_fit_alpha\(\s*(?:"([^"]+)"|'([^']+)'|([^)]*))""")
RE_IMAGE_DECL = re.compile(r"^[ \t]*image[ \t]+([A-Za-z_][A-Za-z0-9_]*)[ \t]*[=:]", re.M)
RE_TBL_KEY = re.compile(r'"([A-Za-z_][A-Za-z0-9_]*)"[ \t]*:')
RE_TBL_KEY2 = re.compile(r'_SPR_[A-Z_]+\["([^"]+)"\][ \t]*=')
RE_TUPLE_NAME = re.compile(r'\("(spr_[A-Za-z0-9_]+)"[ \t]*,')
RE_DECLARE_CALL = re.compile(r'declare_image\(\s*"([^"]+)"')
RE_RENPY_IMAGE = re.compile(r'renpy\.image\(\s*"([^"]+)"')
# 模板占位 / 非图名
RE_PLACEHOLDER = re.compile(r"[<>%{}]|^\s*$")


def strip_comments_and_strings(text):
    """剥掉 `#` 行注释与三引号块（保留行号：用等长空白替换，⛔ 不删行）。"""
    # 1) 三引号块 → 空白（保换行，便于按行号定位）
    def _mask(m):
        s = m.group(0)
        return "".join(ch if ch in "\r\n" else " " for ch in s)

    text = re.sub(r'"""(?:.|\n)*?"""', _mask, text)
    text = re.sub(r"'''(?:.|\n)*?'''", _mask, text)

    # 2) 行注释：按引号状态机逐行剥（⛔ 不能简单 split('#')，字符串里可能有 #）
    out = []
    for line in text.split("\n"):
        quote = None
        cut = None
        i = 0
        while i < len(line):
            ch = line[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
            elif ch == "#":
                cut = i
                break
            i += 1
        out.append(line if cut is None else line[:cut])
    return "\n".join(out)


def iter_rpy(game):
    for base, _dirs, files in os.walk(game):
        for f in files:
            if f.endswith(".rpy"):
                yield os.path.join(base, f)


def rel(path, game):
    try:
        return os.path.relpath(path, game).replace("\\", "/")
    except ValueError:
        return path


def main():
    ap = argparse.ArgumentParser(description="剧本 spr_fit_alpha() 字面量是否已注册")
    ap.add_argument("--game", default=DEFAULT_GAME, help="YYZA/game 目录（阳性对照用）")
    ap.add_argument("--max-print", type=int, default=30, help="明细最多打印条数")
    args = ap.parse_args()

    game = os.path.abspath(args.game)
    if not os.path.isdir(game):
        print("❌ 目录不存在: %s" % game)
        return 2

    files = sorted(iter_rpy(game))
    print("=" * 78)
    print("check_spr_hook_refs —— spr_fit_alpha() 字面量 × 注册面")
    print("=" * 78)
    print("扫描面: %s  (.rpy %d 个)" % (game, len(files)))

    # ---------- ① 注册面 ----------
    declared, table_keys, nohu, dyn_decl, dyn_renpy = set(), set(), set(), set(), set()
    for path in files:
        raw = io.open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
        name = os.path.basename(path)
        clean = strip_comments_and_strings(raw)
        declared.update(m.group(1) for m in RE_IMAGE_DECL.finditer(clean))
        dyn_decl.update(RE_DECLARE_CALL.findall(clean))
        dyn_renpy.update(RE_RENPY_IMAGE.findall(clean))
        if name in TABLE_FILES:
            # ⚠️ 只收 `spr*` 键：这两个文件里还有大量非立绘键，全收会**掩盖**真违规
            #    （判据：注册面越宽 ⇒ 越容易把「没登记的名字」误判成已登记＝假绿）
            table_keys.update(k for k in (m.group(1) for m in RE_TBL_KEY.finditer(clean))
                              if k.startswith("spr"))
            table_keys.update(m.group(1) for m in RE_TBL_KEY2.finditer(clean))
        if name == NOHU_FILE:
            nohu.update(RE_TUPLE_NAME.findall(clean))

    registry = declared | table_keys | nohu | dyn_decl | dyn_renpy
    print("\n① 注册面")
    print("   image 声明      %5d" % len(declared))
    print("   三表键          %5d" % len(table_keys))
    print("   _NOHU_SPR 字面量 %4d" % len(nohu))
    print("   declare_image() %5d" % len(dyn_decl))
    print("   renpy.image()   %5d" % len(dyn_renpy))
    print("   ── 去重合计     %5d" % len(registry))

    # ---------- ② 引用面 ----------
    refs = {}       # name -> [count, first_file, first_line]
    dyn_sites = []  # 非字面量（静态盲区）
    skipped = {}    # 模板占位
    for path in files:
        raw = io.open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
        clean = strip_comments_and_strings(raw)
        for m in RE_CALL.finditer(clean):
            lit = m.group(1) or m.group(2)
            line_no = clean.count("\n", 0, m.start()) + 1
            if not lit:
                dyn_sites.append("%s:%d  %s" % (rel(path, game), line_no, m.group(3).strip()[:40]))
                continue
            if RE_PLACEHOLDER.search(lit):
                skipped[lit] = skipped.get(lit, 0) + 1
                continue
            if lit in refs:
                refs[lit][0] += 1
            else:
                refs[lit] = [1, rel(path, game), line_no]

    print("\n② 引用面")
    print("   字面量唯一名   %5d" % len(refs))
    print("   字面量总处数   %5d" % sum(v[0] for v in refs.values()))
    print("   非字面量(盲区) %5d" % len(dyn_sites))
    print("   模板占位(跳过) %5d  %s" % (len(skipped), sorted(skipped) if skipped else ""))

    # ---------- ③ 违规：引用了但没注册 ----------
    missing = sorted(n for n in refs if n not in registry)
    print("\n③ 未注册引用（违规）: %d" % len(missing))
    for n in missing[: args.max_print]:
        cnt, f, ln = refs[n]
        print("   ❌ %-34s ×%d  首次 %s:%d" % (n, cnt, f, ln))
    if len(missing) > args.max_print:
        print("   … 其余 %d 条略（--max-print 调整）" % (len(missing) - args.max_print))

    # ---------- ④ 已注册但盘上找不到 PNG（WARN，不判红） ----------
    img_root = os.path.join(game, "images")
    subdirs = ("spr", os.path.join("spr", "expr"), os.path.join("spr", "cl"))
    no_disk = []
    for n in sorted(refs):
        if n not in registry:
            continue
        if not any(os.path.exists(os.path.join(img_root, d, n + ".png")) for d in subdirs):
            no_disk.append(n)
    print("\n④ 已注册但盘上无 PNG（WARN，不判红）: %d" % len(no_disk))
    for n in no_disk[: args.max_print]:
        print("   ⚠ %-34s ×%d  %s:%d" % (n, refs[n][0], refs[n][1], refs[n][2]))

    # ---------- ⑤ 静态盲区清单（提示，不判红） ----------
    print("\n⑤ 非字面量调用（静态盲区，需人工/真机兜）: %d" % len(dyn_sites))
    for s in dyn_sites[: args.max_print]:
        print("   · %s" % s)

    scan_ok = bool(registry) and bool(refs)
    verdict = "CHECK" if (missing or not scan_ok) else "PASS"
    print("\n" + "=" * 78)
    if not scan_ok:
        print("OVERALL: CHECK  ⛔ 扫描面为空（注册面 %d / 引用面 %d）⇒ 不可信，按失败处理（判据 35ny）"
              % (len(registry), len(refs)))
        print("=" * 78)
        return 2
    print("OVERALL: %s  （未注册 %d 处 · 盘上无图 %d 个 · 盲区 %d 处）"
          % (verdict, len(missing), len(no_disk), len(dyn_sites)))
    print("=" * 78)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
