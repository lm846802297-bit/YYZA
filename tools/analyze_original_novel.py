#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
analyze_original_novel.py — novel-deconstruction-pro 透镜 E（游戏开发）数据管道

原作：脚本/原作/有翼之暗.md（麻耶雄嵩，桐野醉译，8790 行）
产出：outputs/novel_deconstruction/stats.json + report.md

量化指标（全部可复现，供改编工程引用）：
  1. 章节骨架：10 章 × 节，每章/节字数
  2. 对话密度：每章引号内字符 / 总汉字（决定游戏台词量）
  3. 角色出场矩阵：章 × 角色（决定立绘/名牌需求与出场节奏）
  4. 关键要素词分布：道具/地点/机关（决定线索系统与 BG 需求）
  5. 伏笔显式词：SET/PAY 逐章统计
  6. 章末钩子：末 120 字切片（节奏健康度）
"""
from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


import json
import os
import re
from datetime import datetime

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(PROJ, "脚本", "原作", "有翼之暗.md")
OUT = os.path.join(PROJ, "outputs", "novel_deconstruction")

# 主角：玩家操作香月，第一人称叙述（见 data/characters.rpy 注释 L11）
PROTAGONIST = "香月"

# 角色短名词典（原作叙述常用短称；今镜家成员用名号）
CHARS = [
    "香月", "木更津", "麦卡托", "伊都", "有马", "畝傍", "菅彦", "静马",
    "雾绘", "夕颜", "椎月", "日纱", "绢代", "多侍摩", "万里绘", "加奈绘",
    "辻村", "堀井", "中森", "山部", "河原町",
]

# 关键要素词：地点 / 道具 / 机关 / 概念
ELEMENTS = {
    "地点": ["苍鸦城", "教堂", "地牢", "地下室", "温室", "书房", "走廊",
             "回廊", "大门", "仓库", "餐厅", "客厅", "玄关", "庭院"],
    "道具": ["断头台", "勒克纳诺瓦", "恐吓信", "唱片", "钥匙", "十字架",
             "圣经", "剪刀", "刀刃", "面具", "手记", "信件", "照片", "镜子"],
    "机关": ["尸体", "斩首", "凶手", "真相", "嫌疑", "证词", "不在场",
             "密室", "陷阱", "谜题", "告白", "推理", "投票", "审判"],
}

# 伏笔显式词（与 story-engine ForeshadowLedger 词表一致）
SET_W = ["埋下伏笔", "埋下", "埋伏笔", "留下一句", "留下线索", "留下伏笔", "埋线"]
PAY_W = ["回收伏笔", "呼应", "揭开", "真相大白", "兑现", "揭开谜底", "原来如此"]

HAN = re.compile(r"[\u4e00-\u9fff]")
# 对话：中日欧三种引号
DIALOG_RES = [re.compile(r"“([^”]{1,400})”"),
              re.compile(r"「([^」]{1,400})」")]


def load() -> str:
    raw = open(SRC, "rb").read()
    for enc in ("utf-8", "gb18030", "utf-16"):
        try:
            t = raw.decode(enc)
            break
        except Exception:
            continue
    else:
        raise RuntimeError("编码探测失败")
    # 坑1：\r 残留切断跨行词（SOP 避坑铁律 1）
    t = re.sub(r"\r", "", t)
    return t


def split_chapters(text: str):
    """按 ### 第N章 切章，保留章内节标题位置。返回 [(章名, 正文)]。"""
    pat = re.compile(r"^###\s*(第[一二三四五六七八九十]+章[^\n]*)\n", re.M)
    marks = list(pat.finditer(text))
    out = []
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append((m.group(1).strip(), text[start:end]))
    return out


def dialog_chars(body: str) -> int:
    n = 0
    for r in DIALOG_RES:
        n += sum(len(m.group(1)) for m in r.finditer(body))
    return n


def analyze_chapter(title: str, body: str) -> dict:
    han = len(HAN.findall(body))
    dg = dialog_chars(body)
    secs = re.findall(r"^####\s*(第\d+节)\n", body, re.M)
    sec_bodies = re.split(r"^####\s*第\d+节\n", body, flags=re.M)[1:]

    chars = {c: body.count(c) for c in CHARS if body.count(c) > 0}
    elems = {k: {w: body.count(w) for w in ws if body.count(w) > 0}
             for k, ws in ELEMENTS.items()}
    fs = {"SET": sum(body.count(w) for w in SET_W),
          "PAY": sum(body.count(w) for w in PAY_W)}
    # 章末钩子：末 120 汉字
    tail = HAN.sub(lambda m: m.group(0), body)
    tail = tail[-160:].replace("\n", " ").strip()
    tail = re.sub(r"\s+", " ", tail)

    return {
        "title": title,
        "chars": han,
        "dialog_chars": dg,
        "dialog_ratio": round(dg / max(1, han), 3),
        "sections": secs,
        "n_sections": len(secs),
        "characters": chars,
        "char_total": sum(chars.values()),
        "elements": elems,
        "foreshadow": fs,
        "tail_hook": tail[:120],
    }


def main():
    os.makedirs(OUT, exist_ok=True)
    text = load()
    chapters = split_chapters(text)
    stats = {"generated": datetime.now().isoformat(timespec="seconds"),
             "source": "脚本/原作/有翼之暗.md",
             "protagonist": PROTAGONIST,
             "chapters": []}
    for t, b in chapters:
        c = analyze_chapter(t, b)
        stats["chapters"].append(c)

    tot = sum(c["chars"] for c in stats["chapters"])
    stats["total"] = {
        "n_chapters": len(stats["chapters"]),
        "n_sections": sum(c["n_sections"] for c in stats["chapters"]),
        "chars": tot,
        "dialog_chars": sum(c["dialog_chars"] for c in stats["chapters"]),
        "dialog_ratio": round(sum(c["dialog_chars"] for c in stats["chapters"])
                              / max(1, tot), 3),
        "fs_SET": sum(c["foreshadow"]["SET"] for c in stats["chapters"]),
        "fs_PAY": sum(c["foreshadow"]["PAY"] for c in stats["chapters"]),
        "chars_in_play": sorted(
            CHARS, key=lambda c: -sum(
                x["characters"].get(c, 0) for x in stats["chapters"])),
    }
    json.dump(stats, open(os.path.join(OUT, "stats.json"), "w",
                          encoding="utf-8"), ensure_ascii=False, indent=2)

    # 控制台摘要
    print(f"原作拆解：{tot} 字 / {stats['total']['n_chapters']} 章 / "
          f"{stats['total']['n_sections']} 节 / 对话比 {stats['total']['dialog_ratio']}")
    print(f"伏笔显式词：SET {stats['total']['fs_SET']} / PAY {stats['total']['fs_PAY']}")
    print(f"\n{'章节':<14}{'字数':>7}{'对话比':>8}{'节':>4}{'角色数':>7}{'SET':>5}{'PAY':>5}")
    for c in stats["chapters"]:
        print(f"{c['title']:<14}{c['chars']:>7}{c['dialog_ratio']:>8}"
              f"{c['n_sections']:>4}{len(c['characters']):>7}"
              f"{c['foreshadow']['SET']:>5}{c['foreshadow']['PAY']:>5}")
    print("\n角色出场总频次 TOP10:")
    for name in stats["total"]["chars_in_play"][:10]:
        n = sum(x["characters"].get(name, 0) for x in stats["chapters"])
        print(f"  {name:<6}{n:>6}")
    print(f"\n[done] {os.path.join(OUT, 'stats.json')}")


if __name__ == "__main__":
    main()
