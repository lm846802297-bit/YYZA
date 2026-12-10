# -*- coding: utf-8 -*-
"""生成《有翼之暗》九席专家团 · 客户端可导入配置包。

字段依据（原文取自 C:\\Program Files\\raccoon-ai\\resources\\app.asar）：
  EXPERT_SHARE_SCHEMA_VERSION = 1
  manifest = {schemaVersion, packageType:'expert_team', exportedAt, exportedBy,
              name, payload:{team, experts}, dependencies:{skills:[]}}
  normalizeStoredExpertTeam: leader 必需；members 去重且排除团长
  remapTeamMembersToImportedExperts: orchestration 存在时对
      stages[].owner 与 workstreams[].memberId 都做无保护 .map
      ⇒ 两个数组必须同时存在，否则导入即抛错
  PROFILE_ID_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/

用法：python build_package.py [--check]
"""
import json
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "config.json"
OUT_ZIP = HERE / "有翼之暗九席_专家团配置包.zip"
OUT_MANIFEST = HERE / "manifest.json"
OUT_EXPERTS = HERE / "experts.json"

SCHEMA_VERSION = 1
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

# normalizeStored* 的真实截断上限：超出会被静默截断，所以先自检再打包
LIM = {
    "name": 120,
    "role": 640,
    "description": 1000,
    "starterPrompt": 1000,
    "teamPersona": 1200,
    "outputFormat": 1400,
    "list_len": 520,
    "member_instr_len": 320,
    "member_instr_max": 8,
    "gates_max": 16,
    "gates_len": 420,
    "blocked_max": 12,
    "blocked_len": 420,
    "workflow_max": 16,
}


def _len(s):
    return len(s or "")


def check_expert(e, errs):
    eid = e.get("id", "")
    if not ID_RE.match(eid or ""):
        errs.append("专家 id 非法（须小写字母数字连字符）：%r" % eid)
    for key in ("name", "role", "description", "starterPrompt", "outputFormat"):
        if not e.get(key):
            errs.append("[%s] 缺字段 %s" % (eid, key))
        elif _len(e[key]) > LIM[key]:
            errs.append("[%s] %s 超长 %d > %d" % (eid, key, _len(e[key]), LIM[key]))
    rules = e.get("visibleRules") or []
    if len(rules) > 16:
        errs.append("[%s] visibleRules 条数 %d > 16" % (eid, len(rules)))
    for i, r in enumerate(rules):
        if _len(r) > 320:
            errs.append("[%s] visibleRules[%d] 超长 %d > 320" % (eid, i, _len(r)))
    if e.get("defaultSkills"):
        errs.append("[%s] defaultSkills 必须留空（技能名须界面勾选）" % eid)


