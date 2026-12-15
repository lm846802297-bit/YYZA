# -*- coding: utf-8 -*-
"""gen_w_series.py -- 文件22.5 W系列（跨单元组合）Markdown -> RPY 生成与漂移检查。

数据源：脚本/真相圣经/有翼之暗_真相圣经_开发版.md §6.3 文件22 · 22.5「跨单元组合：
不同案不同凶手（W 系列）」。产物：YYZA/game/data/w_series.rpy 的四个常量——
  W1_CHAIN       连锁清算链（P7-b 可证伪版）：有序链，7 环（U-1~U-7）
  W2_SEGMENTS    分段接力（21.5 推荐主线）：设计/执行/补终 三段
  W3_PROFILE     双核并新型（⚠️ 支线档案）
  W4_CONVERGENCE 终局收敛律（结构性统计，非解）
按 §6.9.2.4 契约：玩家 UI 远期（DLC 立项时），当前只做数据层 + AI 注入。
默认只读打印；--write-rpy 写生成物；--check 检查运行时与生成器一致（防手改漂移）。

独立一等矩阵化见「文件 26 · 连锁清算矩阵（W 系列 · 方向链 7×12）」——
本生成器是其数据层的生成工具；矩阵定义见 脚本/真相圣经/有翼之暗_连锁清算矩阵_文件26_20260930.md。
"""

from __future__ import annotations

import argparse
import re
import ast
from pathlib import Path
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "YYZA/game/data/w_series.rpy"

# W1 连锁清算链（22.5 W1 骨架原文）：
#   畝傍杀 U-1 → 静马杀畝傍（U-2）→ X 杀静马（U-3）→ …… → 最后一人被杀或自刎（U-7）
# 归因：每个凶手在作案之后被下一个凶手杀死；方向＝"后案死者是前案凶手"。
# killer 的死期＝某个**更晚**的案（22.4 时间反演），不要求紧邻 N+1。
# evidence：22.5 原文未给逐环行号的不编造（[]＝骨架级，可证伪结构本身是资产）。
W1_CHAIN_SOURCE = [
    {"unit": "U-1", "day": 1, "killer": "畝傍", "evidence": ["L1617"],
     "label": "畝傍杀伊都·有马（行凶于前夜 3:00–4:00）",
     "victim": "有马"},
    {"unit": "U-2", "day": 3, "killer": "静马", "evidence": ["L3693"],
     "label": "静马杀畝傍（山部目击上楼·黑色旅行包）",
     "victim": "畝傍"},
    {"unit": "U-3", "day": 4, "killer": "X（待指认·须死于更晚的案）", "evidence": [],
     "label": "X 杀静马（浴室·死后斩首）",
     "victim": "静马"},
    {"unit": "U-4", "day": 4, "killer": "X（待指认·须死于更晚的案）", "evidence": ["R22"],
     "label": "X 杀多侍摩（开棺案·一月前毒毙·斩首现于本案）",
     "victim": "多侍摩"},
    {"unit": "U-5", "day": 5, "killer": "X（待指认·须死于更晚的案）", "evidence": [],
     "label": "X 杀双子（湖心小船）",
     "victim": "双子"},
    {"unit": "U-6", "day": 6, "killer": "X（待指认·须死于更晚的案）", "evidence": ["L6430"],
     "label": "X 杀「日纱」（头置 LP 唱片）",
     "victim": "日纱"},
    {"unit": "U-7", "day": 7, "killer": "链条终点·最后一人", "evidence": [],
     "label": "终点：最后一人被杀或自刎",
     "victim": "最后"},
]

