#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_cg_decl_consistency.py —— check_cg_decl_consistency.py 的阳性对照（自检器）

为什么必须有它
----------------------------------------------------------------------------
判据 35st 同款纪律：**一个从来没报过红的检查器，等于没写**。
本器在真实仓库上是「零候选」—— 而零候选有两种可能：
  ① 数据真的都自洽；② 检查器根本没在工作。
不区分这两者就交差，等于自欺。故本脚本在临时目录里自造一个最小仓库，
**复刻 2026-10-29 那次真实事故**，确认真能报出来。

阳性样本（复刻真实事故）
----------------------------------------------------------------------------
情况：`images.rpy` 把 `cg_nohu_body` 登记成「第三章 · 叔叔」（错），
      而剧本把它的挂点放在第 8 章与第 14 章。
      ⇒ 期望：报候选，且输出里出现「登记声明：第3章」与「第8」「第14」。

阴性样本（不该报）
----------------------------------------------------------------------------
D. 登记第 8 章、挂点也在第 8 章 ⇒ ⛔ 不该报（正常）
E. 登记第 8 章、挂点在第 8 与第 14 章 ⇒ ⛔ 不该报（**跨章复用**，
   只要登记章号落在挂点章号集合内就算自洽；这是刻意的放宽，见检查器头注射程）

退出码
----------------------------------------------------------------------------
0 = 对照全部符合预期；1 = 有不符合预期项；2 = 环境问题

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
CHECKER = os.path.join(HERE, "check_cg_decl_consistency.py")

IMAGES = '''# 测试用精简 images.rpy
init python:
    for _name in (
        # 第三章 · 回想：雪晨倒在家中的叔叔（原作 L1085）
        "cg_stale",
        # 第八章 · 鹭之池畔的尸体
        "cg_ok",
    ):
        declare_image(_name)
'''

IMAGES_CLEAN = '''# 测试用：全部自洽，不含任何错配
init python:
    for _name in (
        # 第八章 · 鹭之池畔的尸体
        "cg_ok",
    ):
        declare_image(_name)
'''

IMAGES_CROSS = '''init python:
    for _name in (
        # 第八章 · 鹭之池畔的尸体
        "cg_cross",
    ):
        declare_image(_name)
'''

CH08 = '''label nohu_ch08_walk:
    "（远臣倒在鹭之池畔。）"
    scene cg_stale with dissolve
    pause 1.0
    scene cg_ok with dissolve
    pause 1.0
    scene cg_cross with dissolve
    pause 1.0
'''

CH14 = '''label nohu_ch14_walk:
    "（乙骨靠在隔间门上。）"
    scene cg_stale with dissolve
    pause 1.0
    scene cg_cross with dissolve
    pause 1.0
'''


def build(images_text):
    root = tempfile.mkdtemp(prefix="ctrl_cgdecl_")
    game = os.path.join(root, "YYZA", "game")
    os.makedirs(os.path.join(game, "script"))
    open(os.path.join(game, "images.rpy"), "w", encoding="utf-8").write(images_text)
    open(os.path.join(game, "script", "nohu_ch08.rpy"), "w", encoding="utf-8").write(CH08)
    open(os.path.join(game, "script", "nohu_ch14.rpy"), "w", encoding="utf-8").write(CH14)
    return game


def run_on(game_dir):
    env = dict(os.environ)
    env["CGDECL_GAME_ROOT"] = game_dir
    r = subprocess.run([sys.executable, CHECKER], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, timeout=120)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    if not os.path.exists(CHECKER):
        print("FAIL 检查器不存在：%s" % CHECKER)
        return 2

    results = []

    def expect(label, images_text, want_hit, must=(), must_not=()):
        rc, out = run_on(build(images_text))
        hit = (rc == 1)
        ok = (hit == want_hit) and all(m in out for m in must) and not any(m in out for m in must_not)
        results.append((ok, label, rc, hit, want_hit, out))
        print(("  ✅ " if ok else "  ❌ ") + "%-30s rc=%d 命中=%s（期望=%s）"
              % (label, rc, hit, want_hit))
        if not ok:
            miss = [m for m in must if m not in out]
            if miss:
                print("        缺关键字: %s" % miss)
            bad = [m for m in must_not if m in out]
            if bad:
                print("        不应出现: %s" % bad)

    print("[阳性对照] 复刻 2026-10-29 真实事故（登记写第三章·叔叔，实际挂第8/14章）：")
    # ⚠️ 断言用检查器的实际输出格式（`fmt()` 产出「章3」「章8」，不是「第3章」）
    expect("A 登记章号与挂点不符", IMAGES, True,
           must=("cg_stale", "登记声明：章3", "章8", "章14"))

    print("\n[阴性对照] 自洽或跨章复用，都不该报：")
    expect("B 登记8章·挂8章（正常）", IMAGES_CLEAN, False, must_not=("cg_stale", "cg_ok"))
    expect("C 登记8章·挂8与14章（跨章复用）", IMAGES_CROSS, False, must_not=("cg_cross",))

    n = sum(1 for r in results if r[0])
    print("\n汇总：%d/%d 项符合预期" % (n, len(results)))
    for ok, label, rc, hit, want, out in results:
        if not ok:
            print("\n--- %s 实际输出（前 900 字）---" % label)
            print(out[:900])
    return 0 if n == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