def check_team(t, expert_ids, errs):
    if not t.get("leader"):
        errs.append("团队缺 leader（客户端强制要求团长）")
        return
    leader = t["leader"]
    if leader.get("id") == "":
        errs.append("leader.id 为空")
    if leader.get("id") not in expert_ids:
        errs.append("leader.id %r 不在专家清单内" % leader.get("id"))
    if _len(leader.get("role")) > LIM["role"]:
        errs.append("leader.role 超长")
    li = leader.get("instructions") or []
    if len(li) > LIM["member_instr_max"]:
        errs.append("leader.instructions 条数 %d > 8" % len(li))
    for i, s in enumerate(li):
        if _len(s) > LIM["member_instr_len"]:
            errs.append("leader.instructions[%d] 超长 %d > 320" % (i, _len(s)))

    members = t.get("members") or []
    seen = set()
    for m in members:
        mid = m.get("id")
        if mid == leader.get("id"):
            errs.append("members 含团长 id（会被过滤）：%r" % mid)
        if mid in seen:
            errs.append("members id 重复：%r" % mid)
        seen.add(mid)
        if m.get("sourceExpertId") not in expert_ids:
            errs.append("member %r 的 sourceExpertId 不在专家清单内" % mid)
        mi = m.get("instructions") or []
        if len(mi) > LIM["member_instr_max"]:
            errs.append("member %r instructions 条数 %d > 8" % (mid, len(mi)))
        for i, s in enumerate(mi):
            if _len(s) > LIM["member_instr_len"]:
                errs.append("member %r instructions[%d] 超长" % (mid, i))

    for key in ("name", "description", "teamPersona", "starterPrompt", "outputFormat"):
        if not t.get(key):
            errs.append("团队缺字段 %s" % key)
        elif _len(t[key]) > LIM[key]:
            errs.append("团队 %s 超长 %d > %d" % (key, _len(t[key]), LIM[key]))

    wf = t.get("workflow") or []
    if len(wf) > LIM["workflow_max"]:
        errs.append("workflow 条数 %d > 16" % len(wf))
    for i, s in enumerate(wf):
        if _len(s) > LIM["list_len"]:
            errs.append("workflow[%d] 超长 %d > 520" % (i, _len(s)))

    for key, maxn, maxl in (
        ("qualityGates", LIM["gates_max"], LIM["gates_len"]),
        ("blockedConditions", LIM["blocked_max"], LIM["blocked_len"]),
        ("reviewRules", 16, LIM["list_len"]),
        ("visibleRules", 16, LIM["list_len"]),
    ):
        arr = t.get(key) or []
        if len(arr) > maxn:
            errs.append("%s 条数 %d > %d" % (key, len(arr), maxn))
        for i, s in enumerate(arr):
            if _len(s) > maxl:
                errs.append("%s[%d] 超长 %d > %d" % (key, i, _len(s), maxl))

    orch = t.get("orchestration") or {}
    stages = orch.get("stages")
    ws = orch.get("workstreams")
    if not isinstance(stages, list) or not stages:
        errs.append("orchestration.stages 缺失或为空（导入 remap 会直接抛错）")
    if not isinstance(ws, list) or not ws:
        errs.append("orchestration.workstreams 缺失或为空（导入 remap 会直接抛错）")

    legal = set(expert_ids)
    for s in stages or []:
        if s.get("owner") not in legal:
            errs.append("stage %r 的 owner %r 不在团队 id 内" % (s.get("title"), s.get("owner")))
        for key in ("title", "goal", "deliverable"):
            if not s.get(key):
                errs.append("stage %r 缺 %s" % (s.get("id"), key))
    for w in ws or []:
        if w.get("memberId") not in legal:
            errs.append("workstream %r 的 memberId %r 不在团队 id 内" % (w.get("title"), w.get("memberId")))


def build():
    cfg = json.loads(SRC.read_text(encoding="utf-8"))
    experts = cfg["experts"]
    team = cfg["team"]
    errs = []

    ids = [e.get("id") for e in experts]
    if len(set(ids)) != len(ids):
        errs.append("专家 id 重复")
    for e in experts:
        check_expert(e, errs)
    check_team(team, set(ids), errs)

    if errs:
        print("自检未通过，共 %d 项：" % len(errs))
        for x in errs:
            print("  -", x)
        return 1

    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    manifest = {
        "schemaVersion": SCHEMA_VERSION,
        "packageType": "expert_team",
        "exportedAt": now,
        "exportedBy": "officev3",
        "name": team["name"],
        "payload": {"team": team, "experts": experts},
        "dependencies": {"skills": []},
    }

    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_EXPERTS.write_text(json.dumps(experts, ensure_ascii=False, indent=2), encoding="utf-8")

    readme = (
        "# %s\n\n本包为《有翼之暗》开发专用专家团配置包，含 1 个团长 + 9 个成员专家。\n\n"
        "## 导入方式\n\n在能力中心点击「导入配置包」，选择本 ZIP。manifest.json 是完整机器配置。\n\n"
        "## 依赖\n\n无内置技能；如需技能请在界面按需勾选。\n"
    ) % team["name"]
    preview = "<!doctype html><meta charset='utf-8'><title>%s</title><h1>%s</h1><p>%s</p>" % (
        team["name"],
        team["name"],
        team["description"],
    )

    with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        z.writestr("preview.html", preview)
        z.writestr("README.md", readme)

    print("自检通过：专家 %d 个，成员 %d 个，阶段 %d 步" % (len(experts), len(team["members"]), len(team["orchestration"]["stages"])))
    print("已生成：", OUT_ZIP.name, "(%.1f KB)" % (OUT_ZIP.stat().st_size / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(build())
