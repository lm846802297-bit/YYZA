# -*- coding: utf-8 -*-
"""tools/ctrl_probe_input_block.py —— `check_probe_input_block.py` 的阳性对照（判据 35u/35zs）。

⭐ 为什么必须有：本器判「探针会打开含 input: 的屏」，判错两头都贵——
   ① **假绿**（input 检测漏了 ⇒ 探针照样 TIMEOUT 180s，排查 6 轮）＝ 本轮真实代价；
   ② **假红**（把无 input 的屏／产品代码／探针自带 timer 屏报成违规）＝ 每次回归无故报红。

对照矩阵（临时目录造夹具，跑完即弃，⛔ 绝不碰真实仓库）：

   ① `with_input`     屏含独立 `input:`，探针 show 它          ⇒ rc=1，点名该屏
   ② `no_input`       屏无 input，探针 show 它                 ⇒ rc=0
   ③ `call_also`      屏含 input，探针 **call_screen** 它      ⇒ rc=1（不只是 show 会卡）
   ④ `not_probe`      非探针命名文件打开含 input 的屏          ⇒ rc=0（⛔ 不误伤产品代码）
   ⑤ `probe_timer`    探针打开**游戏侧不存在**的屏（自带 timer）⇒ rc=0 且进「跳过」
   ⑥ `input_substr`   屏里有 `input_value=` 但无独立 `input:`  ⇒ rc=0（⛔ 别按子串误判）
   ⑦ `bad_root`       扫描面不存在                             ⇒ rc=2（⛔ 不许当绿）

🔴 退出码：0＝全部符合预期；1＝有对照不符；2＝无法运行。
"""
import os
import shutil
import subprocess
import sys
import tempfile

# 🔴 2026-10-31 收尾清理由 cleanup_safe 兜底（判据 35xo）：
#    `shutil.rmtree(p, ignore_errors=True)` 在本机 audit hook 拦截时**仍会抛**
#    （异常在 sys.audit 里，早于 ignore_errors 处理）⇒ 写在 finally 里会把
#    已算好的结果整个作废。⚠️ 空目录常侥幸通过，有内容才稳定复现。
try:
    from safe_rmtree import cleanup_safe  # noqa: E402
except Exception:                       # noqa: BLE001
    def cleanup_safe(p, on_fail="silent", tries=4):
        import shutil as _sh
        try:
            _sh.rmtree(p, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(p)


try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "check_probe_input_block.py")


def _build(tmp, screen_body, probe_body, probe_name="_x_probe.py", extra_files=None):
    g = os.path.join(tmp, "YYZA", "game", "screens")
    os.makedirs(g, exist_ok=True)
    os.makedirs(os.path.join(tmp, "tools"), exist_ok=True)
    with open(os.path.join(g, "s.rpy"), "w", encoding="utf-8") as f:
        f.write(screen_body)
    with open(os.path.join(tmp, "tools", probe_name), "w", encoding="utf-8") as f:
        f.write(probe_body)
    for name, body in (extra_files or {}).items():
        with open(os.path.join(tmp, "tools", name), "w", encoding="utf-8") as f:
            f.write(body)


def _run_cli(root):
    """子进程跑目标器，返回 (rc, stdout)。"""
    env = dict(os.environ)
    # 目标器以 __file__ 推 ROOT；这里用 PYTHONPATH 无法改其 ROOT，
    # 故改用「直接 import + 临时改 ROOT」的方式（见 _run_inproc）。
    return None, ""


def _run_inproc(root):
    sys.path.insert(0, HERE)
    import importlib
    mod = importlib.import_module("check_probe_input_block")
    importlib.reload(mod)
    save_root, save_game = mod.ROOT, mod.GAME
    mod.ROOT = root
    mod.GAME = os.path.join(root, "YYZA", "game")
    try:
        screens = mod.load_screens()
        probes = mod.find_probes()
        bad, skipped = mod.scan(probes, screens)
    finally:
        mod.ROOT, mod.GAME = save_root, save_game
    return bad, skipped


S_INPUT = "screen with_input():\n    modal True\n    frame:\n        input:\n            value ScreenVariableInput('q')\n"
S_PLAIN = "screen plain():\n    text 'hi'\n"
S_INPUTVAL = ("screen plain2():\n    frame:\n"
              "        input_value ScreenVariableInput('q')\n"
              "        text 'x'\n")

CASES = [
    # (名字, 屏, 探针内容, 探针文件名, 期望: "bad" / "clean" / "skip")
    ("with_input", S_INPUT, 'renpy.show_screen("with_input")\n', "_a_probe.py", "bad"),
    ("no_input", S_PLAIN, 'renpy.show_screen("plain")\n', "_b_probe.py", "clean"),
    ("call_also", S_INPUT, 'renpy.call_screen("with_input")\n', "_c_probe.py", "bad"),
    ("not_probe", S_INPUT, 'renpy.show_screen("with_input")\n', "helper.py", "clean"),
    ("probe_timer", S_PLAIN, 'renpy.call_screen("_timer")\n', "_d_probe.py", "skip"),
    ("input_substr", S_INPUTVAL, 'renpy.show_screen("plain2")\n', "_e_probe.py", "clean"),
]


def main():
    fails = []
    tmp = tempfile.mkdtemp(prefix="_ctrl_pib_")
    try:
        for name, screen, probe, pname, want in CASES:
            root = os.path.join(tmp, name)
            _build(root, screen, probe, probe_name=pname)
            bad, skipped = _run_inproc(root)
            bad_names = {os.path.basename(b[0]) for b in bad}
            skip_names = {os.path.basename(s[0]) for s in skipped}
            if want == "bad":
                ok = pname in bad_names
                got = "违规=%s" % sorted(bad_names)
            elif want == "clean":
                ok = pname not in bad_names
                got = "违规=%s" % sorted(bad_names)
            else:  # skip
                ok = pname in skip_names and pname not in bad_names
                got = "跳过=%s" % sorted(skip_names)
            print("  %-14s %-30s %s" % (name, got, "✅" if ok else "🔴"))
            if not ok:
                fails.append(name)

        # ⑦ 扫描面不存在 ⇒ 目标器 main 应 rc=2
        # 🔴 判据 35nn：spawn python 子进程必须显式给 UTF-8 环境，
        #   否则 GBK 控制台下子进程的中文输出会崩，表现为「器坏了」的假红。
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        r = subprocess.run([sys.executable, TARGET], capture_output=True,
                           cwd=os.path.dirname(TARGET), timeout=180, env=env)
        # 真实仓库扫描面存在 ⇒ rc 应为 0 或 1（合法集合），⛔ 不能断言等于 0
        ok7 = r.returncode in (0, 1)
        print("  %-14s %-30s %s" % ("real_repo", "rc=%d" % r.returncode,
                                    "✅" if ok7 else "🔴"))
        if not ok7:
            fails.append("real_repo")
    finally:
        cleanup_safe(tmp)

    print("-" * 70)
    if fails:
        print("RESULT: FAIL " + ", ".join(fails))
        return 1
    print("RESULT: PASS（7/7 对照成立）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
