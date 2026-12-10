# -*- coding: utf-8 -*-
r"""
tools/check_kanban_dupnum.py —— 看板类文档「章节编号撞号」**门禁**（2026-10-14 · EVA）
===========================================================================

为什么再造一个（它查什么、别的器不查什么）
----------------------------------------------------------------------------
本项目对看板类文档有三道工序，但**没有一道进门禁**：
  · `gen_kanban_index.py`     —— 会报撞号，但它是**生成器**：只在体检/`--write` 时打印，
                                 ⛔ 不在 `checkers.json` 里 ⇒ `run_checks.py` 永远看不到它的问题。
  · `check_kanban_index.py`   —— 已登记 gate，但它**只校验索引行号对不对**，⛔ 不查编号重复。
  · `_verify_progress_doc.py` —— 校验文档计数基线（行数/节数），同样不查撞号。
⇒ 实测：`§五百二十` 曾**同号两份**（L16338／L16347，同入 commit `e2419737` 18:01），
   跑了一整天 `run_checks --gate-only` **全绿**＝恒绿（判据 35ga④／35ek：
   「打了勾不等于器有效」；本例更狠——**根本没有器在打这个勾**）。

⭐ 立项依据（沿用本项目既有判据，不另立规矩）
----------------------------------------------------------------------------
  · **35id**：检查器必须**打印扫描面**（纳入文档数／标题数／号段构成）——「没看见」的绿与真绿同形。
  · **35ga④／35ek**：恒绿只有**阳性对照**能抓 ⇒ 配套 `tools/ctrl_kanban_dupnum.py`；
    另加器内 `--selftest` 八例反向自证（含「扫描面归零必须报红」「恒红也要防」）。
  · **35cw（双事实源漂移）**：⛔ **不复写编号规则**——文档清单 `TARGETS`、标题正则 `H2`、
    号段归一 `norm_num`、索引块剥离 `strip_block`、撞号判据 `scan` **一律 import 复用
    `gen_kanban_index`** ⇒ 规则只有一份，生成器改了本器自动跟上。
  · **35fw**：只读，⛔ 不改工作区（改号由人做，见「修法提示」）。
  · **35hk**：管道 cp936 下打印 emoji 会自崩 ⇒ 先 reconfigure。

号段模式（本器唯一的「扩展」，写在这里而不是藏在代码里）
----------------------------------------------------------------------------
  生成器 2026-10-10 的修法＝**只有含「百/千」的编号才算章**（否则章节内 `## 一、`～`## 五、`
  子标题会污染索引、引发成堆假撞号——实测 `开发进度.md` 有 **219 个**小编号、8 组天然重复）。
  ⇒ 代价：**零百/千号段的文档，撞号检测射程＝0**。实测 `待办清单_20260915.md`
    整档用 `〇、一、…二十八、` 小编号成章（28 个 H2 编号、百千号 0）⇒ 生成器对它**一个号都不统计**。
  ⇒ 本器按数据自动切模式：某档**百/千号数 > 0** ⇒ 沿用生成器判据（小编号＝子标题，不计）；
    某档**百/千号数 == 0 而小编号 > 0** ⇒ 该档的小编号就是章号，纳入撞号（射程扩展，输出里明说）。
    两模式的报错文本同形（`撞号 \`X\` ×N（行 …）`），便于人和阳性对照双向核对。

用法 / 退出码
----------------------------------------------------------------------------
    python tools/check_kanban_dupnum.py             # 体检（清单来自 G.TARGETS，⛔ 不写死）
    python tools/check_kanban_dupnum.py --selftest  # 器内八例反向自证
    0 = 无撞号且扫描面正常；N = 撞号数 ＋ 扫描面异常数（上限 255）。⛔ 验收写 `exit != 0`。

修法提示（本器 ⛔ 不代劳改号）
----------------------------------------------------------------------------
    ① 先 grep 全库引用（`gen_kanban_index.py:161` 的告警原文＝「⛔ 改号前先 grep 全库引用」）：
       `Select-String -Path docs/00_看板与总览/*.md,.workbuddy/memory/*.md -Pattern "五百二十(?!一|二|三)"`
    ② 让号对象＝**位置靠后者**（2026-10-07 先例）；取号两种都对：文末新章⇒下一空号；
       夹在中间插章⇒**后缀形式** `§五百二十·二`（生成器明文允许 `二百零九·一`，
       且本器 selftest 第⑤例锁定「后缀不算撞号」，⛔ 别把它改红）。
    ③ 改完重跑：`python tools/gen_kanban_index.py --write` ＋ `python tools/check_kanban_index.py`。

顺带记录两个**上游恒绿**（本器不修，⛔ 别误以为已被覆盖）
----------------------------------------------------------------------------
    · 生成器的「章节无编号」体检在中文标题上**恒不触发**：`STRUCT_H2` 的
      `[-—=·\s]+[A-Za-z\\u4e00-\\u9fff]` 会吞掉任何 `## 汉字…` 标题（实测 `## 九·补、`、
      `## 附录 A、` 均判为「结构块」⇒ `problems=0`）⇒「✅ 无编号」这项绿是**空转**。
    · 生成器 docstring 声称体检含「编号乱序」，而 `scan()` **未实现乱序** ⇒ 声称≠实现（35id 族）。
"""
import os
import sys

