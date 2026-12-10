#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branches_reread.py —— 阳性对照：`tools/check_branches_reread.py`

【被验门禁】`tools/check_branches_reread.py`（数据驱动·五类）：
    ① 每个分支 label 的**全部出口**（jump/call/return/full_restart，⛔ 剥注释）
    ② 独立结局收尾（full_restart ＋ show_ending ＋ record_ending；
       失败结局改走 register_bad_end ＋ bad_end_screen）
    ③ 每个分支点在**定义文件之外**恰好接线 1 次
    ④ 每个分支变量**有下游读取**（35do，代价型豁免）
    ⑤ 分支文案 ⛔ 不与主线旁白重复
    universe 由**文档 §6.2 表**现场派生 ⇒ 门禁真正读取＝该文档 ＋ 整个 `YYZA/game/`。

【沙箱基线（最小输入集）】门禁是**全库交叉核对**（③④⑤ 都要跨文件统计）
    ⇒ 真正的输入面就是全库，⛔ 少镜像一个文件就可能造成假红。故镜像：
    · `docs/02_系统设计/分支点可插性_逐条重审_20261010.md`（universe 源）
    · `YYZA/game/` 下**全部 .rpy**（递归，由本文件 `_all_rpy()` 现场枚举）

【注入（只改沙箱副本）】向分支文件 `d7_branch_cost.rpy` 尾追加一个**无出口 label**：
        `label ctrl_probe_dead:` ＋ `    pass`
    ⇒ 命中 ① 的 FAIL 行：
        `YYZA/game/script/d7_branch_cost.rpy: label `ctrl_probe_dead` **无出口**`
    ⭐ 「无出口」＝剧本会**穿透到下一个 label**（或直接出章）——
       正是本器 ① 要防的静默失控形态（同时⛔ 不污染 ②③④⑤ 的既有判定）。

【为什么沙箱式】驱动器把门禁 ＋ 全库副本镜像到 `_st_ctrl/check_branches_reread/`，
    **只在副本里注入**，跑完（无论成败）整目录删除 ⇒ 真实工程文件零触碰。

