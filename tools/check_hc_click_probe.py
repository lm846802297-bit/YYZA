# -*- coding: utf-8 -*-
"""tools/check_hc_click_probe.py —— 勘验屏「隐性矛盾」点验探针的门禁外壳（判据 29ey·补5）

为什么要有这一层：真机探针本体在 `tests/_hc_click_probe.py`（与 `_iwin_probe.py` 等
同族，⛔ 不放进 `tools/` 当普通检查器），而 `tools/run_checks.py` 只跑
`os.path.join("tools", entry["file"])` ⇒ 要进**默认回归**就得在 `tools/` 有一个能返回
退出码的入口。本文件只做「转调 + 退出码透传」，⛔ 不复制探针逻辑（单点判据）。

退出码：0＝探针 6 组硬断言全过；1＝有断言不过；3＝环境不满足（缺 Ren'Py SDK 等，
登记表用 `env_rc: [3]` ⇒ 判 ENV、⛔ 不计 FAIL，判据 35st）。

跑法：python tools/check_hc_click_probe.py（约 40–70 s：链接副本 + lint + 真机 200 s 上限）
"""
import importlib.util
import io
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
PROBE = os.path.join(PROJ, "tests", "_hc_click_probe.py")
SDK = os.environ.get("RENPY_SDK") or r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"


def main():
    print("check_hc_click_probe：勘验屏隐性矛盾热点（点下去会发生什么）")
    print("  探针：tests/_hc_click_probe.py")

    if not os.path.exists(PROBE):
        print("FAIL 探针文件不存在：%s" % PROBE)
        return 1
    if not os.path.exists(SDK):
        print("ENV 找不到 Ren'Py SDK：%s（设 RENPY_SDK 或装 8.5.3 SDK）" % SDK)
        return 3

    spec = importlib.util.spec_from_file_location("_hc_click_probe", PROBE)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as e:
        print("FAIL 探针模块加载失败：%r" % (e,))
        return 1

    try:
        rc = mod.run_probe()
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("FAIL 探针执行异常：%r" % (e,))
        return 1
    return int(rc)


if __name__ == "__main__":
    sys.exit(main())
