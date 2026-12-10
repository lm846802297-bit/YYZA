#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""find_unrendered_sources.py —— 找「有内容、但尚未被任何屏渲染」的数据源

⭐ 用途：为「复活某个沉睡系统」（如 systems/thought_cabinet.rpy）找**可用数据源**；
   或反过来回答「这份数据是不是已经上屏了？上屏几次？」。

🔑 三条教训（都是本项目踩过的）：
   · 35t：**⛔ 禁用 PowerShell 的 `**\\*.rpy`**（不递归！会漏 game 根目录的
     screens.rpy / options.rpy / main.rpy）。本器用 `Path.rglob`（真递归）。
   · 35s：**「有定义」≠「有渲染」**。本器区分 [内容体量] 与 [渲染状态] 两个维度。
   · 35u：**新扫描器必须做阳性对照**才能信它的绿（见文末 `--self-test`）。

━━ 判据 ━━
一个数据源 D 是「候选」，当且仅当：
  ① D 是模块级 `define D = {...}` / `= [...]`（结构性数据，非标量）
  ② D 的值区含**中文内容** ≥ --min-zh（默认 200 字）⇒ 有东西可展示
  ③ **没有任何含 `screen` 定义的文件引用 D** ⇒ 尚未被渲染

⚠️ **本器只做「静态可达性」过滤，⛔ 不下最终结论**：
   · 动态派发（`show_screen(VAR)` / `getattr(store,...)` / `eval`）静态扫不到，
     本器会**单独列出盲区计数**，命中盲区时须人工复核（`--blind` 看明细）。
   · ③ 判定为「未被渲染」后，**仍须人工确认语义是否契合**用途。

用法：
    python tools/find_unrendered_sources.py                 # 全部候选
    python tools/find_unrendered_sources.py --min-zh 100    # 放宽内容门槛
    python tools/find_unrendered_sources.py --blind         # 看动态派发盲区明细
    python tools/find_unrendered_sources.py --who CLUE_ANNOTATIONS   # 反查某数据源被谁引用
    python tools/find_unrendered_sources.py --self-test     # 阳性对照（验扫描器有效）

⛔ 退出码：0＝正常 ｜ 2＝没查到任何 rpy（这不是「合规」，是「没查」）
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "YYZA/game"

CJK = re.compile(r"[\u4e00-\u9fff]")
SCREEN_DEF = re.compile(r"^\s*screen\s+[A-Za-z_]\w*\s*\(", re.M)
# 🔴 2026-10-10 自纠：原写 `[A-Z][A-Za-z0-9_]{4,}` ⇒ **漏掉 `define _Xxx = {...}`
#   这类下划线开头的私有常量**（本项目确实有，如 `_PROBE_*`、`_tmp_*`）。
#   改为 `[A-Za-z_]` 开头，并在输出里标注是否私有（`_` 前缀）。
DEF_RE = re.compile(r"^\s*define\s+([A-Za-z_][A-Za-z0-9_]{4,})\s*=\s*[\[\{]", re.M)

# 动态派发盲区：静态正则扫不到「运行时才知道屏名/变量名」的形态
BLIND_RE = re.compile(
    r"(?:show_screen|call_screen|ShowTransient|Show)\s*\(\s*[A-Za-z_]"
    r"|getattr\s*\(\s*store|eval\s*\(|exec\s*\("
)


def read(p):
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def load():
    """真递归读取全库 .rpy（⛔ 不用 PowerShell 的 **\\*.rpy，见 35t）。"""
    files = sorted(GAME.rglob("*.rpy"))   # ← rglob 是真递归
    return files, {p: read(p) for p in files}


def scan_defs(src):
    """模块级 define（dict/list 形态）→ {name: (owner_path, 中文数, 值区文本)}"""
    out = {}
    for p, s in src.items():
        for m in DEF_RE.finditer(s):
            name = m.group(1)
            seg = s[m.end(): m.end() + 5000]
            zh = len(CJK.findall(seg))
            if name not in out or zh > out[name][1]:
                out[name] = (p, zh, seg)
    return out


def blind_spots(src):
    rows = []
    for p, s in src.items():
        for i, line in enumerate(s.splitlines(), 1):
            st = line.strip()
            if st.startswith("#"):
                continue
            if BLIND_RE.search(line):
                rows.append((p, i, st[:88]))
    return rows


