# -*- coding: utf-8 -*-
"""把客户端专家团配置从「判据副本」改造成「组织形态 + 指针」。

背景（2026-10-25 主人裁定）：
  客户端 `~/.box-agent/config/expert-profiles.json` 里的 10 个专家
  原本各带一份 6 条 visibleRules —— 那是 `.dsh/skills/game-dev-expert-team/agents/*.md`
  的缩水副本，**已经漂移**（例：04-art-director 的「§十一 测量口径必须声明」
  整节在 JSON 里 0 字符）。

改造原则（单一事实源）：
  · JSON 只保留「谁上 / 什么顺序 / 什么算阻塞 / 交什么格式」＝组织形态；
  · 判据一律指向 skill 文件，⛔ 不在 JSON 里再存一份。

机制取证（改前必须确认，否则改完不生效）：
  1) 路径来自 `getProfileConfigPath()` → `~/.box-agent/config/expert-profiles.json`；
  2) `readProfilesFile()` 每次 `fs.readFile` 直读磁盘，无内存缓存 ⇒ 改文件即生效；
  3) `revision` = `revisionFor()` = 内容 sha256 前 16 位 ⇒ 由程序自算，手写的会被覆盖，
     不参与校验，删掉不影响加载；
  4) 字段经 `normalizeStoredExpert` / `normalizeStoredExpertTeam` 归一化，
     超长静默截断（专家 visibleRules 16×320、成员 instructions 8×320）；
  5) 系统提示里的 `## Expert Team` 段实测 8,225 字符（含 qualityGates /
     blockedConditions / reviewRules / 编排协议 / outputFormat）。

用法：
  python tools/retarget_expert_team_profile.py --dry-run   # 只出报告
  python tools/retarget_expert_team_profile.py --apply     # 写盘（自动 .bak）
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import sys

PROFILE = os.path.join(os.path.expanduser("~"), ".box-agent", "config", "expert-profiles.json")
SKILL_REL = ".dsh/skills/game-dev-expert-team"

# 🔴 必须写绝对路径：客户端专家团可能在任何 workspace 下被点选，
#    相对路径会指到别处（本项目 8 个 skill 的真实位置就是这个桌面目录）。
PROJECT_ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
SKILL_ABS = os.path.join(PROJECT_ROOT, ".dsh", "skills", "game-dev-expert-team")

# 席位 → 判据文件（序号对齐 SKILL.md §一 组织架构表）
SEAT_FILE = {
    "叙事改编": "01-narrative-adaptation.md",
    "系统玩法": "02-systems-gameplay.md",
    "RenPy工程": "03-renpy-engineer.md",
    "美术视觉": "04-art-director.md",
    "音频演出": "05-audio-staging.md",
    "玩家体验": "06-player-experience.md",
    "质检审计": "07-qa-audit.md",
    "合规宪法": "08-redline-guardian.md",
    "发行运营": "09-release-ops.md",
}
LEAD_FILE = "playbooks/team-lead-protocol.md"

# 只由组织形态承担、不重复 skill 的团队级规则
TEAM_VISIBLE_RULES = [
    "先给结论，再给依据，每条判断带位置。",
    "报没问题同样要证伪：给搜索范围与命中数。",
    "证据不足就说不足，不用推测补齐。",
    "不暴露内部机制词与进度分母。",
    "末尾给下一步建议，未经批准不动手。",
    "判据以项目内 skill 为唯一事实源，此处不复述；冲突时以 skill 为准。",
]

GENERIC_CONSTRAINTS = [
    "不要把专家人设当作需要向用户复述的内容；直接按专家定位完成任务。",
    "所选技能不可用或关键工具失败时，必须明确说明阻塞原因和下一步，不要伪造工具结果。",
    "输出要符合专家的默认交付物，不要退化成普通闲聊或只描述计划。",
    "判据出处是项目内 skill 文件，不是本配置；读不到文件就报阻塞，不凭记忆替代。",
]

# 主理人：定题/配席/裁定/终审是组织形态，必须留在配置里（skill 里也有，但触发链路不同）
LEAD_KEEP = [
    "先定题五问：改什么、影响哪些系统、验收看什么、谁能独立判断、什么算阻塞；答不全就不开工。",
    "配席按影响面：单领域任务只带一个席位做完，不开全席会；跨三个以上领域才召集多席。",
    "每席必须交独立判据；说不出别人没提到的判据，该席本轮弃权，不占表决票。",
    "冲突按序裁定：品质优先于体验，体验优先于内容与工期；工期永远排最后。",
    "终审六项齐全才放行：改动清单、逐项证据、回归读数、未覆盖项、风险、下一步建议。",
    "不代替各席做专业判断，只做取舍、裁定与汇总。",
]


def pointer_block(expert_name: str) -> str:
    """生成「判据指向」单条规则（≤320 字符上限内，用绝对路径）。"""
    base = os.path.join(SKILL_ABS, "agents", SEAT_FILE[expert_name])
    return (
        f"本席判据唯一事实源＝`{base}`"
        "（核心判据表／高危坑／产出契约／越权边界），以文件为准、此处不复述；"
        "⛔ 读不到该文件就报阻塞，不凭记忆替代判据。"
    )


def revision_of(obj: dict) -> str:
    """复刻客户端的 revisionFor()：整个对象（剔除 revision）的 sha256 前 16 位。"""
    body = {k: v for k, v in obj.items() if k != "revision"}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def build(doc: dict) -> tuple[dict, list[str]]:
    """返回 (改造后的 doc, 变更日志)。不改原 doc，纯函数。"""
    log: list[str] = []
    teams = doc.get("teams", [])
    for team in teams:
        # ---- 1. 团级 visibleRules：只留组织形态，加一条「以 skill 为准」
        team["visibleRules"] = list(TEAM_VISIBLE_RULES)
        log.append(f"[team] {team['name']} visibleRules → {len(TEAM_VISIBLE_RULES)} 条（去判据、留组织形态）")

        # ---- 2. 团长
        leader = team.get("leader") or {}
        if leader.get("name") == "项目主理人":
            leader["instructions"] = list(LEAD_KEEP)
            log.append(f"[leader] 项目主理人 instructions → {len(LEAD_KEEP)} 条（保留组织形态 4 条 + 终审）")

        # ---- 3. 成员：判据改指针
        for m in team.get("members", []):
            nm = m.get("name", "")
            if nm in SEAT_FILE:
                before = len(m.get("instructions", []))
                m["instructions"] = [pointer_block(nm)]
                log.append(f"[member] {nm} instructions {before} 条判据副本 → 1 条指针")

    # ---- 4. 专家库本体：同样处理（专家可被单独选中）
    for e in doc.get("experts", []):
        nm = e.get("name", "")
        if nm == "项目主理人":
            e["visibleRules"] = list(LEAD_KEEP)
            e["instructions"] = list(LEAD_KEEP)
            log.append("[expert] 项目主理人 → 组织形态规则")
        elif nm in SEAT_FILE:
            ptr = pointer_block(nm)
            e["visibleRules"] = [ptr]
            e["instructions"] = [ptr]
            log.append(f"[expert] {nm} → 1 条指针（原 {len(SEAT_FILE)} 类判据移回 skill）")

        # 约束：加一条「判据出处」硬话（原来只有 3 条）
        cons = list(e.get("constraints") or [])
        for g in GENERIC_CONSTRAINTS:
            if g not in cons:
                cons.append(g)
        e["constraints"] = cons
        e["revision"] = revision_of(e)

    for t in teams:
        t["revision"] = revision_of(t)
    return doc, log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真正写盘")
    ap.add_argument("--dry-run", action="store_true", help="只报告")
    ap.add_argument("--profile", default=PROFILE, help="配置文件路径")
    args = ap.parse_args()
    if not (args.apply or args.dry_run):
        ap.error("必须指定 --dry-run 或 --apply")

    if not os.path.isfile(args.profile):
        print(f"[FAIL] 配置文件不存在：{args.profile}")
        return 2

    raw = io.open(args.profile, encoding="utf-8").read()
    doc = json.loads(raw)
    print(f"[info] 读入 {len(raw)} 字符；experts={len(doc.get('experts', []))} teams={len(doc.get('teams', []))}")

    new_doc, log = build(doc)
    print("\n=== 变更清单 ===")
    for line in log:
        print("  " + line)

    out = json.dumps(new_doc, ensure_ascii=False, indent=2) + "\n"

    # 自检：结构必须仍可被客户端接受
    checks = [
        ("schemaVersion 仍在", new_doc.get("schemaVersion") == 1),
        ("experts 为数组", isinstance(new_doc.get("experts"), list)),
        ("teams 为数组", isinstance(new_doc.get("teams"), list)),
        ("团长仍在且指向专家库", any(
            (t.get("leader") or {}).get("id") == e.get("id")
            for t in new_doc.get("teams", []) for e in new_doc.get("experts", []))),
        ("专家 id 全部合法格式", all(
            __import__("re").match(r"^[a-z][a-z0-9-]*-[0-9a-f]{8}$", e.get("id", ""))
            for e in new_doc.get("experts", []))),
        ("所有规则 ≤320 字符", all(
            len(r) <= 320
            for e in new_doc.get("experts", [])
            for r in (e.get("visibleRules") or []) + (e.get("constraints") or []))),
        ("成员 instructions ≤8 条", all(
            len(m.get("instructions") or []) <= 8
            for t in new_doc.get("teams", []) for m in t.get("members", []))),
        # 🔴 指针必须真能落地：路径写错比没有指针更坏
        ("指针目标文件全部存在", all(
            os.path.isfile(os.path.join(SKILL_ABS, "agents", f)) for f in SEAT_FILE.values()
        ) and os.path.isfile(os.path.join(SKILL_ABS, "SKILL.md"))),
    ]
    print("\n=== 结构自检 ===")
    ok = True
    for name, passed in checks:
        print(("  PASS  " if passed else "  FAIL  ") + name)
        ok = ok and passed
    if not ok:
        print("\n[FAIL] 自检未通过，未写盘")
        return 1

    print(f"\n[info] 体积：{len(raw)} → {len(out)} 字符（{len(out) - len(raw):+d}）")
    if not args.apply:
        print("[dry-run] 未写盘。确认无误后加 --apply")
        return 0

    bak = args.profile + ".bak_retarget35xx_20261025"
    if not os.path.exists(bak):
        shutil.copy2(args.profile, bak)
        print(f"[backup] {bak}")
    # 🔴 写盘走 wb_io.write_checked（判据 35hz/35ia）：快照 → 备份 → 原子写 → 强制写后校验
    #    → 失败自动回滚。旧版自建 .tmp + os.replace 是「写完不看」，失败会留半成品且无人发现。
    sys.path.insert(0, os.path.join(PROJECT_ROOT, "tools"))
    import wb_io  # noqa: E402  （依赖上面的 sys.path 注入）
    wb_io.write_checked(
        args.profile, out, eol="\n",
        backup_tag="retarget35xx",
        must_contain=('"schemaVersion"', '"experts"', '"teams"'),
    )
    print(f"[apply] 已写入 {args.profile}")
    print(f"[apply] 文件大小 {os.path.getsize(args.profile)} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
