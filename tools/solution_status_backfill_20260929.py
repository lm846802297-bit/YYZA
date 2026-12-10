#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""solution_status_backfill_20260929.py —— 121 卡初筛 + 157 卡裁定 回写卡库 md（一次执行工具）

回写两批（仅改【实装】行，保持「载体=X ｜ 挂点=Y ｜ 门控=Z ｜ 驱动=W ｜ 状态=S」行格式）：

【批 A】初筛 hit_L（60 张，prescreen JSON verdict == "hit_L"）——L 引用全落在剧本
    「原作位置」标注区间内 = 该解答引用的原作段落已改编进剧本：
      挂点: 「随案层陈词段（未逐条审计）」 → 「随案层陈词段（L 对齐·2026-09-29 初筛）」
      状态: 「预设⏸(未审计——正向解答多已随 L 层陈词呈现，待逐条核实)」 → 「已实装(随案陈词·2026-09-29 初筛)」

【批 B】157 张「待实装设计」（主人裁定：统一降级，手帐 only、设计有意不投剧本）：
      挂点: 「待实装设计」 → 「—（手帐 only）」
      状态: 「预设⏸(未审计)」或「预设⏸」 → 「预设⏸（手帐 only·设计有意不投剧本）」
    ※ 157 张复核 0 张真解候选（layer=0），标注不影响 hs_visible（无 ⛔，手帐仍可见）。
    ※ 状态枚举校验（check_hypothesis_cards）：新串含「已实装」/「预设⏸」前缀，合规。
    ※ 「预设⏸（手帐 only…」不再被「状态=预设⏸(?=｜|$)」二次命中（lookahead 排除）。

安全：改前逐个 md 备份 .bak_20260929_prescreen；只命中【实装】行；输出变更统计 JSON。
"""


import json
import re
import shutil
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIBS = [
    ("U1", ROOT / "脚本/真相圣经/有翼之暗_伪解答库.md"),
    ("U2", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-2.md"),
    ("U3", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-3.md"),
    ("U4", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-4.md"),
    ("U5", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-5.md"),
    ("U6", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-6.md"),
    ("U7", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-7.md"),
    ("P",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库_P系列.md"),
]
PRE = ROOT / "docs/_work/solution_prescreen_20260929.json"
OUT_LOG = ROOT / "docs/_work/solution_backfill_20260929.json"
CARD = re.compile(r"^####\s+(.+?)\s*｜\s*(.+)$")

# ---- 批 A / 批 B 的精确替换串 ----
A_MOUNT_OLD = "随案层陈词段（未逐条审计）"
A_MOUNT_NEW = "随案层陈词段（L 对齐·2026-09-29 初筛）"
A_STATUS_OLD = "预设⏸(未审计——正向解答多已随 L 层陈词呈现，待逐条核实)"
A_STATUS_NEW = "已实装(随案陈词·2026-09-29 初筛)"
B_MOUNT_OLD = "待实装设计"
B_MOUNT_NEW = "—（手帐 only）"
B_STATUS_OLD1 = "预设⏸(未审计)"
B_STATUS_OLD2 = "预设⏸"
B_STATUS_NEW = "预设⏸（手帐 only·设计有意不投剧本）"
# 带括号的全角写法（王码 habit：旧文有「预设⏸(未审计)」半角括号；也兼容全角右括号）
B_STATUS_OLD1B = "预设⏸（未审计）"


def card_sid_from_title(title_full):
    sid = re.sub(r"^U\d-", "", title_full.split("·")[0].strip())
    m5 = re.search(r"（(P5-b)）", title_full)
    if m5:
        sid += "（" + m5.group(1) + "）"
    return sid


def main():
    pre = json.loads(PRE.read_text(encoding="utf-8"))
    hit_keys = {k for k, v in pre.items() if v.get("verdict") == "hit_L"}
    print(f"批 A hit_L 卡: {len(hit_keys)}")

    stats = {"A_hit": 0, "B_all": 0, "files": {}}
    for alias, path in LIBS:
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        bak = str(path) + ".bak_20260929_prescreen"
        shutil.copy2(path, bak)
        changed_lines = 0
        file_A = 0
        i = 0
        while i < len(lines):
            m = CARD.match(lines[i])
            if m:
                title_full = m.group(1).strip()
                key = f"{alias}-{card_sid_from_title(title_full)}"
                j = i + 1
                while j < len(lines) and not lines[j].startswith("####") and not lines[j].startswith("## "):
                    ln = lines[j]
                    new = ln
                    if ln.strip().startswith("【实装】"):
                        is_A = key in hit_keys
                        is_B = "待实装设计" in ln
                        if is_A:
                            if A_MOUNT_OLD in new:
                                new = new.replace(A_MOUNT_OLD, A_MOUNT_NEW)
                            if A_STATUS_OLD in new:
                                new = new.replace(A_STATUS_OLD, A_STATUS_NEW)
                            file_A += 1
                        elif is_B:
                            new = new.replace(B_MOUNT_OLD, B_MOUNT_NEW)
                            if B_STATUS_OLD1 in new:
                                new = new.replace(B_STATUS_OLD1, B_STATUS_NEW)
                            elif B_STATUS_OLD1B in new:
                                new = new.replace(B_STATUS_OLD1B, B_STATUS_NEW)
                            else:
                                new = re.sub(r"状态=预设⏸(?=｜|$)",
                                             "状态=" + B_STATUS_NEW, new)
                        if new != ln:
                            lines[j] = new
                            changed_lines += 1
                    j += 1
                i = j
                continue
            i += 1
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="")
        stats["A_hit"] += file_A
        stats["files"][alias] = {"changed_lines": changed_lines, "bak": str(bak)}
        print(f"  {alias}: 变更行 {changed_lines}（其中 A_hit {file_A}）")

    # 批 B 统计（全库扫描【实装】行含待实装设计的个数——含主库 9）
    b_all = 0
    for alias, path in LIBS:
        if not path.exists():
            continue
        t = path.read_text(encoding="utf-8")
        b_all += sum(1 for ln in t.splitlines() if "手帐 only" in ln)
    stats["B_all"] = b_all
    OUT_LOG.parent.mkdir(parents=True, exist_ok=True)
    OUT_LOG.write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✅ 完成：A_hit 卡改 {stats['A_hit']} 张；「手帐 only」标注存续行 {b_all}（≈ 批 B 157 张）")
    print(f"变更日志: {OUT_LOG.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())