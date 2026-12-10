# -*- coding: utf-8 -*-
"""文件25一键验收：生成物、漂移、审计、静态检查与逻辑测试。"""
from pathlib import Path
import subprocess
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]

def run(label, args):
    print("\n== {} ==".format(label))
    p = subprocess.run(args, cwd=ROOT, encoding="utf-8", errors="replace")
    if p.returncode:
        print("FAIL: {} (exit {})".format(label, p.returncode))
        return False
    print("PASS: {}".format(label))
    return True

def main():
    checks = [
        ("Markdown生成物漂移", [sys.executable, "tools/generate_attribution_matrix.py", "--check"]),
        ("P/Q/U证据审计", [sys.executable, "tools/audit_attribution_matrix.py"]),
        ("Q卡映射检查", [sys.executable, "tools/attribution_matrix_qmap.py", "--check"]),
        ("RenPy静态检查", [sys.executable, "tools/check_rpy.py", "YYZA/game"]),
        ("关系图逻辑回归", [sys.executable, "tools/test_attribution_player_logic.py"]),
        ("关键函数定义完整性", [sys.executable, "tools/verify_rpy_defs.py"]),
        ("在场者矩阵漂移", [sys.executable, "tools/gen_presence_matrix.py", "--check"]),
        ("在场者时间线截图校验", [sys.executable, "tools/verify_presence_screenshots.py"]),
        ("共犯潜力矩阵漂移", [sys.executable, "tools/gen_co_conspiracy.py", "--check"]),
        ("共犯潜力截图校验", [sys.executable, "tools/verify_co_conspiracy_screenshots.py"]),
        ("死者接力矩阵漂移", [sys.executable, "tools/gen_dead_relay.py", "--check"]),
        ("死者接力截图校验", [sys.executable, "tools/verify_dead_relay_screenshots.py"]),
        ("W系列常量漂移", [sys.executable, "tools/gen_w_series.py", "--check"]),
    ]
    ok = all(run(label, args) for label, args in checks)
    print("\nFILE25 VERIFY: {}".format("PASS" if ok else "FAIL"))
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
