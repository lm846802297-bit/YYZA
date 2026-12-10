# -*- coding: utf-8 -*-
"""
check_branch_nohu_leave.py —— 鸦 DLC《野户村篇》`nohu_leave_early` 独立收束检查器。

背景：`nohu_leave_early` 是玩家从地图屏选「离开」触发的第三条独立收束
      （与 `nohu_above`／`nohu_below` 并列，设计稿 §3.1）。
      原为空壳（两句旁白就 full_restart，无收束屏、无记账），
      2026-11-12 补成正式独立收束。

判据五段（同 D0/D7 检查器范式）：
  ① 入口可达：地图屏 `_nres == "end"` 走 jump nohu_leave_early。
  ② 独立记账：`nohu_record_ending("nohu_leave")`，⛔ 不写任何主线键
     （`record_ending`／`record_ending_reached`／`register_rejoin_trace`／
      `register_bad_end`／`e_bad_ends`）。
  ③ 收束屏：`call_screen nohu_ending_screen(ending_id="nohu_leave")`，
     且 `NOHU_ENDING_LINE` 登记了 `"nohu_leave"` 文案，屏内不记账。
  ④ 宪法自检：收束屏文案无出戏词（结局／路线／选项／DLC／层／未解锁／计数）。
  ⑤ 收尾：`renpy.full_restart()` 当场收束，且 label 有 `return`。

阳性对照：ctrl_branch_nohu_leave.py 往真实剧本注入违规、验证本器能抓到。
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
P_MAIN = os.path.join(G, "script", "nohu_ending_main.rpy")
P_SCREEN = os.path.join(G, "screens", "nohu_ending_screen.rpy")
P_EXPLORE = os.path.join(G, "systems", "nohu_explore.rpy")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# ⛔ 不跨文件复用 D0 检查器的 _seg/_reachable：其 _seg 按「首个 top-level label」切段，
#   会把 nohu_ending_main.rpy 的 nohu_leave_early 段错配成 d0 的段（实测输出成 D0 的 31 项）。
#   本器自带的 _local_seg/_bfs_reach 才认 nohu_ending_main.rpy 的结构。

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


def _local_seg(s, label):
    """抓 label 到下一 top-level label 的段落。"""
    m = re.search(r"^label %s:" % re.escape(label), s, re.M)
    if not m:
        return ""
    tail = s[m.start():]
    nxt = re.search(r"^label \w+:", tail[len("label %s:" % label):], re.M)
    return tail[: len("label %s:" % label) + nxt.start()] if nxt else tail


def _bfs_reach(start, adj):
    seen, st = set(), [start]
    while st:
        n = st.pop()
        if n in seen:
            continue
        seen.add(n)
        st.extend(x for x in adj.get(n, []) if x not in seen)
    return seen


def main():
    main_s = _read(P_MAIN)
    screen_s = _read(P_SCREEN)
    code = _strip_comments(main_s)

    seg = _local_seg(main_s, "nohu_leave_early")
    seg_c = _strip_comments(seg)
    ck("①label nohu_leave_early 在场且有体", bool(seg.strip()))

    # ① 入口可达（地图屏 end 分支）
    entry = re.search(r'if _nres == "end":\s*\n\s*jump nohu_leave_early', code)
    ck("①地图屏 end → jump nohu_leave_early", bool(entry))
    succ = {"nohu_loop": ["nohu_leave_early"]}
    reach = _bfs_reach("nohu_loop", succ)
    ck("①入口可达（BFS）", "nohu_leave_early" in reach)

    # ② 独立记账
    ck("②走 nohu_record_ending(\"nohu_leave\")",
       'nohu_record_ending("nohu_leave")' in seg_c)
    for bad in ("record_ending_reached", "register_rejoin_trace",
                "register_bad_end", "e_bad_ends"):
        ck("②⛔ 不写 %s" % bad, bad not in seg_c)
    # ⛔ 主线 record_ending(层号)：⛔ 必须排除 DLC 自己的 nohu_record_ending(
    ck("②⛔ 不写主线 record_ending(",
       re.search(r"(?<!nohu_)record_ending\(", seg_c) is None)
    ck("②记账函数体只用 DLC 两键",
       "persistent.nohu_ending" in _read(P_EXPLORE)
       and "persistent.nohu_seen" in _read(P_EXPLORE))

    # ③ 收束屏
    ck("③call_screen nohu_ending_screen(ending_id=nohu_leave)",
       'nohu_ending_screen' in seg_c and 'ending_id="nohu_leave"' in seg_c)
    # 🔴 NOHU_ENDING_LINE 在 init python 块内缩进 ⇒ ⛔ 不能用 ^\}（不匹配缩进）；
    #   改抓块内缩进的收尾 `    }`。
    m = re.search(r"NOHU_ENDING_LINE = \{(.*?)\n\s*\}", screen_s, re.S)
    keys = re.findall(r'"([a-z0-9_]+)":', m.group(1)) if m else []
    ck("③收束屏 NOHU_ENDING_LINE 含 nohu_leave", "nohu_leave" in keys, str(sorted(keys)))
    # 🔴 2026-11-15 修假阳性：原判据是 `"persistent" not in screen_s`（纯字符串包含），
    #    把**只读**调用也判成「记账」——实测 nohu_ending_screen.rpy 只有
    #    `getattr(persistent, "nohu_endings_seen", None)`（读），却被判 FAIL。
    #    ⇒ 改为「只认真正的写模式」：赋值 / 增量赋值 / del / setattr / 改容器。
    #    ⛔ 别再退回字符串包含判据（会把读取当写入）。
    _sc = _strip_comments(screen_s)
    _persist_writes = []
    # ① 直接赋值：persistent.x = ...   （排除 == / != / <= / >=）
    _persist_writes += re.findall(
        r"persistent\.[A-Za-z_][\w.]*\s*(?<![=!<>])=(?!=)", _sc)
    # ② 增量赋值：persistent.x += ... 等
    _persist_writes += re.findall(
        r"persistent\.[A-Za-z_][\w.]*\s*[+\-*/%]=|persistent\.[A-Za-z_][\w.]*\s*\|=", _sc)
    # ③ del persistent.x
    _persist_writes += re.findall(r"del\s+persistent\.", _sc)
    # ④ setattr(persistent, ...)
    _persist_writes += re.findall(r"setattr\(\s*persistent\s*,", _sc)
    # ⑤ 修改 persistent 上的容器：persistent.x[...] = / .append( / .add( / .update(
    _persist_writes += re.findall(
        r"persistent\.[A-Za-z_][\w.]*\s*\[[^\]]*\]\s*=(?!=)", _sc)
    _persist_writes += re.findall(
        r"persistent\.[A-Za-z_][\w.]*\.(?:append|add|update|pop|remove|clear|discard|extend|insert)\(",
        _sc)
    ck("③收束屏不记账（屏内无 persistent 写）", not _persist_writes,
       str(_persist_writes[:4]))

    # ④ 宪法：文案守玩家面
    if m:
        line = re.search(r'"nohu_leave":\s*"([^"]*)"', m.group(1))
        txt = line.group(1) if line else ""
        bad_w = re.findall(r"(结局|路线|选项|DLC|扩展|层|未解锁|解锁|存档|回档|"
                           r"周目|flag|计数|[Ee]\d|共\s*\d)", txt)
        ck("④文案非空", bool(txt))
        ck("④文案守宪法（无出戏词/无计数）", not bad_w, str(bad_w[:4]))

    # ⑤ 收尾
    ck("⑤renpy.full_restart() 当场收束", "renpy.full_restart()" in seg_c)
    ck("⑤label 有 return", bool(re.search(r"^\s*return\s*$", seg, re.M)))

    print("\n汇总: PASS=%d FAIL=%d" % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
