# -*- coding: utf-8 -*-
"""tools/check_lakeboat_v2_probe.py —— `tests/_lakeboat_v2_probe.py` 的 tools 侧外壳（2026-10-29）。

⚠️ 为什么需要这层：`run_checks.py` 只跑 `tools/` 下登记的文件；探针本体在 `tests/`
（与 `_iwin_probe.py`／`_hc_click_probe.py` 同族），没有这层外壳就进不了默认回归。
⛔ 本文件**不复制**探针逻辑，只做转发——判据单点仍在 `tests/_lakeboat_v2_probe.py`。

## 它守什么

C1 换图（`cg_lake_boat_scene` → `_v2.jpg`）后，`lake_boat` 的 5 个热点全部重标过。
本器把「换图 ⟹ 图/接线/坐标/可达」四层一致性钉成常驻门禁：

1. 站点 `cg` 与 `images_cg` 定义同向 `_v2.jpg`，且**文件真实存在**（按 `YYZA/game/` 解析）
2. 三处下游同批改（`images_cg` / `systems/stage` / `systems/gallery`）——⛔ 只改一处＝半修
3. 旧图保留（回退点）
4. 5 个热点在标注表全覆盖
5. 5 热点命中区零重叠（120px）
6. **真机**进勘验屏无 traceback，且运行时 cg/热点齐备、image 可解析
7. **真机** 5 个热点 `hotspot_pos()` 均落在屏内（＝玩家点得到的实质判据）

⚠️ **不把「屏树按钮数」当判据**：探针 context 里屏树懒构建（实测 children=1），
数不到按钮是环境限制而非缺陷；⛔ 写成恒真断言＝假绿（判据 35gq），故只作 INFO 打印。

## 阳性对照（已验证有牙）

把 `lb_blood` 挪到 `lb_bodies` 附近 ⇒ 第 5 项立刻报
`FAIL [5] 重叠 [('lb_bodies','lb_blood',10,5)]`、rc=1；还原后全绿。
"""
import os
import subprocess
import sys

# 🔴 35nn（判据 33nn/35nn）：stdout/stderr UTF-8 护栏**必须早于任何非 GBK 输出**
#   （check_encoding_guard 核 B 实测：护栏晚于首个 print ⇒ 视为没生效）。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
PROBE = os.path.join(PROJ, "tests", "_lakeboat_v2_probe.py")


def main():
    if not os.path.exists(PROBE):
        print("⛔ 探针本体缺失：%s" % PROBE)
        return 3
    if not os.path.exists(r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"):
        print("ENV：缺 Ren'Py SDK（真机段无法进行）")
        return 3
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, PROBE], capture_output=True, env=env, timeout=600)
    out = r.stdout.decode("utf-8", "replace")
    err = r.stderr.decode("utf-8", "replace")
    sys.stdout.write(out)
    if err.strip():
        sys.stderr.write(err)
    rc = r.returncode
    if rc == 3:
        print("ENV：探针判环境不满足")
        return 3
    if rc != 0:
        print("RESULT: FAIL（rc=%d）" % rc)
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
