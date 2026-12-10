# -*- coding: utf-8 -*-
"""ctrl_probe_assert_stale.py —— `check_probe_assert_stale.py` 的阳性对照（判据 35u）。

⭐ 为什么必须有：本器 v1 曾**假阳**（拿全库比，把剧情台词里的「谁写的」当成 L5 措辞），
   改成 v2 作用域限定后又可能**假阴**（作用域猜错就永远查不到）。
   ⇒ 两头的错都必须用对照钉死。

对照矩阵（沙箱伪造 game 目录，探针 + 实装都自己造）：
   ① `clean`       探针断言与实装常量一致            ⇒ rc=0（⛔ 不可误伤）
   ② `stale`       实装把措辞改了、探针没跟          ⇒ rc=1（点名该措辞）
   ③ `neg_ok`      反向断言，作用域内确实没有该串    ⇒ rc=0（⛔ 不可误伤）
   ④ `neg_stale`   反向断言，但作用域内仍大量出现    ⇒ rc=1
   ⑤ `trap_story`  该串只出现在**剧情台词**里（不在被测作用域）⇒ rc=0 ★v1 假阳现场
   ⑥ `noscope`     断言对象不是函数赋值 ⇒ 作用域未知，跳过 ⇒ rc=0

⛔ 只读：沙箱写在临时目录，跑完即弃。
🔴 退出码：0＝全部对照符合预期；1＝有对照不符；2＝无法运行。
"""
import io
import os
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHECKER = os.path.join(REPO, "tools", "check_probe_assert_stale.py")

# 被测实装：函数 → 常量
IMPL = '''# -*- coding: utf-8 -*-
init python:
    SI_BAN_L5_MOTIVE = (
        "%(MOTIVE)s",
        "他不解释自己。",
    )

    def si_answer(player_text):
        if player_text:
            return SI_BAN_L5_MOTIVE[0]
        return ""
'''

# 干扰文件：剧情台词里含「谁写的」（v1 假阳现场）
STORY = '''# -*- coding: utf-8 -*-
label demo:
    kazuki "（那委托木更津的那封，又是谁写的？）"
    "名单是谁写的？"
'''

PROBE = '''# -*- coding: utf-8 -*-
init python:
    def _demo_probe_run():
        _lines = []
        def _chk(cond, msg):
            _lines.append(("PASS " if cond else "FAIL ") + msg)
        %(ASSERTS)s
        return _lines

label _demo_probe_entry:
    python:
        _demo_probe_run()
    $ quit(0)
'''


def make_impl(motive):
    return IMPL % {"MOTIVE": motive}


def make_probe(asserts):
    return PROBE % {"ASSERTS": asserts}


def run(game_dir):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, CHECKER, "--game", game_dir],
                       capture_output=True, timeout=180, env=env)
    out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    return p.returncode, out


def build(tmp, motive, asserts, story=True):
    os.makedirs(tmp, exist_ok=True)
    io.open(os.path.join(tmp, "data_demo.rpy"), "w", encoding="utf-8", newline="").write(make_impl(motive))
    io.open(os.path.join(tmp, "_demo_probe.rpy"), "w", encoding="utf-8", newline="").write(make_probe(asserts))
    if story:
        io.open(os.path.join(tmp, "story_demo.rpy"), "w", encoding="utf-8", newline="").write(STORY)
    return tmp


A_OK = '        _a5 = si_answer("x")\n        _chk("谁安排的" in _a5, "L5 引向谁安排的")'
A_STALE = '        _a5 = si_answer("x")\n        _chk("谁写的" in _a5, "L5 引向谁写的")'
# 反向断言：作用域内确实没有「谁写的」（但剧情台词里有 2 次 —— 正是 v1 会假阳的点）
A_NEG_OK = '        _a5 = si_answer("x")\n        _chk("谁写的" not in _a5, "L5 不复用谁写的")'
A_NOSCOPE = '        _x = 1\n        _chk("谁安排的" in _x, "对象非函数")'


def main():
    print("=" * 78)
    print("ctrl_probe_assert_stale —— 阳性对照（判据 35u）")
    print("=" * 78)

    if not os.path.exists(CHECKER):
        print("❌ 主器不存在: %s" % CHECKER)
        return 2

    cases = [
        # name, motive, asserts, want_rc, want_txt
        ("clean",      "你问的是谁动的手。可他一直在回答——谁安排的。", A_OK,      0, None),
        ("stale",      "你问的是谁动的手。可他一直在回答——谁安排的。", A_STALE,   1, "谁写的"),
        ("neg_ok",     "你问的是谁动的手。可他一直在回答——谁安排的。", A_NEG_OK,  0, None),
        ("trap_story", "你问的是谁动的手。可他一直在回答——谁安排的。", A_NEG_OK,  0, None),
        # noscope：该沙箱只有 1 条断言且不可追溯 ⇒ 参与校验 0 ⇒ 主器判 rc=2「不可信」
        #   ⭐ 这是**正确行为**（判据 35ny：扫描面为空不许当绿），不是缺陷。
        #   真实仓库参与校验 4 条 ≠ 0，故不会误触发。
        ("noscope",    "你问的是谁动的手。可他一直在回答——谁安排的。", A_NOSCOPE, 2, "不可信"),
    ]

    # neg_stale：作用域内塞满「谁写的」，反向断言 3 次以上 ⇒ 应报
    NEG_STALE_IMPL = "谁写的" * 3

    fails = []
    tmpdir = tempfile.mkdtemp(prefix="ctrl_pas_")
    for name, motive, asserts, want_rc, want_txt in cases:
        d = os.path.join(tmpdir, name)
        build(d, motive, asserts)
        rc, out = run(d)
        ok_rc = (rc == want_rc)
        ok_txt = True if want_txt is None else (want_txt in out)
        print("   %s %-12s rc=%d(期望 %d)  点名「%s」%s"
              % ("✅" if (ok_rc and ok_txt) else "❌", name, rc, want_rc,
                 want_txt or "—", "" if ok_txt else "  ⛔ 未命中"))
        if not (ok_rc and ok_txt):
            fails.append(name)
            for line in out.splitlines():
                if "❌" in line or "OVERALL" in line:
                    print("        ↳ %s" % line.strip()[:96])

    # 追加 neg_stale 一例
    d = os.path.join(tmpdir, "neg_stale")
    build(d, NEG_STALE_IMPL, A_NEG_OK)
    rc, out = run(d)
    ok = (rc == 1 and "谁写的" in out)
    print("   %s %-12s rc=%d(期望 1)  点名「谁写的」%s"
          % ("✅" if ok else "❌", "neg_stale", rc, "" if ok else "  ⛔ 未命中"))
    if not ok:
        fails.append("neg_stale")
        for line in out.splitlines():
            if "❌" in line or "OVERALL" in line:
                print("        ↳ %s" % line.strip()[:96])

    total = len(cases) + 1
    print("\n" + "=" * 78)
    if fails:
        print("OVERALL: FAIL  （%d/%d 对照不符：%s）⇒ 主器可能已失效"
              % (len(fails), total, "、".join(fails)))
        print("=" * 78)
        return 1
    print("OVERALL: PASS  （%d/%d 对照全部符合：过期能报 · 剧情台词不误伤 · 反向断言两头都对）"
          % (total, total))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
