#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_metrics_snapshot.py —— AGENTS.md 里的「体量快照」块生成器

为什么要它（实测动机 · 2026-10-14）：
  AGENTS.md 的读取纪律里**手抄**了记忆/看板的体量，实测已全线失真：
    · 写「MEMORY_DETAIL.md 全文 45 万字符」⇒ 实测 52 万字符（差 1.2 倍）
    · 写「看板 48 万字符 / 约 7950 行 / 236 节」⇒ 实测 95 万字符 / 17,170 行 / 545 节
  根因不是懒，是**机制**：数字散在正文里 ⇒ 文件一涨就没人回头改。
  修法同本库既有药方（`gen_doc_map.py` / `gen_kanban_index.py` / `gen_memory_index.py`）：
  **数字只留一处、由脚本算、由校验器守**。

⚠️ 为什么**不**登记 `tools/generators.json`（与上列生成器不同 · 实测教训）：
     本块的度量对象含**看板**，而看板由并行会话**持续追加**（实测一次观测窗口内
     954,755 → 956,202 字符）⇒ md5 级「重跑比对」会**恒红**（恒红＝不可信，门禁会被无视）。
     ⇒ 门禁改用 **±5% 容差带**（`tools/verify_agents_inject.py` 7h 段）；
       要精确值随时 `--check` 精确复核＋重建。

用法：
  python tools/gen_metrics_snapshot.py                              # 重建（同源同产物）
  python tools/gen_metrics_snapshot.py --check                      # 精确复核（rc=1＝过期）⛔ 不改文件
  python tools/gen_metrics_snapshot.py --check --tolerance 5        # 容差复核（门禁用）
  python tools/gen_metrics_snapshot.py --quiet

