#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_gallery_dup_keys.py —— check_gallery_dup_keys.py 的阳性对照（自检器）

为什么必须有它
----------------------------------------------------------------------------
判据 35st 同款纪律：**一个从来没报过红的检查器，等于没写**。
本对照在临时文件里自造三类样本，逐类确认检查器能报出来，再确认正常表不被误报。

三类阳性样本
----------------------------------------------------------------------------
A. 完全重复：同一个键两行内容一模一样 ⇒ 应报「A 类 纯冗余」
B. 描述冲突：同一个键两行描述不同（模拟 2026-10-29 的 cg_nohu_faceless 事故）
             ⇒ 应报「B 类 内容冲突」，且输出里要出现「生效」标记
C. 三次重复：同一个键三行、三条不同描述（模拟 cg_nohu_doll_daylight）
             ⇒ 应报 B 类，并列出全部三条

阴性样本
----------------------------------------------------------------------------
D. 每个键只出现一次 ⇒ ⛔ 不该报
E. 形似但不是我们管的东西（注释行、非 "键": (...) 形态） ⇒ ⛔ 不该报

退出码
----------------------------------------------------------------------------
0 = 对照全部符合预期；1 = 有不符合预期项；2 = 环境/路径问题

⚠️ 只在 `tempfile.mkdtemp()` 里造样本，⛔ 不碰生产文件。
"""
import os
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_gallery_dup_keys.py")


def run_on(path):
    env = dict(os.environ)
    env["GALLERY_DUP_ROOT"] = path
    r = subprocess.run([sys.executable, CHECKER], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, timeout=120)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def write_case(text):
    d = tempfile.mkdtemp(prefix="ctrl_gallery_dup_")
    p = os.path.join(d, "gallery.rpy")
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


CASE_A = (
    'init python:\n'
    '    CG_CATALOG = {\n'
    '        "cg_a":    ("场景甲",    "鸦",    "cg_a.jpg"),\n'
    '        "cg_a":    ("场景甲",    "鸦",    "cg_a.jpg"),\n'
    '    }\n'
)

CASE_B = (
    'init python:\n'
    '    CG_CATALOG = {\n'
    '        "cg_nohu_faceless":    ("帘幕后无脸、右手四指的人偶被弃置角落",    "鸦",    "cg_nohu_faceless.jpg"),\n'
    '        "cg_nohu_faceless":    ("本殿·帘幕与后面的人影",    "鸦",    "cg_nohu_faceless.jpg"),\n'
    '    }\n'
)

CASE_C = (
    'init python:\n'
    '    CG_CATALOG = {\n'
    '        "cg_d":    ("白天看人偶",    "鸦",    "cg_d.jpg"),\n'
    '        "cg_d":    ("人偶的肉色布料",    "鸦",    "cg_d.jpg"),\n'
    '        "cg_d":    ("触到冰冷僵硬的肩膀，才发现是人偶",    "鸦",    "cg_d.jpg"),\n'
    '    }\n'
)

CASE_D = (
    'init python:\n'
    '    CG_CATALOG = {\n'
    '        "cg_a":    ("场景甲",    "鸦",    "cg_a.jpg"),\n'
    '        "cg_b":    ("场景乙",    "鸦",    "cg_b.jpg"),\n'
    '    }\n'
)

CASE_E = (
    'init python:\n'
    '    # 下面这两行只是注释，不是字典项\n'
    '    # "cg_x": ("注释里的", "鸦", "x.jpg")\n'
    '    # "cg_x": ("注释里的", "鸦", "x.jpg")\n'
    '    CG_CATALOG = {\n'
    '        "cg_a":    ("场景甲",    "鸦",    "cg_a.jpg"),\n'
    '    }\n'
)


def main():
    if not os.path.exists(CHECKER):
        print("FAIL 检查器不存在：%s" % CHECKER)
        return 2

    results = []

    def expect(label, text, want_hit, must_contain=()):
        rc, out = run_on(write_case(text))
        hit = (rc == 1)
        ok = (hit == want_hit) and all(m in out for m in must_contain)
        results.append((ok, label, rc, hit, want_hit, out))
        print(("  ✅ " if ok else "  ❌ ") + "%-26s rc=%d 命中=%s（期望=%s）"
              % (label, rc, hit, want_hit))
        if not ok:
            missing = [m for m in must_contain if m not in out]
            if missing:
                print("        缺关键字: %s" % missing)

    print("[阳性对照] 三类重复应被报出：")
    expect("A 完全重复", CASE_A, True, ("纯冗余",))
    expect("B 描述冲突", CASE_B, True, ("内容冲突", "生效"))
    expect("C 三次重复", CASE_C, True, ("×3", "人偶的肉色布料"))

    print("\n[阴性对照] 正常表不该被误报：")
    expect("D 每键唯一", CASE_D, False)
    expect("E 注释里的形似行", CASE_E, False)

    n_ok = sum(1 for r in results if r[0])
    print("\n汇总：%d/%d 项符合预期" % (n_ok, len(results)))
    for ok, label, rc, hit, want, out in results:
        if not ok:
            print("\n--- %s 实际输出（前 800 字）---" % label)
            print(out[:800])

    return 0 if n_ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
