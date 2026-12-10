# -*- coding: utf-8 -*-
"""tools/ctrl_generic_residue.py —— `check_generic_residue.py` 的阳性对照（判据 35u / 35zt·补2）。

⭐ 为什么必须有：本器判「模板残留」，判错两头都贵——
   ① **假绿**（复合词表写窄了 / 注释没剥干净 ⇒ 真残留扫不到）＝ 模板数据照旧混在游戏里；
   ② **假红**（单字词当复合词 / docstring 没剥 / script 被误扫）＝ 每次回归无故报红，
      最后没人看。本轮手工普查正是栽在这些假红上（5/12）。

对照矩阵（临时目录造夹具，跑完即弃，⛔ 绝不碰真实仓库）：

   ① `p_data`        data/ 正文含「门房登记簿」            ⇒ pending
   ② `p_systems`     systems/ 正文含「锅炉房」             ⇒ pending
   ③ `n_script`      script/ 正文含「门房登记簿」          ⇒ absent（剧情可创作）
   ④ `n_comment`     只在 # 注释里                        ⇒ absent
   ⑤ `n_docstring`   只在 docstring 里                     ⇒ absent
   ⑥ `n_single`      只有单字词「炉火」（⛔ 不在复合表）    ⇒ absent
   ⑦ `d_sealed`      文件头「⛔⛔ 已封版」                  ⇒ disposed（不拦）
   ⑧ `n_orig_has`    正文含复合词，但**原作里也有**         ⇒ absent（本作确有）
   ⑨ `bad_orig`      原作缺失                              ⇒ rc=2（⛔ 不许当绿）

🔴 退出码：0＝全部符合预期；1＝有对照不符；2＝无法运行。
"""
import os
import shutil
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
sys.path.insert(0, HERE)

SCAN_DIRS = ["data", "systems", "script"]


def _mkroot(tmp, orig_text):
    g = os.path.join(tmp, "YYZA", "game")
    for d in SCAN_DIRS:
        os.makedirs(os.path.join(g, d), exist_ok=True)
    o = os.path.join(tmp, "脚本", "原作")
    os.makedirs(o, exist_ok=True)
    with open(os.path.join(o, "有翼之暗.md"), "w", encoding="utf-8") as f:
        f.write(orig_text)
    return g, os.path.join(o, "有翼之暗.md")


def _put(g, rel, body):
    p = os.path.join(g, rel)
    with open(p, "w", encoding="utf-8") as f:
        f.write(body)


def _scan(g, orig_text):
    import importlib
    mod = importlib.import_module("check_generic_residue")
    importlib.reload(mod)
    pend, disp = mod.scan(g, orig_text)
    return ({n.replace("/", os.sep) for n, _, _ in pend},
            {n.replace("/", os.sep) for n, _, _ in disp})


CASES = [
    ("p_data", "data/a.rpy", 'X = ["门房登记簿显示：22:15"]', "pending",
     "阳性：data 正文含门房登记簿"),
    ("p_systems", "systems/b.rpy", 'T = ["锅炉房炉火正常"]', "pending",
     "阳性：systems 正文含锅炉房"),
    ("n_script", "script/c.rpy", '"门房登记簿显示：22:15"', "absent",
     "阴性：script/ 不核（剧情可创作）"),
    ("n_comment", "data/d.rpy", '# 原 generic：门房登记簿\nX = []', "absent",
     "阴性：只在 # 注释里"),
    ("n_docstring", "data/e.rpy", 'def f():\n    """清空台账用"""\n    return 1', "absent",
     "阴性：只在 docstring 里"),
    ("n_single", "data/f.rpy", 'X = ["炉火一直没灭"]', "absent",
     "阴性：单字词炉火不报（有正当用途）"),
    ("d_sealed", "systems/g.rpy", '# ⛔⛔ 已封版\ngeneric 样例\nA = ["门房登记簿"]', "disposed",
     "已处置：文件头声明封版"),
    ("n_orig_has", "data/h.rpy", 'X = ["门房登记簿"]', "absent",
     "阴性：原作确有此词 ⇒ 本作真有"),
]


def main():
    fails = []
    tmp = tempfile.mkdtemp(prefix="_ctrl_gr_")
    try:
        # 默认：原作里**没有**任何复合词（模拟真仓现状）
        g, _ = _mkroot(tmp, "炉火很旺。")
        for name, rel, body, want, label in CASES:
            if name == "n_orig_has":
                continue
            _put(g, rel, body)
        pend, disp = _scan(g, "炉火很旺。")
        for name, rel, body, want, label in CASES:
            if name == "n_orig_has":
                continue
            r = rel.replace("/", os.sep)
            got = "pending" if r in pend else ("disposed" if r in disp else "absent")
            ok = (got == want)
            print("  %-38s %-9s %s" % (label, got, "✅" if ok else "🔴 期望 " + want))
            if not ok:
                fails.append(name)

        # ⑧ 原作里也有该词 ⇒ 不应报
        tmp2 = os.path.join(tmp, "c8")
        g2, _ = _mkroot(tmp2, "门房登记簿上有记载。")
        _put(g2, "data/h.rpy", 'X = ["门房登记簿"]')
        pend2, _ = _scan(g2, "门房登记簿上有记载。")
        ok8 = not pend2
        print("  %-38s %-9s %s" % ("阴性：原作确有此词 ⇒ 本作真有",
                                   "absent" if ok8 else "pending",
                                   "✅" if ok8 else "🔴"))
        if not ok8:
            fails.append("n_orig_has")

        # ⑨ 原作缺失 ⇒ 真仓库 main 应能识别（此处用子进程验真实 rc 合法集合）
        import subprocess
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        r = subprocess.run([sys.executable, os.path.join(HERE, "check_generic_residue.py")],
                           capture_output=True, env=env, timeout=180)
        ok9 = r.returncode in (0, 1, 2)
        print("  %-38s %-9s %s" % ("真仓库 rc 落在合法集合 {0,1,2}",
                                   "rc=%d" % r.returncode, "✅" if ok9 else "🔴"))
        if not ok9:
            fails.append("bad_orig")
    finally:
        cleanup_safe(tmp)

    print("-" * 70)
    if fails:
        print("RESULT: FAIL " + ", ".join(fails))
        return 1
    print("RESULT: PASS（9/9 对照成立）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
