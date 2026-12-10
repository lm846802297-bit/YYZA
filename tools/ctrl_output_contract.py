#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：check_output_contract.py（探针输出契约 OC-1／OC-2）

对照形态＝**%TEMP% 迷你树差分**（⛔ 不碰真实仓库、⛔ 不启动游戏）：
    ① 健康树（只有 capture lint 的驱动） ⇒ rc=0
    ② 追加一条「run ＋ capture_output」   ⇒ rc=1 且**点名**该文件（阳性：新违规抓得到）
    ③ 把它登记进豁免表                    ⇒ rc=0（登记制豁免通道生效）
    ④ 豁免表塞一条「本次已不再违规」的项 ⇒ rc=1 且报「豁免失效」（自证：登记不许变橡皮图章）
    ⑤ 删掉所有驱动（射程为空）            ⇒ rc=2（防静默空跑）

⭐ 为什么不走 `ctrl_gate_common.run_control`（本项目标准沙箱驱动器）：
   该驱动器把输入按**仓库相对路径**镜像进 `_st_ctrl/<gate名>/`；本门禁的输入是
   「`tools/*.py` ＋ `tools/*.log` 全目录」——换根就得在真实 `tools/` 里塞 fixture，
   那会被别的检查器当真实文件（判据 7.26 同族）⇒ 改用门禁自带的 `--root`／`--allowlist`
   做差分（门禁已为该用途实现这两个参数）。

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
import check_output_contract as oc  # noqa: E402
import wb_io  # noqa: E402
from safe_rmtree import cleanup_safe, remove_safe, rmdir_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SDK = "SDK = r'C:\\\\Renpy\\\\renpy-8.5.3-sdk\\\\renpy.exe'\n"
CLEAN = SDK + "r = subprocess.run([SDK, proj, 'lint'], capture_output=True)\n"
BAD = SDK + "r = subprocess.run([SDK, copy, 'run'], capture_output=True, timeout=420)\n"


def _run(args):
    """跑门禁并吞掉正文输出（只回传 rc 与文本，供断言用）。"""
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        rc = oc.main(args)
    finally:
        sys.stdout = old
    return rc, buf.getvalue()


def _write(path, text):
    wb_io.write_checked(path, text, "\n")


def main():
    base = os.path.join(os.environ.get("TEMP", HERE),
                        "_st_ctrl_output_contract_%s" % time.strftime("%H%M%S"))
    tools = os.path.join(base, "tools")
    os.makedirs(tools)
    none_al = os.path.join(base, "none.json")
    al = os.path.join(base, "al.json")
    checks = []
    try:
        # ① 健康树 ⇒ rc=0
        _write(os.path.join(tools, "clean_driver.py"), CLEAN)
        rc, out = _run(["--root", base, "--allowlist", none_al])
        checks.append(("① 健康树 rc=0（实得 %d）" % rc, rc == 0))

        # ② 新违规 ⇒ rc=1 且点名
        _write(os.path.join(tools, "bad_driver.py"), BAD)
        rc, out = _run(["--root", base, "--allowlist", none_al, "--all"])
        checks.append(("② 新违规 ⇒ rc=1（实得 %d）" % rc, rc == 1))
        checks.append(("② 点名 bad_driver.py 且判 OC-1",
                       "OC-1 bad_driver.py" in out and "capture_output" in out))

        # ②b 2026-10-15 体检补：**命令由变量拼出**（初版漏报形态）⇒ 必须同样抓到
        _write(os.path.join(tools, "bad_driver.py"),
               SDK + "cmd = [SDK, proj, 'run']\nr = subprocess.run(cmd, capture_output=True, timeout=420)\n")
        rc, out = _run(["--root", base, "--allowlist", none_al, "--all"])
        checks.append(("②b 变量拼命令 ⇒ rc=1（实得 %d）" % rc, rc == 1))
        checks.append(("②b 点名 bad_driver.py 且判 OC-1",
                       "OC-1 bad_driver.py" in out and "capture_output" in out))

        # ②c 2026-10-15 体检修正（假阳性回归）：清理类调用（taskkill＋capture）
        #     在「真启动用 DEVNULL」的脚本里 ⛔ 不得上报
        _write(os.path.join(tools, "bad_driver.py"),
               SDK + "p = subprocess.Popen([SDK, proj, 'run'], stdout=subprocess.DEVNULL, "
                     "stderr=subprocess.DEVNULL)\n"
                     "subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], "
                     "capture_output=True, timeout=25)\n")
        rc, out = _run(["--root", base, "--allowlist", none_al, "--all"])
        checks.append(("②c 清理类调用不误报（rc=0，实得 %d）" % rc, rc == 0))
        checks.append(("②c bad_driver.py 未出现在候选里", "bad_driver.py" not in out))
        _write(os.path.join(tools, "bad_driver.py"), BAD)   # 复原成违规件，供 ③ 用

        # ③ 登记 ⇒ rc=0（豁免通道生效）
        _write(al, json.dumps({"bad_driver.py": {"why": "对照用", "ref": "ctrl_output_contract",
                                                 "date": "2026-10-15"}},
                              ensure_ascii=False, indent=2))
        rc, out = _run(["--root", base, "--allowlist", al])
        checks.append(("③ 已登记 ⇒ rc=0（实得 %d）" % rc, rc == 0))
        checks.append(("③ 该条不再出现在候选里", "bad_driver.py" not in out))

        # ④ 豁免表自证：登记项已不再违规 ⇒ rc=1 且报失效
        _write(os.path.join(tools, "bad_driver.py"),
               SDK + "r = subprocess.run([SDK, copy, 'run'], timeout=420)\n")
        rc, out = _run(["--root", base, "--allowlist", al])
        checks.append(("④ 豁免失效 ⇒ rc=1（实得 %d）" % rc, rc == 1))
        checks.append(("④ 报「豁免失效」并点名", "豁免失效" in out and "bad_driver.py" in out))

        # ⑤ 射程为空 ⇒ rc=2
        for n in ("clean_driver.py", "bad_driver.py"):
            p = os.path.join(tools, n)
            if os.path.exists(p):
                remove_safe(p)
        rc, out = _run(["--root", base, "--allowlist", none_al])
        checks.append(("⑤ 射程为空 ⇒ rc=2（实得 %d）" % rc, rc == 2))
        checks.append(("⑤ 打出「射程为空」", "射程为空" in out))
    finally:
        cleanup_safe(base)
    print("=" * 92)
    print("阳性对照（%TEMP% 迷你树差分）：check_output_contract.py ｜ ⛔ 未触碰真实工程文件")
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
