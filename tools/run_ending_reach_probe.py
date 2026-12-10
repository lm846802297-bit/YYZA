# -*- coding: utf-8 -*-
"""run_ending_reach_probe.py —— 「走向独立结局的独立分支」12 结局·真机可达性探针 runner

回答：「这些独立结局真能从主线撞上吗？」——静态门禁只证 label 在盘／接线唯一，
本探针在**活引擎**里证明每个独立结局：
  ① registered = renpy.has_label(label) 为真（label 被编译进 namemap，拼写/声明无误）
  ② jumped     = 真能跳进去、走到收束屏 bad_end_screen
  ③ recorded   = register_bad_end 真把 bad_id 写进 e_bad_ends

⛔ 只在 ProbeSandbox 临时副本里跑（硬链接 → 真实项目零改动）；门控未武装时零副作用。
跑法： python tools/run_ending_reach_probe.py
"""
from __future__ import print_function

import io
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wb_io  # noqa: E402  （write_checked 单点实现）
from probe_scaffold import ProbeSandbox  # noqa: E402

ROOT = os.path.dirname(HERE)
PROBE_RPY = os.path.join(HERE, "_ending_reach_probe.rpy")
RESULT_LOG = os.path.join(HERE, "_ending_reach_probe_result.txt")
GATE_LOG = os.path.join(HERE, "_ending_reach_probe_gate.txt")
ENV_VAR = "YYZA_ENDING_REACH_PROBE"

# (结局 label, 收束屏 bad_id)，与 check_branch_expand2 / _ending_reach_probe.rpy 同源
ENDINGS = [
    ("d0_prologue_ending_back",   "d0_letter_back"),
    ("d1_arrive_ending_threshold","d1_arrive_threshold"),
    ("d1b_salon_ending_outside",  "d1b_salon_outside"),
    ("d2_morning_ending_empty",   "d2_morning_empty"),
    ("d3_morning_ending_door",    "d3_morning_door"),
    ("d3_deadlock_ending_stuck",  "d3_deadlock_stuck"),
    ("d3_mitsue_ending_silence",  "d3_mitsue_silence"),
    ("d5_makkato_ending_hall",    "d5_makkato_hall"),
    ("d7_branch_ending_leave",    "d7_gather_leave"),
    ("d7_night_ending_dawn",      "d7_night_dawn"),
    ("d8_pause_ending_leave",     "d8_pause_leave"),
    ("n3_errand_ending_stay",     "n3_errand_stay"),
]


def install_probe_rpy(sb):
    """把探针 rpy 放进副本 game/（真实项目零改动）。返回副本内路径。"""
    dst = os.path.join(sb.copy, "game", "_ending_reach_probe.rpy")
    raw = io.open(PROBE_RPY, "rb").read()
    io.open(dst, "wb").write(raw)
    pc = os.path.splitext(dst)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("已放入探针 rpy：%s（%d B）" % (dst, len(raw)))
    return dst


def inject_entry_gate(sb):
    """在副本 main.rpy 的 label start: 下注入门控跳转 → _erp_probe_entry。
    env + flag 双通道（⛔ 单通道在 env 被清洗时静默不触发，L41 教训）。"""
    gate = ('    if os.environ.get("%s") == "1" or os.path.exists(r"%s"):\n'
            '        jump _erp_probe_entry\n' % (ENV_VAR, sb.flag))
    return sb.inject_gate(gate, anchor="label start:")


def parse_result_log():
    """解析 _ending_reach_probe_result.txt，返回 {(label): dict}。"""
    if not os.path.exists(RESULT_LOG):
        return {}
    out = {}
    txt = io.open(RESULT_LOG, encoding="utf-8", errors="replace").read()
    cur = None
    for ln in txt.splitlines():
        m = re.match(r"HASLABEL (\S+) = (\w+)", ln)
        if m:
            cur = m.group(1)
            out.setdefault(cur, {})["registered"] = (m.group(2) == "True")
            continue
        m = re.match(r"SCREEN_OK (\S+) bad_id=(\S+)", ln)
        if m:
            out.setdefault(m.group(1), {})["jumped"] = True
            out[m.group(1)]["screen_bad_id"] = m.group(2)
            continue
        m = re.match(r"RECORD (\S+) bad_id=(\S+) in_e_bad_ends=(\w+)", ln)
        if m:
            out.setdefault(m.group(1), {})["recorded"] = (m.group(3) == "True")
            out[m.group(1)]["record_bad_id"] = m.group(2)
            continue
        m = re.match(r"RESULT (\S+) = (\w+)", ln)
        if m:
            out.setdefault(m.group(1), {})["verdict"] = m.group(2)
            continue
        if ln.startswith("MISSING_LABEL") or ln.startswith("SKIP"):
            pass
    return out


def main():
    for p in (RESULT_LOG, GATE_LOG):
        if os.path.exists(p):
            os.remove(p)

    sb = ProbeSandbox("ending_reach5", timeout=420)
    if not os.path.exists(PROBE_RPY):
        print("🔴 找不到探针 rpy：%s" % PROBE_RPY)
        return 2

    sb.link_copy()
    sb.fingerprint()
    install_probe_rpy(sb)
    inject_entry_gate(sb)
    if not sb.lint():
        print("🔴 副本 lint 未通过（探针 rpy 或门控语法错）")
        print(sb.report())
        sb.save_report(sb.report())
        sb.clean()
        return 1

    sb.run(env={ENV_VAR: "1"})

    parsed = parse_result_log()
    lines = ["=== 12 独立结局·真机可达性探针 ==="]
    lines.append("副本: %s" % sb.copy)
    lines.append("真机 rc=%s  %.1fs" % (sb.run_rc, sb.run_seconds or 0))
    lines.append("")
    lines.append("%-30s %-11s %-8s %-9s %s" % ("结局 label", "registered", "jumped", "recorded", "判定"))
    lines.append("-" * 78)
    n_ok = 0
    for lab, bid in ENDINGS:
        d = parsed.get(lab, {})
        reg = d.get("registered", False)
        jmp = d.get("jumped", False)
        rec = d.get("recorded", False)
        ok = reg and jmp and rec
        if ok:
            n_ok += 1
        lines.append("%-30s %-11s %-8s %-9s %s" % (
            lab, "True" if reg else "False", "True" if jmp else "False",
            "True" if rec else "False", "OK ✅" if ok else "❌ 未达"))
    lines.append("-" * 78)
    lines.append("汇总: %d/%d 三判据全达" % (n_ok, len(ENDINGS)))
    tail = io.open(RESULT_LOG, encoding="utf-8", errors="replace").read().splitlines()[-6:] \
        if os.path.exists(RESULT_LOG) else ["（无结果日志）"]
    lines.append("引擎日志末 6 行:")
    for ln in tail:
        lines.append("  " + ln)

    rep = "\n".join(lines)
    print(rep)
    try:
        wb_io.write_checked(os.path.join(HERE, "_ending_reach_probe_report.txt"),
                            rep + "\n", "\n", backup_tag="erp")
    except Exception:
        io.open(os.path.join(HERE, "_ending_reach_probe_report.txt"), "w",
                encoding="utf-8", newline="").write(rep + "\n")
    sb.clean()
    return 0 if n_ok == len(ENDINGS) else 1


if __name__ == "__main__":
    sys.exit(main())
