#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照（沙箱）：tools/check_brain_kg.py —— 7 枪，一枪只打一条判据（判据 35ek）。

⭐ 本件由来（2026-10-26 普查复核 · task-4）：`docs/03_质检与审计/已解析未断言字段普查_20261026.md`
   §四 第 202 行把本器的 `id`／`state`／`audit`／`gate`／`keys`（5 条）判为「普查判据的误报」
   （理由：本器不用 `ck()`，用 `problems.append(…)` ＋ `sys.exit(1 if problems)` 判红）。
   ⇒ 以**证伪**为前提逐条实测，结论（详见每枪 NOTE）：

   ① `state`／`audit`／`gate` 缺 day／`keys` 空／必需字段缺项 —— **真有牙**（注入 ⇒ rc=1 且打印自己的问题行）。
   ② `id` —— ⚠️ **普查判据在这里判错了**，它确实有缺口（不是「写法不同」）：
      · `id` 唯一性：`dup` 算出来后**只打印、从不 append 进 problems** ⇒ 重复 id 静默放过
        （而本文件 docstring 第 3 行明写「id 唯一性」＝宣称的判据没牙）；
      · `id` 为空 / 非 `KG_` 前缀：条目被块切分**整条跳过**（一个字段都不查、rc 也不变）
        ⇒ 静默假绿通道。
      ⇒ 两条都已按本器风格补成 `problems.append(…)`（进退出码），本件 1／2 枪就是给它们上的锁。
      与 bird_spoiler 的 3 条不同：那 3 条确属普查误报（值已被字面量等值断言），本器的 `id` 不是。

