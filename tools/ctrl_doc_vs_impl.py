#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_doc_vs_impl.py —— 阳性对照：`tools/check_doc_vs_impl.py`

【被验门禁】`tools/check_doc_vs_impl.py`（防「文档 vs 实现」漂移）四核：
    ① 文档 §6.1 列的**分支文件**须都存在
    ② 文档声称的 label／menu／full_restart 数须等于实装（剥注释后统计）
    ③ 文档 §6.2 的**调用点**（主文件 ＋ L 行号）须对得上（±30 行容差）
    ④ 🔴 17 个分支点须**从 `start` 完整寻路可达**（全库 BFS）
    每条打印 `PASS/FAIL <标题>`，汇总 `汇总: PASS=n FAIL=m`；rc=1 ＝ 有 FAIL。

【沙箱基线（最小输入集）】③④ 是全库交叉核对（行号 ±30、BFS 从 start 寻路）
    ⇒ 真正的输入面就是全库，⛔ 少镜像一个文件就会让 BFS 断链、造出假红。故镜像：
    · `docs/02_系统设计/分支点可插性_逐条重审_20261010.md`（文档声称源）
    · `YYZA/game/` 下**全部 .rpy**（递归，由本文件 `_all_rpy()` 现场枚举）

【注入（只改沙箱副本）】向该文档尾追加一行**虚构的 §6.2 调用点**：
        `| `d5_probe_dead` | `d5_makkato.rpy` | L10 |`
    ⇒ 一个注入同时命中两条判据（门禁打印）：
        ③ `FAIL ③调用点行号（N 行） | [('d5_probe_dead', 'd5_makkato.rpy', '文档 L10 vs 实际 []')]`
        ④ `FAIL ④分支点从 `start` 完整寻路可达（N 个） | 不可达: ['d5_probe_dead']`
    ⭐ 这是本器最贵的一条（④）：⭐「有入口」≠「可达」——
       文档声明了一个**全库 BFS 从 start 走不到**的分支点。

【为什么沙箱式】驱动器把门禁 ＋ 文档 ＋ 全库副本镜像到 `_st_ctrl/check_doc_vs_impl/`，
    **只在副本里注入**，跑完整目录删除 ⇒ 真实文档与剧本零触碰。

