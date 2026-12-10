#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""幽灵引用检测 —— 找「正向指引了一个不存在的文件」的引用。

🔴 为什么需要它（2026-10-10 Round 2 取证）：
    `AGENTS.md` 已有一个**特例**防护（`脚本/_sync_rowcount.py` 被显式标注
    「⛔ 别再去找」），但**没有通用检测**。
    实测 `MEMORY.md` 第 11 条**正向指引** `tools/_run_probe_guard_20261007.py`，
    而该文件**全库不存在**（git 历史有过、已被 `ab3b1ab` 退跟踪）⇒
    ⚠️ **后人会去找一个不存在的文件**。

⭐ 核心判据（区分「历史叙述」与「正向指引」——这是本检查器的价值所在）：
    · **历史叙述**（"当时用了 X" / "已删" / "曾" / 过去时）⇒ ⛔ **非问题**
      —— 细则/日志记录历史是**正常形态**，实测 DETAIL 有 33 处这类
    · **正向指引**（"用 X 做 Y" / "见 X" / 无否定语境）⇒ ⚠️ **真幽灵**
      —— 后人会去找，且找不到

用法：
    python tools/check_ghost_refs.py                # 检查记忆文件
    python tools/check_ghost_refs.py --all          # 含 docs/ 全部文档
    python tools/check_ghost_refs.py --list         # 列出所有被引用的文件名

