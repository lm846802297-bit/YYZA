#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_lessons_compliance.py —— 门禁 `tools/check_lessons_compliance.py` 的**沙箱式阳性对照**（判据 35ek／35fg①）

做法：
    驱动器 `tools/ctrl_gate_common.py` 把门禁 ＋ **一个输入**（`tools/check_zero_denominator.py`）
    复制到 `_st_ctrl/check_lessons_compliance/`，只改沙箱副本，跑门禁，断言：
      ⓪ 基线 rc=0（沙箱内 13 项判据全绿）
      ① 把沙箱副本里的 `check_zero_denominator.py` 换成**无 EXEMPT 登记表的等价件**
         ⇒ 第 7 项「35ai 零分母豁免须登记且可审计」应转 ⚠️，且必须打印出
         「无 EXEMPT 登记表」＋ rc=1
    跑完自动删除沙箱（⛔ 全程未触碰真实仓库文件）。

⚠️ 为什么选 `check_zero_denominator.py`：
    门禁 35ai 项的判据＝「该文件里必须同时有 `EXEMPT` ＋ `已登记豁免`」，
    ⛔ 与「文件是否存在」无关（被检查表跳过就恒绿），只能靠**改文件内容**测。
    且它是本门禁 13 项里**唯一**能靠单文件内容注入精确触发的一项
    （其余各项要么依赖 memory／看板／checkers.json 的真实态，要么是目录级扫描）。

⚠️ 门禁输出的是 `⚠️` 而非 `FAIL` 行 ⇒ 驱动器 `_fail_lines()` 恒为 0，
    ⛔ 因此本对照**按退出码 ＋ 文本**判定（门禁自身 `sys.exit(main())` 语义明确）。

🔴 2026-10-17 修结构性缺陷（判据 35lx）：本门禁 rc 是**二值**（0／1，不是计数），
    而 35ca「MEMORY.md 体积」随并行会话**易变** ⇒ 体积超护栏时沙箱基线本就 rc=1，
    旧写法 base_rc=0 会把它判成「基线不干净」⇒ 元门禁 `check_gate_controls.py` ⑤
    「实跑全部对照 rc=0」恒 FAIL（＝**REVIEW 级候选传导成门禁红**）。
    ⛔ 也不能用差分式：二值 rc 下「基线 1 → 注入后 1」⇒ Δ=0 恒判红。
    ⛔ 也不能省掉 rc 判定（mut_rc=None）：条目名在**基线也会打印** ⇒ 空转。
    ✅ 正解＝base_rc=None（接受任意基线 rc）＋base_expect（基线里该项是 ✅）
       ＋expect（注入后同一项变 ⚠️）——**状态标记是分水岭**，敏感性与仓库干净度解耦。

用法：python tools/ctrl_lessons_compliance.py    （退出码 0＝对照成立／1＝抓不到）
"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import ROOT, run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_lessons_compliance.py"

# 被注入对象：门禁 35ai 项检查的正是这个文件（既非门禁自身，也非驱动器的输入镜像）
VICTIM = "tools/check_zero_denominator.py"
# ⚠️ 实测（本对照第一版）：门禁 main() 开头有 `if not os.path.exists(MEM): return 2`
#    ⇒ 若不镜像 MEMORY.md，沙箱基线 rc=2（「❌ MEMORY.md 不存在」）⇒ 基线不干净。
#    ⇒ 必须一并镜像 `.workbuddy/memory/MEMORY.md`（该文件本身也是本门禁的真实输入之一）。
FILES = [VICTIM,
         ".workbuddy/memory/MEMORY.md",
         # 🔴 2026-10-12 m06545 实测补：门禁 35ca／35cc 两项要读**检查器登记表**
         #    （`checkers.json`）——不镜像它时沙箱基线报
         #    「35ca … —— checkers.json 不存在」「35cc … —— checkers.json 不存在」⇒ 基线不干净。
         "tools/checkers.json",
         # 🔴 同批第二次实测补：35ba 项读 `tools/run_checks.py` 里的 `remind_lesson_sink`
         #    ⇒ 不镜像时基线报「35ba 软提醒判据须用 mtime —— remind_lesson_sink 不存在」。
         "tools/run_checks.py"]

