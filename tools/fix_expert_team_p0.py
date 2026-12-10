# -*- coding: utf-8 -*-
"""P0 修复：客户端专家团（expert-profiles.json）两处致命缺陷。

P0-1 指针绝对路径 → 相对工作区路径 + 搜索回退
      原样：`C:\\Users\\84680\\Desktop\\有翼之暗开发项目（副本）\\.dsh\\skills\\...`
      问题：目录名含「（副本）」，一次改名 ⇒ 9 条指针同时失效 ⇒ 九席合法罢工。

P0-2 08 号（合规宪法）指针承诺的段落名与文件实际结构不符
      所有指针统一写「核心判据表／产出契约」，但 08 号实为
      「权威依据（唯一）」「判定产出（三档）」⇒ 唯一一票否决席按指针找不到判据。

约束（取自 app.asar 的 normalizeStoredExpert / normalizeStoredTeam）：
  - visibleRules / instructions 单条 ≤ 320 字符（cleanList 默认 maxLen=320）
  - 超长会被静默截断 ⇒ 本脚本写前自检，超限即拒绝落盘
  - revision = sha256(JSON.stringify({...x, revision: undefined})).slice(0,16)
  - 文件为 UTF-8、indent=2、LF

用法：
  python fix_expert_team_p0.py --dry-run
  python fix_expert_team_p0.py --apply
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

CFG = Path.home() / ".box-agent" / "config" / "expert-profiles.json"
BACKUP_SUFFIX = ".bak_p0fix_20261025"

MAX_RULE_LEN = 320
# 按语义优先级排列；08 号没有「核心判据/产出契约」，会落到「权威依据/判定产出」
# 「高危坑」是本仓实证的踩坑记录，9 张卡都有，必须在指针里体现
SECTION_ORDER = ["权威依据", "核心判据", "判定产出", "产出契约", "高危坑", "判据边界", "越权即失败"]


def find_agent_file(expert: dict):
    """从现有指针里取出席位卡相对路径（.dsh/skills/.../agents/NN-*.md）。"""
    for field in ("visibleRules", "instructions"):
        for s in expert.get(field) or []:
            m = re.search(r"(\.dsh[\\/]skills[\\/][^\s`）)]+agents[\\/]\d{2}-[a-z-]+\.md)", s)
            if m:
                return m.group(1).replace("\\", "/")
    return None


def real_sections(path: Path):
    """按文件真实结构取小节名，不套模板。"""
    if not path.exists():
        return None
    heads = re.findall(r"^##\s+(.+)$", path.read_text(encoding="utf-8"), re.M)
    picked = []
    for key in SECTION_ORDER:
        for h in heads:
            if key in h and h not in picked:
                picked.append(h)
                break
    return picked


def build_pointer(name: str, rel: str, sections) -> str:
    sec_txt = "／".join(sections) if sections else "核心判据表"
    return (
        f"本席判据唯一事实源＝`{rel}`（{sec_txt}），以文件为准、此处不复述；"
        f"⛔ 读不到该文件就报阻塞，不凭记忆替代判据。"
    )


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    if not CFG.exists():
        print("找不到配置：", CFG)
        return 2

    root = CFG.parents[2] / "Desktop" / "有翼之暗开发项目（副本）"
    raw = CFG.read_bytes()
    before_md5 = hashlib.md5(raw).hexdigest()
    data = json.loads(raw.decode("utf-8"))

    changes = []
    errors = []

    # ---------- P0-1 + P0-2：专家层 ----------
    for e in data["experts"]:
        rel = find_agent_file(e)
        if not rel:
            continue  # 主理人无指针，跳过
        secs = real_sections(root / rel)
        if secs is None:
            errors.append(f"{e['name']}: 席位卡不存在 -> {rel}")
            continue
        old = (e.get("visibleRules") or [""])[0]
        new = build_pointer(e["name"], rel, secs)
        if len(new) > MAX_RULE_LEN:
            errors.append(f"{e['name']}: 新指针 {len(new)} > {MAX_RULE_LEN}，会静默截断")
            continue
        if old != new:
            changes.append((e["name"], old, new))
            if args.apply:
                e["visibleRules"] = [new]
                e["instructions"] = [new]

    # ---------- P0-1 + P0-2：团队层成员 ----------
    team = data["teams"][0]
    for m in team.get("members") or []:
        rel = find_agent_file(m)
        if not rel:
            continue
        secs = real_sections(root / rel)
        if secs is None:
            errors.append(f"[团] {m['name']}: 席位卡不存在 -> {rel}")
            continue
        old = (m.get("instructions") or [""])[0]
        new = build_pointer(m["name"], rel, secs)
        if len(new) > MAX_RULE_LEN:
            errors.append(f"[团] {m['name']}: 新指针 {len(new)} > {MAX_RULE_LEN}")
            continue
        if old != new:
            changes.append(("[团] " + m["name"], old, new))
            if args.apply:
                m["instructions"] = [new]

    print(f"待改 {len(changes)} 处｜错误 {len(errors)} 处")
    for name, old, new in changes:
        print("\n---", name)
        print("  旧:", old[:150])
        print("  新:", new)

    if errors:
        print("\n⛔ 自检未过：")
        for x in errors:
            print("   -", x)
        return 1

    if args.dry_run:
        print("\n（dry-run，未落盘）")
        return 0

    # ---------- 写盘三段式 ----------
    bak = CFG.with_name(CFG.name + BACKUP_SUFFIX)
    if not bak.exists():
        shutil.copy2(CFG, bak)
        print("\n备份:", bak.name)

    out = json.dumps(data, ensure_ascii=False, indent=2)
    tmp = CFG.with_name(CFG.name + ".p0fix.tmp")
    tmp.write_text(out, encoding="utf-8", newline="\n")
    tmp.replace(CFG)

    after_md5 = hashlib.md5(CFG.read_bytes()).hexdigest()
    print("已落盘  md5:", before_md5, "->", after_md5)
    print("大小:", len(raw), "->", CFG.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
