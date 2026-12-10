#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：看板索引生成器 gen_kanban_index.py（判据 35ub·补5／补3 的常驻化）。

来历（2026-10-27 第十五轮）：本对照原形是 `.workbuddy/_tmp_cg/test_selfcheck_35ub.py`
（12/12 的临时自测，即判据 35ub ② 的验收件）。临时脚本「不在管就会腐坏」（判据 35kr）
⇒ 拆成三段提升为常驻对照：

    甲（run_control 沙箱）：生成器 `--write` 的**索引自证**能被注入打红（rc=3）
    乙（纯函数夹具）：`self_check_lines()` 三类反例各报 1 条（越界／非 `## ` 行／标题不含编号）
    丙（tempdir 夹具）：`_append_doc_section.py` 的**落点自动判据**（判据 35ub·补3）
                        —— 该脚本没有独立对照（不在登记表），这段覆盖原本只活在临时脚本里

── 甲：门禁机制（见 `tools/gen_kanban_index.py`）──
    `--write` 时生成器重建顶部精简索引＋文末全量索引，**写完自己算账**（判据 35ub·补5）：
      ① `self_check_lines()`：索引行号须落在正文内、须指向 `## ` 行、标题须含该编号；
      ② 文末全量索引**行数只增不减**（章节被吃掉＝索引变短）；
      ③ 幂等：同输入再生成必须逐行相同（`write_lines` 补尾换行 ⇒ 比文本不比列表）。
    任一不合 ⇒ 打 `⛔ 索引自检失败` 并 `return 3`（rc=3）。
    注入：在 `开发进度.md` 的 `<!-- AUTO-INDEX-FULL-END -->` **之前**插 2 行伪造索引行
    ⇒ `_before_rows` = 真值+2，重建后只剩真值 ⇒ 应报 `文末索引行数减少：N+2 → N`，rc 0→3。
    基线侧 `base_expect=["✅ 索引自检通过", "只增不减"]`：证同一套判据在基线**是通过**的
    —— 只验「能红」不验「基线绿」＝恒红也能过（判据 35mi）。

🔴 判据 35vd（并行期三态）：`base_rc=None`。生成器不带 `--write` 时 rc＝编号体检问题数，
   并行会话可能正往里追加撞号章节 ⇒ 绝对 rc=0 会把外部改动算成本对照失败。
   本器只要求「基线自检通过」（base_expect）＋「注入必被抓」（expect/mut_rc）。

⛔ 刻意**放弃**原临时脚本的第①项（"拿生产文档跑 self_check_lines 应 0 问题"）：
   那是把**生产文档状态**当对照判据，并行期必然假红；该断言的正主是
   `check_kanban_index.py`（独立登记、`⚠️ 提示级` 口径）。
