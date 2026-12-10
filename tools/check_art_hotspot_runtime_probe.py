# -*- coding: utf-8 -*-
"""tools/check_art_hotspot_runtime_probe.py —— 真机热点命中几何探针的 tools/ 外壳（2026-11-16）

为什么要有这一层：探针本体在 `tests/_art_hotspot_runtime_probe.py`，而
`tools/run_checks.py` 只跑 `tools/<file>` ⇒ 没有这层就进不了 `--slow` 回归。
本文件只做「转调 + 退出码透传」，⛔ 不复制探针逻辑（单点判据，先例
`check_hc_click_probe.py` / `check_lakeboat_v2_probe.py`）。

它验什么（与静态 `check_art_hotspot_coords.py` 分工）：
  · 静态器：执行单 §八 ↔ `investigation_sites.rpy` 的坐标/线索契约。
  · 本探针：`investigation_sites.rpy` → 真机 `investigation` 屏的 **120×120 命中区**。
    5 现场 / 10 个 H/R 热点：左上角 = 比例×当前分辨率−60；命中区完整在屏；
    同现场零重叠；并用 `renpy.test.testmouse` 在中心发真实 MOUSEMOTION/DOWN/UP，
    验证 10/10 点击都被路由到对应的 `site_id/hotspot`（动作入口换成记录器，
    ⛔ 不执行剧情动作）。
  · 附加 `ossuary.obs_bloodstain`：二周目 + H16/H10/H06 才可见，真鼠标点击命中；
    一周目 / 缺 H06 必须不可见且不路由（门控判据复用 `hidden_contradiction_hotspot_state`）。

✅ 2026-11-16 主人裁定：tier 升 `closeout`（不是 `slow`）。
退出码：0=PASS｜1=FAIL｜3=ENV（缺 Ren'Py SDK / 建链失败）。
跑法：python tools/check_art_hotspot_runtime_probe.py
      python tools/check_art_hotspot_runtime_probe.py --mutate-offset  # 阴性对照，期望 rc=1
"""
import os
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
PROBE = os.path.join(PROJ, "tests", "_art_hotspot_runtime_probe.py")
SDK = os.environ.get("RENPY_SDK") or r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"


def main():
    print("check_art_hotspot_runtime_probe：§八 5 现场/10 热点 + ossuary 隐性矛盾")
    print("  探针：tests/_art_hotspot_runtime_probe.py")

    if not os.path.exists(PROBE):
        print("FAIL 探针文件不存在：%s" % PROBE)
        return 1
    if not os.path.exists(SDK):
        print("ENV 找不到 Ren'Py SDK：%s（设 RENPY_SDK 或装 8.5.3 SDK）" % SDK)
        return 3

    cmd = [sys.executable, PROBE] + sys.argv[1:]
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("PYTHONUTF8", "1")
    rc = subprocess.call(cmd, cwd=PROJ, env=env)
    return int(rc)


if __name__ == "__main__":
    sys.exit(main())