# 🔴 2026-10-16 实测补：门禁新增 35lm 项 `check_probe_log_truncation()`，
#    它 **import 本目录的 `check_output_contract`**（35lm 的单一事实源＝其 `scan_oc4()`）。
#    沙箱只镜像了「门禁本体 ＋ 4 个数据输入」，⛔ 不含这个**同目录辅助模块**
#    ⇒ 沙箱基线直接 `ModuleNotFoundError: No module named 'check_output_contract'`
#    ⇒ `check_probe_log_truncation` 返回「OC-4 调用异常」⇒ 35lm 转 ⚠️ ⇒ 基线 rc=1
#    ⇒ 元门禁 `check_gate_controls.py` ⑤「实跑全部对照 rc=0」持续 FAIL。
#    ⇒ 正解：把该辅助模块经 `extra_tools` 一起镜像进沙箱（⛔ 只镜像副本，不碰真工程）。
EXTRA_TOOLS = ["wb_io.py", "check_output_contract.py"]

# 等价件：语法合法、可运行，但**剥掉了免除登记表与本检查器要认的打印串**
# ⚠️ 2026-10-12 m06545 实测：首版 docstring 里写了「无 EXEMPT 登记表」这几个字 ⇒
#    门禁 `if "EXEMPT" not in txt` 反而不成立，走到下一分支报「豁免项未打印」
#    ⇒ 期望串与实现错位。现在 docstring **不含该标识符**，走「无免除登记表」分支。
STUB = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照注入件：零分母检查器（注入后 ⛔ 已剥掉免除登记表）。"""
import sys


def main():
    print("零分母扫描：0 处")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

# 期望串取**条目名**（⛔ 不取明细文案——明细随实现分支变化：判据 35fg②）
# 🔴 2026-10-17（判据 35lx）：必须带**状态标记**（✅/⚠️）——条目名在
#    基线与注入后**都会打印**（通过行同样印条目名）⇒ 只验条目名＝空转。
#    字符串按门禁打印格式组装：`"  %s %-6s %-30s %s"`（cid 补到 6 字跨）。
_TITLE = "%-6s %s" % ("35ai", "零分母豁免须登记且可审计")
BASE_EXPECT = ["✅ " + _TITLE]
EXPECT = ["⚠️ " + _TITLE]


def check_self_check_logic():
    """白盒测本器 self_check 五个关键行为（⛔ 只 import 模块，不 spawn 进程不写文件）。

    🔴 2026-10-19 加（判据 35ny）：本门禁新增射程自检，若逻辑写错（例如把「锚点」
       当「必须全部覆盖清单」⇒ 正常世界也红）则元门禁 ① 会假红。故在此先测逻辑。
    """
    import check_lessons_compliance as mod
    ids = [c[0] for c in mod.CHECKS]
    cases = []
    # ① 正常世界不红
    f, line = mod.self_check(len(mod.CHECKS), ids, True)
    cases.append((f == [] and line is not None, "①正常世界不红"))
    # ② 塌下限必红
    f2, _ = mod.self_check(3, ids, True)
    cases.append((any("塌到 3" in x for x in f2), "②塌下限必红"))
    # ③ 锚点丢 1 个必红且点名类别（35ny 核心：⛔ 必须指名「哪个锚点、哪类」）
    lost = "35oe"
    f3, _ = mod.self_check(len(mod.CHECKS),
                           [c for c in ids if c != lost], True)
    hit3 = any(lost in x for x in f3)
    cases.append((hit3, "③锚点丢必红且点名 35oe"))
    # ④ 传 set（旧喂法）兜底「未分类」不崩
    f4, _ = mod.self_check(len(mod.CHECKS), set(ids), True)
    cases.append((f4 == [], "④传 set 兜底不崩"))
    # ⑤ 沙箱侧跳过
    f5, l5 = mod.self_check(0, set(), False)
    cases.append((f5 == [] and l5 is None, "⑤沙箱侧跳过"))
    print("-- 白盒 self_check 逻辑 --")
    for ok, why in cases:
        print("   %s %s" % ("✅" if ok else "❌", why))
    return all(o for o, _ in cases)


if __name__ == "__main__":
    # 驱动器只提供 append/prepend/old+new/delete 四种注入形态
    # ⇒ 用「整文件内容」当 old（沙箱副本内唯一命中 1 次），new = STUB。
    _ok_wb = check_self_check_logic()
    _old = io.open(os.path.join(ROOT, VICTIM), encoding="utf-8", newline="").read()
    injections = [{"rel": VICTIM, "old": _old, "new": STUB}]
    _rc = run_control(gate=GATE, files=FILES, injections=injections, expect=EXPECT,
                      # 🔴 base_rc=None：本门禁 rc 是二值，且 35ca 体积随并行会话易变
                      #    ⇒ 基线可能本就 rc=1；靠 base_expect 证「该项基线通过」。
                      base_rc=None, mut_rc=1,
                      base_expect=BASE_EXPECT,
                      extra_tools=EXTRA_TOOLS,
                      note="35ai 项（零分母豁免须登记且可审计）")
    sys.exit(1 if not _ok_wb else _rc)
