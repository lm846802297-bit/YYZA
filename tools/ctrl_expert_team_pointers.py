#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_expert_team_pointers.py —— 指针门禁的阳性对照（判据 35dh④／35ek）

目的：证明 `check_expert_team_pointers.py` **不是恒绿**——人为制造 3 类真实失效，
断言它 rc=1 且**逐类点名**，再确认正常态 rc=0。

⚠️ 本器**不动真实文件**：把「门禁脚本 ＋ 配置 ＋ 相关 md」镜像到
   OS 临时目录的沙箱（复用 ctrl_gate_common 的沙箱机制思想，但本门禁读的是
   `~/.box-agent/config/expert-profiles.json`，故此处自建沙箱并用环境变量改道）。

注入的三类（对应真实风险）：
  ① 文件缺失：把某席位卡从沙箱删掉
  ② 小节改名：把 SKILL.md 的 `### 11.1 质量门槛（qualityGates）` 改成别的
  ③ 绝对路径：把某条指针改成 `C:\\...` 形态

退出码：0=对照有效（正例通过 & 反例被抓）｜1=对照失效（门禁恒绿或误伤）
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "tools" / "check_expert_team_pointers.py"
REAL_CFG = Path.home() / ".box-agent" / "config" / "expert-profiles.json"
SKILL_DIR = ROOT / ".dsh" / "skills" / "game-dev-expert-team"
CFG_ENV = "EXPERT_TEAM_CFG"   # 门禁支持的环境变量改道（沙箱用）


def run_gate(cfg: Path, root: Path):
    env = dict(os.environ)
    env[CFG_ENV] = str(cfg)
    env["EXPERT_TEAM_ROOT"] = str(root)
    p = subprocess.run(
        [sys.executable, str(GATE)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=120,
    )
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def build_sandbox(tmp: Path):
    """镜像最小输入集：agents/*.md + references/ + SKILL.md + 配置。"""
    root = tmp / "root"
    skill_dir = root / ".dsh" / "skills" / "game-dev-expert-team"
    (skill_dir / "agents").mkdir(parents=True)
    for f in (SKILL_DIR / "agents").glob("*.md"):
        shutil.copy2(f, skill_dir / "agents" / f.name)
    refs_src = SKILL_DIR / "references"
    if refs_src.is_dir():
        shutil.copytree(refs_src, skill_dir / "references")
    shutil.copy2(SKILL_DIR / "SKILL.md", skill_dir / "SKILL.md")
    cfg = tmp / "expert-profiles.json"
    shutil.copy2(REAL_CFG, cfg)
    return root, cfg, skill_dir


def main():
    fails = []
    # ⚠️ 不用 TemporaryDirectory：它在退出时递归 rm，会被运行时保护拦截
    #    （CHAT_REFERENCE_PROTECTED: retention scan incomplete），导致本对照件
    #    逻辑全对但 rc=1。改用「固定子目录 + 只清自己建的沙箱子目录」。
    base = Path(tempfile.gettempdir()) / f"ctrl_tptr_{uuid.uuid4().hex[:8]}"
    base.mkdir(parents=True, exist_ok=False)
    try:
        root, cfg, dst = build_sandbox(base)

        # ---------- 基线：正常态应 rc=0 ----------
        rc, out = run_gate(cfg, root)
        ok_base = (rc == 0 and "RESULT: PASS" in out)
        print(f"[基线] rc={rc} {'✅ PASS' if ok_base else '❌ 期望 rc=0/PASS'}")
        if not ok_base:
            fails.append("基线未通过（沙箱搭建有误或门禁误伤）")
            print(out[-1500:])

        # ---------- 注入 ① 文件缺失 ----------
        victim = dst / "agents" / "05-audio-staging.md"
        backup = victim.read_bytes()
        victim.unlink()
        rc1, out1 = run_gate(cfg, root)
        hit1 = rc1 == 1 and "目标文件不存在" in out1
        print(f"[① 文件缺失] rc={rc1} {'✅ 抓到' if hit1 else '❌ 未抓到'}")
        if not hit1:
            fails.append("反例①（文件缺失）未被抓到")
        victim.write_bytes(backup)

        # ---------- 注入 ② 小节改名 ----------
        # ⚠️ 2026-11-15 下沉：§十一 四小节已从 SKILL.md 移到
        #    references/子代理模板与自检.md ⇒ 对照必须改这份，改 SKILL.md 已打不中。
        ref = dst / "references" / "子代理模板与自检.md"
        orig = ref.read_text(encoding="utf-8")
        mutated = orig.replace("### 11.1 质量门槛（qualityGates）",
                               "### 11.1 质量门槛（renamed）")
        ref.write_text(mutated, encoding="utf-8")
        rc2, out2 = run_gate(cfg, root)
        hit2 = rc2 == 1 and "小节" in out2
        print(f"[② 小节改名] rc={rc2} {'✅ 抓到' if hit2 else '❌ 未抓到'}")
        if not hit2:
            fails.append("反例②（小节改名）未被抓到")
        ref.write_text(orig, encoding="utf-8")

        # ---------- 注入 ③ 绝对路径 ----------
        data = json.loads(cfg.read_text(encoding="utf-8"))
        e = next(x for x in data["experts"] if x.get("name") == "叙事改编")
        e["visibleRules"] = [
            s.replace(".dsh/skills/", r"C:\Users\x\Desktop\proj\.dsh\skills\\")
            for s in e["visibleRules"]
        ]
        cfg.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        rc3, out3 = run_gate(cfg, root)
        hit3 = rc3 == 1 and "绝对路径" in out3
        print(f"[③ 绝对路径] rc={rc3} {'✅ 抓到' if hit3 else '❌ 未抓到'}")
        if not hit3:
            fails.append("反例③（绝对路径）未被抓到")

        # ---------- 复原后应回到 rc=0 ----------
        shutil.copy2(REAL_CFG, cfg)
        rc4, out4 = run_gate(cfg, root)
        ok_restore = (rc4 == 0 and "RESULT: PASS" in out4)
        print(f"[复原] rc={rc4} {'✅ 回到 PASS' if ok_restore else '❌ 未回到 PASS'}")
        if not ok_restore:
            fails.append("复原后未回到 PASS（说明注入污染了沙箱）")
    finally:
        # 只清自己建的沙箱子目录；失败不改变判定（保留供人工检查）
        try:
            cleanup_safe(base)
        except Exception:
            pass

    print("\n" + "=" * 60)
    if fails:
        print("⛔ 阳性对照失效：")
        for f in fails:
            print("   -", f)
        print("RESULT: FAIL")
        return 1
    print("✅ 阳性对照有效：基线 PASS｜3 类失效全部被抓并点名｜复原回 PASS")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
