#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：check_flow_coverage.py（全库静态流程/可达性）

对照形态＝**%TEMP% 迷你树差分**（⛔ 不碰真实仓库、⛔ 不跑游戏）：
    ① 健康树                  ⇒ rc=0
    ② 追加一条无人指向的 label ⇒ rc=1 且**点名**该 label（阳性：新死内容抓得到）
    ③ 把该 label 登记进豁免表  ⇒ rc=0（登记制豁免通道确实生效）
    ④ 豁免表里塞一条「本次已可达」的 label ⇒ rc=1 且报「已可达」（自证：登记不许变成橡皮图章）
    ⑤ 清空 .rpy（射程为空）    ⇒ rc=2（防静默空跑）

⭐ 为什么本文件**不走** `ctrl_gate_common.run_control`（本项目标准沙箱驱动器）：
   该驱动器只能把输入按**仓库相对路径**镜像进沙箱；而本门禁的输入是
   「`<root>/YYZA/game/**/*.rpy` 全树」——要在沙箱里换根就得把 fixtures 放进真实
   `YYZA/game/`，那会被 Ren'Py 当第二份定义（判据 7.26）⇒ 故改用门禁自带的
   `--root` 换根参数做差分（门禁已为该用途实现 `--root`）。

退出码：0＝对照成立 ｜ 1＝抓不到／基线不干净／沙箱自检失败
"""
import io
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_flow_coverage as fc  # noqa: E402
from safe_rmtree import cleanup_safe, remove_safe, rmdir_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _run(args):
    """跑门禁并吞掉它的正文输出（只回传 rc 与文本，供断言用）。"""
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        rc = fc.main(args)
    finally:
        sys.stdout = old
    return rc, buf.getvalue()


def main():
    base = os.path.join(os.environ.get("TEMP", HERE),
                        "_st_ctrl_flow_coverage_%s" % time.strftime("%H%M%S"))
    g = os.path.join(base, "YYZA", "game")
    os.makedirs(g)
    al = os.path.join(base, "allow.json")
    checks = []
    try:
        # ① 健康树 ⇒ rc=0
        with io.open(os.path.join(g, "main.rpy"), "w", encoding="utf-8", newline="") as f:
            f.write(fc.FIX_GOOD.replace("\n", "\r\n"))
        rc, out = _run(["--root", base])
        checks.append(("① 健康树 rc=0（实得 %d）" % rc, rc == 0))

        # ② 追加一条真死 label ⇒ rc=1 且点名
        with io.open(os.path.join(g, "main.rpy"), "a", encoding="utf-8", newline="") as f:
            f.write("\r\nlabel ctrl_dead_branch_zz:\r\n    \"永远进不来\"\r\n")
        rc, out = _run(["--root", base, "--all"])
        checks.append(("② 新死 label ⇒ rc=1（实得 %d）" % rc, rc == 1))
        checks.append(("② 点名 ctrl_dead_branch_zz ＋ 标「未登记」",
                       "⛔未登记 ctrl_dead_branch_zz" in out))

        # ③ 登记后 ⇒ rc=0（豁免通道生效）
        with io.open(al, "w", encoding="utf-8") as f:
            json.dump({"ctrl_dead_branch_zz": {"why": "对照用", "ref": "ctrl_flow_coverage",
                                               "date": "2026-10-14"}}, f, ensure_ascii=False)
        rc, out = _run(["--root", base, "--allowlist", al])
        checks.append(("③ 已登记 ⇒ rc=0（实得 %d）" % rc, rc == 0))
        checks.append(("③ 列出「已登记豁免」来源", "已登记豁免" in out))

        # ④ 豁免表自证：塞一条本次已可达的 label ⇒ rc=1 且报「已可达」
        with io.open(al, "w", encoding="utf-8") as f:
            json.dump({"ctrl_dead_branch_zz": {"why": "对照用", "ref": "ctrl",
                                               "date": "2026-10-14"},
                       "a_end": {"why": "健康树里可达 ⇒ 应报失效", "ref": "ctrl",
                                 "date": "2026-10-14"}}, f, ensure_ascii=False)
        rc, out = _run(["--root", base, "--allowlist", al])
        checks.append(("④ 豁免失效 ⇒ rc=1（实得 %d）" % rc, rc == 1))
        checks.append(("④ 报「已可达」并点名 a_end", "已可达" in out and "a_end" in out))

        # ⑤ 射程为空 ⇒ rc=2
        remove_safe(os.path.join(g, "main.rpy"))
        rc, out = _run(["--root", base])
        checks.append(("⑤ 射程为空 ⇒ rc=2（实得 %d）" % rc, rc == 2))
        checks.append(("⑤ 打出「射程为空」", "射程为空" in out))
    finally:
        cleanup_safe(base)
    print("=" * 92)
    print("阳性对照（%TEMP% 迷你树差分）：check_flow_coverage.py ｜ ⛔ 未触碰真实工程文件")
    print("=" * 92)
    ok = True
    for name, good in checks:
        print("  %s %s" % ("✅" if good else "🔴", name))
        ok = ok and good
    print("结论：%s（%d/%d 命中）｜ 沙箱已清理"
          % ("✅ 对照成立" if ok else "🔴 对照不成立", sum(1 for _n, gd in checks if gd), len(checks)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
