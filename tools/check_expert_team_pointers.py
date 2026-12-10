#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_expert_team_pointers.py —— 客户端专家团「配置指针」健康门禁。

🔴 为什么需要它（2026-10-25 实测）：
  客户端专家团的 `expert-profiles.json` 已全面改为**指针式**——
  判据、交付格式、团队规则都指向项目内的 skill 文件，配置里只留一句
  「本席判据唯一事实源＝`<相对路径>`（<小节名>）」。

  指针是**静态字符串**：客户端每次读盘都直读、不校验指向是否还存在
  （原文 `readProfilesFile()` 每次 `fs.readFile`，`revision` 读时自算）。
  所以一旦下列任一情况发生，九席会**静默失能**——
  不报错，只是每席都说「读不到判据，阻塞」：

    A. 席位卡被重命名/移动/删除
    B. 席位卡里的**小节标题被改名**（指针写的是「产出契约」，文件改成「交付格式」）
    C. 项目目录改名 ⇒ 相对路径仍能解析（相对 cwd），但 **cwd 换了就不是本项目**
    D. 配置被手改成绝对路径 ⇒ 换机器/换目录即失效

核：
  ① 规模核：配置里有 10 个专家、1 个团、9 名成员（少一个就说明配置被改坏）
  ② 路径核：每条指针的 `<相对路径>` 必须**存在且是文件**
  ③ 小节核：指针括号里写的**每个小节标题**必须在该文件的 `## ` 标题里**逐字存在**
     · ⛔ 跳过 ``` 代码块内的伪标题（席位卡的「产出契约」正文本身就是 ```markdown 块，
       块里也有 `## 机制方案` 之类 ⇒ 不跳过会误判）
  ④ 绝对路径核：指针里 ⛔ 不得出现盘符／`Desktop`／`Users` 等绝对路径痕迹
     （改回绝对路径 = 换目录即九席全废，见 docs 复核文档缺陷 1）
  ⑤ 覆盖核：每个专家（除主理人）都必须有 visibleRules 指针 + outputFormat 指针
  ⑥ 阳性对照（纯内存自证）：本节标题比对、路径解析、绝对路径检测三个判定器
     对「正例/反例」都必须给对 ⇒ 防「门禁恒绿」（判据 35dh④／35ek）

退出码：0=全绿｜1=有违规（逐条点名）｜2=环境/输入缺失（配置不存在）

