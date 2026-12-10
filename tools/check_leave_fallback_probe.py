# -*- coding: utf-8 -*-
"""tools/check_leave_fallback_probe.py —— 「离开→静默补齐」真机探针的门禁外壳

同 `check_hc_click_probe.py` 的角色：真机探针本体在 `tests/_leave_fallback_probe.py`，
本文件只转调 + 透传退出码，⛔ 不复制断言逻辑（单点判据）。

退出码：0＝硬断言全过；1＝有断言不过；3＝环境不满足（缺 Ren'Py SDK / 副本建链失败）。
跑法：python tools/check_leave_fallback_probe.py（约 40–70 s：链接副本 + lint + 真机 200 s 上限）
"""
import importlib.util
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
PROBE = os.path.join(PROJ, "tests", "_leave_fallback_probe.py")
SDK = os.environ.get("RENPY_SDK") or r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"


def main():
    print("check_leave_fallback_probe：勘验屏提前离开→静默补齐 required（运行时）")
    print("  探针：tests/_leave_fallback_probe.py")

    if not os.path.exists(PROBE):
        print("FAIL 探针文件不存在：%s" % PROBE)
        return 1
    if not os.path.exists(SDK):
        print("ENV 找不到 Ren'Py SDK：%s（设 RENPY_SDK 或装 8.5.3 SDK）" % SDK)
        return 3

    spec = importlib.util.spec_from_file_location("_leave_fallback_probe", PROBE)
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
