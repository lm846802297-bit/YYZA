#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_b_family_cards.py —— 从总集 §20.3 生成「B 系 41 族 · 428 条」卡库。

## 背景（P3④ 定案 · 丰富度优先）
`P3四项_定案_20261009.md` ④：
  · 红线 #8「B 系族级不逐条」的**三条理由全部针对「A 文档不该复制」**
    （三判据不适用／双份维护漂移／文档膨胀）——⛔ 没有一条说游戏不该呈现；
  · ⇒ **游戏侧逐条做**（428 条全量），进档案页「解答」的**只读区**。

## 数据源
`脚本/真相圣经/有翼之暗_解答总集与合理性检验.md` §20.3（L4892 起）
  格式：`### U1-M（26 条）` + `| **U1-M1** | 遗产／继承顺位 |`

## 输出
`YYZA/game/data/b_family_cards.rpy`（供档案页消费）

## ⛔ 纪律
  · **不进卡牌提交流**（B 系是陈述层，不是归因层解答——分区呈现）；
  · ⛔ 零分母（⛔ 不显示"428 条中的 N 条"）；
  · ⛔ 不给"正确答案"（B 系是外部穷举的候选）；
  · 中文 .rpy：纯 LF。
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "脚本/真相圣经/有翼之暗_解答总集与合理性检验.md"
OUT = ROOT / "YYZA/game/data/b_family_cards.rpy"

# 族码 → 人类可读名（据总集 §20.4 表头与各族标题）
FAM_NAMES = {
    "E": "事件与手法",
    "F": "物证与比拟",
    "G": "场景与时机",
    "M": "动机",
    "P": "现象",
    "S": "人物",
    "T": "结构类型",
    "W": "WHY（为何如此）",
}

HEADER = '''# ============================================================================
# data/b_family_cards.rpy —— B 系 41 族 · {n} 条（外部改编项目的陈述级穷举）
#                                          （P3④ 定案 · 2026-10-09 · 丰富度优先）
# ----------------------------------------------------------------------------
# ★ 定位：**档案页「解答」的只读索引层**。
#   ⛔ **不进卡牌提交流**——B 系是「陈述级说法」（怎么运／为何涂／选哪个房间…），
#      ⛔ 不是「归因层解答」（谁是真凶）。这是**分区呈现**，不是删减。
#
# ★ 为什么逐条做（P3④ 定案）：
#   红线 #8「B 系族级不逐条」的三条理由**全部针对「A 文档不该复制」**——
#     ① 三判据对"运头用什么容器"无意义（A 的否证判据不适用陈述层）
#     ② B 已在维护，A 复制必漂移（**文档双份维护**问题）
#     ③ A 会膨胀到 7000+ 行（**文档可读性**问题）
#   ⇒ ⛔ 没有一条说「游戏不该呈现」。故游戏侧逐条做。
#
# ★ 数据源：`脚本/真相圣经/有翼之暗_解答总集与合理性检验.md` §20.3
#   ⛔ 手改无效——改内容请改总集 §20.3，然后重跑
#     `python tools/gen_b_family_cards.py`
#
# ⛔ 宪法边界：
#   · **零分母**——⛔ 不显示"428 条中的 N 条"、无进度比；
#   · ⛔ **不给"正确答案"**（B 系是外部穷举的候选，⛔ 不是本作内容）；
#   · 只读（⛔ 无提交入口）。
# ============================================================================

init python:

    ## 族级索引：{族码: {"unit": 单元, "code": 族码, "name": 族名, "count": 条数}}
    B_FAMILIES = {families}

    ## 条目全集：[{"id","name","unit","fam","fam_name","fam_label"}, ...]
    B_FAMILY_ITEMS = {items}

    def b_family_list():
        """返回族列表（按单元 + 族码排序），供档案页族级区渲染。"""
        _out = []
        for _k in sorted(B_FAMILIES.keys(), key=lambda x: (B_FAMILIES[x]["unit"], x)):
            _f = B_FAMILIES[_k]
            _out.append((_k, _f["unit"], _f["code"], _f["name"], _f["count"]))
        return _out

    def b_items_of_family(fam_key):
        """返回某族的全部条目（供下钻）。"""
        return [_it for _it in B_FAMILY_ITEMS if _it["fam_label"] == fam_key]

    def b_search_items(query):
        """搜索条目（编号 + 名称，模糊匹配，任一关键词命中即算）。

        ⚠️ 与 archive_search 同型匹配规则（标题+正文）；此处仅编号+名称。
        ⛔ 返回列表不显示"命中 N 条"（零分母）。
        """
        _q = (query or "").strip()
        if not _q:
            return []
        _kws = [k for k in _q.split() if k]
        if not _kws:
            return []
        _out = []
        for _it in B_FAMILY_ITEMS:
            _hay = _it["id"] + " " + _it["name"]
            if any(_k in _hay for _k in _kws):
                _out.append(_it)
        return _out
'''


def parse():
    text = SRC.read_text(encoding="utf-8")
    m = re.search(r"^### 20\.3", text, re.M)
    if not m:
        return [], []
    start = m.start()
    m2 = re.search(r"^### 20\.4", text[m.end():], re.M)
    end = m.end() + (m2.start() if m2 else len(text) - m.end())
    sec = text[start:end]

    families, items = [], []
    # 族节：`### U1-M（26 条）`
    for fm in re.finditer(r"^###\s+(U\d+)-([A-Z])\s*[（(](\d+)\s*条[）)]", sec, re.M):
        unit, code, cnt = fm.group(1), fm.group(2), int(fm.group(3))
        fam_label = f"{unit}-{code}"
        fam_name = FAM_NAMES.get(code, code)
        families.append({
            "key": fam_label, "unit": unit, "code": code,
            "name": fam_name, "count": cnt,
        })
        # 该族段落到下一个 ### 为止
        seg_start = fm.end()
        nxt = re.search(r"^###\s+", sec[seg_start:], re.M)
        seg_end = seg_start + (nxt.start() if nxt else len(sec) - seg_start)
        seg = sec[seg_start:seg_end]
        for im in re.finditer(r"\|\s*\*\*([A-Za-z0-9\-]+)\*\*\s*\|\s*([^|]+?)\s*\|", seg):
            items.append({
                "id": im.group(1).strip(),
                "name": im.group(2).strip(),
                "unit": unit, "fam": code,
                "fam_name": fam_name, "fam_label": fam_label,
            })
    return families, items


def py_literal(obj, indent=8):
    """把 dict/list 序列化为 Ren'Py/Python 字面量（缩进友好）。"""
    import json
    return json.dumps(obj, ensure_ascii=False, indent=indent)


def main():
    families, items = parse()
    print(f"解析：族 {len(families)} 个 ｜ 条目 {len(items)} 条")
    if not families:
        print("⛔ 零命中——检查总集 §20.3 的族标题格式")
        return 1

    # 族 dict：{key: {...}}
    fam_dict = {}
    for f in families:
        fam_dict[f["key"]] = {
            "unit": f["unit"], "code": f["code"],
            "name": f["name"], "count": f["count"],
        }

    text = HEADER.replace("{n}", str(len(items))) \
                 .replace("{families}", py_literal(fam_dict, 8)) \
                 .replace("{items}", py_literal(items, 8))
    OUT.write_text(text, encoding="utf-8", newline="")
    print(f"✅ 已写入 {OUT.name}")
    print(f"   族 {len(fam_dict)} ｜ 条目 {len(items)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