# W2 分段接力（22.5 W2 原文）：
#   多侍摩（设计）→ 香月（执行 U-2～U-6）→ 装置／共犯（补 U-7）＝21.5 推荐主线
W2_SEGMENTS_SOURCE = [
    {"segment": "设计", "who": "多侍摩", "covers": ["U-1", "U-2", "U-3", "U-4", "U-5"],
     "evidence": ["R22"], "note": "R-1 接力规则：死者生前布置，执行者不必在场（Q3/P4 成立的技术原因）"},
    {"segment": "执行", "who": "香月", "covers": ["U-2", "U-3", "U-4", "U-5", "U-6"],
     "evidence": ["Q3"], "note": "21.5 推荐主线中段；对应 Q3 分段接力（已有 Q3／T2，此处量化）"},
    # 🔴 2026-10-10 对齐文件26 设计（L173/L286/L306）：
    #   「U-7 补位方案待核；P10 装置假说不作为当前已确认实现」
    #   「U-7 的补位不再由 P10 装置假说承担」
    #   ⇒ 原写 evidence=["P10"]、who="装置／共犯" 已作废（生成器落后于设计）
    # ⭐ 2026-11-08 剧情侧核补裁定（主人点名核补）：
    #   「待核」＝圣经现行裁定、**非未竟事项**——文件26 §26.6.2「U-7 补位仍开放，
    #   只有在装置／共犯方案完成原作支点与物理可行性复核后才能重新进入正式实现」＋
    #   §26.6.3「U-7 是黑洞：三终局同时收束（菅彦/雾绘/麦卡托），链条在此断裂」＋
    #   圣经 §22.5「U-7 补位与 P10 均待核，暂不宣称 100%」＋ (U-7,1香月) 终⚠＝香月无法覆盖。
    #   U-7 三终局无原作 L 行号（头注「不编造」）⇒ evidence=[] 为现行正确态。
    {"segment": "补终（待核）", "who": "待定（装置／共犯假说不实装）", "covers": ["U-7"],
     "evidence": [], "note": "U-7 补位待核＝已核设计开放（2026-11-08，文件26 §26.6.2/3）；P10 不作为运行时证据"},
]

# W3 双核并新型（22.5 W3 原文）：两个独立动机源并行作案，互不知情
W3_PROFILE_SOURCE = {
    "name": "双核并新型",
    "status": "warn",
    "verdict": "⚠️ 支线（假设数高）",
    "note": "两个独立动机源并行作案，互不知情（如日纱位为『藏』、香月为『继承』）——"
            "与 M-23『三人三心型』同源，但此处是**并行**而非轮演",
    "evidence": ["M-23"],
}

# W4 终局收敛律（22.5 W4 原文·结构性发现，非解）：
#   单人 ✅ 数随死亡推进收敛；首尾交集法则；全七单元均 ✅ 者＝无
W4_CONVERGENCE_SOURCE = {
    "name": "终局收敛律",
    "status": "structural",
    "single_ok_by_unit": {"U-1": 4, "U-2": 7, "U-3": 5, "U-4": 7, "U-5": 7, "U-6": 6, "U-7": 3},
    "first_last": {
        "U1∩U7(ok)": ["日纱位"],
        "U1∩U7(ok_warn)": ["日纱位", "夕颜"],
        "all7(ok_warn)": ["夕颜", "日纱位", "宫古"],
        "all7(ok)": [],
    },
    "no_omnipotent_solver": True,
    "inferences": [
        "唯一首尾自洽的单人解＝日纱位（L4 官方答案 36% 覆盖率的结构性原因）",
        "没有任何单一活人能 ✅ 覆盖全部七单元 → 量化确认 21.3『没有全能解』",
        "夕颜是唯一『全七单元可用且首尾皆通』的非日纱位角色 → Q9 结构上比此前估计更强",
    ],
    "evidence": ["21.3", "22.8.2", "16.8"],
}


def constants():
    return {
        "W1_CHAIN": W1_CHAIN_SOURCE,
        "W2_SEGMENTS": W2_SEGMENTS_SOURCE,
        "W3_PROFILE": W3_PROFILE_SOURCE,
        "W4_CONVERGENCE": W4_CONVERGENCE_SOURCE,
    }


