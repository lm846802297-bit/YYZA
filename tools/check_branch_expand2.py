# -*- coding: utf-8 -*-
"""
check_branch_expand2.py —— 独立分支结局「扩分第二批」8 落点检查器。

背景：扩分第二批（主人裁定「全量实装」）给 8 个原先零独立结局的轻分支各补一条独立结局：
      D1/D1b/D2/D3上午/D3僵局/D3只剩两人/D5麦卡托/N3差事（设计稿 §二）。
      全部走 register_bad_end(id) + bad_end_screen + renpy.full_restart()（截断式·不占 E 槽位·判据 35dw）。

判据（逐落点）：
  ① 入口可达：原选项 → jump 独立结局 label（BFS）。
  ② 记账：register_bad_end("<id>")，⛔ 不写主线键（record_ending/record_ending_reached/
     register_rejoin_trace/e_bad_ends）。
  ③ 收束屏：renpy.call_screen("bad_end_screen", bad_id="<id>")；文案在 ENDING_BAD_LINE。
  ④ 宪法：收束文案无出戏词/无计数（C4/C3）；单向门 block_rollback（回退边界）。
  ⑤ 收尾：renpy.full_restart() + return；retry 回原选择点。

阳性对照：ctrl_branch_expand2.py 注入违规验证本器真能抓到。
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
P_END = os.path.join(G, "script", "endings.rpy")

# (剧本相对路径, 独立结局 id, 原选择点 label, 结局 label)
POINTS = [
    ("d1_branch_arrive.rpy", "d1_arrive_threshold", "d1_arrive_cars", "d1_arrive_ending_threshold"),
    ("d1b_branch_salon.rpy", "d1b_salon_outside", "d1b_salon_wait", "d1b_salon_ending_outside"),
    ("d2_branch_morning.rpy", "d2_morning_empty", "d2_morning_wait", "d2_morning_ending_empty"),
    ("d3_branch_morning.rpy", "d3_morning_door", "d3_branch_down_door", "d3_morning_ending_door"),
    ("d3_branch_deadlock.rpy", "d3_deadlock_stuck", "d3_deadlock_corridor", "d3_deadlock_ending_stuck"),
    ("d3_branch_mitsue.rpy", "d3_mitsue_silence", "d3_mitsue_silent", "d3_mitsue_ending_silence"),
    ("d5_branch_makkato.rpy", "d5_makkato_hall", "d5_branch_tail_back", "d5_makkato_ending_hall"),
    ("n3_branch_errand.rpy", "n3_errand_stay", "n3_errand_look", "n3_errand_ending_stay"),
]

PASS = FAIL = 0
FAILS = []


def ck(name, ok, info=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("  PASS %s" % name)
    else:
        FAIL += 1
        FAILS.append(name)
        print("  FAIL %s | %s" % (name, info))


def _strip_comments(s):
    return "\n".join(l for l in s.split("\n") if not l.lstrip().startswith("#"))


def _read(p):
    with io.open(p, "r", encoding="utf-8", errors="replace") as f:
        return f.read().lstrip("\ufeff")


def _seg(s, label):
    m = re.search(r"^label %s:" % re.escape(label), s, re.M)
    if not m:
        return ""
    tail = s[m.start():]
    nxt = re.search(r"^label \w+:", tail[len("label %s:" % label):], re.M)
    return tail[: len("label %s:" % label) + nxt.start()] if nxt else tail


def _bfs(start, adj):
    seen, st = set(), [start]
    while st:
        n = st.pop()
        if n in seen:
            continue
        seen.add(n)
        st.extend(x for x in adj.get(n, []) if x not in seen)
    return seen


def main():
    end_s = _read(P_END)
    m = re.search(r"ENDING_BAD_LINE = \{(.*?)\n\}", end_s, re.S)
    keys = set(re.findall(r'"([a-z0-9_]+)":', m.group(1))) if m else set()

    for rel, eid, sel_lab, end_lab in POINTS:
        path = os.path.join(G, "script", rel)
        s = _read(path)
        code = _strip_comments(s)
        head = eid.split("_")[0] + "_" + "_".join(eid.split("_")[1:2])
        sel_seg = _seg(s, sel_lab)
        sel_code = _strip_comments(sel_seg)
        end_seg = _seg(s, end_lab)
        end_code = _strip_comments(end_seg)
        tag = eid

        ck("①%s 结局 label 在场" % tag, bool(end_seg.strip()))
        # ① 入口：原选择点 → jump 结局 label（可达）
        ck("①%s 选择点 → jump 结局" % tag, ('jump %s' % end_lab) in sel_code)
        adj = {sel_lab: re.findall(r"jump (\w+)", sel_code)}
        ck("①%s 可达（BFS）" % tag, end_lab in _bfs(sel_lab, adj))

        # ② 记账
        ck("②%s 走 register_bad_end" % tag, ('register_bad_end("%s")' % eid) in end_code)
        for bad in ("record_ending(", "record_ending_reached", "register_rejoin_trace", "e_bad_ends"):
            ck("②%s ⛔ 不写 %s" % (tag, bad), bad not in end_code)

        # ③ 收束屏 + 文案
        ck("③%s 走 bad_end_screen" % tag, 'bad_end_screen' in end_code and ('bad_id="%s"' % eid) in end_code)
        ck("③%s 文案在 ENDING_BAD_LINE" % tag, eid in keys, "keys=%s" % sorted(keys))

        # ④ 宪法 + 单向门
        ck("④%s 单向门 block_rollback" % tag, "renpy.block_rollback()" in end_code)
        lm = re.search(r'"%s":\s*_p\("""(.*?)"""' % re.escape(eid), end_s, re.S)
        txt = lm.group(1) if lm else ""
        bad_w = re.findall(r"(结局|路线|选项|层|未解锁|解锁|存档|回档|周目|flag|计数|[Ee]\d|共\s*\d)", txt)
        ck("④%s 文案非空" % tag, bool(txt))
        ck("④%s 文案守宪法（无出戏词/无计数）" % tag, not bad_w, str(bad_w[:4]))

        # ⑤ 收尾
        ck("⑤%s full_restart 当场收束" % tag, "renpy.full_restart()" in end_code)
        ck("⑤%s label 有 return" % tag, bool(re.search(r"^\s*return\s*$", end_seg, re.M)))
        ck("⑤%s retry 回原选择点" % tag, ('jump %s' % sel_lab) in end_code)

    print("\n汇总: PASS=%d FAIL=%d" % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
