#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_python_undefined.py —— `tools/check_python_undefined.py` 的**沙箱阳性对照**（判据 35dh④／35ek）

⭐ 立项理由：本筛查器 2026-10-16 补了「死代码 label 豁免」（判据 35lc v2·地面真值 jump/call=0），
   改动后必须有**可重跑的阳性对照**证明它没被豁免逻辑放走（否则 `check_gate_controls.py` ②/③ 长期红灯）。

⛔ 不写真实工程文件：经 `tools/ctrl_gate_common.py` 复制到 OS 临时目录沙箱，**只改副本**。

🔴 为什么挑 `YYZA/game/script/d0_detective.rpy` 当宿主：
    实测该文件含大量 `$` 行、语义干净 ⇒ 沙箱基线 rc=0（零候选），
    注入 1 处未定义裸引用 ⇒ rc=1，判据干净。

🔴 为什么必须**全库镜像**（2026-10-21 修，判据 35oy 同族）：
    本门禁三处 `os.walk(GAME)` **全库扫描**（collect_defined / collect_reachable_labels / main）。
    早期只镜像 2 个文件（d0_detective + gallery）⇒ 沙箱「已定义 store 名」由 4773 塌到 285
    ⇒ 冒出 11 个**假候选**（add_ink / chapter_autosave / letter_seen / mark_mm_unlocked ——
    真仓库里都有定义，只是定义在未镜像的文件里）⇒ **基线 rc=1 永不通过**
    ⇒ 驱动器在「基线不干净」处提前 return，**连 md5 零改动断言都走不到**。
    ⇒ 现按 `ctrl_branch_n3_unwritten.py` 的现成先例：`_all_rpy()` 枚举全部 .rpy。

注入 1 处（沙箱内）：
    往 `YYZA/game/script/d0_detective.rpy` 追加一条 `$` 行引用全库未定义名
    ⇒ 期望出现在 triage 清单 `[zzz_ctrl_probe_python]` 且 rc=1。

预期命中（按 **输出文本子串**判定，判据 35es②）：
    "zzz_ctrl_probe_python"   # 候选名出现在清单里

用法：python tools/ctrl_python_undefined.py    （退出码：0＝对照成立／1＝抓不到）
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "check_python_undefined.py"
def _all_rpy():
    """枚举全库 .rpy 作镜像面 —— 本门禁三处 `os.walk(GAME)` 全库扫描，
    只镜像少数文件会让「已定义 store 名」基数塌陷 ⇒ 假候选 ⇒ 基线永不通过。
    （先例：`ctrl_branch_n3_unwritten.py:53` 同款；驱动器只复制 .rpy 文本，成本可控。）"""
    out = []
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "YYZA", "game")
    for root, sub, fs in os.walk(base):
        sub[:] = [x for x in sub if x not in (".git", "__pycache__", "cache", "saves")]
        for f in fs:
            if f.endswith(".rpy") and ".bak" not in f:
                out.append(os.path.relpath(os.path.join(root, f), 
                                           os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                           .replace("\\", "/"))
    return sorted(out)


FILES = _all_rpy()
INJECTIONS = [{
    "rel": "YYZA/game/script/d0_detective.rpy",
    "append": (
        # ⚠️ 三个坑（全库镜像后才露出来，此前都被「基线假红」遮着）：
        #  ① label 必须**可达**（有 jump）：否则被 ⑤「全库 jump/call=0」死代码豁免吞掉；
        #  ② 🔴 **label 名 ≠ 测试函数名**：`collect_defined()` 会把 `label NAME:` 的 NAME
        #     也收进「已定义」集 ⇒ 若两者同名，那个"未定义"调用会变成"已定义"，永不命中
        #     （实测：`zzz_ctrl_probe_python 在 defined 里？ True`）；
        #  ③ 被调用的名字必须**只在这里出现**，否则被别处的定义/赋值救掉。
        "label zzz_ctrl_probe_label:\n"
        "    $ zzz_undefined_fn_call()\n"
        "    return\n"
        "\n"
        "label zzz_ctrl_reach_label:\n"
        "    jump zzz_ctrl_probe_label\n"
    ),
}]
EXPECT = ["zzz_undefined_fn_call"]

if __name__ == "__main__":
    # 自证：注入宿主必须在镜像面里（否则注入落空 ⇒ 对照静默假绿）
    _host = INJECTIONS[0]["rel"]
    assert _host in FILES, "注入宿主 %r 不在镜像面 FILES 里（%d 个）" % (_host, len(FILES))
    # 🔴 自证：注入文本必须含 jump（否则被「死代码豁免」吞掉 ⇒ 对照静默变绿）
    _inj = INJECTIONS[0]["append"]
    assert "jump zzz_ctrl_probe_label" in _inj, (
        "注入文本缺少 jump ⇒ 目标 label 全库不可达 ⇒ 被门禁 ⑤ 死代码豁免吞掉，对照会静默变绿")
    # 🔴 label 名 ⛔ 不可与被调用的未定义名相同（否则被 label 声明收进 defined 集）
    assert "zzz_undefined_fn_call:" not in _inj and "label zzz_undefined_fn_call" not in _inj, (
        "label 名与未定义函数名同名 ⇒ 门禁把 label 名当『已定义』⇒ 永不命中（实测踩过）")
    print("镜像面：%d 个 .rpy（全库，因本门禁 os.walk(GAME) 全库扫描）" % len(FILES))
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS, expect=EXPECT,
                         note="违规＝$ 行引用了一个全库未定义的函数名"))
