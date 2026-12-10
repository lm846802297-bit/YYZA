# -*- coding: utf-8 -*-
"""`tools/check_audio_spread.py` 的阳性对照：证明它真的会为「极差扩大」报警。

判据（判据 35km 族）：新检查器必须自带 ctrl，否则「全绿」只说明没报错、不说明器有效。
五个情形，每个都断言 **rc** 与 **关键输出片段**（⛔ 只断言 rc）：
  1) 各族极差正好等于基线        ⇒ rc=0，输出含「都在基线内」
  2) bgm 多一条极轻的新资产      ⇒ rc=1，点名 bgm 且给出「最轻 …」的行
  3) bgm 多一条近静音（I=-70.0） ⇒ rc=0（回归：R128 近静音下限读数不得虚增极差）
  4) 表项没有测量注释            ⇒ rc=3（本器唯一数据源缺失＝环境不满足，⛔ 不是违规）
  5) 表文件不存在                ⇒ rc=3
  6) 某条资产系数被硬拉（+18dB） ⇒ rc=1，点名族与文件（2026-11-07 新增判据「最大增益偏离」）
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

# 🔴 判据（check_encoding_guard 核 D 抓过两次）：本器 spawn 子进程 ⇒ 子进程继承本进程环境，
#    ⛔ 光给 subprocess 的 env 参数不够，必须**任何 spawn 之前**设进 os.environ。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_audio_spread.py")


def row(path, coef, raw_i, raw_tp, post_i, post_tp):
    return '    "%s": %.4f,  # I=%-.1f TP=%+.1f → %-.1f/%+.1f\n' % (
        path, coef, raw_i, raw_tp, post_i, post_tp)


def build(root, fams, annotated=True):
    """fams = [(fam, [(path, coef, raw_i, raw_tp, post_i, post_tp), ...]), ...]"""
    body = "# -*- coding: utf-8 -*-\ndefine AUDIO_LEVEL = {\n"
    for fam, rows in fams:
        body += "    # ---- %s（%d 条）----\n" % (fam, len(rows))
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


def b(p, i):
    """bgm 行：路径、系数、原始 I、原始 TP、播后 I、播后 TP（播后按 -18 目标近似）"""
    return (p, 1.0000, i, -1.0, max(i, -18.0), -1.0)


# 🔴 判据 35mi（候选语义门 base_rc=None 对齐）：本门禁 ok_rc=[0]／review_rc=[1]／env_rc=[3]，
#    **基线态不假定为 0**（真实表随时可能因新资产变差 ⇒ 判候选）。本对照**自带 tempfile 夹具表**
#    （`--table` 指夹具，⛔ 不读仓库真表）⇒ 基线与病变都由夹具裁定：`base_rc=None` 在此是
#    「不依赖真实基线」的真话，下面 `expect=` 表给出每个夹具情形的期望退出码（断言直接读它）。
base_rc=None
expect={
    "健康表": 0,        # 防恒红：夹具正好等于基线 ⇒ 必须绿
    "极差扩大": 1,      # 候选：新资产撑大族内极差 ⇒ 点名族与文件
    "近静音排除": 0,    # 回归：-70.0 不得虚增极差
    "无注释": 3,        # ENV：唯一数据源缺失（⛔ 不是违规）
    "表缺失": 3,        # ENV：表文件不存在
    "增益扩大": 1,      # 候选：系数被硬拉到 +18dB ⇒ 点名族与文件
}


def run(table):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, CHECKER, "--table", table],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def main():
    root = tempfile.mkdtemp(prefix="casp_")
    fails = []
    try:
        base = [
            ("bgm", [b("audio/bgm/lowest.mp3", -34.7), b("audio/bgm/highest.mp3", -10.3)]),   # 极差 24.4
            ("ambience", [b("audio/sfx/ambience_low.mp3", -27.8),
                          b("audio/sfx/ambience_high.ogg", -17.1)]),                            # 10.7
            ("sfx", [b("audio/sfx/bird.wav", -45.8), b("audio/sfx/mbox.mp3", -11.1)]),          # 34.7
        ]

        # 1) 健康表
        t = build(root, base)
        rc, out = run(t)
        if rc != expect["健康表"] or "都在基线内" not in out:
            fails.append("情形1 健康表：期望 rc=0 且含「都在基线内」，实际 rc=%d\n%s" % (rc, out))

        # 2) bgm 多一条极轻新资产 ⇒ 极差扩大
        worse = [("bgm", base[0][1] + [b("audio/bgm/new_quiet.mp3", -45.0)])] + base[1:]
        t = build(root, worse)
        rc, out = run(t)
        if rc != expect["极差扩大"]:
            fails.append("情形2 极差扩大：期望 rc=1，实际 rc=%d\n%s" % (rc, out))
        if "极差比基线扩大了" not in out or "new_quiet.mp3" not in out:
            fails.append("情形2 输出需点名「极差比基线扩大了」与 new_quiet.mp3\n%s" % out)
        if "· bgm：" not in out:
            fails.append("情形2 输出需点名族 bgm\n%s" % out)

        # 3) 近静音不得虚增极差（回归：sfx 曾因 7 条 -70.0 从 34.7 虚增到 58.9）
        silent = [("bgm", base[0][1]), ("ambience", base[1][1]),
                  ("sfx", base[2][1] + [b("audio/sfx/click.wav", -70.0)])]
        t = build(root, silent)
        rc, out = run(t)
        if rc != expect["近静音排除"]:
            fails.append("情形3 近静音排除：期望 rc=0（-70.0 不参与极差），实际 rc=%d\n%s" % (rc, out))
        if "排除近静音 1" not in out:
            fails.append("情形3 输出需报「排除近静音 1」\n%s" % out)

        # 4) 无测量注释 ⇒ 环境不满足
        t = build(root, base, annotated=False)
        rc, out = run(t)
        if rc != expect["无注释"] or "没有任何带测量注释的表项" not in out:
            fails.append("情形4 无注释：期望 rc=3 且含「没有任何带测量注释的表项」，实际 rc=%d\n%s" % (rc, out))

        # 5) 表文件不存在
        missing = os.path.join(root, "nope.rpy")
        rc, out = run(missing)
        if rc != expect["表缺失"] or "表文件缺失" not in out:
            fails.append("情形5 表缺失：期望 rc=3 且含「表文件缺失」，实际 rc=%d\n%s" % (rc, out))

        # 6) 系数被硬拉（+18.1 dB）⇒ 新判据「最大增益偏离」必须点名
        hard = [("bgm", [b("audio/bgm/lowest.mp3", -34.7),
                         ("audio/bgm/highest.mp3", 8.0000, -10.3, -1.0, -10.3, -1.0)])] + base[1:]
        t = build(root, hard)
        rc, out = run(t)
        if rc != expect["增益扩大"]:
            fails.append("情形6 增益扩大：期望 rc=1，实际 rc=%d\n%s" % (rc, out))
        if "最大增益偏离比基线扩大了" not in out or "highest.mp3" not in out:
            fails.append("情形6 输出需点名「最大增益偏离比基线扩大了」与 highest.mp3\n%s" % out)

        if fails:
            print("❌ 阳性对照 %d/6 失败：\n" % len(fails))
            for f in fails:
                print(f + "\n" + "-" * 60)
            return 1
        print("✅ 阳性对照 6/6 通过（健康/极差扩大/近静音排除/无注释/表缺失/增益扩大）")
        return 0
    finally:
        cleanup_safe(root)


if __name__ == "__main__":
    sys.exit(main())