（全部夹具在沙箱/tempdir 内，真实文档零改动。）
"""
import importlib.util
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import io
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import ROOT, run_control

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DOC = "docs/00_看板与总览/开发进度.md"

_OK = [0]
_BAD = [0]


def _ck(ok, bad, label):
    if ok:
        _OK[0] += 1
        print("  ✅ " + label)
    else:
        _BAD[0] += 1
        print("  🔴 " + label)


def phase_self_check_classes():
    """乙：`self_check_lines()` 三类反例（纯函数夹具，⛔ 不碰生产文档）。"""
    print("=" * 92)
    print("乙 self_check_lines() 三类反例（夹具）")
    spec = importlib.util.spec_from_file_location(
        "_gki_ctrl", os.path.join(ROOT, "tools", "gen_kanban_index.py"))
    G = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(G)
    FIX = [
        "# 标题",
        G.BEGIN,
        "| §一 | 章一 | 10-27 | 4 |",
        "",
        G.END,
        "## 一、章一",
        "正文",
        G.FULL_BEGIN,
        "| §二 | 章二 | 10-27 | 99 |",     # 行号越界
        "| §二 | 章二 | 10-27 | 7 |",      # 指向正文行（非 `## `）
        "| §三 | 章三 | 10-27 | 6 |",      # 标题不含编号
        G.FULL_END,
    ]
    probs = G.self_check_lines(FIX)
    _ck(any("越界" in p for p in probs), _BAD, "行号越界被报出")
    _ck(any("不是 `## ` 行" in p for p in probs), _BAD, "指向非 `## ` 行被报出")
    _ck(any("标题不含此编号" in p for p in probs), _BAD, "标题不含该编号被报出")


def phase_insert_point():
    """丙：`_append_doc_section.py` 落点自动判据（判据 35ub·补3，tempdir 夹具）。"""
    print("=" * 92)
    print("丙 _append_doc_section.py 落点自动判据（判据 35ub·补3）")
    tool = os.path.join(ROOT, "tools", "_append_doc_section.py")
    tmpd = tempfile.mkdtemp(prefix="ctrl_gki_")
    FB, FE = "<!-- AUTO-INDEX-FULL-BEGIN -->", "<!-- AUTO-INDEX-FULL-END -->"
    try:
        def run_append(dst, extra=()):
            src = os.path.join(tmpd, "sec.md")
            with io.open(src, "w", encoding="utf-8", newline="") as f:
                f.write("## 九、新章\n\n正文\n")
            r = subprocess.run([sys.executable, tool, src, dst] + list(extra),
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", cwd=ROOT,
                               # 🔴 check_encoding_guard 核 D：spawn python 必须给子进程 UTF-8 环境
                               #   （否则子进程 stdout 落 GBK，它一 print ✅/🔀 就 UnicodeEncodeError）。
                               env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            return (r.stdout or "") + (r.stderr or "")

        def fixture(tag, tail):
            p = os.path.join(tmpd, tag + ".md")
            with io.open(p, "w", encoding="utf-8", newline="") as f:
                f.write("## 一、旧章\n正文\n\n" + FB + "\n| §一 | 旧章 | d | 1 |\n" + FE + tail)
            return p

        # A：索引块之后已有章节（并行会话 --append-end 风格）⇒ 必须自动切文末
        pa = fixture("a", "\n\n## 二、文末章\n正文\n")
        out = run_append(pa)
        _ck("落点自动切换" in out, _BAD, "A：索引块之后有章节 ⇒ 自动切文末")
        txt = io.open(pa, encoding="utf-8").read()
        _ck(txt.index("## 九、新章") > txt.index("## 二、文末章"), _BAD,
            "A：新章落在文末章之后")

        # B：索引块之后没有章节 ⇒ 用默认落点（插在索引块之前），⛔ 不切换
        pb = fixture("b", "")
        out = run_append(pb)
        _ck("落点自动切换" not in out, _BAD, "B：之后没章节 ⇒ 用默认落点（不切换）")
        txt = io.open(pb, encoding="utf-8").read()
        _ck(txt.index("## 九、新章") < txt.index(FB), _BAD, "B：新章落在索引块之前")

        # C：--before-index 强制旧落点（即便索引块之后有章节，也不切文末）
        pc = fixture("c", "\n\n## 二、文末章\n正文\n")
        out = run_append(pc, ["--before-index"])
        _ck("落点自动切换" not in out, _BAD, "C：--before-index ⇒ 恢复旧落点（不切换）")
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmpd, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmpd))


if __name__ == "__main__":
    rc = run_control(
        gate="gen_kanban_index.py",
        files=[
            DOC,
            "docs/00_看板与总览/待办清单_20260915.md",
            "docs/00_看板与总览/历史轮次章节_归档_20260929.md",
        ],
        # ⚠️ 必须 `--write`：索引自证只在写盘路径里跑（不带 --write 时 rc＝编号体检问题数）。
        args=["--write"],
        injections=[{
            # 🔴 锚点＝文末全量索引的结束标记（三份文档各只有一个索引块，count=1 可校验）。
            #   伪造行只需「首格编号＋末格数字」即可被 _index_rows 认出（判据 35ub·补5
            #   ⛔ 不依赖表格列数）；它们会被 strip_block 整块丢掉、不进正文。
            "rel": DOC,
            "old": "<!-- AUTO-INDEX-FULL-END -->",
            "new": ("| §998 | 阳性对照伪造行 | 2026-10-27 | 3 |\n"
                    "| §999 | 阳性对照伪造行 | 2026-10-27 | 3 |\n"
                    "<!-- AUTO-INDEX-FULL-END -->"),
            "count": 1,
        }],
        expect=["⛔ 索引自检失败", "文末索引行数减少", "rc=3"],
        mut_rc=3,
        base_rc=None,
        base_expect=["✅ 索引自检通过", "只增不减"],
        note="生成器索引自证：伪造索引行 ⇒ 行数只增不减应报红（rc=3）",
    )
    if rc != 0:
        sys.exit(rc)
    phase_self_check_classes()
    phase_insert_point()
    print("=" * 92)
    if _BAD[0]:
        print("🔴 对照不成立：丙/乙段 %d/%d 通过" % (_OK[0], _OK[0] + _BAD[0]))
        sys.exit(1)
    print("✅ 对照成立：甲 3/3（沙箱注入）＋ 乙/丙 %d/%d" % (_OK[0], _OK[0]))
    sys.exit(0)
