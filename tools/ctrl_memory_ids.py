#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_memory_ids.py —— 门禁 `tools/check_memory_ids.py` 的**沙箱式阳性对照**（判据 35ek／35fg①）

做法：
    驱动器把 `check_memory_ids.py` ＋ 两个输入（`.workbuddy/memory/MEMORY.md`／`MEMORY_DETAIL.md`）
    复制到 `_st_ctrl/check_memory_ids/`，只改沙箱副本，跑门禁，断言：
       ⓪ 基线 rc **接受任意**（2026-10-14 起差分式——并行施工态下规范块缺失会让基线 rc=1，
          ⛔ 不是对照假红；真重复断言只看注入后 rc==1 且命中 EXPECT 标题）
      ① 往沙箱副本 `MEMORY.md` 尾追加 **行内式** 编号行 `- **35ex（…）｜⛔ 阳性对照注入…`
         ⇒ 门禁 `classify()` 判「MEMORY 内两处（L332 原有 ＋ 新追加）」＝**真重复** ⇒ rc=1，
            且必须打印出「⛔ 真重复」标题、`35ex ×2`、以及 `[MEMORY L…]` 那行违规原文
    跑完自动删除沙箱（⛔ 全程未触碰真实仓库文件）。

⚠️ 为什么必须用「行内式」`- **35ex`（本次实测踩到，⛔ 别改成 `### 35ex`）：
    门禁三条编号正则是
        TITLE_RE     = `^#{2,4}\\s*(3[0-9][a-z]{1,2})\\b`   （只用于 DETAIL）
        MEM_TITLE_RE = 同上                                  （MEMORY 用）
        INLINE_RE    = `^(?:-\\s*(?:\\*\\*)?)?(3[0-9][a-z]{1,2})\\b`
    实测（本对照第一版）：往 MEMORY.md 追加 `### 35bva …` ⇒ **rc 仍为 0、零命中** ——
    因为 MEMORY.md 走 `MEM_TITLE_RE` ＋ `INLINE_RE`，而标题式前缀 `### ` 不在其列
    ⇒ `### 35xx` 行**一条正则都不认**（详见同目录 ctrl 报告里的「门禁问题线索」）。