退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败。
"""
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import (  # noqa: E402
    PY, _eol_fix, _file_eol, _md5_snapshot, _md5_verify, _preclean, _rd, _rel,
    _wr, run_control, sandbox_base)

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = "check_branches_reread.py"
DOC = "docs/02_系统设计/分支点可插性_逐条重审_20261010.md"
BR = "YYZA/game/script/d7_branch_cost.rpy"


def _all_rpy():
    """门禁真正读的输入面＝全库 .rpy（它 os.walk 整个 YYZA/game）⇒ 现场枚举。"""
    out = []
    base = os.path.join(REPO, "YYZA", "game")
    for root, sub, fs in os.walk(base):
        sub[:] = [x for x in sub if x not in (".git", "__pycache__")]
        for f in fs:
            if f.endswith(".rpy"):
                out.append(os.path.relpath(os.path.join(root, f), REPO)
                           .replace("\\", "/"))
    return sorted(out)


FILES = [DOC] + _all_rpy()

INJECTIONS = [{
    "rel": BR,
    "append": "\nlabel ctrl_probe_dead:\n    pass\n",
}]

EXPECT = ["⛔ 问题 1 条", "label `ctrl_probe_dead` **无出口**"]

# ══════════════════════════════════════════════════════════════════════════════
# 场景 2（2026-10-26 新增）：`--json` **机读契约**
#   契约三条（照抄 `tools/_verify_progress_doc.py` L91-102／L850-865 的模式）：
#     ① stdout **只含一个 JSON 对象**（人工可读行全部收进 `log`）
#     ② 计数与退出码一致：`(problems == 0) == (rc == 0)`；`findings` 每条含 kind/file/detail
#     ③ 不带 `--json` 时**旧行为仍在**（人类可读输出 ＋ 原 rc 语义，⛔ 不被 JSON 污染）
#   ⚠️ 沙箱机制**复用** `ctrl_gate_common`（镜像到 OS 临时目录、只改副本、跑完删除）：
#      ⛔ 不自创机制，也 ⛔ 不写真实工程文件（收尾用 md5 快照证明）。
# ══════════════════════════════════════════════════════════════════════════════
_ENV_UTF8 = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")


def _loads(text):
    """严格 `json.loads`（⛔ 不用 raw_decode 兜底）：不是**整段**合法 JSON 就返回 None。"""
    try:
        return json.loads(text)
    except ValueError:
        return None


def _run_gate(sb, args):
    """沙箱里跑门禁；stdout 与 stderr **分开**取（契约只约束 stdout）。"""
    r = subprocess.run([PY, os.path.join(sb, "tools", GATE)] + list(args or []),
                       cwd=sb, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=_ENV_UTF8)
    return (r.stdout or ""), (r.stderr or ""), r.returncode


def _mirror(sb):
    """镜像「门禁 ＋ 输入面」到沙箱副本（与 run_control 同一套沙箱口径）。"""
    if not _preclean(sb):
        return False
    if not os.path.isdir(os.path.join(sb, "tools")):
        os.makedirs(os.path.join(sb, "tools"))
    shutil.copy2(os.path.join(REPO, "tools", GATE),
                 os.path.join(sb, "tools", GATE))
    for spec in FILES:
        rel = _rel(spec)
        dst = os.path.join(sb, rel)
        d = os.path.dirname(dst)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        shutil.copy2(os.path.join(REPO, rel), dst)
    return True


def _json_contract():
    """场景 2：断言 `--json` 契约成立 ＋ 旧行为不变。rc=0 成立／1 不成立。"""
    sb = os.path.join(sandbox_base(REPO), GATE.replace(".py", "") + "__json")
    print()
    print("=" * 92)
    print("场景 2（--json 机读契约）：%s" % GATE)
    print("=" * 92)
    bad = []
    if not _mirror(sb):
        print("\U0001f534 沙箱无法清理：%s" % sb)
        return 1
    snap = _md5_snapshot([_rel(s) for s in FILES])
    try:
        # ── ① 不带 --json：旧行为仍在（人类可读文本、⛔ 不是 JSON、rc 语义不变）──
        out0, _e0, rc0 = _run_gate(sb, [])
        head0 = "分支点回头精读核对" in out0
        not_json0 = _loads(out0) is None
        rc_old_ok = (("⛔ 问题" in out0) == (rc0 == 1))
        print("  ① 旧行为（不带 --json）：rc=%d ｜ 人类标题%s ｜ stdout 非 JSON %s ｜"
              " rc↔「⛔ 问题」一致 %s"
              % (rc0, "\u2705" if head0 else "\U0001f534缺",
                 "\u2705" if not_json0 else "\U0001f534否",
                 "\u2705" if rc_old_ok else "\U0001f534否"))
        if not head0:
            bad.append("①旧行为丢人类标题")
        if not not_json0:
            bad.append("①旧行为输出被 JSON 污染")
        if not rc_old_ok:
            bad.append("①旧行为 rc 语义变了")

        # ── ② 带 --json（干净沙箱）：单对象 ＋ 键齐 ＋ log 与①同文 ＋ 计数↔rc ──
        out1, _e1, rc1 = _run_gate(sb, ["--json"])
        d1 = _loads(out1)
        if not isinstance(d1, dict):
            bad.append("②--json 的 stdout 不是单个 JSON 对象")
            d1 = {}
        need = ("checker", "problems", "exempts", "findings", "log")
        miss = [k for k in need if k not in d1]
        if miss:
            bad.append("②缺键 %s" % miss)
        if d1.get("checker") != GATE:
            bad.append("②checker 不是 %s" % GATE)
        same = (str(d1.get("log", "")).strip() == out0.strip())
        ok_cnt = ((d1.get("problems", -1) == 0) == (rc1 == 0))
        ok_find = (len(d1.get("findings") or []) == d1.get("problems", -1))
        print("  ② --json 基线：rc=%d ｜ 键%s ｜ log 与①同文%s ｜ problems=%s"
              "（↔rc %s）｜ findings=%d"
              % (rc1, "\u2705齐" if not miss else "\U0001f534%s" % miss,
                 "\u2705" if same else "\U0001f534否", d1.get("problems"),
                 "\u2705" if ok_cnt else "\U0001f534否",
                 len(d1.get("findings") or [])))
        if not same:
            bad.append("②log 与不带 --json 的输出不一致")
        if not ok_cnt:
            bad.append("②(problems==0)==(rc==0) 不成立")
        if not ok_find:
            bad.append("②findings 条数与 problems 不一致")

        # ── ③ 注入一个问题后：`--json` 里必须**结构化出现**（证明 findings 真会填）──
        p = os.path.join(sb, _rel(BR))
        cur = _rd(p)
        eol = _file_eol(cur)
        if not cur.endswith(eol):
            cur += eol
        _wr(p, cur + _eol_fix("\nlabel ctrl_probe_dead:\n    pass\n", eol))
        out2, _e2, rc2 = _run_gate(sb, ["--json"])
        d2 = _loads(out2)
        if not isinstance(d2, dict):
            bad.append("③注入后 stdout 不是单个 JSON 对象")
            d2 = {"problems": -99, "findings": []}
        fs = d2.get("findings") or []
        hit = [f for f in fs if f.get("kind") == "no_exit"
               and "ctrl_probe_dead" in str(f.get("detail") or "")]
        schema = all(isinstance(f, dict) and {"kind", "file", "detail"} <= set(f)
                     for f in fs)
        d_cnt = d2.get("problems", -99) - d1.get("problems", 0)
        ok2 = ((d2.get("problems", -1) == 0) == (rc2 == 0))
        print("  ③ --json 注入后：rc=%d ｜ problems=%s（Δ=%+d）｜ findings=%d ｜"
              " 命中 no_exit/ctrl_probe_dead %s ｜ 字段齐 %s ｜ 计数↔rc %s"
              % (rc2, d2.get("problems"), d_cnt, len(fs),
                 "\u2705" if hit else "\U0001f534否",
                 "\u2705" if schema else "\U0001f534否",
                 "\u2705" if ok2 else "\U0001f534否"))
        if d_cnt != 1:
            bad.append("③注入后 problems 未 +1（Δ=%+d）" % d_cnt)
        if not hit:
            bad.append("③findings 里没有 no_exit/ctrl_probe_dead")
        if not schema:
            bad.append("③findings 字段不齐（kind/file/detail）")
        if not ok2:
            bad.append("③注入后 计数↔rc 不一致")
        if len(fs) != d2.get("problems", -1):
            bad.append("③findings 条数与 problems 不一致")
    finally:
        shutil.rmtree(sb, ignore_errors=True)

    if _md5_verify(snap, GATE + " --json"):
        bad.append("真实工程文件被改动")
    if bad:
        print("\U0001f534 场景 2 不成立：%s" % "；".join(bad))
        return 1
    print("\u2705 场景 2 成立：--json 单对象／键齐／计数↔rc／旧行为不变／findings 结构化")
    return 0


if __name__ == "__main__":
    _rc_old = run_control(
        gate=GATE,
        files=FILES,
        injections=INJECTIONS,
        expect=EXPECT,
        note="分支点出口齐全性：注入一个无出口 label",
    )
    _rc_json = _json_contract()
    sys.exit(0 if (_rc_old == 0 and _rc_json == 0) else 1)
