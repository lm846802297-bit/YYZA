# -*- coding: utf-8 -*-
"""ctrl_probe_mount.py —— `check_probe_mount.py` 的阳性对照（判据 35u）。

⭐ 为什么必须有它：本器抓的是「探针静默失效」——这类缺陷**看不出来**
   （rc=0、无报错、只是永远拿不到结果）。若本器自己恒绿，等于第二层静默失效。

对照矩阵（沙箱伪造 game 目录）：
   ① 干净副本（无 start 挂探针）           ⇒ rc=0，⛔ 不可误伤
   ② start 下挂 1 个探针 jump              ⇒ rc=1，须点名该 label 与「永不执行」
   ③ start 下挂探针 + 该探针也已挂 splash ⇒ rc=1，须点名「双挂点」
   ④ 只有剧情 jump（jump prologue）        ⇒ rc=0，⛔ 剧情跳转不许误报
   ⑤ start 段内**注释掉**的探针 jump       ⇒ rc=0，⛔ 注释剥离必须生效
   ⑥ 无 label splashscreen                 ⇒ rc=2，须报「无处可挂」

⛔ 本器只读：沙箱写在临时目录，跑完即弃；不碰 YYZA/。
🔴 退出码：0＝全部对照符合预期；1＝有对照不符（主器可能失效）；2＝无法运行。
"""
import io
import os
import shutil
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
CHECKER = os.path.join(REPO, "tools", "check_probe_mount.py")

MAIN_CLEAN = """label start:
    # 探针已全部迁到 splashscreen，这里只有剧情跳转
    jump prologue


label prologue:
    "正文开始"
"""

MAIN_BAD = """label start:
    if os.environ.get("YYZA_DEMO_PROBE") == "1":
        jump _demo_probe_entry
    jump prologue


label prologue:
    "正文开始"
"""

MAIN_BAD_COMMENTED = """label start:
    # if os.environ.get("YYZA_DEMO_PROBE") == "1":
    #     jump _demo_probe_entry
    jump prologue


label prologue:
    "正文开始"
"""

SPLASH_OK = """label splashscreen:
    if getattr(renpy.store, "_demo_probe_armed", False):
        jump _demo_probe_entry
    return
"""

SPLASH_WITH_DEMO = """label splashscreen:
    if getattr(renpy.store, "_demo_probe_armed", False):
        jump _demo_probe_entry
    return
"""


SPLASH_EXPR = """label splashscreen:
    if os.environ.get("YYZA_L5_HARDCORE_PROBE") == "1":
        jump expression "_l5_hardcore_probe_entry"
    return
"""


# splashscreen 存在但**不含** _demo_probe_entry ⇒ 用于测「start 独挂＝永不执行」
SPLASH_NO_DEMO = """label splashscreen:
    if getattr(renpy.store, "_other_probe_armed", False):
        jump _other_probe_entry
    return
"""