退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败。
"""
import json
import os
import re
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
GATE = "check_doc_vs_impl.py"
DOC = "docs/02_系统设计/分支点可插性_逐条重审_20261010.md"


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
    "rel": DOC,
    # 🔴 35ur（2026-10-25）：行必须是 §6.2 **现行四列**格式。旧三列 `| L10 |` 在新正则下
    #   不匹配 ⇒ ③ 不再命中（本对照曾因此「注入无效但自以为在验」）。
    "append": "\n| `d5_probe_dead` | `d5_makkato.rpy` | — | `ch2_d5_arrive` |\n",
}]

# 🔴 35ur：EXPECT 必须与门禁**现行**检查名一致——曾写旧名 `FAIL ③调用点行号`，
#   而门禁已改名 `③调用点（N 行 · label 锚定）` ⇒ 期望串永不命中 ⇒ ctrl 恒 rc=1。
EXPECT = ["无 call/jump 接入", "FAIL ④分支点从 `start` 完整寻路可达",
          "文档声明与实装**有漂移**"]

# ══════════════════════════════════════════════════════════════════════════════
# 场景 2（2026-10-26 新增）：`--json` **机读契约**
#   契约三条（照抄 `tools/_verify_progress_doc.py` L91-102／L850-865 的模式）：
#     ① stdout **只含一个 JSON 对象**（人工可读行全部收进 `log`）
#     ② `pass`／`fail` ＝ PASS/FAIL 条数，且 `rc == (0 if fail == 0 else 1)`；
#        `findings` 每条含 kind/id/file/doc_line/real_line/note（取不到给 null）
#     ③ 不带 `--json` 时**旧行为仍在**（人类可读输出 ＋ 原 rc 语义，⛔ 不被 JSON 污染）
#   ⚠️ 沙箱机制**复用** `ctrl_gate_common`（镜像到 OS 临时目录、只改副本、跑完删除）：
#      ⛔ 不自创机制，也 ⛔ 不写真实文档／剧本（收尾用 md5 快照证明）。
# ══════════════════════════════════════════════════════════════════════════════
_ENV_UTF8 = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
_SUM = re.compile(r"汇总: PASS=(\d+) FAIL=(\d+)")
_KEYS = ("kind", "id", "file", "doc_line", "real_line", "note")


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


def _maxes(out):
    """从人类可读输出里取 `汇总: PASS=n FAIL=m` ⇒ (n, m)；取不到给 None。"""
    m = _SUM.search(out)
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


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
        # ── ① 不带 --json：旧行为仍在（人类可读文本、⛔ 不是 JSON、rc↔FAIL 数）──
        out0, _e0, rc0 = _run_gate(sb, [])
        head0 = "文档 vs 实装核对" in out0
        not_json0 = _loads(out0) is None
        p0, f0 = _maxes(out0)
        rc_old_ok = (p0 is not None and rc0 == (0 if f0 == 0 else 1))
        print("  ① 旧行为（不带 --json）：rc=%d ｜ 人类标题%s ｜ stdout 非 JSON %s ｜"
              " 汇总 PASS=%s FAIL=%s（rc 一致 %s）"
              % (rc0, "\u2705" if head0 else "\U0001f534缺",
                 "\u2705" if not_json0 else "\U0001f534否", p0, f0,
                 "\u2705" if rc_old_ok else "\U0001f534否"))
        if not head0:
            bad.append("①旧行为丢人类标题")
        if not not_json0:
            bad.append("①旧行为输出被 JSON 污染")
        if not rc_old_ok:
            bad.append("①旧行为 rc↔汇总 不一致")

        # ── ② 带 --json（干净沙箱）：单对象 ＋ 键齐 ＋ log 与①同文 ＋ 计数↔rc ──
        out1, _e1, rc1 = _run_gate(sb, ["--json"])
        d1 = _loads(out1)
        if not isinstance(d1, dict):
            bad.append("②--json 的 stdout 不是单个 JSON 对象")
            d1 = {}
        need = ("checker", "pass", "fail", "findings", "log")
        miss = [k for k in need if k not in d1]
        if miss:
            bad.append("②缺键 %s" % miss)
        if d1.get("checker") != GATE:
            bad.append("②checker 不是 %s" % GATE)
        same = (str(d1.get("log", "")).strip() == out0.strip())
        lp, lf = _maxes(str(d1.get("log", "")))
        ok_cnt = (lp == d1.get("pass") and lf == d1.get("fail")
                  and rc1 == (0 if d1.get("fail") == 0 else 1))
        ok_find = (len(d1.get("findings") or []) == d1.get("fail", -1))
        schema = all(isinstance(f, dict) and set(_KEYS) == set(f)
                     for f in (d1.get("findings") or []))
        print("  ② --json 基线：rc=%d ｜ 键%s ｜ log 与①同文%s ｜ pass=%s fail=%s"
              "（log 内 PASS=%s FAIL=%s）｜ findings=%d ｜ 字段齐 %s"
              % (rc1, "\u2705齐" if not miss else "\U0001f534%s" % miss,
                 "\u2705" if same else "\U0001f534否", d1.get("pass"),
                 d1.get("fail"), lp, lf, len(d1.get("findings") or []),
                 "\u2705" if schema else "\U0001f534否"))
        if not same:
            bad.append("②log 与不带 --json 的输出不一致")
        if not ok_cnt:
            bad.append("②pass/fail 与汇总行或 rc 不一致")
        if not ok_find:
            bad.append("②findings 条数与 fail 不一致")
        if not schema:
            bad.append("②findings 字段不齐（%s）" % (_KEYS,))

        # ── ③ 注入后：`--json` 里必须**结构化出现**（证明 findings 真会填）──
        p = os.path.join(sb, _rel(DOC))
        cur = _rd(p)
        eol = _file_eol(cur)
        _wr(p, cur + _eol_fix(INJECTIONS[0]["append"], eol))
        out2, _e2, rc2 = _run_gate(sb, ["--json"])
        d2 = _loads(out2)
        if not isinstance(d2, dict):
            bad.append("③注入后 stdout 不是单个 JSON 对象")
            d2 = {"pass": -9, "fail": -9, "findings": []}
        fs = d2.get("findings") or []
        hit = [f for f in fs if "d5_probe_dead" in str(f)]
        d_fail = d2.get("fail", -9) - d1.get("fail", 0)
        ok2 = (rc2 == (0 if d2.get("fail") == 0 else 1))
        schema2 = all(isinstance(f, dict) and set(_KEYS) == set(f) for f in fs)
        print("  ③ --json 注入后：rc=%d ｜ pass=%s fail=%s（Δfail=%+d）｜ findings=%d"
              " ｜ 命中 d5_probe_dead %s ｜ 字段齐 %s ｜ 计数↔rc %s"
              % (rc2, d2.get("pass"), d2.get("fail"), d_fail, len(fs),
                 "\u2705" if hit else "\U0001f534否",
                 "\u2705" if schema2 else "\U0001f534否",
                 "\u2705" if ok2 else "\U0001f534否"))
        if d_fail < 1:
            bad.append("③注入后 fail 未增加（Δ=%+d）" % d_fail)
        if not hit:
            bad.append("③findings 里没有 d5_probe_dead")
        if not schema2:
            bad.append("③findings 字段不齐（%s）" % (_KEYS,))
        if not ok2:
            bad.append("③注入后 rc 与 fail 不一致")
        if len(fs) != d2.get("fail", -9):
            bad.append("③findings 条数与 fail 不一致")
    finally:
        shutil.rmtree(sb, ignore_errors=True)

    if _md5_verify(snap, GATE + " --json"):
        bad.append("真实工程文件被改动")
    if bad:
        print("\U0001f534 场景 2 不成立：%s" % "；".join(bad))
        return 1
    print("\u2705 场景 2 成立：--json 单对象／键齐／pass·fail↔rc／旧行为不变／findings 结构化")
    return 0


if __name__ == "__main__":
    _rc_old = run_control(
        gate=GATE,
        files=FILES,
        injections=INJECTIONS,
        expect=EXPECT,
        note="文档 vs 实装：追加一个从 start 不可达的虚构分支点",
    )
    _rc_json = _json_contract()
    sys.exit(0 if (_rc_old == 0 and _rc_json == 0) else 1)
