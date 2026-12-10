# -*- coding: utf-8 -*-
"""
[2026-10-14] 订正需求说明书：CG1 实际 10-04 只入了库、并未挂接（10-14 才补挂）
＋ 新增 §十·补 L。用 wb_io 落盘（示范第二次）。
"""
import io
import os
import sys

sys.path.insert(0, os.path.join(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）", "tools"))
from wb_io import read_norm, write_checked

DOC = (r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\docs\06_美术需求"
       r"\觉醒系统_美术音频需求说明书_v2核验修订_20261003.md")

text, eol, raw = read_norm(DOC)
print("eol=%r 行数=%d" % (eol, text.count("\n") + 1))

OLD_ROW = ("| B6/B7、CG1/CG2 | ✅ **已于 10-04 入库并挂接**：B7 `bg_infinite_mirror`（P16/P17）、"
           "CG1 `cg_shattered_mirror`、CG2 `cg_mastermind_vision`（P17，**纯城景俯瞰·无人物**"
           "——绕开了 CG2 原构图的语义矛盾） |")
NEW_ROW = ("| B6/B7、CG2 | ✅ **已于 10-04 入库并挂接**：B7 `bg_infinite_mirror`（P16/P17）、"
           "CG2 `cg_mastermind_vision`（P17，**纯城景俯瞰·无人物**——绕开了 CG2 原构图的语义矛盾） |\n"
           "| CG1 `cg_shattered_mirror` | ⚠️ **10-04 只入了库、并未挂接**（`images_cg.rpy:277` 有定义、"
           "全库**零 `scene`/`show` 调用**＝死资产 523KB）⇒ 🔴 **10-14 补挂入 P16** 并入画廊，见 §十·补 L |")

n = text.count(OLD_ROW)
print("订正行锚点命中 =", n)
if n != 1:
    raise SystemExit("FATAL 锚点 %d" % n)
text = text.replace(OLD_ROW, NEW_ROW, 1)

# ---- 追加 §十·补 L（插在文末签名块之前）
SEC_L = "\n".join([
    "",
    "### §十·补 L：CG1 碎镜挂入 P16 ＋ 落盘安全闸（2026-10-14 · EVA）",
    "",
    "#### 一、CG1 `cg_shattered_mirror`：从死资产到 P16 高潮视觉锚点",
    "",
    "**取证**：该 CG 523KB，`images_cg.rpy:277` 有定义，但**全库零 `scene`/`show` 调用**——",
    "即 §十 原表写的「已于 10-04 入库并挂接」**与实测不符**（只入了库）。本轮已就地订正。",
    "",
    "**图况**（已目视）：金框里一面碎裂的镜，每块碎片映出宅内不同场景（拱廊／楼梯／门口／雾中），",
    "中心蛛网状辐射。与觉醒链镜像意象（`bg_infinite_mirror`／`bg_mirror_room_3d`）同源。",
    "",
    "**挂入位置**（P16 献祭者）：`bg_infinite_mirror` → `ambience_heartbeat` → `pause 2.5` →",
    "**【CG1 碎镜 + 碎裂声】** → 头句台词「你把香月读成了主谋。」",
    "",
    "| # | 决策 | 依据 |",
    "|---|---|---|",
    "| 1 | 挂 P16 而非 P17 | P17 已有 `cg_mastermind_vision` 作 climax；P16 画面最弱（原用复用的 `cg_p2_atmo_05_chapel_candle`） |",
    "| 2 | ⛔ 不加 pause | **零时长成本**，不破坏 P16 既有 37.0s 节奏与音乐驻留 |",
    "| 3 | 视觉逻辑 | 递归镜像 → **碎裂（每块碎片一个读法）** → 「你读出了另一个人」，构图与台词互文 |",
    "| 4 | 碎裂声复用 `sfx_glass_shatter.ogg` | P15 S2 已在用；语义不同（薄冰 vs 镜面）可复用，不新造资产 |",
    "| 5 | 同时入画廊 | CG_CATALOG「碎镜回廊」＋ `unlock_cg` 埋点（听到/看到才解） |",
    "| 6 | ⛔ 非自拟文本 | 只加 `scene` 画面，判据 35gp 射程（台词/旁白/自陈/环境描写）不覆盖 ⇒ 合规 |",
    "",
    "**验收**：`epilogue.rpy` 2453→**2458**（+5）｜lint rc=0｜R 挂点零漂移｜verify EXIT=0｜"
    "⭐ 首次用 `tools/wb_io.py` 的 `write_checked()` 落盘（`expect_delta` 强校验＋自动 `.bak`＋"
    "写完 `git diff --numstat` 自检）。",
    "",
    "#### 二、落盘安全闸（机制化，判据 35ic）",
    "",
    "本轮我自己的落盘脚本连出 3 个 bug、2 个真落了盘（双重 CRLF 转换致整文件假 diff／"
    "边遍历边插行致内存炸 9886 万行）⇒ 把防线做进机制：",
    "",
    "| 件 | 作用 |",
    "|---|---|",
    "| `tools/wb_io.py` | `read_norm` 读出即 normalize；`write_checked` 写后**强制校验失败即回滚**；`splice_lines` 倒序插行 |",
    "| `tools/check_write_guard.py` | 门禁：会写盘却无自检的脚本 ⇒ 违规（已登记 `checkers.json`，102 个） |",
    "| `tools/ctrl_write_guard.py` | 阳性对照（人造只写不检，必须被列违规） |",
    "| `tools/test_wb_io.py` | 常驻对抗测试 **8/8** |",
    "| `.githooks/pre-commit` 门控 B | 改了基线覆盖的生产文件必须同步行数基线（判据 35z/35hg 机制化） |",
    "",
    "⚠️ **门控 B 首版正则写死列数，导致 `drift_files` 恒空、打印「✅ 放行」却什么都没查**——",
    "已修（只锚「文件路径 + 同行 ⚠ 漂移」），并用真拦截测试复验（exit 1、列出涉事文件）。",
    "同族判据 35fu/35fw：**检查器自身失效还报绿，比报红危险得多**。",
    "",
    "---",
    "",
])

anchor = "*v2 修订："
i = text.find("\n" + anchor)
if i < 0:
    raise SystemExit("FATAL 找不到签名块")
text = text[:i] + "\n" + SEC_L + text[i + 1:]

sig_j = "*§十·补 J：2026-10-14 · EVA · Act1／Act4 环境音落地 ＋ C6 复核结论（**碰 §Q-04② 裁定，不动**）*"
sig_k = ("*§十·补 K：2026-10-14 · EVA · 通道实测改判——`audio` 通道在本环境不发音（真机四组对照）"
         "⇒ PATTERN 三处环境音 `play audio` 改 `play sound`，改后复验 PASS*")
sig_l = ("*§十·补 L：2026-10-14 · EVA · CG1 碎镜挂入 P16＋入画廊（零时长成本）"
         "＋ 落盘安全闸机制化（wb_io／check_write_guard／pre-commit 门控 B）*")
if sig_k in text and sig_l not in text:
    text = text.replace(sig_k, sig_k + "\n" + sig_l, 1)
    print("签名行已补 L")
elif sig_l in text:
    print("签名行 L 已存在")
else:
    raise SystemExit("FATAL 找不到签名行 K")

write_checked(DOC, text, eol, backup_tag="shattered_doc",
              must_contain=("§十·补 L", "碎镜回廊", "wb_io.py"),
              must_not_contain=("CG1/CG2 | ✅ **已于 10-04 入库并挂接**：B7 `bg_infinite_mirror`（P16/P17）、"
                                "CG1 `cg_shattered_mirror`、",))
print("\n完成")