def run(game_dir, extra=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [sys.executable, CHECKER, "--game", game_dir] + list(extra or [])
    p = subprocess.run(cmd, capture_output=True, timeout=180, env=env)
    out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    return p.returncode, out


def run_sandboxed(root, extra=None):
    """把检查器复制到 `root/tools/` 再跑 —— 使其 REPO 指向 root，
    从而产物 glob 落在 root 内（用于构造「从未产出」场景）。"""
    checker = os.path.join(root, "tools", os.path.basename(CHECKER))
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [sys.executable, checker, "--game", os.path.join(root, "YYZA", "game")] + list(extra or [])
    proc = subprocess.run(cmd, capture_output=True, timeout=180, env=env)
    out = (proc.stdout or b"").decode("utf-8", "replace") + (proc.stderr or b"").decode("utf-8", "replace")
    return proc.returncode, out


def build(tmp, main_text, splash_text):
    os.makedirs(tmp, exist_ok=True)
    io.open(os.path.join(tmp, "main.rpy"), "w", encoding="utf-8", newline="").write(main_text)
    if splash_text is not None:
        io.open(os.path.join(tmp, "_voice_probe.rpy"), "w", encoding="utf-8", newline="").write(splash_text)
    return tmp


def main():
    print("=" * 78)
    print("ctrl_probe_mount —— 阳性对照（判据 35u）")
    print("=" * 78)

    if not os.path.exists(CHECKER):
        print("❌ 主器不存在: %s" % CHECKER)
        return 2

    cases = [
        ("clean",       MAIN_CLEAN,          SPLASH_OK,           0, None),
        ("startmount",  MAIN_BAD,            SPLASH_NO_DEMO,      1, "永不执行"),
        ("dual",        MAIN_BAD,            SPLASH_WITH_DEMO,    1, "双挂点"),
        ("prologue",    MAIN_CLEAN,          SPLASH_OK,           0, None),
        ("commented",   MAIN_BAD_COMMENTED,  SPLASH_OK,           0, None),
        ("nosplash",    MAIN_BAD,            None,                2, "无处可挂"),
        # ---- 产物新鲜度（2026-10-26 加）----
        #   ⭐ 光验挂载位置不够：本轮 12 个探针挂对位置后一次跑通，但此前 11 个从未产出。
        #   以下两案证明「新鲜度只报 WARN（不拦 rc）」与「过期/从未都能被点名」。
        ("stale_warn",  MAIN_CLEAN, SPLASH_OK, 0, "过期", "stale"),
        ("never_warn",  MAIN_CLEAN, SPLASH_OK, 0, "从未产出", "never"),
        # ---- QA249：jump expression "label" 必须也算挂载 ----
        ("expr_mount",  MAIN_CLEAN, SPLASH_EXPR, 0, "OVERALL: PASS", "", "`_l5_hardcore_probe_entry` 未在 splashscreen 挂载"),
    ]

    fails = []
    tmpdir = tempfile.mkdtemp(prefix="ctrl_probe_mount_")
    for case in cases:
        name, m, s, want_rc, want_txt = case[0], case[1], case[2], case[3], case[4]
        mode = case[5] if len(case) > 5 else ""
        forbid = case[6] if len(case) > 6 else None
        d = os.path.join(tmpdir, name)
        build(d, m, s)
        if mode == "stale":
            # 阈值 -1 ⇒ 所有产物都判过期（证明「过期」分支能报）
            rc, out = run(d, ["--stale-days", "-1"])
        elif mode == "never":
            # 把检查器复制进沙箱根 ⇒ 其 REPO 指向沙箱，产物 glob 全空（证明「从未」分支能报）
            sd = os.path.join(tmpdir, name + "_root")
            os.makedirs(os.path.join(sd, "tools"), exist_ok=True)
            os.makedirs(os.path.join(sd, "YYZA", "game"), exist_ok=True)
            shutil.copy2(CHECKER, os.path.join(sd, "tools", os.path.basename(CHECKER)))
            shutil.copy2(os.path.join(d, "main.rpy"), os.path.join(sd, "YYZA", "game", "main.rpy"))
            sp = os.path.join(d, "_voice_probe.rpy")
            if os.path.exists(sp):
                shutil.copy2(sp, os.path.join(sd, "YYZA", "game", "_voice_probe.rpy"))
            rc, out = run_sandboxed(sd)
        else:
            rc, out = run(d)
        ok_rc = (rc == want_rc)
        ok_txt = True if want_txt is None else (want_txt in out)
        ok_forbid = True if forbid is None else (forbid not in out)
        print("   %s %-12s rc=%d(期望 %d)  点名「%s」%s"
              % ("✅" if (ok_rc and ok_txt and ok_forbid) else "❌", name, rc, want_rc,
                 want_txt or "—",
                 "" if ok_txt else "  ⛔ 未命中"))
        if not (ok_rc and ok_txt and ok_forbid):
            fails.append(name)
            for line in out.splitlines():
                if "❌" in line or "OVERALL" in line or (forbid and forbid in line):
                    print("        ↳ %s" % line.strip()[:96])

    print("\n" + "=" * 78)
    total = len(cases)
    if fails:
        print("OVERALL: FAIL  （%d/%d 对照不符：%s）⇒ 主器可能已失效" % (len(fails), total, "、".join(fails)))
        print("=" * 78)
        return 1
    print("OVERALL: PASS  （%d/%d 对照全部符合：违规能红 · 剧情/注释不误伤 · 无 splash 报 rc=2）"
          % (total, total))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
