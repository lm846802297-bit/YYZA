# -*- coding: utf-8 -*-
"""P1 修复：团队层判据「单一事实源」化。

问题（实证）：
  1. 团队层 qualityGates(5) / blockedConditions(5) / reviewRules(8) / workflow(5)
     全是内嵌判据，与专家层「指针」策略不一致 ⇒ 双源必漂。
     实证：主理人那句已被删掉尾巴「不得因赶工牺牲前三条」（旧版有、新版无）。
  2. 已实测（会话 067643a2 @12:20 system 51,860 字符）：
     qualityGates / blockedConditions / reviewRules / workflow **全部进入模型上下文**；
     而 constraints 与 outputFormat **0 次命中** ⇒ P2 结论：constraints 不进上下文。

做法（不是简单替换，避免丢内容）：
  ① 先把团队层这 4 个字段的**完整原文**下沉进 SKILL.md 新建章节
     「十一、团队层判据（单一事实源）」——因为实测这 4 段在 SKILL.md/playbook 中
     **一条都不存在**，直接指针化会把判据整段丢掉。
  ② 再由 JSON 侧改成指针（2 条：质量门槛与阻塞、复核与流程），指向该章节。
  ③ 保留 reviewRules 中属于「系统默认」的 3 条（那是 DEFAULT_TEAM_INTERNAL_RULES
     的原文，删了反而不符平台预期，且不构成判据双源）。

约束：
  - qualityGates ≤16×420｜blockedConditions ≤12×420｜reviewRules/workflow ≤16×520
  - 单条 ≤320 字符的**不适用于**团队层这 4 个字段（它们用 420/520）
用法：
  python fix_team_rules_p1.py --dry-run
  python fix_team_rules_p1.py --apply
"""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFG = Path.home() / ".box-agent" / "config" / "expert-profiles.json"
SKILL = ROOT / ".dsh" / "skills" / "game-dev-expert-team" / "SKILL.md"
MARK = "## 十一、团队层判据（单一事实源）"

POINTER_GATES = (
    "质量门槛与阻塞判据：见 `.dsh/skills/game-dev-expert-team/SKILL.md` "
    "§十一 的「质量门槛」「阻塞条件」两节，以文件为准、此处不复述。"
)
POINTER_FLOW = (
    "复核规则与工作流：见 `.dsh/skills/game-dev-expert-team/SKILL.md` "
    "§十一 的「复核规则」「工作流」两节，以文件为准、此处不复述。"
)