⛔ 只读：本器不写任何文件。
"""
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CFG = os.path.join(os.path.expanduser("~"), ".box-agent", "config", "expert-profiles.json")

# 🔴 沙箱改道（判据：阳性对照必须能在临时副本上跑，⛔ 不动真实配置/真实文件）
#    EXPERT_TEAM_CFG  ：配置路径改道
#    EXPERT_TEAM_ROOT ：项目根改道（指针按此根解析）
if os.environ.get("EXPERT_TEAM_CFG"):
    CFG = os.environ["EXPERT_TEAM_CFG"]
if os.environ.get("EXPERT_TEAM_ROOT"):
    ROOT = os.environ["EXPERT_TEAM_ROOT"]

# 指针形态：
#   判据指针  ...＝`<rel>`（<小节1>／<小节2>…），以文件为准…
#   格式指针  交付格式见 `<rel>`「<小节>」，以文件为准…
RE_RULE_PTR = re.compile(r"`([^`]+\.md)`（([^）]*(?:）[^）]*)*)），以文件为准")
RE_FMT_PTR = re.compile(r"`([^`]+\.md)`「([^」]+)」")
ABS_HINTS = ("C:\\", "C:/", "Desktop", "Users\\", "Users/", ":\\")


def section_titles(path):
    """返回该文件的标题集合（⛔ 跳过 ``` 代码块内的伪标题）。

    ⚠️ 必须收 **## 与 ### 两级**：席位卡的小节是 `## 产出契约`，
    而 SKILL.md §十一 的四个小节是 `### 11.1 质量门槛（qualityGates）`。
    只收 `##` 会把 11.x 全部漏掉 ⇒ 团队层 4 条指针被误判「小节不存在」
    （2026-10-25 实测踩过：本器首版只收 ##，误报 4 条）。
    """
    titles, in_code = [], False
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            s = ln.rstrip("\n")
            if s.strip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            if s.startswith("## "):
                titles.append(s[3:].strip())
            elif s.startswith("### "):
                titles.append(s[4:].strip())
    return titles


def is_abs_like(rel):
    """指针是否含绝对路径痕迹（换机器/换目录即失效）。"""
    return any(h in rel for h in ABS_HINTS)


def split_sections(inner):
    """把「核心判据／产出契约／⛔ 越权即失败」拆成小节名列表。"""
    parts = [p.strip() for p in re.split(r"／", inner) if p.strip()]
    return parts


# ------------------------------------------------------------------ ⑥ 自证
def self_check():
    """纯内存阳性对照：三个判定器对正例/反例都要给对。"""
    fails = []

    # 1. split_sections
    if split_sections("核心判据／产出契约") != ["核心判据", "产出契约"]:
        fails.append("split_sections 正例错")
    if split_sections("") != []:
        fails.append("split_sections 空串应得 []")

    # 2. is_abs_like
    for bad in (r"C:\Users\x\a.md", "C:/tmp/a.md", "Desktop/a.md"):
        if not is_abs_like(bad):
            fails.append(f"绝对路径反例漏判: {bad}")
    for good in (".dsh/skills/a/b.md", "docs/x.md"):
        if is_abs_like(good):
            fails.append(f"相对路径正例误判: {good}")

    # 3. section_titles 必须跳过代码块内伪标题 —— 用本仓真实席位卡验证
    probe = os.path.join(ROOT, ".dsh", "skills", "game-dev-expert-team",
                         "agents", "02-systems-gameplay.md")
    if os.path.isfile(probe):
        ts = section_titles(probe)
        if "产出契约" not in ts:
            fails.append("section_titles 漏掉真标题「产出契约」")
        if "机制方案" in ts:
            fails.append("section_titles 未跳过代码块内伪标题「机制方案」")
    else:
        fails.append("自证探针文件缺失（席位卡 02 不存在）")

    # 4. section_titles 必须同时收 ## 与 ###（2026-10-25 实测踩坑：
    #    只收 ## 会把 §十一 的 `### 11.1 …` 全漏掉 ⇒ 团队层 4 条误报）
    #    2026-11-15 下沉订正：§十一 四小节已从 SKILL.md 逐字下沉到
    #    references/子代理模板与自检.md（编号未变）⇒ 自证探针同步改指新位置。
    skill = os.path.join(ROOT, ".dsh", "skills", "game-dev-expert-team",
                         "references", "子代理模板与自检.md")
    if os.path.isfile(skill):
        st = section_titles(skill)
        if not any(t.startswith("11.1") for t in st):
            fails.append("section_titles 未收 ### 级标题（漏掉 11.1 ⇒ 团队层误报）")
        if not any("十一" in t for t in st):
            fails.append("section_titles 未收 ## 级标题（漏掉 §十一 本身）")
    else:
        fails.append("自证探针文件缺失（SKILL.md 不存在）")
    return fails


def main():
    if not os.path.isfile(CFG):
        print(f"⛔ 环境不满足：找不到配置 {CFG}")
        return 2

    with open(CFG, encoding="utf-8") as fh:
        data = json.load(fh)

    experts = data.get("experts") or []
    teams = data.get("teams") or []
    violations = []

    # ---------- ① 规模核 ----------
    print("① 规模核")
    print(f"   专家 {len(experts)} 个（期望 10）｜团 {len(teams)} 个（期望 1）")
    if len(experts) != 10:
        violations.append(f"①专家数 {len(experts)} ≠ 10")
    if len(teams) != 1:
        violations.append(f"①团数 {len(teams)} ≠ 1")
    members = (teams[0].get("members") or []) if teams else []
    if len(members) != 9:
        violations.append(f"①成员数 {len(members)} ≠ 9")

    # ---------- ②③④ 逐席指针核 ----------
    print("\n②③④ 逐席指针核")
    ptr_total = 0
    for e in experts:
        name = e.get("name", "?")
        # 判据指针
        rules = e.get("visibleRules") or []
        m = RE_RULE_PTR.search(rules[0]) if rules else None
        if not m:
            if name != "项目主理人":
                violations.append(f"⑤{name}: 缺 visibleRules 判据指针")
            else:
                print(f"   {name:9s} — 无判据指针（主理人，预期）")
        else:
            rel, inner = m.group(1), m.group(2)
            ptr_total += 1
            if is_abs_like(rel):
                violations.append(f"④{name}: 指针含绝对路径 → {rel}")
            path = os.path.join(ROOT, rel.replace("/", os.sep))
            if not os.path.isfile(path):
                violations.append(f"②{name}: 目标文件不存在 → {rel}")
                print(f"   {name:9s} ❌ 文件缺失 {rel}")
            else:
                titles = section_titles(path)
                miss = [s for s in split_sections(inner) if s not in titles]
                if miss:
                    violations.append(f"③{name}: 小节标题不存在 {miss} → {rel}")
                    print(f"   {name:9s} ❌ 小节缺失 {miss}")
                else:
                    print(f"   {name:9s} ✅ 判据指针 {len(split_sections(inner))} 节")

        # 格式指针
        of = e.get("outputFormat") or ""
        m2 = RE_FMT_PTR.search(of)
        if not m2:
            if name != "项目主理人":
                violations.append(f"⑤{name}: 缺 outputFormat 指针")
        else:
            rel, sec = m2.group(1), m2.group(2)
            ptr_total += 1
            if is_abs_like(rel):
                violations.append(f"④{name}: outputFormat 含绝对路径 → {rel}")
            path = os.path.join(ROOT, rel.replace("/", os.sep))
            if not os.path.isfile(path):
                violations.append(f"②{name}: outputFormat 目标不存在 → {rel}")
            else:
                if sec not in section_titles(path):
                    violations.append(f"③{name}: outputFormat 小节「{sec}」不存在")
                else:
                    print(f"   {name:9s} ✅ 格式指针 → §{sec}")

    # ---------- 团队层指针 ----------
    print("\n②③④ 团队层指针核")
    t = teams[0] if teams else {}
    for key in ("qualityGates", "blockedConditions", "reviewRules", "workflow"):
        arr = t.get(key) or []
        hit = False
        for s in arr:
            for mm in re.finditer(r"`([^`]+\.md)`[^「]*「([^」]+)」", s):
                rel, sec = mm.group(1), mm.group(2)
                ptr_total += 1
                hit = True
                if is_abs_like(rel):
                    violations.append(f"④团队层 {key}: 含绝对路径 → {rel}")
                path = os.path.join(ROOT, rel.replace("/", os.sep))
                if not os.path.isfile(path):
                    violations.append(f"②团队层 {key}: 目标不存在 → {rel}")
                elif sec not in section_titles(path):
                    violations.append(f"③团队层 {key}: 小节「{sec}」不存在")
                else:
                    print(f"   {key:18s} ✅ → §{sec}")
        if not hit and key != "reviewRules":
            violations.append(f"⑤团队层 {key}: 未找到指针")

    # ---------- ⑥ 自证 ----------
    print("\n⑥ 阳性对照（纯内存自证）")
    sc = self_check()
    if sc:
        for x in sc:
            violations.append(f"⑥自证失败: {x}")
        print("   ❌", sc)
    else:
        print("   ✅ 三个判定器正例/反例全部判对（防恒绿）")

    # ---------- 汇总 ----------
    print("\n" + "=" * 62)
    print(f"指针总数 {ptr_total}｜违规 {len(violations)}")
    if violations:
        print("⛔ 违规明细：")
        for v in violations:
            print("   -", v)
        print("RESULT: FAIL")
        return 1
    print("✅ 全部指针可达、小节逐字命中、无绝对路径")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
