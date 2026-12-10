# -*- coding: utf-8 -*-
"""重建《文档网络导航机制》的 🔗 双行导航块互链（原 _net_build.py 已丢失，算法见
docs/00_看板与总览/文档网络导航机制_20261003.md §二）。

功能：
  为缺失导航块的活跃 .md 在首行 H1 下注入两行：
    > 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
    > 🔗 **关联**：`A.md` ｜ `B.md` ｜ `C.md`
  关联 Top-3 由加权算法算出（共引/权威共引/同目录/标题2-gram/反向引用/正向引用）。

安全护栏：
  - 幂等：已有 🔗（H1 后 3000 字符内）跳过，可反复重跑只补缺。
  - UTF-8 BOM 处理：用 utf-8-sig 解码，插入点判定用 lstrip 后判 '# '。
  - 保留原行尾：探测原文件 EOL 并沿用（纯 CRLF 才 CRLF，否则 LF）。
  - 写盘三段式：临时文件 + os.replace。
  - 排除：看板拼接片段 / 文档地图本身 / 真相圣经(行基线敏感) / 三份看板文档(行号级联) /
          mermaid 文件 / base64 数据文件 / 无 H1 的文件。

用法：
    python tools/link_docs.py            # dry-run：打印每个待注入文档的 Top-3 预览
    python tools/link_docs.py --exec      # 写入（幂等）
"""
import os, re, sys, glob
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent.parent
DOC_MAP = "docs/00_看板与总览/文档地图_20260918.md"

# 活跃文档集（与 gen_doc_map.py SECTIONS 一致）
SECTIONS = [
    "docs/00_看板与总览", "docs/01_剧本与改编", "docs/02_系统设计",
    "docs/03_质检与审计", "docs/04_CG与美术", "docs/05_音频", "docs/architecture",
    "脚本/真相圣经", "脚本/剧本", "脚本/角色设定", "脚本/世界观", "脚本/主线大纲",
    "脚本/伏笔", "脚本/信息投放表", "脚本/分支图", "脚本/结局矩阵", "脚本/原作",
    "design", "production", "outputs",
    "docs/06_美术需求", "artifacts", "美术",
    "脚本/交互系统设计", "脚本/嫌疑人矩阵", "docs/03_验证记录", "tests", "参考资料",
]

# 不在上述子目录树内、但需互链的零散文件（glob，相对 ROOT）
EXTRA_GLOBS = ["docs/字形覆盖扫描报告_*.md", "docs/Playtest_*.md",
               "docs/README_目录索引.md", "docs/新旧账迁移对照报告_*.md",
               "docs/角色图鉴埋点审计_*.md", "脚本/同步日志_D轮_*.md",
               "tools/attribution_warn_investigation_*.md", "YYZA/game/movie/i2v/*.md"]

# 排除注入的「特殊文件」（避免行号级联 / 行基线破坏）
EXCLUDE_FILES = {
    DOC_MAP,
    "docs/00_看板与总览/开发进度.md",
    "docs/00_看板与总览/待办清单_20260915.md",
    "docs/00_看板与总览/历史轮次章节_归档_20260929.md",
    "脚本/真相圣经/有翼之暗_真相圣经_开发版.md",
}
EXCLUDE_SUBSTR = ("_看板节_", "_kanban_append_", "_board_", "tools/_section_")
NAV_MARK = "🔗"

STOPWORDS = set("有翼 之暗 设计 文档 报告 清单 规范 方案 系统 实现 说明 总结 调查 分析 "
                "设计文档 索引 总览 看板 项目 开发 需求 评估 核查 审计 检查 草稿 定案 "
                "建议 记录 快照 归档 对照 重审 逐条 全量 详细 版本".split())


