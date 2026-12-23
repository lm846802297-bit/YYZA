# -*- coding: utf-8 -*-
"""ctrl_redlines_r257.py —— `tools/check_redlines_r257.py` 的阳性对照（2026-10-26 新建）

判据 29ey·补2（普查 §三·12／13 落地）：堵 `check_r7()` 的**假绿通道**——
旧代码拿 `id` 当话题关键词扫剧本（`if core and core in ln`）⇒ **id 一空该条整条跳过**；
全部跳过时照旧打印「✅ 零命中」并 rc=0。另 `question` 是**玩家面正本**，
旧代码 `zip` 进来后只打印 id，`q` 一次没用过。

本对照 6 枪（每枪都只打自己那条判据，35ek 注入互遮蔽）：

  ① **核心枪**：把第 1 条 `"id"` 置空 ⇒ `FAIL id 非空` ＋ rc 0→1
     （＝假绿通道的直接复现：旧器对同一注入会「零命中 ＋ rc=0」）
  ② 把第 3 条 `id` 改成与第 1 条相同 ⇒ `FAIL id 互异`（重名 ⇒ 两条互遮蔽）
  ③ 把第 1 条 `"question"` 置空 ⇒ `FAIL question 非空`（玩家面上屏文案缺失）
  ④ 把第 4 条问句末尾的「？」删掉 ⇒ `FAIL question 含「？」`（形态异常）
  ⑤ 把整个 `U_PERMANENT_MYSTERIES` 清成 `[]` ⇒ `FAIL 扫描面异常：… 解析到 0 条`
     （零候选 ≠ 通过：dead += 1 ⇒ rc>0，⛔ 不许静默通过）
  ⑥（QA216）追加全角括号键的 open proof（缺开放标记）⇒ R5 必须抓到；
     旧 ASCII 窄正则会静默漏掉该块而假绿。

🔴 锚点全部**运行时从真实文件取值**（id／question 是中文短语，⛔ 不硬编码），
   并在注入前自断言「锚点恰好 1 次」——文件被并行会话改名时立刻显式失败，⛔ 不静默空转。

判据：**差分式**（base_rc=None ＋ mut_rc_delta=+1 ＋ base_allow_fail=True）——
   并行会话可能给剧本正文新增 R7 候选（基线 rc 由 0 变 1），绝对 rc 会假红。
   负侧同证（35jg）：`base_expect` 断言基线四条判据**全部 PASS**（FAIL=0），
   即「新判据不会误伤现有语料」。

用法：python tools/ctrl_redlines_r257.py
退出码：0 ＝ 六组对照全部成立。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # 判据 35hk：spawn 子进程须显式 UTF-8
from ctrl_gate_common import run_control, needle  # noqa: E402

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = "check_redlines_r257.py"
R7_REL = "YYZA/game/data/permanent_mysteries.rpy"

BASE_EXPECT = ["PASS id 非空", "PASS id 互异", "PASS question 非空", "PASS question 含「？」"]


def build():
    """从真实数据表取锚点（＋「清空列表」注入串）。自断言失败给 None。"""
    path = os.path.join(ROOT, R7_REL)
    if not os.path.exists(path):
        print("🔴 数据源不存在：%s" % R7_REL)
        return None
    text = open(path, encoding="utf-8", newline="").read()
    ids = re.findall(r'"id":\s*"([^"]*)"', text)
    qs = re.findall(r'"question":\s*"([^"]*)"', text)
    if len(ids) < 4 or len(qs) < 4:
        print("🔴 数据源条目不足（id=%d ／ question=%d，本对照需 ≥4）" % (len(ids), len(qs)))
        return None
    a_id1 = '"id": "%s",' % ids[0]
    a_id3 = '"id": "%s",' % ids[2]
    a_q1 = '"question": "%s",' % qs[0]
    a_q4 = '"question": "%s",' % qs[3]
    # 「清空整表」注入：从 define 行到文件尾
    lines = text.split("\n")
    i0 = None
    for i, ln in enumerate(lines):
        if "U_PERMANENT_MYSTERIES" in ln and "[" in ln:
            i0 = i
            break
    if i0 is None:
        print("🔴 找不到 `U_PERMANENT_MYSTERIES = [` 行")
        return None
    body_old = "\n".join(lines[i0:])
    anchors = [("id[0]", a_id1, 1), ("id[2]", a_id3, 1),
               ("question[0]", a_q1, 1), ("question[3]", a_q4, 1),
               ("列表体", body_old, 1)]
    ok = True
    for name, s, want in anchors:
        n = text.count(s)
        print("  锚点自断言 %-12s 命中 %d 次（须 %d）%s"
              % (name, n, want, "OK" if n == want else "🔴"))
        ok = ok and n == want
    if not ok:
        return None
    return {
        "id1": a_id1, "id3": a_id3, "q1": a_q1, "q4": a_q4,
        "q4_nowm": a_q4.replace("？", ""), "list_old": body_old,
    }


def main():
    a = build()
    if a is None:
        return 1

    # ① 核心枪：id 置空 ⇒ 旧器「整条跳过 → 零命中 → rc=0」的假绿通道，新判据必须打红
    rc1 = run_control(
        GATE,
        files=[R7_REL],
        injections=[{"rel": R7_REL, "old": a["id1"], "new": '"id": "",', "count": 1}],
        expect=["FAIL id 非空：1 条 id 为空", needle("redlines_r257.neg")],
        base_rc=None, mut_rc_delta=1, base_allow_fail=True, base_expect=BASE_EXPECT,
        args=["r7"],
        note="核心枪：第 1 条 id 置空 ⇒ 剧本扫描整条跳过（旧器零命中 rc=0）⇒ 新判据须红",
    )

    # ② id 重名 ⇒ 两条用同一话题关键词扫剧本，命中互相遮蔽（35ek 同类）
    rc2 = run_control(
        GATE,
        files=[R7_REL],
        injections=[{"rel": R7_REL, "old": a["id3"], "new": a["id1"], "count": 1}],
        expect=["FAIL id 互异：重名", needle("redlines_r257.neg")],
        base_rc=None, mut_rc_delta=1, base_allow_fail=True, base_expect=BASE_EXPECT,
        args=["r7"],
        note="第 3 条 id 改成与第 1 条同名 ⇒ 「id 互异」须红",
    )

    # ③ question 置空（玩家面正本缺失）——⚠️ 空已由本条抓，不再重复计入「含？」判据
    rc3 = run_control(
        GATE,
        files=[R7_REL],
        injections=[{"rel": R7_REL, "old": a["q1"], "new": '"question": "",', "count": 1}],
        expect=["FAIL question 非空：1 条 question 为空", needle("redlines_r257.neg")],
        base_rc=None, mut_rc_delta=1, base_allow_fail=True, base_expect=BASE_EXPECT,
        args=["r7"],
        note="第 1 条 question 置空 ⇒ 「question 非空」须红（且只红一条）",
    )

    # ④ 问句末尾「？」被删 ⇒ 形态判据须红
    rc4 = run_control(
        GATE,
        files=[R7_REL],
        injections=[{"rel": R7_REL, "old": a["q4"], "new": a["q4_nowm"], "count": 1}],
        expect=["FAIL question 含「？」：1 条问句未含「？」", needle("redlines_r257.neg")],
        base_rc=None, mut_rc_delta=1, base_allow_fail=True, base_expect=BASE_EXPECT,
        args=["r7"],
        note="第 4 条问句删掉「？」⇒ 「question 含「？」」须红",
    )

    # ⑤ 零候选：整表清成 [] ⇒ 扫描面异常（dead += 1）⇒ rc>0，⛔ 不许静默通过
    rc5 = run_control(
        GATE,
        files=[R7_REL],
        injections=[{"rel": R7_REL, "old": a["list_old"],
                     "new": "define U_PERMANENT_MYSTERIES = []", "count": 1}],
        expect=["FAIL 扫描面异常", "解析到 0 条"],
        base_rc=None, mut_rc_delta=1, base_allow_fail=True, base_expect=BASE_EXPECT,
        args=["r7"],
        note="整表清空 ⇒ 扫描面 0 条 ⇒ dead += 1 ⇒ rc>0（零候选 ≠ 通过）",
    )
    # ⑥ QA216：全角 proof 键必须被解析，不能静默漏掉 open 条目
    rc6 = run_control(
        GATE,
        files=["YYZA/game/data/solution_proofs.rpy"],
        injections=[{
            "rel": "YYZA/game/data/solution_proofs.rpy",
            "append": (
                '\n    "测试（全角）": dict(\n'
                '        title="全角键测试",\n'
                '        kind="open",\n'
                '        conclusion="此条目为一个临时测试占位。",\n'
                '    ),\n'
            ),
        }],
        expect=["测试（全角）", "缺开放标记", "三条红线：共 1 处待处理"],
        base_rc=None, mut_rc_delta=1, base_allow_fail=True,
        base_expect=["7 条均合规（含正式开放码／无判定词）"],
        args=["r5"],
        note="QA216：追加全角括号键 open proof（缺开放标记）⇒ R5 必须点名，旧正则曾静默漏块",
    )
    return rc1 or rc2 or rc3 or rc4 or rc5 or rc6


if __name__ == "__main__":
    sys.exit(main())
