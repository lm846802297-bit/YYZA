# -*- coding: utf-8 -*-
"""ctrl_audio_levels.py —— `check_audio_levels.py` 与 `gen_audio_levels.py` 防丢守卫的阳性对照。

⭐ 为什么必须有它（判据 35km／35ny：恒绿的门禁＝没有门禁）：
   本器真仓当前是绿的，但**绿本身不能证明它会红**——
   可能是 `parse_table` 正则没匹配上（读回 0 条 → 反而判 FAIL）、也可能是 disk_paths
   根本没扫到 audio 目录（空集合 → 恒绿）。⇒ 在临时沙箱里造最小仓库，要求它：
     ① 干净副本（表与磁盘一一对应）⇒ rc=0 PASS
     ② 磁盘多一个音频、表里没这条 ⇒ rc=1 且点名该文件（「新资产忘重跑生成器」这个真 bug）
     ③ 表里多一条、磁盘已删 ⇒ rc=1 且点名（「系数表过期」这个真 bug）
     ④ 表文件不存在 ⇒ rc=3 ENV（不是 PASS，⛔ 别把「没表可查」当绿）
     ⑤ `gen_audio_levels.py --apply` 发现既有表项仍存在于磁盘却未进本次报告
        ⇒ rc=5 拒写、点名被丢键、表文件字节不变（QA232 防丢行守卫固化为常驻负例）
     ⑥ 报告全覆盖时 dry-run ⇒ rc=0，不误报「拒写」
     ⑦ 旧表项对应文件已删除 ⇒ rc=0，不拦正常清理（守卫只保护磁盘仍存在的文件）
   七条全过才打印 CTRL: PASS，任何一条不符即 rc=1。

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
GEN_SCRIPT = os.path.join(HERE, "gen_audio_levels.py")

GOOD = "audio/bgm/bgm_ctrl_good.ogg"
KEEP = "audio/bgm/bgm_ctrl_keep.ogg"        # gen 防丢守卫：既有表项、磁盘仍在（case ⑤）
EXTRA = "audio/sfx/sfx_ctrl_extra.ogg"      # 只有磁盘、没有表项（case ②）
GONE = "audio/bgm/bgm_ctrl_gone.ogg"        # 只有表项、磁盘没有（case ③/⑦）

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


def build_gen(root, table_keys, disk_files, report_keys):
    """造 gen_audio_levels.py 的最小沙箱：脚本放 <root>/tools/，ROOT 自动指向 <root>。"""
    game = os.path.join(root, "YYZA", "game")
    os.makedirs(os.path.join(root, "tools"), exist_ok=True)
    shutil.copyfile(GEN_SCRIPT, os.path.join(root, "tools", "gen_audio_levels.py"))
    for rel in disk_files:
        p = os.path.join(game, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b"OggS\x00ctrl")
    data_dir = os.path.join(game, "data")
    os.makedirs(data_dir, exist_ok=True)
    table_path = os.path.join(data_dir, "audio_levels.rpy")
    with open(table_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(table(table_keys))
    report_path = os.path.join(root, "report.md")
    lines = [
        "| 族 | 文件 | 时长 s | 集成 LUFS | 真峰值 dBTP | 备注 |",
        "|---|---|---|---|---|---|",
    ]
    for key in report_keys:
        rel = key[len("audio/"):] if key.startswith("audio/") else key
        lines.append("| bgm | `%s` | 10.00 | -18.0 | -3.0 | - |" % rel)
    with open(report_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return root, table_path, report_path


def run_gen(root, table_path, report_path, apply=False):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    cmd = [sys.executable, os.path.join(root, "tools", "gen_audio_levels.py"),
           "--measure", report_path, "--out", table_path]
    if apply:
        cmd.append("--apply")
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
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

        # ⑤ gen_audio_levels 防丢行守卫负例：报告漏掉 KEEP ⇒ rc=5 拒写且目标字节不变
        r, tpath, rpath = build_gen(os.path.join(tmp, "gen_guard"),
                                    [GOOD, KEEP], [GOOD, KEEP], [GOOD])
        with open(tpath, "rb") as f:
            before = f.read()
        rc, out = run_gen(r, tpath, rpath, apply=True)
        with open(tpath, "rb") as f:
            after = f.read()
        results.append(("⑤ gen 报告漏既有行 ⇒ rc=5 拒写且文件不变",
                        rc == 5 and "拒写" in out and KEEP in out and before == after,
                        "rc=%d" % rc))

        # ⑥ gen 报告全覆盖 dry-run ⇒ 守卫不误报
        r, tpath, rpath = build_gen(os.path.join(tmp, "gen_ok"),
                                    [GOOD, KEEP], [GOOD, KEEP], [GOOD, KEEP])
        rc, out = run_gen(r, tpath, rpath, apply=False)
        results.append(("⑥ gen 报告全覆盖 dry-run ⇒ rc=0 不误报",
                        rc == 0 and "拒写" not in out, "rc=%d" % rc))

        # ⑦ 旧表项文件已删除 ⇒ 允许正常清理，不触发防丢拒写
        r, tpath, rpath = build_gen(os.path.join(tmp, "gen_gone"),
                                    [GOOD, GONE], [GOOD], [GOOD])
        rc, out = run_gen(r, tpath, rpath, apply=False)
        results.append(("⑦ 旧表项文件已删 ⇒ rc=0 不拦清理",
                        rc == 0 and "拒写" not in out, "rc=%d" % rc))
    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except OSError:
            pass

    print("=" * 78)
    for label, ok, extra in results:
        print(" %s %-44s %s" % ("✅" if ok else "❌", label, extra))
    passed = all(ok for _l, ok, _e in results)
    print("=" * 78)
    print("CTRL:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
