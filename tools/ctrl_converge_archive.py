#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ctrl_converge_archive.py —— `converge_archive.py` 的阳性对照（判据 35fw）

为什么需要：归档收敛器会**移动别人的历史备份**，恒绿比漏报危险得多。这里用沙箱夹具
证明它四件事都成立：
  ① R1 同内容只留 1 份（5 份同 md5 ⇒ 移走 4）
  ② R2 distinct 只留最新 cap 代（4 种内容／cap=3 ⇒ 移走 1）
  ③ R3 分级（活文档 8／普通 3／状态 json 1）
  ④ 射程与安全：只爬 `_archive_bak_*`、不爬 `_archive_products_*`；`--apply` 后原文件消失
     且 `.trash` 里出现同尺寸副本（移动非删除）

⛔ 全程在 `tempfile.mkdtemp()` 沙箱里造目录，**不碰真实归档区**。
"""
import os
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import shutil
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import converge_archive as ca  # noqa: E402


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _age(path, age):
    """造 mtime 次序：`age` 越大越**老**（cap 取最新，故次序必须确定）。"""
    t = 1_700_000_000 - age
    os.utime(path, (t, t))


def main():
    ok = 0
    fail = []
    tmp = tempfile.mkdtemp(prefix="ctrl_converge_")
    try:
        tools = os.path.join(tmp, "tools")
        bak = os.path.join(tools, "_archive_bak_20261026")
        prod = os.path.join(tools, "_archive_products_20261026")

        # ---- 夹具：普通宿主 5 份同内容 ＋ 4 种不同内容（共 9 份）
        plain = os.path.join(bak, "demo.md.bak_x")
        for i in range(5):
            p = "%s%d" % (plain, i)
            _write(p, "SAME\n")
            _age(p, 10 + i * 10)           # x0 最新 ⇒ 同内容组代表应是 x0
        for i in range(4):
            p = os.path.join(bak, "demo.md.bak_v%d" % i)
            _write(p, "VER-%d\n" % i)
            _age(p, 100 + i * 100)         # v0 最新 ⇒ cap=3 应留 v0/v1/v2

        # ---- 夹具：状态缓存 3 种内容（cap=1 ⇒ 留 1）
        for i in range(3):
            p = os.path.join(bak, "state.json.bak_s%d" % i)
            _write(p, "STATE-%d\n" % i)
            _age(p, 500 + i * 50)         # s0 最新 ⇒ cap=1 留 s0

        # ---- 夹具：活文档（cap+1 种内容 ⇒ 留 cap 份、移 1 份）
        #   ⚠️ 2026-10-29：原写死 9 份内容＋断言 keep=8。cap 由 8 降到 2（主人 m01359）后
        #   断言必须跟着常量走，否则「改策略」会被当成「器坏了」。夹具改为 N_ACTIVE+1 份。
        _n_act = ca.N_ACTIVE + 1
        for i in range(_n_act):
            p = os.path.join(bak, "MEMORY_DETAIL.md.bak_a%d" % i)
            _write(p, "DETAIL-%d\n" % i)
            _age(p, 900 + i * 10)         # a0 最新 ⇒ 留最新 N_ACTIVE 份

        # ---- 夹具：产物区（不该被爬）
        _write(os.path.join(prod, "keepme.md.bak_p0"), "PROD\n")
        _write(os.path.join(prod, "keepme.md.bak_p1"), "PROD\n")

        groups = ca.scan_areas(tools)
        hosts = set(groups)

        # ① 射程
        if "keepme.md" not in hosts:
            ok += 1
        else:
            fail.append("① 射程越界：爬进了 _archive_products_")

        # ② 普通宿主：9 份 ⇒ distinct=5（4 同内容合成 1）⇒ 留 3
        keep, move = ca.plan_group(groups["demo.md"], ca.N_PLAIN)
        if len(keep) == 3 and len(move) == 6:
            ok += 1
        else:
            fail.append("② 普通宿主 cap=3 期望 keep=3/move=6，实际 keep=%d/move=%d"
                        % (len(keep), len(move)))
        kept_same = [p for p in keep if os.path.basename(p).endswith("bak_x0")]
        if kept_same:
            ok += 1
        else:
            fail.append("②' 同内容组应留最新那份（bak_x0），实际 kept=%r"
                        % [os.path.basename(p) for p in keep])

        # ③ 状态缓存 cap=1
        keep_s, move_s = ca.plan_group(groups["state.json"], ca.N_STATE)
        if len(keep_s) == 1 and len(move_s) == 2:
            ok += 1
        else:
            fail.append("③ 状态缓存 cap=1 期望 keep=1/move=2，实际 %d/%d"
                        % (len(keep_s), len(move_s)))

        # ④ 活文档 cap（N_ACTIVE+1 种内容 ⇒ 移 1）
        keep_a, move_a = ca.plan_group(groups["MEMORY_DETAIL.md"], ca.N_ACTIVE)
        if len(keep_a) == ca.N_ACTIVE and len(move_a) == 1:
            ok += 1
        else:
            fail.append("④ 活文档 cap=%d 期望 keep=%d/move=1，实际 %d/%d"
                        % (ca.N_ACTIVE, ca.N_ACTIVE, len(keep_a), len(move_a)))

        # ⑤ apply 真移动 ＋ 读回核对
        rows = ca.build_plan(groups)
        trash = os.path.join(tmp, ".trash", "archive_converged_test")
        moved, freed, bad = ca.apply_plan(rows, trash)
        src_gone = not os.path.exists(os.path.join(bak, "demo.md.bak_x1"))
        dst_ok = any(f.startswith("demo.md.bak_x1") for f in os.listdir(trash))
        if moved > 0 and not bad and src_gone and dst_ok and freed > 0:
            ok += 1
        else:
            fail.append("⑤ apply 期望真移动且核对通过（moved=%d bad=%d src_gone=%s dst_ok=%s freed=%d）"
                        % (moved, len(bad), src_gone, dst_ok, freed))
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    print("=" * 74)
    print("归档收敛器阳性对照（ctrl_converge_archive）")
    print("=" * 74)
    for line in fail:
        print("  ❌ %s" % line)
    if not fail:
        print("  ✅ 5/5 全对：射程只爬 _archive_bak_ ／ 同内容留最新 ／ 普通 cap=3 ／"
              "状态 cap=1 ／ 活文档 cap=%d ／ apply 真移动且读回核对" % ca.N_ACTIVE)
    print("\n%s" % ("✅ 对照成立" if not fail else "❌ 对照失败（%d 项）" % len(fail)))
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(main())
