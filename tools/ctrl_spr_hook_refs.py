# -*- coding: utf-8 -*-
"""ctrl_check_spr_hook_refs.py —— `check_spr_hook_refs.py` 的阳性对照（三件套之一）。

⭐ 为什么必须有它（判据 35km/35ny：恒绿的门禁＝没有门禁）：
   新写的检查器如果只跑真仓、看到 `OVERALL: PASS`，并不能证明它**会红**——
   可能是正则没匹配上、也可能是注册面被读得太宽。本脚本在临时沙箱里造一个
   「引用了一个绝对不存在的图名」的最小仓库，跑同一个检查器，要求它：
     ① 干净副本 ⇒ rc=0（PASS）
     ② 注入假名 ⇒ rc=1（CHECK）且输出里出现该假名
     ③ 空扫描面 ⇒ rc=2（不可信，判据 35ny）
   三条全过才打印 CTRL: PASS，任何一条不符即 rc=1。

用法：python tools/ctrl_check_spr_hook_refs.py
⛔ 只写系统临时目录（tempfile.mkdtemp），跑完即删；不碰真仓任何文件。
"""
import os
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_spr_hook_refs.py")
FAKE = "spr_ctrl_phantom_name"

DECL = (
    "# -*- coding: utf-8 -*-\n"
    "image spr_ctrl_real_01 = \"images/spr/spr_ctrl_real_01.png\"\n"
    "_SPR_SIZE = {}\n"
    "_SPR_SIZE[\"spr_ctrl_real_01\"] = (1000, 1400)\n"
)
GOOD_SCRIPT = (
    "label ctrl_good:\n"
    "    show expression spr_fit_alpha(\"spr_ctrl_real_01\") as spr_x at sprite_center\n"
    "    return\n"
)
BAD_SCRIPT = GOOD_SCRIPT + (
    "label ctrl_bad:\n"
    "    show expression spr_fit_alpha(\"%s\") as spr_y at sprite_center\n"
    "    return\n" % FAKE
)


def build(root, script_text, with_registry=True):
    game = os.path.join(root, "YYZA", "game")
    os.makedirs(os.path.join(game, "script"), exist_ok=True)
    if with_registry:
        with open(os.path.join(game, "images_spr_png.rpy"), "w", encoding="utf-8", newline="") as f:
            f.write(DECL)
    with open(os.path.join(game, "script", "ctrl_case.rpy"), "w", encoding="utf-8", newline="") as f:
        f.write(script_text)
    return game


def run(game):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, CHECKER, "--game", game],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_spr_hook_")
    results = []
    try:
        # ① 干净副本 ⇒ PASS(0)
        g = build(os.path.join(tmp, "clean"), GOOD_SCRIPT)
        rc, out = run(g)
        ok1 = (rc == 0 and "OVERALL: PASS" in out)
        results.append(("① 干净副本 rc=0/PASS", ok1, "rc=%d" % rc))

        # ② 注入假名 ⇒ CHECK(1) 且点名
        g = build(os.path.join(tmp, "bad"), BAD_SCRIPT)
        rc, out = run(g)
        ok2 = (rc == 1 and "OVERALL: CHECK" in out and FAKE in out)
        results.append(("② 注入 %s ⇒ rc=1/CHECK 且点名" % FAKE, ok2, "rc=%d 点名=%s" % (rc, FAKE in out)))

        # ③ 空扫描面（无注册面/无引用）⇒ rc=2 不可信
        g = build(os.path.join(tmp, "empty"), "label x:\n    return\n", with_registry=False)
        rc, out = run(g)
        ok3 = (rc == 2 and "不可信" in out)
        results.append(("③ 空扫描面 ⇒ rc=2 不可信", ok3, "rc=%d" % rc))
    finally:
        cleanup_safe(tmp)

    print("=" * 70)
    for label, ok, extra in results:
        print(" %s %-46s %s" % ("✅" if ok else "❌", label, extra))
    passed = all(ok for _l, ok, _e in results)
    print("=" * 70)
    print("CTRL:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