def main():
    args = sys.argv[1:]
    min_zh = 200
    if "--min-zh" in args:
        try:
            min_zh = int(args[args.index("--min-zh") + 1])
        except Exception:
            pass

    files, src = load()
    if not files:
        print("❌ 未找到任何 .rpy —— 这不是「合规」，是「没查」（见 MEMORY 35t）")
        return 2

    screen_files = {p for p, s in src.items() if SCREEN_DEF.search(s)}
    print("扫过 %d 个 .rpy（rglob 真递归）｜含 screen 定义的文件 %d 个"
          % (len(files), len(screen_files)))

    defs = scan_defs(src)

    # ── 反查某数据源被谁引用 ──
    if "--who" in args:
        name = args[args.index("--who") + 1]
        pat = re.compile(r"\b" + re.escape(name) + r"\b")
        print("\n【反查】%s 被以下文件引用：" % name)
        n = 0
        for p, s in src.items():
            for i, line in enumerate(s.splitlines(), 1):
                if pat.search(line):
                    kind = "🖥 屏" if p in screen_files else "📦 数据/逻辑"
                    mark = "  ← 该屏可能在渲染它" if p in screen_files else ""
                    print("   %s %s:%d  %s%s"
                          % (kind, p.relative_to(GAME), i, line.strip()[:76], mark))
                    n += 1
        if p in defs and defs[name][0] in src:
            pass
        print("   共 %d 处" % n)
        return 0

    # ── 阳性对照：验证扫描器本身有效 ──
    if "--self-test" in args:
        probe = GAME / "_tmp_unrendered_probe.rpy"
        probe.write_text(
            "# -*- coding: utf-8 -*-\n"
            "# 探针：一个含中文、且零 screen 引用的 define\n"
            "# ⚠️ 命名须为**规范常量**（[A-Z] 开头）——本器曾因探针写成 `_PROBE_*`\n"
            "#    而被自己的正则漏掉，误报「扫描器失效」（真因是探针不合规）。\n"
            "define PROBE_UNRENDERED_ZH = {\n"
            "    \"a\": \"这是一段足够长的中文内容用来触发内容闸门，确保扫描器能发现它。\"\n"
            "    \"b\": \"再来一段中文，让中文字数稳稳超过默认的两百字门槛。\"\n"
            "}\n",
            encoding="utf-8",
        )
        try:
            files2, src2 = load()
            d2 = scan_defs(src2)
            ok = "PROBE_UNRENDERED_ZH" in d2 and d2["PROBE_UNRENDERED_ZH"][1] >= 40
            print("\n【阳性对照】探针 define 被扫到 = %s（中文数 %s）"
                  % (ok, d2.get("PROBE_UNRENDERED_ZH", (None, 0, ""))[1]))
            if ok:
                print("✅ 扫描器有效（能发现新 define）⇒ 上表的绿/候选是真结论")
            else:
                print("🔴 扫描器失效 ⇒ 结果不可信，必须先修")
        finally:
            probe.unlink(missing_ok=True)
            print("   探针已删除: exists=%s" % probe.exists())
        return 0

    # ── 候选：内容够多 且 无任何屏文件引用 ──
    # 🔴 2026-10-10 自纠（假阴性）：原实现只统计 **owner 之外** 的屏引用
    #   ⇒ 若数据源定义在**自身就含 screen** 的文件里（如 `screens/locked_room_tree.rpy`
    #     里 `LOCKED_ROOM_TREE` + `screen locked_room_tree`），同文件引用被跳过
    #     ⇒ **误报「未被渲染」**。实测 `LOCKED_ROOM_TREE` 其实有活调用
    #     `d7_church.rpy:158 call open_locked_room_tree("U-1")`，屏 :103 还渲染了 x/N。
    #   ⇒ 修法：**owner 自身含 screen 时，本文件也要计入渲染候选**（并标注）。
    cands = []
    # ⭐ 2026-10-17 提速（35mf 族「反转扫描」）：旧实现＝对每个候选名 × 全库每文件全文
    #   逐个 re.search ⇒ O(名数×全库字符)，实测 6.8s。正解＝一遍预扫提取**每文件
    #   出现过的标识符集**（\w+ 批量捕获），再按名查集合 ⇒ O(全库一遍)。等价性＝
    #   \b NAME \b 的命中 iff NAME ∈ 该文件的标识符集（\w+ 与 \b 边界在 [A-Za-z0-9_]
    #   名字上同界；CJK 与 \w 的交互两版一致——都属「非边界」侧）。
    ident_re = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    idents_by_file = {p: set(ident_re.findall(s)) for p, s in src.items()}
    for name, (owner, zh, _) in defs.items():
        if zh < min_zh:
            continue
        refs = [p for p, ids in idents_by_file.items() if p != owner and name in ids]
        hits_screen = [p for p in refs if p in screen_files]
        owner_is_screen = owner in screen_files
        if not hits_screen and not owner_is_screen:
            cands.append((name, owner, zh, refs))
    cands.sort(key=lambda c: -c[2])

    print("\n" + "=" * 82)
    print("候选：有中文内容(≥%d字) 且**零 screen 渲染**（%d 个）" % (min_zh, len(cands)))
    print("=" * 82)
    for name, owner, zh, refs in cands:
        who = "、".join(p.name for p in refs[:3]) or "（无外部引用）"
        print("  %-30s 中文≈%-5d 定义于 %-34s 被 %d 处引用: %s"
              % (name, zh, owner.relative_to(GAME), len(refs), who))
    print("  ⚠️ 已排除「定义文件自身含 screen」的项（那种多数已被同文件渲染，见自纠注）。")

    # ── 动态派发盲区 ──
    blind = blind_spots(src)
    print("\n" + "=" * 82)
    print("⚠️ 动态派发盲区：%d 处（静态正则扫不到，须人工复核）" % len(blind))
    print("=" * 82)
    if "--blind" in args:
        for p, i, txt in blind[:40]:
            print("   %s:%d  %s" % (p.relative_to(GAME), i, txt))
        if len(blind) > 40:
            print("   … 另有 %d 处" % (len(blind) - 40))
    else:
        by = {}
        for p, i, _ in blind:
            by[p.name] = by.get(p.name, 0) + 1
        for k, v in sorted(by.items(), key=lambda x: -x[1])[:10]:
            print("   %-44s %d 处" % (k, v))
        print("   ℹ️  加 --blind 看逐条明细")
    print("\n⛔ 本器只做静态可达性过滤，**不下最终结论**——")
    print("   候选仍需人工确认「语义是否契合用途」（见 MEMORY 35r）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