退出码：0 = 最新/已写入；1 = `--check` 判定过期；2 = 环境/标记缺失
"""
import io
import os
import re
import sys

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if hasattr(sys.stdout, "reconfigure"):
    # 本机控制台 GBK ⇒ 打印 emoji 会 UnicodeEncodeError（本库通用坑，判据 35hk/35i）
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import wb_io  # noqa: E402 —— 安全写盘（判据 35hz/35ia）；check_write_guard.py 要求写盘脚本自带自检

AGENTS = os.path.join(ROOT, "AGENTS.md")
BEGIN = "<!-- AUTO-METRICS-BEGIN · tools/gen_metrics_snapshot.py 生成，⛔ 勿手改 -->"
END = "<!-- AUTO-METRICS-END -->"

READ_CAP = 26000      # 实测单次 read 输出字符上限量级（verify_agents_inject.py 7e 同值）
INJECT_CAP = 1048576  # DSH 注入上限 maxSourceBytes（verify_agents_inject.py 首注）

# ⚠️ 第一列必须是**仓库相对路径**（可被反引号引用并被 ③ 段校验存在性）——
#    实测教训：写短名 `handover/latest.md` / `开发进度.md` ⇒ 引用路径不存在 ⇒ 基线假红。
TARGETS = [
    ".workbuddy/memory/MEMORY.md",
    ".workbuddy/memory/MEMORY_DETAIL.md",
    "docs/00_看板与总览/开发进度.md",
    ".workbuddy/handover/latest.md",
]
AGENTS_ROW = "`AGENTS.md`（本文件，含本块）"


def _fmt(n):
    return "{:,}".format(n)


def measure_file(rel):
    """返回 (chars, lines, secs)。chars 按 \\n 归一后计（避免 CRLF 文件虚高一倍）。"""
    raw = io.open(os.path.join(ROOT, rel), "rb").read()
    text = raw.decode("utf-8").replace("\r\n", "\n")
    _crlf, _bare, lines = wb_io.counts(raw)
    return len(text), lines, len(re.findall(r"(?m)^## ", text))


def measure_text(text):
    """同一口径，但直接量一段内存文本（用于 AGENTS.md 的自指收敛）。"""
    return len(text), text.count("\n") + (0 if text.endswith("\n") else 1), \
        len(re.findall(r"(?m)^## ", text))


def render(rows, agents):
    """渲染快照块（纯函数 ⇒ 幂等）。rows = [(rel, (chars, lines, secs))]；agents 同构。"""
    a_chars, a_lines, a_secs = agents
    out = [BEGIN]
    out.append("> 📏 **体量快照（机器生成 · ⛔ 勿手改）**：重建 `python tools/gen_metrics_snapshot.py`"
               "｜精确复核 `--check`｜容差复核 `--check --tolerance 5`")
    out.append(">")
    out.append("> | 文件 | 字符 | 行 | `##` 节 | 单次 read ≈%s 字符 ⇒ 整读需 |" % _fmt(READ_CAP))
    out.append("> | --- | ---: | ---: | ---: | ---: |")
    for rel, (chars, lines, secs) in rows:
        out.append("> | `%s` | %s | %s | %s | %d 次 |"
                   % (rel, _fmt(chars), _fmt(lines), _fmt(secs), -(-chars // READ_CAP)))
    out.append("> | %s | %s | %s | %s | 1 次｜注入上限 %s B |"
               % (AGENTS_ROW, _fmt(a_chars), _fmt(a_lines), _fmt(a_secs), _fmt(INJECT_CAP)))
    out.append(">")
    out.append("> ⚠️ 体量数字**只此一处**：正文⛔ 不得再手抄（`tools/verify_agents_inject.py` 第 ⑧ 段会 FAIL）。")
    out.append("> ⚠️ 看板/日志由并行会话**持续追加** ⇒ 本块⛔ 不登记 `tools/generators.json`"
               "（md5 级漂移会恒红）；门禁走 **±5% 容差带**（同文件 7h 段）。")
    out.append(END)
    return "\n".join(out)


def build(text, rows):
    """把快照块（重）写进 text（LF 归一后）。⛔ 缺标记时报错，不猜位置。"""
    i = text.find(BEGIN)
    j = text.find(END)
    if i < 0 or j < 0 or j < i:
        raise SystemExit("FATAL AGENTS.md 缺 AUTO-METRICS 区块标记（BEGIN/END）"
                         " ⇒ 用一次性脚本种入后再跑本生成器")
    base = text[:i] + text[j + len(END):]        # 不含块（含标记）的其余原文
    block = render(rows, (len(base), 1, 0))
    # AGENTS.md 的「含本块」尺寸是自指 ⇒ 定点迭代到收敛（数字位数极少变，2~3 轮即稳）
    for _ in range(8):
        cand = base[:i] + block + base[i:]
        nxt = render(rows, measure_text(cand))
        if nxt == block:
            break
        block = nxt
    final = base[:i] + block + base[i:]
    # 收敛自检：块里的自指数字必须与实际文本一致（⛔ 不许静默写错）
    if render(rows, measure_text(final)) != block:
        raise SystemExit("FATAL 自指尺寸未收敛 —— 拒绝写盘（⛔ 不静默）")
    return final


def parse_block(text):
    """取回块里上次写下的数字：{label: (chars, lines, secs)}（表头行不匹配）。"""
    i, j = text.find(BEGIN), text.find(END)
    if i < 0 or j < 0:
        return {}
    out = {}
    for m in re.finditer(r"(?m)^> \| (.+?) \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \|", text[i:j]):
        out[m.group(1)] = tuple(int(g.replace(",", "")) for g in m.groups()[1:])
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--help" in argv or "-h" in argv:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check = "--check" in argv
    quiet = "--quiet" in argv
    tolerance = 0.0
    if "--tolerance" in argv:
        k = argv.index("--tolerance")
        tolerance = float(argv[k + 1]) if k + 1 < len(argv) else 5.0

    text, eol, _raw = wb_io.read_norm(AGENTS)
    rows = [(rel, measure_file(rel)) for rel in TARGETS]
    new = build(text, rows)

    if not quiet:
        for rel, (chars, lines, secs) in rows:
            print("  %-40s %s 字符 / %s 行 / %s 节" % (rel, _fmt(chars), _fmt(lines), _fmt(secs)))

    if check:
        if new == text:
            print("✅ AGENTS.md 体量快照最新（与实测逐字一致）")
            return 0
        if tolerance > 0:
            old = parse_block(text)
            bad = []
            for rel, (chars, lines, secs) in rows:
                o = old.get("`%s`" % rel)
                if not o:
                    bad.append("%s：块内缺行" % rel)
                    continue
                for name, ov, nv in (("字符", o[0], chars), ("行", o[1], lines), ("节", o[2], secs)):
                    pct = (abs(nv - ov) / float(ov) * 100.0) if ov else 0.0
                    if pct > tolerance:
                        bad.append("%s %s：块内 %s vs 实测 %s（%.1f%%）"
                                   % (rel, name, _fmt(ov), _fmt(nv), pct))
            if bad:
                print("❌ AGENTS.md 体量快照超 ±%.0f%% 容差 ⇒ 跑 "
                      "`python tools/gen_metrics_snapshot.py` 重建：" % tolerance)
                for b in bad:
                    print("   ·", b)
                return 1
            print("✅ AGENTS.md 体量快照在 ±%.0f%% 容差内（看板/日志由并行会话持续追加）" % tolerance)
            return 0
        print("❌ AGENTS.md 体量快照已过期 ⇒ 跑 `python tools/gen_metrics_snapshot.py` 重建")
        return 1

    if new == text:
        if not quiet:
            print("✅ 无变化（幂等：同源同产物）")
        return 0

    wb_io.write_checked(AGENTS, new, eol, backup_tag="metrics",
                        must_contain=(BEGIN, END))
    return 0


if __name__ == "__main__":
    sys.exit(main())