# 🔴 35hk：本器 print 含 ✅/⛔——管道下（本机 cp936）不 reconfigure 会 UnicodeEncodeError 自崩，
#    且往往只在报错路径触发 ⇒ 真因被藏掉。⛔ 别指望调用方设 PYTHONIOENCODING。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_kanban_index as G   # noqa: E402  ⭐ 单一事实源：编号规则与文档清单一律复用生成器

DUP = "撞号"                    # 与 G.scan() 的报错前缀同源


def analyze(lines):
    """一份文档（含索引块的原始行）→ 判据结果。⛔ 只读，不改任何状态。"""
    clean = G.strip_block(G.strip_block(lines, G.BEGIN, G.END), G.FULL_BEGIN, G.FULL_END)
    while clean and clean[-1] == "":      # 同 gen_kanban_index.process() 的非幂等修法
        clean.pop()
    rows, problems = G.scan(clean)
    h2 = [m.group("num") for m in (G.H2.match(l) for l in clean) if m]
    big = [x for x in h2 if ("百" in x or "千" in x)]
    small = [x for x in h2 if x not in big]
    dups = [p for p in problems if p.startswith(DUP)]
    others = [p for p in problems if not p.startswith(DUP)]
    mode = "百千号段"
    if not big and small:                 # 该档零百/千号 ⇒ 小编号＝章号（射程扩展）
        mode = "小编号号段"
        import collections
        cnt = collections.Counter(G.norm_num(x) for x in small)
        for k, v in sorted(cnt.items()):
            if v > 1:
                hits = [i for i, l in enumerate(clean, 1)
                        if G.H2.match(l) and G.norm_num(G.H2.match(l).group("num")) == k]
                dups.append("撞号 `%s` ×%d（行 %s）⛔ 改号前先 grep 全库引用"
                            % (k, v, "、".join(str(x) for x in hits)))
    dead = 1 if not h2 else 0             # 🔴 扫描面归零＝本结果不可信（恒绿防线）
    return dict(rows=len(rows), h2=len(h2), big=len(big), small=len(small),
                dups=dups, others=others, mode=mode, dead=dead, body=len(clean))


def check_doc(name, path):
    if not os.path.exists(path):
        print("  ⛔ %-6s 文件不存在 ⇒ 计为异常（缺文件⛔不算绿）：%s"
              % (name, os.path.relpath(path, G.ROOT)))
        return 1
    lines, eol = G.read_lines(path)
    r = analyze(lines)
    bad = len(r["dups"]) + r["dead"]
    print("  %s %-6s [%s] 正文 %d 行／行尾 %s／章 %d／H2 编号 %d（百千 %d＋小 %d）⇒ 撞号 %d 条"
          % ("⛔" if bad else "✅", name, r["mode"], r["body"],
             "CRLF" if eol == "\r\n" else "LF", r["rows"], r["h2"], r["big"], r["small"],
             len(r["dups"])))
    for p in r["dups"]:
        print("      ⛔ %s" % p[:160])
    if r["mode"] == "小编号号段":
        print("      ℹ 该档零百/千号段 ⇒ 沿用生成器判据将**完全不统计**，本器按小编号判撞号")
    if r["dead"]:
        print("      ⛔ 扫描面归零：**一个编号标题都没解析到** ⇒ 标题形态或读取失效，本结果不可信")
    if r["others"]:
        print("      · 生成器另报 %d 条（本器不判红，属生成器体检范围）：%s"
              % (len(r["others"]), r["others"][0][:70]))
    return bad


