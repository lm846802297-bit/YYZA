#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_spr_alpha_present.py —— `check_spr_alpha_present.py` 的**沙箱阳性对照**
（判据 35pe「升 gate 前先跑元门禁」／35fw「检查器必须证明自己能红」）

注入方式（沙箱内，⛔ 不碰真实工程文件）：
   把一张正常立绘的 alpha 通道**全部置 255**（复现「未去背白底整图」）。
   ⇒ 透明区从 ~49% 掉到 0%、四角全 255 ⇒ 门禁必须判红（rc 1）。

用法：python tools/ctrl_spr_alpha_present.py
      退出码：0＝对照成立（基线绿/注入红）／1＝抓不到
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import numpy as np
from PIL import Image
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE_SRC = os.path.join(WS, "tools", "check_spr_alpha_present.py")
E = os.path.join(WS, "YYZA", "game", "images", "spr", "expr")
TARGET = "spr_makkato_01_ne.png"


def run_gate(path):
    import subprocess
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    r = subprocess.run([sys.executable, path], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600, env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def make_gate(tmp, root, name):
    """复制门禁并把扫描目录指到沙箱。

    🔴 2026-10-24 改：整体替换 scan_dirs 函数体（`def scan_dirs():` → `def main():` 之间），
    ⛔ 不再对元组文本做字符串替换 —— 门禁一改射程（本轮加 cl）替换串就失配，
    只能靠兜底分支踉跄运行（判据 35mw：脆弱的锚点＝将来的静默失效）。
    """
    txt = open(GATE_SRC, encoding="utf-8").read()
    try:
        i = txt.index("def scan_dirs():")
        j = txt.index("def main():")
    except ValueError:
        raise RuntimeError("在 %s 里定位不到 scan_dirs/main，对照无法建立" % GATE_SRC)
    if j <= i:
        raise RuntimeError("scan_dirs 与 main 顺序异常（i=%d j=%d）" % (i, j))
    txt = txt[:i] + 'def scan_dirs():\n    return [%r]\n\n\n' % os.path.join(root, "expr") + txt[j:]
    p = os.path.join(tmp, name)
    open(p, "w", encoding="utf-8", newline="\n").write(txt)
    return p


def main():
    if not os.path.exists(os.path.join(E, TARGET)):
        print("❌ 对照靶不存在：%s" % TARGET)
        return 1
    tmp = tempfile.mkdtemp(prefix="ctrl_alpha_")
    try:
        base = os.path.join(tmp, "base", "expr")
        mut = os.path.join(tmp, "mut", "expr")
        os.makedirs(base)
        # 基线：拷 1 张正常图
        shutil.copy2(os.path.join(E, TARGET), os.path.join(base, TARGET))
        # 注入：alpha 全 255
        os.makedirs(mut)
        a = np.array(Image.open(os.path.join(E, TARGET)).convert("RGBA"))
        a[:, :, 3] = 255
        Image.fromarray(a, "RGBA").save(os.path.join(mut, TARGET), "PNG")

        gb = make_gate(tmp, os.path.join(tmp, "base"), "gate_base.py")
        gm = make_gate(tmp, os.path.join(tmp, "mut"), "gate_mut.py")
        rc0, out0 = run_gate(gb)
        rc1, out1 = run_gate(gm)

        print("=" * 74)
        print("基线（正常立绘）：rc=%d  %s" % (rc0, out0.strip().split("\n")[-1]))
        print("注入（alpha 全 255）：rc=%d  %s" % (rc1, out1.strip().split("\n")[-1]))
        print("=" * 74)
        ok = (rc0 == 0) and (rc1 == 1) and ("未去背" in out1)
        if ok:
            print("✅ 对照成立：基线 rc=0（绿）／注入后 rc=1（红）⇒ 门禁有牙")
            return 0
        print("❌ 对照不成立：基线 rc=%d 注入 rc=%d" % (rc0, rc1))
        return 1
    finally:
        cleanup_safe(tmp)


if __name__ == "__main__":
    sys.exit(main())