用法：python tools/ctrl_brain_kg.py   （退出码 0＝7 枪全部成立／1＝有枪打不红或基线不干净）
⛔ 沙箱式：门禁＋数据镜像到 OS 临时目录，只改沙箱副本，真实工程零触碰（判据 35je）。
"""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# 🔴 check_brain_kg.py 支持 `YYZA_BRAIN_KG` 环境变量覆盖数据路径（供临时探针用）。
#   若调用本对照的 shell 里恰好带着该变量 ⇒ 沙箱门禁会去读**真实**数据文件
#   ⇒ 注入无效＝对照空转（与判据 35jf 同族）。⇒ 本件启动即清掉它。
os.environ.pop("YYZA_BRAIN_KG", None)

GATE = "check_brain_kg.py"
DATA = "YYZA/game/systems/ai_brain/brain_knowledge.rpy"


def _block(src_lf, kid):
    """从真源现取某条目的完整 dict 块（`{` … `},`）—— 判据 35kq：锚点从文件复制，⛔ 不手抄。

    返回**纯 LF**文本：ctrl_gate_common 的注入器会按目标文件行尾再把 old/new 对齐
    （见其 `_eol_fix` docstring），所以这里不必保留 CRLF。
    """
    lines = src_lf.splitlines(True)
    head = '"id": "%s"' % kid
    for i, ln in enumerate(lines):
        if ln.strip() == "{" and i + 1 < len(lines) and head in lines[i + 1]:
            for j in range(i + 1, len(lines)):
                if lines[j].strip() == "},":
                    return "".join(lines[i:j + 1])
    raise SystemExit("[ctrl_brain_kg] 块定位失败（数据表结构变了？）：%s" % kid)


def _mut(blk, old, new, tag):
    """块内定点替换；锚点未命中 ⇒ 显式失败（⛔ 不静默产出空转注入）。"""
    if old not in blk:
        raise SystemExit("[ctrl_brain_kg] 块内锚点未命中（%s）：%r" % (tag, old[:70]))
    out = blk.replace(old, new, 1)
    if out == blk:
        raise SystemExit("[ctrl_brain_kg] 注入为空操作（%s）" % tag)
    return out


def _guns(src_lf):
    """7 枪：每枪 ＝ 一个条目块 ＋ 一处注入 ⇒ 只应打红它自己那条问题行。"""
    b1 = _block(src_lf, "KG_kisarazu_001")   # constant 蓝灯条目（state/audit/gate/keys/content 齐备）
    b2 = _block(src_lf, "KG_kisarazu_002")   # 第二个条目 —— 只用来造「重复 id」
    b3 = _block(src_lf, "KG_kisarazu_003")   # 第三个条目 —— 只用来造「id 为空」
    return [
        # ── ① id 唯一性（本轮补进退出码的那条）──
        ({"rel": DATA, "old": b2,
          "new": _mut(b2, '"id": "KG_kisarazu_002"', '"id": "KG_kisarazu_001"', "dup-id")},
         ["KG_kisarazu_001 DUPLICATE id"],
         "id 重复（002 改成 001）⇒ DUPLICATE id"),
        # ── ② id 为空 ⇒ 条目被整条跳过（扫描面异常，本轮补）──
        ({"rel": DATA, "old": b3,
          "new": _mut(b3, '"id": "KG_kisarazu_003"', '"id": ""', "empty-id")},
         ["被跳过全部分项检查"],
         "id 置空（003）⇒ 扫描面异常（条目被跳过）"),
        # ── ③ state 非法值 ──
        ({"rel": DATA, "old": b1,
          "new": _mut(b1, '"state": "constant"', '"state": "bogus_state"', "state")},
         ["KG_kisarazu_001 BAD state bogus_state"],
         "state 非法值（constant→bogus_state）"),
        # ── ④ audit 非法值 ──
        ({"rel": DATA, "old": b1,
          "new": _mut(b1, '"audit": "OK"', '"audit": "MAYBE"', "audit")},
         ["KG_kisarazu_001 audit=MAYBE"],
         "audit 非法值（OK→MAYBE）"),
        # ── ⑤ gate 缺 day（只留 flags）──
        ({"rel": DATA, "old": b1,
          "new": _mut(b1, '"gate": {"day": 1, "flags": []}', '"gate": {"flags": []}', "gate")},
         ["KG_kisarazu_001 gate without day"],
         "gate 缺 day（去掉 day 只留 flags）"),
        # ── ⑥ keys 为空列表 ──
        ({"rel": DATA, "old": b1,
          "new": re.sub(r'"keys": \[[^\]]*\]', '"keys": []', b1, count=1)},
         ["KG_kisarazu_001 EMPTY keys"],
         "keys 空（整表置 []）"),
        # ── ⑦ 必需字段缺 content（证 required 循环本身有牙 —— 它是普查给 `id` 记功的唯一依据）──
        ({"rel": DATA, "old": b1,
          "new": re.sub(r'\n[ \t]+"content": "[^\n]*",',
                        '\n            # [ctrl 注入] content 字段整行删除', b1, count=1)},
         ["KG_kisarazu_001 MISSING field content"],
         "必需字段缺 content（required 循环有无牙）"),
    ]


if __name__ == "__main__":
    _src = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "YYZA", "game", "systems", "ai_brain", "brain_knowledge.rpy"),
                   encoding="utf-8", newline="").read().replace("\r\n", "\n")
    _guns_list = _guns(_src)
    rc_all = 0
    for inj, exp, note in _guns_list:
        # 基线侧：problems 段打印 "(none)" ＝ 基线零问题（状态标记分水岭，防空转·判据 35lx）。
        # ⚠️ 本器不打 "[OK ]" 行，唯一可用的基线标记就是 (none)；配合 base_rc=0 双证。
        rc = run_control(gate=GATE,
                         files=[DATA],
                         injections=[inj],
                         expect=exp,
                         base_rc=0,
                         base_expect=["(none)"],
                         mut_rc=1,
                         note=note)
        if rc != 0:
            rc_all = rc
    if rc_all == 0:
        print("\u2705 对照成立：%d/%d 枪逐一打红对应问题行（check_brain_kg 非常绿摆设）"
              % (len(_guns_list), len(_guns_list)))
    sys.exit(rc_all)