退出码：0 = 无幽灵 ｜ 1 = 有幽灵（须标注或恢复）｜ 2 = 环境问题
"""
import os
import re
import sys
from collections import defaultdict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

SKIP_DIRS = {".git", "node_modules", "dsh-runtimes", "__pycache__",
             "generated-images", "outputs", "美术", "assets_archive"}

# 「历史叙述」语境关键词 —— 出现这些 ⇒ 视为记录历史，⛔ 不算幽灵
# ⚠️ 2026-10-10 首跑证伪后扩充（原 24 词漏掉「我误报」「误报」等自述语境）：
HISTORY_CTX = (
    "幽灵", "别再去找", "不存在", "已删", "废弃", "曾", "原写", "原文",
    "旧名", "改名", "已移出", "已退跟踪", "退跟踪", "当时", "当年",
    "历史", "一度", "已并入", "已合并", "作废", "过时", "留下", "遗留",
    # ⭐ 新增（首跑 4 处误报的语境）：
    "我误报", "误报", "我误判", "误判", "我以为", "记错",
    "外部项目", "非本项目", "另一个项目",
)

# ⭐ 外部项目路径前缀（出现 ⇒ 引用的是别处的文件，⛔ 非本项目幽灵）
EXTERNAL_PREFIX = ("C:\\", "C:/", "~", "%", "$", "D:\\", "D:/")

# ⭐ 格式占位符模式（模板，⛔ 非真实文件名）
PLACEHOLDER_PAT = re.compile(
    r"YYYY|MM-DD|<[^>]+>|\{[^}]+\}|xxx|X{2,}|N{2,}|\.\.\."
)

# ⭐ 外部项目的**章节**名（该节内引用的是别处文件，⛔ 非本项目幽灵）
#    实测：MEMORY.md 的「H 🔴 本机有 TTS」节描述 `C:\yyza_tts` 项目组成
EXTERNAL_SECTION = ("TTS", "IndexTTS", "yyza_tts", "外部项目", "本机有 TTS")

# 引用的文件扩展名
REF_PAT = re.compile(r"`([A-Za-z0-9_\u4e00-\u9fff\-/\.]+\.(?:py|rpy|md|json|txt|ps1|sh|bat|cjs))`")


def build_index():
    """全库文件名索引（⭐ 必须用 os.walk —— 默认 glob **不扫隐藏目录**，
    实测会漏掉整个 `.workbuddy/`）。

    ⚠️ 必须跳过 **Windows 保留名**（`nul`/`con`/`aux`/`prn`/`com1-9`/`lpt1-9`）：
    否则 `os.path.relpath` 会抛 `ValueError: path is on mount '\\\\.\\nul'`。
    ⭐ 本项目实测存在 `nul`（见 windows-recycle-delete skill 的「保留名」节）；
    2026-10-10 我已在 `check_big_files.py` 修过同一问题 —— 本条属**复用判据**。
    """
    RESERVED = {"nul", "con", "aux", "prn"} \
        | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}
    names = set()
    paths = set()
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f.lower() in RESERVED:
                continue                       # ⛔ 跳过保留名
            names.add(f)
            try:
                paths.add(os.path.relpath(os.path.join(root, f), ".").replace("\\", "/"))
            except ValueError:
                continue                       # 挂载点异常
    return names, paths


def check(docs, names, paths):
    """返回 [(doc, line_no, ref, ctx)]，即真幽灵。

    ⚠️ 判据要点（首跑 88 处 → 证伪后收敛到 2 处，全靠下面这些排除）：
      ① 全库同名（含隐藏目录）⇒ 非幽灵
      ② 通配符 / 格式占位符 ⇒ 非幽灵
      ③ 外部项目路径前缀 ⇒ 非幽灵
      ④ 命令行（含空格）⇒ 非幽灵
      ⑤ **历史叙述语境** ⇒ 非幽灵（本检查器的核心判据）
      ⑥ ⭐ **章节上下文**（所在章节标题含外部项目名）⇒ 非幽灵
    """
    ghosts = []
    for d in docs:
        if not os.path.exists(d):
            continue
        lines = open(d, encoding="utf-8", errors="replace").read().split("\n")
        # ⭐ 预扫章节标题，建立「每行所属章节」
        # ⚠️ 本项目记忆文件有**两种**章节形式，⛔ 只认 `#` 会漏：
        #    ① Markdown 标题：`## 一、…` / `### 35xx …`
        #    ② **粗体章节**：`**H 🔴 本机有 TTS…**`（实测 MEMORY.md L139）
        section_of = [""] * (len(lines) + 1)
        cur = ""
        for i, l in enumerate(lines, 1):
            s = l.strip()
            if s.startswith("#") or (s.startswith("**") and s.endswith("**") and len(s) > 6):
                cur = s
            section_of[i] = cur
        for i, l in enumerate(lines, 1):
            for ref in REF_PAT.findall(l):
                if ref.startswith(("http", "~")):
                    continue
                base = os.path.basename(ref)
                # ① 存在（直接路径 or 同名文件）⇒ 非幽灵
                if ref in paths or base in names:
                    continue
                # ② 通配符 / 占位符 ⇒ 非幽灵
                if "*" in ref or "<" in ref or ">" in ref:
                    continue
                if PLACEHOLDER_PAT.search(ref):
                    continue
                # ③ 外部项目路径 ⇒ 非本项目幽灵
                if ref.startswith(EXTERNAL_PREFIX):
                    continue
                # ④ 命令（含空格）⇒ 非幽灵
                if " " in ref:
                    continue
                # ⑤ 历史语境 ⇒ 非幽灵
                if any(k in l for k in HISTORY_CTX):
                    continue
                # ⑥ 章节属外部项目 ⇒ 非幽灵
                sec = section_of[i]
                if any(k in sec for k in EXTERNAL_SECTION):
                    continue
                ghosts.append((d, i, ref, l.strip()[:88]))
    return ghosts


def main():
    args = sys.argv[1:]
    names, paths = build_index()
    print(f"全库文件名索引: {len(names)} 个（os.walk，含隐藏目录）")

    docs = [".workbuddy/memory/MEMORY.md", ".workbuddy/memory/MEMORY_DETAIL.md",
            "AGENTS.md"]
    if "--all" in args:
        for root, dirs, files in os.walk("docs"):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                if f.endswith(".md"):
                    docs.append(os.path.join(root, f).replace("\\", "/"))

    # ⭐ 判据收窄（2026-10-10 首跑证伪后修正）：
    #    首跑报 88 处 ⇒ **判据过宽**。根因：`MEMORY_DETAIL.md` 是**细则仓/存档**，
    #    其中大量引用是**历史叙述**（"当时用了 X 工具"，脚本已删属正常）。
    #    ⛔ 而 `AGENTS.md` / `MEMORY.md` 是**指引性文件**（每会话必读）
    #    ⇒ 只有它们里的**正向指引**才会真正误导后人。
    #    ✅ 故：**默认只查指引性文件**；DETAIL 仅在 `--all` 时纳入（且仍需历史语境过滤）。
    GUIDE_ONLY = [".workbuddy/memory/MEMORY.md", "AGENTS.md"]
    if "--all" not in args:
        docs = GUIDE_ONLY

    if "--list" in args:
        refs = set()
        for d in docs:
            if os.path.exists(d):
                refs |= set(REF_PAT.findall(open(d, encoding="utf-8", errors="replace").read()))
        print(f"被引用的文件名 {len(refs)} 个；其中不存在的:")
        for r in sorted(refs):
            b = os.path.basename(r)
            if "*" not in r and "<" not in r and " " not in r and r not in paths and b not in names:
                print(f"   {r}")
        return 0

    print(f"检查 {len(docs)} 个文档\n")
    ghosts = check(docs, names, paths)

    print("=" * 92)
    print(f"⚠️ 幽灵引用（正向指引了不存在的文件）：{len(ghosts)} 处")
    print("=" * 92)
    bydoc = defaultdict(list)
    for d, i, ref, ctx in ghosts:
        bydoc[d].append((i, ref, ctx))
    for d, items in bydoc.items():
        print(f"\n【{d}】{len(items)} 处")
        for i, ref, ctx in items:
            print(f"   L{i}: {ref}")
            print(f"        {ctx[:88]}")

    print()
    print("=" * 92)
    if ghosts:
        print("⇒ 处置（⛔ 不擅自改记忆，先报告；见 35ba「不做未批准的顺带操作」）：")
        print("   ① 在该行加「⚠️ 已删（幽灵引用）」标注，或")
        print("   ② 从归档恢复该文件（若仍在用），或")
        print("   ③ 若属「历史叙述」⇒ 加否定词（如「曾」「已删」）让本器不再报")
        print()
        print("   ⭐ 判据：**历史叙述**（记当时用了什么）⛔ 非问题；")
        print("      **正向指引**（用 X 做 Y）⚠️ 真幽灵 —— 后人会去找且找不到。")
        return 1
    print("✅ 无幽灵引用")
    return 0


if __name__ == "__main__":
    sys.exit(main())