🔴 2026-10-12 修（判据 35fu）——**注入一直是对的，红不起来是门禁的错**：
    本对照原注入 `- **35ex…`（粗体）却 rc=0，我一度误判为「沙箱没生效」。
    逐层取证后真因＝**门禁 `INLINE_RE` 的盲区**：旧式 `^(?:-\\s*\\*\\*)?` 只认
    「裸 `35xx`」与「`- **35xx`（粗体）」，而 MEMORY.md 实际有 **145 行**写成
    **`- 35xx …`（短横＋空格、⛔ 不带粗体）** ⇒ 那些行**整批隐形**，
    `35ex` 在 MEMORY 侧被数成 0 ⇒ 注入后成 `DETAIL(1)+MEMORY(1)`
    ＝门禁**故意放行**的「索引↔细则配对」⇒ 必然 rc=0。
    ✅ 门禁已修（`INLINE_RE` 放宽行首前缀，实测编号总数 136→172、配对 9→118），
    本对照随之**真红**：`ⓐ 基线 rc=0` ⇒ 注入后 `rc=1`，命中「⛔ 真重复」＋「[MEMORY L」。
    ⚠️ 教训：对照「注入不生效」时，**先查被对照的门禁有没有盲区**，
    ⛔ 别急着改对照的注入形态（本次若照此改，会把正确的注入改成错的）。

🔴 2026-10-31 新增分支（task-3）：**跨文件一号两义**——同一编号在 MEMORY 索引行
    ＋ DETAIL **独立主节**各一份、但两边讲的是不同主题（编号债）。
    本对照补四组：① **正例**（同号两主题 ⇒ 须报「跨文件一号两义」＋ 未登记 ⇒ rc=1）
    ② **反例①**（同号**同题** ⇒ 须放行：rc 不变、不得点名该号）
    ③ **反例②**（DETAIL 侧是 `## §36xx` **指针节** ⇒ 结构放行）
    ④ **判据 35ys**（两个两义号只登记其一 ⇒ 另一个**仍须红**：豁免不得吞真红）
    ⚠️ 四组全部在 `tempfile.mkdtemp()` 夹具里造，⛔ 绝不写真实记忆文件。

用法：python tools/ctrl_memory_ids.py    （退出码 0＝对照成立／1＝抓不到）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_memory_ids.py"

FILES = [".workbuddy/memory/MEMORY.md",
         ".workbuddy/memory/MEMORY_DETAIL.md"]

# 🔴 2026-10-14 修（施工连带伤害）：旧注入只 append **一行** `- **35ex`，依赖真实 MEMORY.md
#   「L332 已有同号」做「MEMORY 第二处」⇒ 但并行瘦身把索引整段下沉，39 行版**该锚点行已不存在**
#   ⇒ 注入后成 `MEMORY(1)+DETAIL(1)`＝门禁**故意放行**的索引↔细则配对 ⇒ 零命中真红不起来。
#   ✅ 改为一次追加**两行同号**行内式，自行凑足「MEMORY 内两处」⇒ classify=dup。
INJECTIONS = [{"rel": ".workbuddy/memory/MEMORY.md",
               "append": "- **35ex（2026-10-10 · 阳性对照注入）｜⛔ 沙箱注入：与下一行同号构成 MEMORY 内两处\n"
                         "- **35ex（阳性对照注入·第二处）｜⛔ 两处同号才能触发 dup，不依赖仓库既有行**\n"}]

# ⚠️ 2026-10-12 m06545 实测订正：门禁明细行**不是**「35ex ×2」——`×2` 那套只出现在它自己
#    docstring 的历史文案里；实测输出的是 `⛔ 真重复` 标题 ＋ `[MEMORY L###] …` 定位串
#    ⇒ 期望值改为门禁**真会打印**的两串（⛔ 不删断言，只是把期望文本对齐实现）。
EXPECT = ["⛔ 真重复",
          "[MEMORY L"]

# 🔴 2026-10-25 补第二组对照：**DETAIL 侧主节撞号**（新增分支，此前零对照）。
#   本轮把 classify() 从「DETAIL >1 处即 dup」放宽成「主节唯一即可」——
#   ⛔ 只放行不设对照 ＝ 真撞号也会被一起放过，而真仓库当前恰好 0 例
#   ⇒ 无阴性/阳性对照 ＝ 假绿（35pd／35ny 同族）。
#   两个注入态必须**同时**成立：
#     · `## 35ex`（第二个**主节**）        ⇒ 必须判 dup（否则新分支恒绿）
#     · `### 35ex 补二`（**补充节**）      ⇒ 必须**不**判 dup（否则合法写法被误报）
#   ⚠️ 命中判据只认 `⛔ 真重复`——摘要行「真重复 : 0」含「真重复」但不含 `⛔`，
#      首版用宽判据时 baseline 也命中 ⇒ 恒真（35ca 同族，已实测）。
SECOND_INJECTIONS = [
    {"rel": ".workbuddy/memory/MEMORY_DETAIL.md",
     "append": "\n## 35ex（阳性对照注入·第二个主节）｜⛔ 应判真重复\n\n沙箱注入正文。\n"},
]
THIRD_INJECTIONS = [
    {"rel": ".workbuddy/memory/MEMORY_DETAIL.md",
     "append": "\n### 35ex 补二（阳性对照注入·合法补充节）\n\n沙箱注入正文。\n"},
]


# ══════════════════════════════════════════════════════════════════════
# `--selftest`：自证本对照**非恒绿**（判据 35pd/35ny 同族：对照件恒绿＝假绿）
# ══════════════════════════════════════════════════════════════════════
# 🔴 为什么必须有这一段：阳性对照「注入 ⇒ 必须报」如果**永远**报得出来，
#    那它可能是因为**别的原因**报出来的（判据 35ca：判据特征词太宽 ⇒ 恒真）。
#    ⇒ 反过来做：把门禁**人为破坏**，断言「本对照的断言不再成立」——
#      破坏 ⇒ 断言失效 ⇒ 断言真的在守那条边界。
# ⛔ 全程只在 tempfile 夹具里造最小 MEMORY.md/MEMORY_DETAIL.md，
#    ⛔ 绝不复制/改写真实记忆文件。
_SELFTEST_BREAKS = [
    # (标签, 门禁源码锚点, 替换成)
    ("A 关掉整档判定",
     '    secs = collect_detail_sections() if sections is None else sections',
     '    return {}   # [SELFTEST-BREAK] 关掉整档判定\n'
     '    secs = collect_detail_sections() if sections is None else sections'),
    ("B 关掉「识别性词元零重叠」层",
     '        if best["ident_hit"]:\n'
     '            continue                      # ④ 有专有词重合 ⇒ 同题',
     '        if False:\n'
     '            continue                      # [SELFTEST-BREAK] 关掉专有词层'),
]

# 夹具内容：⛔ 与真实记忆无关，主题词刻意造得可区分
_SELFTEST_MEM = (
    "> ① 写入规范①\n> ② 写入规范②\n> ③ 写入规范③\n"
    "> ④ 写入规范④\n> ⑤ 写入规范⑤\n> ⑥ 写入规范⑥\n"
    "\n## 三、判据\n\n"
    "- 36zz｜运费险只覆盖退货退款，不覆盖仅退款 ⇒ 判重脚本须区分 refund_type 字段\n"
    "- 36zy｜新器验收三条：登记＋能跑＋**有 ctrl_ 对照件**（漏第三条灯在 closeout 才炸）\n"
)
_SELFTEST_DET = (
    "### 36zz｜⛔ 判断「运镜幅度」不能用帧差（MAD），要用「边缘位移/秒」\n\n夹具正文一。\n"
    "### 36zy｜新建门禁器必须**同一批**补对照件：元判据查的是「盘上有没有 ctrl_*.py」\n\n夹具正文二。\n"
)


def _selftest_run_gate(gate_text, mem_text, det_text):
    """在临时目录里跑一份门禁副本，返回 (rc, stdout)。"""
    import io as _io
    import os as _os
    import subprocess as _sp
    import tempfile as _tf
    from safe_rmtree import cleanup_safe
    _d = _tf.mkdtemp(prefix="ctrlmids_selftest_")
    try:
        _os.makedirs(_os.path.join(_d, ".workbuddy", "memory"))
        _os.makedirs(_os.path.join(_d, "tools"))
        _io.open(_os.path.join(_d, "tools", GATE), "w",
                 encoding="utf-8", newline="").write(gate_text)
        _io.open(_os.path.join(_d, ".workbuddy", "memory", "MEMORY.md"), "w",
                 encoding="utf-8", newline="").write(mem_text)
        _io.open(_os.path.join(_d, ".workbuddy", "memory", "MEMORY_DETAIL.md"), "w",
                 encoding="utf-8", newline="").write(det_text)
        _r = _sp.run([sys.executable, _os.path.join(_d, "tools", GATE)],
                     cwd=_d, capture_output=True, text=True,
                     encoding="utf-8", errors="replace")
        return _r.returncode, (_r.stdout or "")
    finally:
        cleanup_safe(_d)


def _selftest():
    import io as _io
    import os as _os
    _root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    _gate_text = _io.open(_os.path.join(_root, "tools", GATE),
                          encoding="utf-8", newline="").read()
    _bad = []
    # ① 正确门禁 ⇒ 正例断言成立、反例断言也成立（36zy 不得被点名）
    _rc, _out = _selftest_run_gate(_gate_text, _SELFTEST_MEM, _SELFTEST_DET)
    if "跨文件一号两义" not in _out:
        _bad.append("正确门禁：输出未见「跨文件一号两义」（⛔ 本对照的正例根本不会触发？）")
    if "36zz" not in _out:
        _bad.append("正确门禁：输出未见 36zz（同号两主题那个号）")
    if "**未登记**" not in _out:
        _bad.append("正确门禁：输出未见「**未登记**」（⛔ 不许静默放行）")
    if "36zy" in _out:
        _bad.append("正确门禁：36zy（同题正常配对）被误点名 ⇒ 反例①在正确门禁上就不成立")
    if _rc != 1:
        _bad.append("正确门禁：未登记的两义号应 rc=1（实得 rc=%d）" % _rc)
    if _bad:
        for _m in _bad:
            print("   ❌ " + _m)
        sys.exit(1)
    print("   ✅ 正确门禁：36zz 被抓（未登记 ⇒ rc=1）＋ 36zy（同题）被放行")

    # ②③ 逐个破坏 ⇒ 对应断言必须**不再成立**（否则对照恒绿＝假绿）
    for _label, _old, _new in _SELFTEST_BREAKS:
        if _gate_text.count(_old) != 1:
            print("   ❌ 破坏锚点命中 %d 次（须恰好 1 次）：%s"
                  % (_gate_text.count(_old), _label))
            sys.exit(1)
        _broken = _gate_text.replace(_old, _new, 1)
        _rc, _out = _selftest_run_gate(_broken, _SELFTEST_MEM, _SELFTEST_DET)
        if "跨文件一号两义" in _out and "36zy" not in _out and "**未登记**" in _out:
            print("   ❌ 破坏「%s」后断言仍成立 ⇒ 本对照**恒绿**（假绿！）" % _label)
            sys.exit(1)
        print("   ✅ 破坏「%s」⇒ 对应断言不再成立（对照守得住这条边界）" % _label)

    print()
    print("✅ 自证通过：本对照**能红**（两种人为破坏都被抓到）—— 判据 35pd/35ny 同族："
          "恒绿不可信")

if __name__ == "__main__":
    if "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__)
        print("用法：python tools/ctrl_memory_ids.py")
        print("  rc=0 对照成立（含 DETAIL 主节/补充节两组新对照"
              "＋跨文件一号两义四组）｜ rc=1 抓不到")
        print("  python tools/ctrl_memory_ids.py --selftest"
              "  ⇒ 自证本对照非恒绿（人为破坏门禁 ⇒ 断言须失效）")
        sys.exit(0)
    # 🔴 2026-10-31：--selftest ⇒ 自证本对照非恒绿（⛔ 默认不跑，避免拖慢日常对照）
    if "--selftest" in sys.argv:
        print("⓼ 自证：本对照**非恒绿**（人为破坏门禁 ⇒ 对应断言必须失效）")
        _selftest()
        sys.exit(0)
    # 🔴 2026-10-14 改差分式（判据 35dn 遗留项收口配套）：门禁 `_spec_bad` 已纳入 rc——
    # 磁盘 MEMORY.md 若处「施工态无规范块」（并行会话 staged 未提交），基线 rc 自然＝1，
    # ⛔ 不算本对照假红（与 _verify_progress_doc 差分式同族；mut_rc=1＋标题命中仍是核心断言）。
    # 若基线 rc=0（规范完好）：注入真重复 ⇒ rc=1 ✓；若基线 rc=1（施工态）：注入后仍 1 ✓。
    rc = run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                     base_rc=None, mut_rc=1,
                     note="注入行内式同号 35ex ⇒ 应判真重复")
    if rc != 0:
        sys.exit(rc)
    # ⓷ DETAIL 第二个主节 ⇒ 必须判 dup
    rc2 = run_control(gate=GATE, files=FILES, injections=SECOND_INJECTIONS,
                      expect=["⛔ 真重复", "[DETAIL L"], base_rc=None, mut_rc=1,
                      note="DETAIL 第二主节 35ex ⇒ 应判真重复（新分支阳性对照）")
    if rc2 != 0:
        sys.exit(rc2)
    print()
    print("⓸ DETAIL 补充节（`### 35ex 补二`）⇒ 期望**不**判 dup（阴性对照）")
    import io as _io
    import os as _os
    import shutil as _sh
    import subprocess as _sp
    import tempfile as _tf
    from safe_rmtree import cleanup_safe
    _root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    _d = _tf.mkdtemp(prefix="ctrlmids_supp_")
    try:
        _os.makedirs(_os.path.join(_d, ".workbuddy", "memory"))
        _os.makedirs(_os.path.join(_d, "tools"))
        _sh.copy2(_os.path.join(_root, "tools", GATE), _os.path.join(_d, "tools", GATE))
        for _rel in FILES:
            _t = _io.open(_os.path.join(_root, _rel), encoding="utf-8", newline="").read()
            _io.open(_os.path.join(_d, _rel), "w", encoding="utf-8", newline="").write(_t)
        _p = _os.path.join(_d, ".workbuddy", "memory", "MEMORY_DETAIL.md")

        def _dup_ids(out):
            """抽输出里的真重复编号集合（形如 `   35xx ×N` 的行）——⛔ 别只验「有没有真重复标题」。"""
            found = set()
            for _l in (out or "").split("\n"):
                _s = _l.strip()
                if len(_s) >= 6 and " ×" in _s:
                    _k = _s.split(" ×")[0].strip()
                    if len(_k) == 4 and _k[0] == "3" and _k[1].isdigit() and _k[2:].isalpha():
                        found.add(_k)
            return found

        def _run_gate():
            return _sp.run([sys.executable, _os.path.join(_d, "tools", GATE)],
                           cwd=_d, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")

        # 🔴 判据 35lt·补5·补3（2026-11-03 · 主人 m06671①）：基线**先跑一次**——
        # 真实 MEMORY_DETAIL.md 基线本身含他人在途的真重复（实测 `35me ×2`／`35ug ×4`），
        # 旧写法断言「注入后必须**零**真重复」在基线上恒假（判据 35ca 恒真类）⇒ 本对照
        # 从「阴性对照」退化成「永远红」。改成**差分式**：注入不得让 `35ex` 进入真重复集。
        _r0 = _run_gate()
        _base = _dup_ids(_r0.stdout or "")
        _t = _io.open(_p, encoding="utf-8", newline="").read() + THIRD_INJECTIONS[0]["append"]
        _io.open(_p, "w", encoding="utf-8", newline="").write(_t)
        _r = _run_gate()
        _out = _r.stdout or ""
        _after = _dup_ids(_out)
        if "35ex" in _after and "35ex" not in _base:
            print("   ❌ 补充节被误判成真重复（新口径过严 ⇒ 合法写法被打回）")
            sys.exit(1)
        print("   ✅ 补充节未被误判（真重复集：基线 %d 个 → 注入后 %d 个，35ex 不在集内；rc=%d）"
              % (len(_base), len(_after), _r.returncode))
    finally:
        cleanup_safe(_d)
    print()
    print("⓹ `memory_headroom()`（判据 35wr）：三档 ＋ 读不到 ＋ 护栏常量自洽")
    import importlib as _il
    import tempfile as _tf5
    if _root not in sys.path:
        sys.path.insert(0, _root)
    _g5 = _il.import_module("tools.check_memory_ids")
    _d5 = _tf5.mkdtemp(prefix="ctrlmids_headroom_")

    def _mk(n):
        _p5 = _os.path.join(_d5, "MEMORY.md")
        _io.open(_p5, "w", encoding="utf-8", newline="").write("字" * n)
        return _p5

    _bad5 = []
    try:
        _s = _g5.memory_headroom(_mk(8000))
        if "可直接取号" not in _s:
            _bad5.append("8000 字符（余量 1400）应判「可直接取号」，实得：%s" % _s)
        _s = _g5.memory_headroom(_mk(9000))
        if "先下沉" not in _s:
            _bad5.append("9000 字符（余量 400 <600）应判「先下沉」，实得：%s" % _s)
        _s = _g5.memory_headroom(_mk(9600))
        if "≥ 上限" not in _s:
            _bad5.append("9600 字符（超上限）应判「≥ 上限」，实得：%s" % _s)
        _s = _g5.memory_headroom(_os.path.join(_d5, "__not_exist__.md"))
        if "余量未知" not in _s:
            _bad5.append("文件读不到应判「余量未知」（⛔ 别当够用），实得：%s" % _s)
        if (_g5.MEM_CAP, _g5.MEM_HEADROOM_WARN) != (9400, 600):
            _bad5.append("护栏常量应＝(9400, 600)，实得 (%r, %r)"
                         % (_g5.MEM_CAP, _g5.MEM_HEADROOM_WARN))
    finally:
        cleanup_safe(_d5)
    if _bad5:
        for _m in _bad5:
            print("   ❌ " + _m)
        sys.exit(1)
    print("   ✅ 三档（够用／须下沉／超上限）＋ 读不到 ＋ 护栏常量 全部成立")
    print()

    # ══════════════════════════════════════════════════════════════════════
    # ⓺🔴 2026-10-31 新增分支对照：跨文件一号两义（task-3）
    #   正例：同一编号在 MEMORY 索引行与 DETAIL **独立主节**各一份、主题无关
    #         ⇒ 门禁须报「跨文件一号两义」，且**未登记 ⇒ rc=1**（⛔ 不许静默放行）。
    #   反例①：同号**同题**（独立主节形态）⇒ 门禁须放行（rc 不变、不得点名该号）。
    #   反例②：同号、DETAIL 侧是 `## §36xx` **指针节** ⇒ 结构放行。
    #   35ys：两个两义号只登记其一 ⇒ 另一个**仍须红**（豁免不得吞真红）。
    #   ⚠️ 全部在 tempfile 夹具里造（⛔ 绝不写真实记忆文件）。
    # ══════════════════════════════════════════════════════════════════════

    def _sandbox_gate(mem_extra="", det_extra="", gate_patch=None, args=()):
        """在临时目录里造一套 MEMORY.md / MEMORY_DETAIL.md ＋ 门禁副本，跑门禁。

        返回 (rc, stdout)。⛔ 全程不碰真实工程文件（只在 mkdtemp 里写）。
        ⚠️ `args`：⓺ 各组一律走 `--list`（判据 35lt·补5·补3）——主路径在有真重复时
           **提前 return 1**（本仓基线就含他人在途的 `35me ×2`／`35ug ×4`）⇒ 两义明细
           根本打不出来，逐号旗标也就无从断言。
        """
        _d = _tf.mkdtemp(prefix="ctrlmids_twoway_")
        try:
            _os.makedirs(_os.path.join(_d, ".workbuddy", "memory"))
            _os.makedirs(_os.path.join(_d, "tools"))
            _sh.copy2(_os.path.join(_root, "tools", GATE),
                      _os.path.join(_d, "tools", GATE))
            for _rel in FILES:
                _t = _io.open(_os.path.join(_root, _rel),
                              encoding="utf-8", newline="").read()
                _io.open(_os.path.join(_d, _rel), "w",
                         encoding="utf-8", newline="").write(_t)
            if mem_extra:
                _p = _os.path.join(_d, ".workbuddy", "memory", "MEMORY.md")
                _t = _io.open(_p, encoding="utf-8", newline="").read()
                if not _t.endswith("\n"):
                    _t += "\n"
                _io.open(_p, "w", encoding="utf-8", newline="").write(_t + mem_extra)
            if det_extra:
                _p = _os.path.join(_d, ".workbuddy", "memory", "MEMORY_DETAIL.md")
                _t = _io.open(_p, encoding="utf-8", newline="").read()
                if not _t.endswith("\n"):
                    _t += "\n"
                _io.open(_p, "w", encoding="utf-8", newline="").write(_t + det_extra)
            if gate_patch:
                _gp = _os.path.join(_d, "tools", GATE)
                _t = _io.open(_gp, encoding="utf-8", newline="").read()
                _old, _new = gate_patch
                if _t.count(_old) != 1:
                    raise RuntimeError("门禁副本锚点命中 %d 次（须恰好 1 次）"
                                       % _t.count(_old))
                _io.open(_gp, "w", encoding="utf-8",
                         newline="").write(_t.replace(_old, _new, 1))
            _r = _sp.run([sys.executable, _os.path.join(_d, "tools", GATE)] + list(args),
                          cwd=_d, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
            return _r.returncode, (_r.stdout or "")
        finally:
            cleanup_safe(_d)

    # 基线（不注入）—— ⛔ 差分式口径：并行会话可能弄脏真实记忆文件
    #   ⇒ 只能比「注入前后的差」，不能拿绝对 rc 当基线（判据 35vd 同族）。
    _base_rc, _base_out = _sandbox_gate(args=("--list",))

    # ── ⓺-1 正例：同号两主题（独立主节）⇒ 必须报「跨文件一号两义」且 rc=1 ──
    # 🔴 判据 35lt·补5·补3（2026-11-03 · 主人 m06671①）：本组**改用 `--list` 口径**。
    #   主路径（不带 `--list`）在有**真重复**时**提前 return 1**——而本仓基线本身就含
    #   他人在途的 `35me ×2`／`35ug ×4` ⇒ 两义明细（`🔍 …`）根本打不出来 ⇒ 断言
    #   `"36zz" in stdout` **恒假**（判据 35ca 恒真类）。`--list` 不提前返回，且逐号打旗标。
    _TW = "36zz"
    _rc, _out = _sandbox_gate(
        mem_extra=("- %s｜运费险只覆盖退货退款，不覆盖仅退款 ⇒ 判重脚本须区分 refund_type 字段\n"
                   % _TW),
        det_extra=("\n### %s｜⛔ 判断「运镜幅度」不能用帧差（MAD），要用「边缘位移/秒」；"
                   "⛔ 文件名编号≠叙事顺序\n\n沙箱注入正文：讲的是运镜调幅，与索引行讲的内容完全无关。\n"
                   % _TW),
        args=("--list",))
    _line = next((l for l in _out.split("\n") if l.strip().startswith(_TW)), "")
    _bad = []
    if "跨文件一号两义（未登记）" not in _line:
        _bad.append("正例：`--list` 里 %s 那行未见「跨文件一号两义（未登记）」旗标（新分支恒绿？）" % _TW)
    if _rc != 1:
        _bad.append("正例：未登记的两义号应 rc=1（实得 rc=%d）" % _rc)
    if _bad:
        for _m in _bad:
            print("   ❌ " + _m)
        sys.exit(1)
    print("   ✅ 正例：同号两主题（%s）⇒ `--list` 打「跨文件一号两义（未登记）」旗标 ⇒ rc=1" % _TW)

    # ── ⓺-2 反例①：同号**同题**（独立主节）⇒ 必须放行（不得点名该号、不得变红）──
    _NG = "36zy"
    # ⚠️ 措辞＝**35xy 原形**（实测 2026-10-31）：recall=0.231（＜阈值 0.25 ⇒ 单靠阈值
    #   会误报）＋ ident_hit=['ctrl']（⇒ **只有「识别性词元零重叠」那层能救回它**）。
    #   ⛔ 若换成 recall 更高的措辞 ⇒ 关掉 ident 层反例① 仍绿 ⇒ 对照件守不到那条边界。
    _rc, _out = _sandbox_gate(
        mem_extra=("- %s｜新器验收三条：登记＋能跑＋**有 ctrl_ 对照件**（漏第三条灯在 closeout 才炸）\n"
                   % _NG),
        det_extra=("\n### %s｜新建门禁器必须**同一批**补对照件：元判据查的是「盘上有没有 ctrl_*.py」（2026-10-30）\n\n"
                   "沙箱注入正文：与索引行同题（措辞不同 ⇒ 主题词元包含度低）。\n" % _NG),
        args=("--list",))
    _line = next((l for l in _out.split("\n") if l.strip().startswith(_NG)), "")
    if "跨文件一号两义" in _line:
        print("   ❌ 反例①：同号**同题**的正常配对被误判成「跨文件一号两义」（%s）" % _NG)
        sys.exit(1)
    if _rc != _base_rc:
        print("   ❌ 反例①：同号同题的正常配对不该变红（基线 rc=%d ⇒ 注入后 rc=%d）"
              % (_base_rc, _rc))
        sys.exit(1)
    print("   ✅ 反例①：同号**同题**（%s，独立主节形态）⇒ 放行（rc 不变、不点名）" % _NG)

    # ── ⓺-3 反例②：同号、DETAIL 侧是 `## §36xx` **指针节** ⇒ 结构放行 ──
    _PT = "36zx"
    _rc, _out = _sandbox_gate(
        mem_extra=("- %s｜探针打开含 input: 的屏必 TIMEOUT（DETAIL §%s）\n" % (_PT, _PT)),
        det_extra=("\n## §%s｜探针打开含 input: 的屏必 TIMEOUT\n\n沙箱注入正文：指针节形态。\n" % _PT),
        args=("--list",))
    _line = next((l for l in _out.split("\n") if l.strip().startswith(_PT)), "")
    if "跨文件一号两义" in _line:
        print("   ❌ 反例②：指针节形态（%s）被误判成「跨文件一号两义」" % _PT)
        sys.exit(1)
    if _rc != _base_rc:
        print("   ❌ 反例②：指针节形态不该变红（基线 rc=%d ⇒ 注入后 rc=%d）" % (_base_rc, _rc))
        sys.exit(1)
    print("   ✅ 反例②：指针节形态（%s）⇒ 结构放行（rc 不变、不点名）" % _PT)

    # ── ⓺-4 判据 35ys：两个两义号只登记其一 ⇒ 另一个**仍须红** ──
    _REG = "36zw"
    _UNREG = "36zq"
    # 2026-10-31 主人裁定 35zi 让号 ⇒ 真实登记表已清空为 TWO_WAY_PENDING: dict = {}，
    # 锚改用「登记表开头」而非 `"35zi": {`：向空表注入沙箱登记条即可。
    _patch = ("TWO_WAY_PENDING: dict = {",
              "TWO_WAY_PENDING: dict = {\n    \"%s\": {\"since\": \"2026-10-31\", "
              "\"why\": \"沙箱注入：模拟主人已裁定登记\"}," % _REG)
    _rc, _out = _sandbox_gate(
        mem_extra=("- %s｜运费险只覆盖退货退款，不覆盖仅退款 ⇒ 判重脚本须区分 refund_type 字段\n"
                   "- %s｜探针打开含 input: 的屏必 TIMEOUT ⇒ 自写探针脚本别用 input 阻塞\n"
                   % (_REG, _UNREG)),
        det_extra=("\n### %s｜⛔ 判断「运镜幅度」不能用帧差（MAD），要用「边缘位移/秒」\n\n沙箱注入正文一。\n"
                   "\n### %s｜⛔ 文件名编号≠叙事顺序：按创作顺序命名而非按批次\n\n沙箱注入正文二。\n"
                   % (_REG, _UNREG)),
        gate_patch=_patch, args=("--list",))
    _line_r = next((l for l in _out.split("\n") if l.strip().startswith(_REG)), "")
    _line_u = next((l for l in _out.split("\n") if l.strip().startswith(_UNREG)), "")
    _bad = []
    if _rc != 1:
        _bad.append("35ys：已登记的 %s 不该拦回归，但未登记的 %s 必须仍红 ⇒ rc 应为 1（实得 %d）"
                    % (_REG, _UNREG, _rc))
    if "已登记待裁定" not in _line_r:
        _bad.append("35ys：`--list` 里 %s 那行未见「已登记待裁定」旗标（登记项状态没打出来）" % _REG)
    if "跨文件一号两义（未登记）" not in _line_u:
        _bad.append("35ys：`--list` 里 %s 那行未见「未登记」旗标（豁免把真红吞了？）" % _UNREG)
    if not _line_r or not _line_u:
        _bad.append("35ys：`--list` 未同时点名 %s 与 %s" % (_REG, _UNREG))
    if _bad:
        for _m in _bad:
            print("   ❌ " + _m)
        sys.exit(1)
    print("   ✅ 35ys：登记 %s ＋ 未登记 %s ⇒ 只有已登记的放行，另一个仍红（rc=1）"
          % (_REG, _UNREG))

    print()
    print("✅ 对照全部成立：MEMORY 同号 / DETAIL 第二主节（阳性）＋ DETAIL 补充节（阴性）"
          "＋ 余量三档（判据 35wr）＋ 跨文件一号两义（正例 1／反例 2／35ys 豁免不吞真红 1）")
    sys.exit(0)