def build_section(team):
    gates = team.get("qualityGates") or []
    blocked = team.get("blockedConditions") or []
    review = team.get("reviewRules") or []
    workflow = team.get("workflow") or []

    # 复核规则里属于平台默认的三条，不重复登记（它们不是本团判据）
    defaults = {
        "非极小任务必须按团长拆题、成员产出、复核、最终交付的方式执行。",
        "最终回复需要展示“专家动作”或等价团队执行段落，让用户看到成员分别产出了什么。",
        "所需技能或工具不可用时，必须标记阻塞或降级边界，不要静默变成普通问答。",
    }
    review_core = [s for s in review if s not in defaults]

    L = [
        "",
        MARK,
        "",
        "> 🔴 **本节的地位**：这四组规则原先直接写在客户端 `expert-profiles.json` 里，",
        "> 与专家层的「判据唯一事实源＝skill 文件」策略不一致（双源必漂）。",
        "> 2026-10-25 P1 修复：**原文下沉到本节，JSON 侧只留指针**。",
        "> ⛔ 改这四组规则 ⇒ 只改本节，不要去改 JSON。",
        "",
        "### 11.1 质量门槛（qualityGates）",
        "",
    ]
    L += [f"{i}. {s}" for i, s in enumerate(gates, 1)]
    L += ["", "### 11.2 阻塞条件（blockedConditions）", ""]
    L += [f"{i}. {s}" for i, s in enumerate(blocked, 1)]
    L += ["", "### 11.3 复核规则（reviewRules）", ""]
    L += [f"{i}. {s}" for i, s in enumerate(review_core, 1)]
    L += ["", "### 11.4 工作流（workflow）", ""]
    L += [f"{i}. {s}" for i, s in enumerate(workflow, 1)]
    L += [
        "",
        "> ⚠️ 平台默认的三条团队内部规则（团长拆题/展示专家动作/工具不可用须标阻塞）",
        "> 不在本节重复登记——它们由客户端 `DEFAULT_TEAM_INTERNAL_RULES` 自动注入。",
        "",
    ]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    for p in (CFG, SKILL):
        if not p.exists():
            print("缺文件:", p)
            return 2

    data = json.loads(CFG.read_text(encoding="utf-8"))
    team = data["teams"][0]

    # ---------- ① 先确保 SKILL.md 里有 §十一 ----------
    skill_raw = SKILL.read_bytes()
    skill_txt = skill_raw.decode("utf-8")
    has_section = MARK in skill_txt
    new_section = build_section(team)

    print("SKILL.md 已有 §十一:", has_section)
    print("\n= = = 将追加进 SKILL.md 的内容 = = =")
    print(new_section)

    # ---------- ② JSON 侧指针化 ----------
    old_gates = team.get("qualityGates") or []
    old_blocked = team.get("blockedConditions") or []
    old_review = team.get("reviewRules") or []
    old_workflow = team.get("workflow") or []

    print("\n= = = JSON 侧改动 = = =")
    print(f"qualityGates     {len(old_gates)} 条 -> 1 条指针")
    print(f"blockedConditions{len(old_blocked)} 条 -> 1 条指针（与质量门槛合并同一条）")
    print(f"reviewRules      {len(old_review)} 条 -> 3 条（仅保留平台默认）+ 1 条指针")
    print(f"workflow         {len(old_workflow)} 条 -> 1 条指针")

    if args.dry_run:
        print("\n（dry-run，未落盘）")
        return 0

    # ---------- 写 SKILL.md（保留原行尾） ----------
    crlf = b"\r\n" in skill_raw
    bak = SKILL.with_name(SKILL.name + ".bak_p1fix_20261025")
    if not bak.exists():
        shutil.copy2(SKILL, bak)
        print("\n备份 SKILL.md ->", bak.name)

    if not has_section:
        sep = "\r\n" if crlf else "\n"
        body = new_section.replace("\n", sep)
        txt = skill_txt
        if not txt.endswith(sep):
            txt += sep
        txt += body
        tmp = SKILL.with_name(SKILL.name + ".p1fix.tmp")
        tmp.write_bytes(txt.encode("utf-8"))
        tmp.replace(SKILL)
        print("SKILL.md 已追加 §十一  (行尾 %s)" % ("CRLF" if crlf else "LF"))

    # ---------- 写 JSON ----------
    team["qualityGates"] = [POINTER_GATES]
    team["blockedConditions"] = [POINTER_GATES]
    keep = [s for s in old_review if s in {
        "非极小任务必须按团长拆题、成员产出、复核、最终交付的方式执行。",
        "最终回复需要展示“专家动作”或等价团队执行段落，让用户看到成员分别产出了什么。",
        "所需技能或工具不可用时，必须标记阻塞或降级边界，不要静默变成普通问答。",
    }]
    team["reviewRules"] = keep + [POINTER_FLOW]
    team["workflow"] = [POINTER_FLOW]

    cbak = CFG.with_name(CFG.name + ".bak_p1fix_20261025")
    if not cbak.exists():
        shutil.copy2(CFG, cbak)
        print("备份配置 ->", cbak.name)

    out = json.dumps(data, ensure_ascii=False, indent=2)
    tmp = CFG.with_name(CFG.name + ".p1fix.tmp")
    tmp.write_text(out, encoding="utf-8", newline="\n")
    tmp.replace(CFG)
    print("配置已落盘  大小:", CFG.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