def _fmt(value, indent):
    """把 Python 值渲染成 RPY 字面量（缩进敏感，供写回用）。"""
    import json
    inner = json.dumps(value, ensure_ascii=False, indent=4)
    pad = " " * indent
    inner = inner.replace("\n", "\n" + pad)
    return inner


def rpy_blocks():
    """把各常量渲染成 RPY 字面量块（行首 4 空格缩进；用 pprint 保证
    True/False/None 是合法 Python——JSON 的 true/false 在 Ren'Py 里会 NameError）。"""
    import pprint
    out = {}
    for name, value in constants().items():
        lines = pprint.pformat(value, indent=4, width=100).split("\n")
        out_lines = ["    %s = %s" % (name, lines[0])]
        for ln in lines[1:-1]:
            out_lines.append("    " + ln)
        out_lines.append("    " + lines[-1])
        out[name] = "\n".join(out_lines) + "\n"
    return out


def _locate(lines, name):
    """返回常量 NAME 的 (start, end) 行号（行首深度计数闭合；
    支持单行常量 `NAME = [...]`——pprint 小结构可能压成一行）。"""
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith("    %s = [" % name) or ln.startswith("    %s = {" % name):
            start = i
            break
    if start is None:
        raise ValueError("w_series.rpy 里找不到 %s" % name)
    depth = 0
    end = start
    for j in range(start, len(lines)):
        for ch in lines[j]:
            if ch in "[{":
                depth += 1
            elif ch in "]}":
                depth -= 1
        if depth == 0:
            return start, j
        end = j
    raise ValueError("%s 常量未闭合" % name)


def extract_runtime():
    """按行深度计数解析各常量（兼容嵌套 dict/list，避免闭合括号歧义）。"""
    lines = RUNTIME.read_text(encoding="utf-8").split("\n")
    result = {}
    for name in constants():
        start, end = _locate(lines, name)
        body = "\n".join(lines[start:end + 1]).split("=", 1)[1].strip()
        result[name] = ast.literal_eval(body)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-rpy", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    src = constants()
    print("W系列生成物：%s（W1=%d 环 / W2=%d 段）" % (
        "、".join(src), len(src["W1_CHAIN"]), len(src["W2_SEGMENTS"])))

    if args.write_rpy:
        # 🔴 2026-10-10 修行尾：原用 read_text/write_text ——
        #   `read_text()` 把 CRLF 归一成 \n，而 `write_text()` 在 Windows
        #   默认按 `os.linesep` 写成 **CRLF** ⇒ **每次重写都把纯 LF 文件变成 CRLF**
        #   （实测：HEAD 是 CRLF=0 纯 LF，重写后变 CRLF=150）。
        #   ✅ 改为**探测原文件行尾**并沿用 ＋ `newline=""`（项目红线：按原行尾回写）。
        raw = RUNTIME.read_bytes()
        _n_crlf = raw.count(b"\r\n")
        _n_lf = raw.count(b"\n")
        eol = "\r\n" if (_n_lf > 0 and _n_crlf == _n_lf) else "\n"
        text = raw.decode("utf-8").replace("\r\n", "\n")
        lines = text.split("\n")
        blocks = rpy_blocks()
        # 从后往前替换，避免行号漂移
        spans = [(name, _locate(lines, name)) for name in blocks]
        for name, (start, end) in sorted(spans, key=lambda x: -x[1][0]):
            new_block = blocks[name].rstrip("\n").split("\n")
            lines[start:end + 1] = new_block
        with open(RUNTIME, "w", encoding="utf-8", newline="") as f:
            f.write(eol.join(lines))
        print("已写回 %s（eol=%s）" % (RUNTIME, "CRLF" if eol == "\r\n" else "LF"))

    if args.check:
        runtime = extract_runtime()
        for name, value in src.items():
            if value != runtime.get(name):
                print("DRIFT: 常量 %s 与生成器不一致" % name)
                raise SystemExit(1)
        print("PASS: 运行时 W系列常量与生成器一致（%s）" % "、".join(src))
        return 0
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
