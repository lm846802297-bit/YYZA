# -*- coding: utf-8 -*-
"""阳性对照（2026-10-17）：证明 5 条原「恒 rc=0」筛查器补的退出码真能报错。

背景：check_assets / check_screens / check_empty_menus / check_brain_kg /
check_investigation_sites 原先无 sys.exit ⇒ 恒 rc=0，run_checks 判据里是"装饰品"。
2026-10-17 给它们补了退出码（rc=1 有候选 / rc=0 干净），并加 env 路径覆盖便于重定向到沙箱。

本对照每条做**双侧**验证：
  ① 阳性：植入 1 个缺陷的沙箱 ⇒ 期望 rc=1（证明"能报错"，⛔ 不是永远 0）
  ② 阴性：干净沙箱         ⇒ 期望 rc=0（证明"不假阳"，⛔ 不是永远 1）

⚠️ 踩坑（本对照第一版自己犯的，保留为教训）：
  · YYZA_BRAIN_KG / YYZA_INV_SITES 期望的是**文件路径**，YYZA_GAME_DIR 才是**目录**
    ⇒ 传错会让 open(目录) 抛异常 → rc=1，"因错而对"的假阳性对照。故 envfile 字段区分。
  · check_investigation_sites 的 `required` 是按热点 **clue_id** 匹配（不是热点 id）
    ⇒ 干净沙箱的 required 必须填 clue_id，否则必误报 ❌。

用法：python tools/ctrl_screen_exit_codes.py   （全过 rc=0；任一不符 rc=1）
⛔ 只在 tempfile 沙箱内造文件，不触碰真实 YYZA/game/。
"""
import os, subprocess, sys, tempfile, shutil

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

TOOLS = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")

# 每条：脚本 / env键 / env指向沙箱内的「文件名」（None=目录） / 缺陷文件dict / 干净文件dict
CASES = [
    dict(script="check_assets.py", key="YYZA_GAME_DIR", envfile=None,
         defect={"script.rpy": 'image cg ctrl_missing = "cg/ctrl_missing_zzz.png"\n'},
         clean={"script.rpy": 'image cg ctrl_ok = "cg/exists.png"\n', "cg/exists.png": "x"}),
    dict(script="check_screens.py", key="YYZA_GAME_DIR", envfile=None,
         defect={"script.rpy": "label start:\n    call screen ctrl_undefined_zzz\n"},
         clean={"script.rpy": "screen ctrl_ok():\n    pass\nlabel start:\n    call screen ctrl_ok\n"}),
    dict(script="check_empty_menus.py", key="YYZA_GAME_DIR", envfile=None,
         defect={"script.rpy": 'label start:\n    menu:\n        "A" if False:\n            jump a\n        "B" if False:\n            jump b\n'},
         clean={"script.rpy": 'label start:\n    menu:\n        "A" if False:\n            jump a\n        "B":\n            jump b\n'}),
    dict(script="check_brain_kg.py", key="YYZA_BRAIN_KG", envfile="brain_knowledge.rpy",
         defect={"brain_knowledge.rpy": 'KG_KNOWLEDGE["t"] = [\n  {"id": "KG_ctrl_zzz", "keys": ["a"], "content": "c", "gate": {"day": 1}, "state": "bogus_state"}\n]\n'},
         clean={"brain_knowledge.rpy": 'KG_KNOWLEDGE["t"] = [\n  {"id": "KG_ctrl_ok", "keys": ["a"], "content": "c", "gate": {"day": 1}, "state": "normal"}\n]\n'}),
    dict(script="check_investigation_sites.py", key="YYZA_INV_SITES", envfile="sites.rpy",
         # 缺陷：required 里的 clue_id 不在任一 H 热点的 clue_id 集合内 ⇒ ❌
         defect={"sites.rpy": 'define INVESTIGATION_SITES = {"s": {"required": ["missing_clue"], "hotspots": [{"id": "h1", "type": "H", "clue_id": "C1", "title": "t", "text": "x", "x": 0.5, "y": 0.5}]}}\n'},
         # 干净：required 恰等于 H 热点的 clue_id 集合（注意按 clue_id 匹配，非热点 id）
         clean={"sites.rpy": 'define INVESTIGATION_SITES = {"s": {"required": ["C1"], "hotspots": [{"id": "h1", "type": "H", "clue_id": "C1", "title": "t", "text": "x", "x": 0.5, "y": 0.5}]}}\n'}),
]


def build_sandbox(root, files):
    for rel, body in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p) or root, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(body)
    return root


def run(case, sandbox):
    env = dict(ENV)
    env[case["key"]] = sandbox if case["envfile"] is None else os.path.join(sandbox, case["envfile"])
    r = subprocess.run([PY, os.path.join(TOOLS, case["script"])], env=env,
                       capture_output=True, timeout=120, cwd=TOOLS)
    return r.returncode


def main():
    fails = []
    for case in CASES:
        d = tempfile.mkdtemp(prefix="ctrl_def_")
        c = tempfile.mkdtemp(prefix="ctrl_cln_")
        try:
            build_sandbox(d, case["defect"])
            build_sandbox(c, case["clean"])
            rc_def = run(case, d)
            rc_cln = run(case, c)
            ok_pos = (rc_def == 1)     # 阳性：有缺陷须 rc=1
            ok_neg = (rc_cln == 0)     # 阴性：干净须 rc=0
            mark = "PASS" if (ok_pos and ok_neg) else "FAIL"
            print("%s  %-32s 缺陷rc=%s(期望1)  干净rc=%s(期望0)" %
                  (mark, case["script"], rc_def, rc_cln))
            if not (ok_pos and ok_neg):
                fails.append(case["script"])
        finally:
            shutil.rmtree(d, ignore_errors=True)
            shutil.rmtree(c, ignore_errors=True)
    print("=" * 60)
    if fails:
        print("❌ 阳性对照未过：%s" % fails)
        return 1
    print("✅ 5 条筛查器退出码双侧对照全过（能报错 且 不假阳）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