def collect_docs():
    docs = {}
    for rel_dir in SECTIONS:
        base = ROOT / rel_dir
        if not base.is_dir():
            continue
        for dp, _, fns in os.walk(base):
            for fn in sorted(fns):
                if not fn.endswith(".md") or ".bak" in fn:
                    continue
                # 🔴 必须用「相对 ROOT 的路径」——否则子目录文档会变成绝对路径，
                #    与根目录 md（仅文件名）混用会导致关联匹配漏判，且导航块写入绝对路径不可移植。
                rel = str((Path(dp) / fn).relative_to(ROOT)).replace("\\", "/")
                docs[rel] = base
    # 根目录 md（跳过 _/~/.）
    for fn in sorted(os.listdir(ROOT)):
        if fn.endswith(".md") and not fn.startswith(("_", "~", ".")):
            docs[fn] = ROOT
    # 零散 glob 文件（如 docs/字形覆盖扫描报告_*.md）
    for pat in EXTRA_GLOBS:
        for fp in sorted(glob.glob(pat, root_dir=str(ROOT))):
            rel = fp.replace("\\", "/")
            docs.setdefault(rel, ROOT / os.path.dirname(rel))
    return docs


def read_text(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def first_h1(text):
    for line in text.splitlines():
        s = line.lstrip()
        if s.startswith("# "):
            return s[2:].strip(), line
    return None, None


def section_of(rel):
    for d in SECTIONS:
        if rel == d or rel.startswith(d + "/"):
            return d
    return "root"


def title_bigrams(title):
    # 中文按字 2-gram；英文/数字按词
    grams = set()
    # 去标点
    t = re.sub(r"[《》（）、，。：:；;，,\.\s\-_/（）\(\)\[\]【】]+", " ", title)
    # 英文词
    for w in re.findall(r"[A-Za-z0-9]+", t):
        grams.add(w.lower())
    # 中文 2-gram（去掉停止词后）
    cjk = "".join(re.findall(r"[\u4e00-\u9fff]", title))
    for i in range(len(cjk) - 1):
        g = cjk[i:i+2]
        if g not in STOPWORDS:
            grams.add("中:" + g)
    return grams


def extract_citations(text, all_paths):
    """返回本文件引用的其他活跃文档路径集合。"""
    cited = set()
    # 反引号路径
    for m in re.findall(r"`([^`]+\.md)`", text):
        p = m.strip()
        if p in all_paths:
            cited.add(p)
    # markdown 链接
    for m in re.findall(r"\]\(([^)]+\.md)\)", text):
        p = m.strip()
        if p in all_paths:
            cited.add(p)
    # 裸路径（docs/...md 或 design/...md 等）
    for m in re.findall(r"(?<![\`\(\w])((?:docs|design|脚本|production|outputs|scripts)/[^\s`\)]+\.md)", text):
        if m in all_paths:
            cited.add(m)
    return cited


def detect_eol(raw_bytes):
    n_crlf = raw_bytes.count(b"\r\n")
    n_lf = raw_bytes.count(b"\n")
    if n_lf > 0 and n_crlf == n_lf:
        return "\r\n"
    return "\n"


def main():
    docs = collect_docs()
    all_paths = set(docs.keys())
    print(f"活跃文档集: {len(all_paths)}")

    # 解析标题 / 引用
    titles = {}
    citations_out = {}   # rel -> set(cited)
    h1_line = {}
    for rel in all_paths:
        p = ROOT / rel
        if not p.exists():
            continue
        raw = p.read_bytes()
        text = raw.decode("utf-8-sig", errors="replace")
        h1, line = first_h1(text)
        if h1 is None:
            h1_line[rel] = None
            titles[rel] = ""
        else:
            h1_line[rel] = line
            titles[rel] = h1
        citations_out[rel] = extract_citations(text, all_paths)

    # 入度（被引次数，用于权威共引）
    indeg = {r: 0 for r in all_paths}
    for rel, cited in citations_out.items():
        for t in cited:
            indeg[t] = indeg.get(t, 0) + 1

    # 反向索引：target -> [docs citing it]（共引）
    cocite = {}
    for rel, cited in citations_out.items():
        for t in cited:
            cocite.setdefault(t, []).append(rel)

    title_grams = {r: title_bigrams(titles.get(r, "")) for r in all_paths}

    def score(a, b):
        if a == b:
            return -1
        s = 0.0
        # 共引
        ca, cb = citations_out[a], citations_out[b]
        shared = ca & cb
        if shared:
            s += 2.0 * len(shared)
            # 权威共引
            auth = sum(min(indeg.get(t, 0), 10) for t in shared)
            s += 0.3 * auth
        # 同目录
        if section_of(a) == section_of(b):
            s += 1.5
        # 标题 2-gram 重叠
        ga, gb = title_grams[a], title_grams[b]
        if ga and gb:
            inter = ga & gb
            if inter:
                s += 0.8 * len(inter)
        # 引用关系
        if b in ca:
            s += 1.0   # a 引 b
        if a in citations_out[b]:
            s += 1.4   # b 引 a（更强）
        return s

    # 候选筛选 + Top-3
    def top3(a):
        cand = set()
        sa = section_of(a)
        for b in all_paths:
            if b == a:
                continue
            if section_of(b) == sa:
                cand.add(b); continue
            if citations_out[a] & citations_out[b]:
                cand.add(b); continue
            if title_grams[a] & title_grams[b]:
                cand.add(b); continue
            if b in citations_out[a] or a in citations_out[b]:
                cand.add(b)
        scored = [(score(a, b), indeg.get(b, 0), b) for b in cand]
        # 分数降序；同分优先高入度；再按路径序
        scored.sort(key=lambda x: (-x[0], -x[1], x[2]))
        return [b for _, _, b in scored[:3]]

    # 待注入集合
    inject = []
    for rel in sorted(all_paths):
        if rel in EXCLUDE_FILES:
            continue
        if EXCLUDE_SUBSTR and any(s in rel for s in EXCLUDE_SUBSTR):
            continue
        p = ROOT / rel
        if not p.exists():
            continue
        raw = p.read_bytes()
        head = raw.decode("utf-8-sig", errors="replace")[:3000]
        if NAV_MARK in head:
            continue  # 已有导航块
        if h1_line.get(rel) is None:
            continue  # 无 H1，无法安全插入
        inject.append(rel)

    print(f"待注入导航块: {len(inject)}")

    # --only：按子串过滤（多值以「」或逗号皆可，重复传 --only 亦可）。
    #   例：python tools/link_docs.py --exec --only 鸦 --only 鸦_麻耶
    #   用途：并行会话在途、只想补自己名下那几份时，避免误伤他人的未注入文档。
    only_args = []
    _i = 1
    while _i < len(sys.argv):
        if sys.argv[_i] == "--only":
            _i += 1
            while _i < len(sys.argv) and not sys.argv[_i].startswith("--"):
                only_args.append(sys.argv[_i])
                _i += 1
        else:
            _i += 1
    if only_args:
        n_before = len(inject)
        inject = [rel for rel in inject if any(o in rel for o in only_args)]
        print(f"--only 过滤: {n_before} → {len(inject)}（过滤子串 {only_args}）")
        if not inject:
            print("（过滤后无待注入项，直接退出）")
            return

    if "--exec" not in sys.argv:
        print("\n=== dry-run：Top-3 预览（前 50）===")
        for i, rel in enumerate(inject):
            if i >= 50:
                print(f"  … 其余 {len(inject) - 50} 份省略")
                break
            t3 = top3(rel)
            print(f"  {rel}")
            print(f"      → {t3}")
        print("\n（dry-run，未写入。加 --exec 注入）")
        return

    # 执行写入（幂等，逐文件）
    done = 0
    for rel in inject:
        p = ROOT / rel
        raw = p.read_bytes()
        eol = detect_eol(raw)
        text = raw.decode("utf-8-sig", errors="replace")
        lines = text.splitlines()
        # 找 H1 行索引
        h1_idx = None
        for i, line in enumerate(lines):
            if line.lstrip().startswith("# "):
                h1_idx = i
                break
        if h1_idx is None:
            continue
        t3 = top3(rel)
        rel_paths = " ｜ ".join(f"`{b}`" for b in t3) if t3 else "（暂无关联文档）"
        nav_lines = [
            "",
            f"> {NAV_MARK} **导航**：全项目文档索引 `{DOC_MAP}`（按类别查全部）",
            f"> {NAV_MARK} **关联**：{rel_paths}",
        ]
        new_lines = lines[:h1_idx+1] + nav_lines + lines[h1_idx+1:]
        out = eol.join(new_lines)
        if not out.endswith(eol):
            out += eol
        tmp = p.with_suffix(p.suffix + ".tmp_link")
        tmp.write_text(out, encoding="utf-8", newline="")
        os.replace(tmp, p)
        done += 1
    print(f"\nOK: 已注入 {done} 份文档的 🔗 导航块（幂等，已有者跳过）")


if __name__ == "__main__":
    main()
