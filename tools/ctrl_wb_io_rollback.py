# -*- coding: utf-8 -*-
"""
ctrl_wb_io_rollback.py —— check_wb_io_rollback.py 的**阳性对照**（判据 35fw：门禁必须证明自己红得起来）

做法：在沙箱临时目录里生成 `tools/wb_io.py` 的**变异体**（把语义改回出事故的写法），
再以 `WB_IO_UNDER_TEST=<变异体>` 跑门禁，逐条断言「门禁确实红 + 点名的那条判据红」。

  对照 0  未变异副本                    ⇒ 门禁 rc=0（防恒红）
  对照 1  backup() 改回「已存在不覆盖」  ⇒ 打红 P2（`.bak_<tag>` 停在第一次）
  对照 2  backup() 覆盖但**不轮转归档**  ⇒ 打红 P3（上一代被覆盖丢失）
  对照 3  新建文件失败后**不删**文件      ⇒ 打红 P4
  对照 4  历史组合：不覆盖同名 ＋ 回滚按同名备份恢复 ⇒ 打红 P1（＝2026-10-18 事故现场语义）

⛔ 安全：所有变异体/样本都写在 `tempfile.mkdtemp()` 里，⛔ 不碰仓库任何生产文件；
本文件被 import 时零副作用、默认不写盘（判据 35fq：阳性对照是危险品）。
"""
import io
import os
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))
WBIO = os.path.join(TOOLS, "wb_io.py")
CHECKER = os.path.join(TOOLS, "check_wb_io_rollback.py")

# ---- 变异点（锚点必须与 wb_io.py 逐字一致；失配即报错 ⇒ 防「变异没生效却以为红过」）
M_BACKUP_OLD = ('    bak = "%s.bak_%s" % (path, tag)\n'
                '    if os.path.exists(bak):\n'
                '        _rotate_tag_backup(bak)\n'
                '    shutil.copy2(path, bak)\n'
                '    return bak\n')
M_BACKUP_NOROTATE = ('    bak = "%s.bak_%s" % (path, tag)\n'
                     '    if os.path.exists(bak):\n'
                     '        _rotate_tag_backup(bak)\n'
                     '    shutil.copy2(path, bak)\n'
                     '    return bak\n')
M_BACKUP_NOROTATE_NEW = ('    bak = "%s.bak_%s" % (path, tag)\n'
                         '    shutil.copy2(path, bak)\n'
                         '    return bak\n')
M_BACKUP_NOOVERWRITE_NEW = ('    bak = "%s.bak_%s" % (path, tag)\n'
                            '    if not os.path.exists(bak):\n'
                            '        shutil.copy2(path, bak)\n'
                            '    return bak\n')
M_ROLLBACK_OLD = ('            with io.open(rb, "wb") as f:\n'
                  '                f.write(raw_before)\n')
M_ROLLBACK_OLD_NEW = ('            with io.open(rb, "wb") as f:\n'
                      '                f.write(io.open(bak, "rb").read()\n'
                      '                        if (bak and os.path.exists(bak)) else raw_before)\n')
M_KEEP_NEWFILE = '            os.remove(path)\n'
M_KEEP_NEWFILE_NEW = '            pass  # 变异：不回滚删除\n'

M_SWALLOW_OLD = '    bak = backup(path, tag) if os.path.exists(path) else None\n'
M_SWALLOW_NEW = ('    try:\n'
                 '        bak = backup(path, tag) if os.path.exists(path) else None\n'
                 '    except Exception:\n'
                 '        bak = None\n')
M_CLEANUP_OLD = ('            if os.path.exists(tmp):\n'
                 '                os.remove(tmp)\n')
M_CLEANUP_NEW = ('            if os.path.exists(tmp):\n'
                 '                pass  # 变异：不清理残件\n')

CASES = [
    ("对照 0 未变异", [], None),
    ("对照 1 backup() 不覆盖同名", [("b", M_BACKUP_OLD, M_BACKUP_NOOVERWRITE_NEW)], "P2"),
    ("对照 2 backup() 不轮转归档", [("b", M_BACKUP_NOROTATE, M_BACKUP_NOROTATE_NEW)], "P3"),
    ("对照 3 新建失败不删文件", [("f", M_KEEP_NEWFILE, M_KEEP_NEWFILE_NEW)], "P4"),
    ("对照 4 历史组合（不覆盖＋按同名回滚）",
     [("b", M_BACKUP_OLD, M_BACKUP_NOOVERWRITE_NEW), ("r", M_ROLLBACK_OLD, M_ROLLBACK_OLD_NEW)], "P1"),
    ("对照 5 备份失败被吞（照写不误）",
     [("s", M_SWALLOW_OLD, M_SWALLOW_NEW)], "P5"),
    ("对照 6 原子写失败不清理残件",
     [("c", M_CLEANUP_OLD, M_CLEANUP_NEW)], "P6"),
]


def mutate(src, ops):
    out = src
    for _, old, new in ops:
        if old not in out:
            raise SystemExit("❌ 变异锚点失配（wb_io.py 已改？）：%r" % old[:60])
        out = out.replace(old, new, 1)
    return out


def run_checker(mod_path):
    env = dict(os.environ)
    env["WB_IO_UNDER_TEST"] = mod_path
    env["PYTHONIOENCODING"] = "utf-8"
    pr = subprocess.run([sys.executable, CHECKER], capture_output=True,
                        timeout=300, env=env, cwd=TOOLS)
    out = pr.stdout.decode("utf-8", "replace")
    fails = [l.strip()[:64] for l in out.splitlines() if "[FAIL]" in l]
    return pr.returncode, out, fails


def main():
    src = io.open(WBIO, encoding="utf-8").read()
    d = tempfile.mkdtemp(prefix="wbio_ctrl_")
    print("沙箱：%s" % d)
    bad = []
    for label, ops, expect in CASES:
        p = os.path.join(d, "wb_io_%s.py" % label.split()[1])
        io.open(p, "w", encoding="utf-8", newline="\n").write(mutate(src, ops))
        rc, out, fails = run_checker(p)
        if expect is None:
            ok = (rc == 0 and not fails)
            print("  [%s] %-30s rc=%s FAIL=%d（应 rc=0/0）" % ("PASS" if ok else "FAIL", label, rc, len(fails)))
        else:
            named = any(expect in f for f in fails)
            ok = (rc != 0 and named and len(fails) >= 1)
            print("  [%s] %-30s rc=%s ΔFAIL=%d 点名%s=%s（应 rc≠0 且点名）"
                  % ("PASS" if ok else "FAIL", label, rc, len(fails), expect, named))
        if not ok:
            bad.append(label)
            print("      ── 子进程输出尾部 ──")
            for l in out.strip().splitlines()[-4:]:
                print("      %s" % l[:110])
    if bad:
        print("❌ 阳性对照失败 %d 项：%s ⇒ 门禁存在恒绿/漏报" % (len(bad), "；".join(bad)))
        return 1
    print("✅ 阳性对照全部成立：%d 例（1 基线绿 ＋ %d 例注入全部 Δ≥+1 且点名）"
          % (len(CASES), len(CASES) - 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
