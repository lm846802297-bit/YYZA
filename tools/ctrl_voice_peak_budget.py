# -*- coding: utf-8 -*-
"""`tools/check_voice_peak_budget.py` 的阳性对照：证明它真的会为每一种病报警。

判据（判据 35km 族）：新检查器必须自带 ctrl 对照，否则「全绿」只说明没报错、不说明器有效。
五个情形，每个都断言 **rc** 与 **关键输出片段**（⛔ 只断言 rc）：
  1) 健康表            ⇒ rc=0，输出含「✅ 通过」
  2) 造一条偏轻离群    ⇒ rc=1，点名该文件、输出含「轻 4.0 dB」
  3) 播后真峰值未压到  ⇒ rc=1，输出含「守卫未压到位」
  4) voice 行缺测量注释 ⇒ rc=1，输出含「缺测量注释」
  5) 表文件不存在      ⇒ rc=3（环境不满足，⛔ 不是违规）
"""
import os
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 🔴 判据（check_encoding_guard 核 D 实测抓过一次）：本器会 spawn 子进程跑被测器，
#    子进程继承本进程环境；若不带 PYTHONIOENCODING，子进程 stdout 落 GBK ⇒ 中文输出被曲解。
#    ⇒ 必须在**任何 spawn 之前**设进 os.environ（⛔ 不是只传给 subprocess 的 env 参数就算）。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_voice_peak_budget.py")

HEADER = """# -*- coding: utf-8 -*-
# 测试用系数表
define AUDIO_LEVEL = {
    # ---- bgm（1 条）----
    "audio/bgm/x.mp3": 1.0000,  # I=-18.0 TP=-1.0 → -18.0/-1.0
    # ---- voice（%d 条）----
"""


def row(path, coef, raw_i, raw_tp, post_i, post_tp):
    return '    "%s": %.4f,  # I=%-.1f TP=%+.1f → %-.1f/%+.1f\n' % (
        path, coef, raw_i, raw_tp, post_i, post_tp)


def build(root, rows, annotated=True):
    body = HEADER % len(rows)
    for r in rows:
        if annotated:
            body += row(*r)
        else:
            body += '    "%s": %.4f,\n' % (r[0], r[1])
    body += "}\n"
    p = os.path.join(root, "audio_levels.rpy")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    return p


def run(table):
    cmd = [sys.executable, CHECKER, "--table", table]
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def main():
    root = tempfile.mkdtemp(prefix="cvpb_")
    base = [
        ("audio/voice/a.ogg", 0.90, -18.0, -0.5, -18.9, -1.0),
        ("audio/voice/b.ogg", 0.90, -18.0, -0.5, -18.9, -1.0),
        ("audio/voice/c.ogg", 0.90, -18.0, -0.5, -18.9, -1.0),
    ]
    fails = []
    try:
        # 1) 健康
        rc, out = run(build(root, base))
        ok1 = rc == 0 and "✅ 通过" in out
        print("[1] 健康表            rc=%d  %s" % (rc, "OK" if ok1 else "FAIL"))
        if not ok1:
            fails.append(("1", rc, out))

        # 2) 偏轻离群（-23.0 对中位 -18.9 ⇒ 轻 4.1dB > 3.0）
        rows2 = list(base) + [("audio/voice/quiet.ogg", 0.50, -18.0, -0.5, -24.0, -6.5)]
        rc, out = run(build(root, rows2))
        ok2 = rc == 1 and "quiet.ogg" in out and "轻" in out
        print("[2] 偏轻离群          rc=%d  %s" % (rc, "OK" if ok2 else "FAIL"))
        if not ok2:
            fails.append(("2", rc, out))

        # 3) 播后真峰值未压到（-0.4 > -1.0+0.05）
        rows3 = list(base) + [("audio/voice/hot.ogg", 0.90, -18.0, +0.5, -18.9, -0.4)]
        rc, out = run(build(root, rows3))
        ok3 = rc == 1 and "守卫未压到位" in out and "hot.ogg" in out
        print("[3] 峰值未压到位      rc=%d  %s" % (rc, "OK" if ok3 else "FAIL"))
        if not ok3:
            fails.append(("3", rc, out))

        # 4) voice 行缺测量注释
        rc, out = run(build(root, base, annotated=False))
        ok4 = rc == 1 and "缺测量注释" in out
        print("[4] 缺测量注释        rc=%d  %s" % (rc, "OK" if ok4 else "FAIL"))
        if not ok4:
            fails.append(("4", rc, out))

        # 5) 表文件不存在
        missing = os.path.join(root, "nope.rpy")
        rc, out = run(missing)
        ok5 = rc == 3 and "ENV" in out
        print("[5] 表文件缺失        rc=%d  %s" % (rc, "OK" if ok5 else "FAIL"))
        if not ok5:
            fails.append(("5", rc, out))
    finally:
        cleanup_safe(root)

    if fails:
        print("\n❌ 失败 %d 个情形：" % len(fails))
        for tag, rc, out in fails:
            print("---- 情形 %s (rc=%d) ----" % (tag, rc))
            print(out.strip()[-1200:])
        return 1
    print("\n✅ 5/5 情形符合预期")
    return 0


if __name__ == "__main__":
    sys.exit(main())
