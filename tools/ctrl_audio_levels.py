# -*- coding: utf-8 -*-
"""ctrl_audio_levels.py —— `check_audio_levels.py` 的阳性对照（三件套之一）。

⭐ 为什么必须有它（判据 35km／35ny：恒绿的门禁＝没有门禁）：
   本器真仓当前是绿的（磁盘 143 ↔ 表 375 条一一对应），但**绿本身不能证明它会红**——
   可能是 `parse_table` 正则没匹配上（读回 0 条 → 反而判 FAIL）、也可能是 disk_paths
   根本没扫到 audio 目录（空集合 → 恒绿）。⇒ 在临时沙箱里造最小仓库，要求它：
     ① 干净副本（表与磁盘一一对应）⇒ rc=0 PASS
     ② 磁盘多一个音频、表里没这条 ⇒ rc=1 且点名该文件（「新资产忘重跑生成器」这个真 bug）
     ③ 表里多一条、磁盘已删 ⇒ rc=1 且点名（「系数表过期」这个真 bug）
     ④ 表文件不存在 ⇒ rc=3 ENV（不是 PASS，⛔ 别把「没表可查」当绿）
   四条全过才打印 CTRL: PASS，任何一条不符即 rc=1。

用法：python tools/ctrl_audio_levels.py
⛔ 只写系统临时目录（tempfile.mkdtemp），跑完即删；不碰真仓任何文件。
"""
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_audio_levels.py")

GOOD = "audio/bgm/bgm_ctrl_good.ogg"
EXTRA = "audio/sfx/sfx_ctrl_extra.ogg"      # 只有磁盘、没有表项（case ②）
GONE = "audio/bgm/bgm_ctrl_gone.ogg"        # 只有表项、磁盘没有（case ③）

TABLE_HEAD = (
    "# -*- coding: utf-8 -*-\n"
    "# 音频音量系数表（测试沙箱）\n"
    "AUDIO_LEVEL = {\n"
)


def table(keys):
    body = "".join('    "%s": 0.85,\n' % k for k in keys)
    return TABLE_HEAD + body + "}\n"


def build(root, keys, disk_files, with_table=True):
    """造一个最小仓库：root/YYZA/game/{audio/...,data/audio_levels.rpy}。"""
    game = os.path.join(root, "YYZA", "game")
    for rel in disk_files:
        p = os.path.join(game, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b"OggS\x00ctrl")           # 内容无所谓：本器只看文件名
    os.makedirs(os.path.join(game, "data"), exist_ok=True)
    if with_table:
        with open(os.path.join(game, "data", "audio_levels.rpy"), "w",
                  encoding="utf-8", newline="") as f:
            f.write(table(keys))
    return root


def run(root):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_audio_levels_")
    results = []
    try:
        # ① 干净：磁盘 {GOOD} ↔ 表 {GOOD}
        r = build(os.path.join(tmp, "clean"), [GOOD], [GOOD])
        rc, out = run(r)
        results.append(("① 表↔磁盘一一对应 ⇒ rc=0/PASS",
                        rc == 0 and "PASS 覆盖完整" in out, "rc=%d" % rc))

        # ② 磁盘多一个、表里没有 ⇒ rc=1 且点名
        r = build(os.path.join(tmp, "missing"), [GOOD], [GOOD, EXTRA])
        rc, out = run(r)
        results.append(("② 新音频没表项 ⇒ rc=1 且点名",
                        rc == 1 and "没有系数表项" in out and EXTRA in out, "rc=%d" % rc))

        # ③ 表里多一条、磁盘没这个文件 ⇒ rc=1 且点名
        r = build(os.path.join(tmp, "stale"), [GOOD, GONE], [GOOD])
        rc, out = run(r)
        results.append(("③ 表项指向已删文件 ⇒ rc=1 且点名",
                        rc == 1 and "已不存在的文件" in out and GONE in out, "rc=%d" % rc))

        # ④ 表文件不存在 ⇒ rc=3 ENV（⛔ 不许当绿）
        r = build(os.path.join(tmp, "notable"), [], [GOOD], with_table=False)
        rc, out = run(r)
        results.append(("④ 系数表缺失 ⇒ rc=3/ENV",
                        rc == 3 and "ENV" in out, "rc=%d" % rc))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=" * 78)
    for label, ok, extra in results:
        print(" %s %-44s %s" % ("✅" if ok else "❌", label, extra))
    passed = all(ok for _l, ok, _e in results)
    print("=" * 78)
    print("CTRL:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