def main():
    argv = sys.argv[1:]
    if "--selftest" in argv:
        return selftest()
    print("=" * 74)
    print("看板类文档「章节编号撞号」门禁（只读；规则与文档清单复用 gen_kanban_index）")
    print("=" * 74)
    bad = 0
    docs = list(G.TARGETS.items())
    for name, path in docs:
        bad += check_doc(name, path)
    print("=" * 74)
    print("RESULT: %s（扫 %d 份文档，撞号＋扫描面异常 %d 处）"
          % ("PASS" if bad == 0 else "FAIL", len(docs), bad))
    if bad:
        print("修法见本文件 docstring「修法提示」；⛔ 改号前先 grep 全库引用。")
    print("=" * 74)
    return min(bad, 255)


# ---------------------------------------------------------------- 器内反向自证（八例）
def _mk(*heads):
    return ["# 测试看板", ""] + list(heads) + ["", G.FULL_BEGIN,
                                               "| §九百九十九 | 索引行 | — | 2 |", G.FULL_END]


def selftest():
    cases = []
    r = analyze(_mk("## 五百二十、甲（2026-10-14）", "## 五百二十、乙（2026-10-14）"))
    cases.append(("①同号两章判红", len(r["dups"]) == 1 and r["mode"] == "百千号段", str(r["dups"])[:70]))
    r = analyze(_mk("## 五百二十、甲", "## 五百二十一、乙"))
    cases.append(("②不同号不误报（防恒红）", len(r["dups"]) == 0, str(r["dups"])[:70]))
    r = analyze(_mk("## 一百〇五、甲", "## 一百零五、乙"))
    cases.append(("③〇/零 归一后判红", len(r["dups"]) == 1, str(r["dups"])[:70]))
    r = analyze(_mk("## 一百、甲", "## 一、子标题A", "## 一、子标题B"))
    cases.append(("④百千档内小编号重复＝子标题，不算撞号", len(r["dups"]) == 0, str(r["dups"])[:70]))
    r = analyze(_mk("## 五百二十、甲", "## 五百二十·二、乙"))
    cases.append(("⑤后缀插章不算撞号（让号方案依赖此例）", len(r["dups"]) == 0, str(r["dups"])[:70]))
    r = analyze(_mk("## 十二、甲", "## 十二、乙"))
    cases.append(("⑥零百千档 ⇒ 小编号判撞号（射程扩展）",
                  r["mode"] == "小编号号段" and len(r["dups"]) == 1, "%s %s" % (r["mode"], str(r["dups"])[:60])))
    r = analyze(_mk("## 📜 归档说明"))
    cases.append(("⑦扫描面归零必须可检出（恒绿防线）", r["dead"] == 1 and r["h2"] == 0,
                  "dead=%d h2=%d" % (r["dead"], r["h2"])))
    r = analyze(["# 只有大标题", "正文若干行"])
    cases.append(("⑧空文档不算撞号但判扫描面异常", r["dead"] == 1 and len(r["dups"]) == 0,
                  "dead=%d dups=%d" % (r["dead"], len(r["dups"]))))

    print("=" * 74)
    print("check_kanban_dupnum --selftest（八例反向自证）")
    print("=" * 74)
    fails = 0
    for title, ok, detail in cases:
        print("  %s %s%s" % ("✅" if ok else "⛔", title, "" if ok else "  ← %s" % detail))
        fails += 0 if ok else 1
    print("-" * 74)
    print("RESULT: %s（%d/%d）" % ("PASS" if fails == 0 else "FAIL", len(cases) - fails, len(cases)))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
