# -*- coding: utf-8 -*-
"""归档后守恒复核：移动前集合 ≡ 移动后活跃集合 ⊎ 归档集合（逐件 size 比对）。"""
import csv
import datetime
import json
import os
import stat as statmod
import sys

sys.stdout.reconfigure(encoding="utf-8")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(REPO)
TODAY = datetime.date.today().strftime("%Y%m%d")
DEST = "tools/_archive_bak_%s" % TODAY
INV = os.path.join(os.environ.get("TEMP", "/tmp"), "bak_inv_%s.json" % TODAY)
SKIP_TOP = {".git", "__pycache__", "node_modules"}
DEST_NAME = DEST.split("/")[-1]


def walk(skip_dest):
    out = {}
    for dp, dn, fn in os.walk("."):
        dn[:] = [d for d in dn if d not in SKIP_TOP and not (skip_dest and d == DEST_NAME)]
        rel_d = os.path.relpath(dp, ".").replace("\\", "/")
        rel_d = "" if rel_d == "." else rel_d
        for f in fn:
            if ".bak" not in f:
                continue
            rel = (rel_d + "/" + f) if rel_d else f
            try:
                st = os.lstat(rel)
            except OSError:
                continue
            if statmod.S_ISREG(st.st_mode):
                out[rel] = st.st_size
    return out


before = {r["rel"]: r["size"] for r in json.load(open(INV, encoding="utf-8"))["rows"]}
man = list(csv.reader(open("%s/_manifest.tsv" % DEST, encoding="utf-8"), delimiter="\t"))[1:]
moves = {r[0]: int(r[2]) for r in man if r[4] == "MOVE"}

active = walk(skip_dest=True)          # 活跃区（不含归档目标目录）
dest = walk(skip_dest=False)           # 含归档目标目录
dest_only = {k: v for k, v in dest.items() if k.startswith(DEST + "/")}
active_only = {k: v for k, v in dest.items() if not k.startswith(DEST + "/")}

print("=" * 62)
print("守恒复核  before(移动前扫描) = %d" % len(before))
print("          after 活跃区(不含归档目标) = %d" % len(active_only))
print("          after 归档目录 %s = %d" % (DEST, len(dest_only)))
print("          after 全仓 .bak*（含归档目录） = %d" % len(dest))
print("-" * 62)
print("① 活跃 + 归档 = %d ＋ %d = %d   vs before %d   差 %+d"
      % (len(active_only), len(dest_only), len(active_only) + len(dest_only),
         len(before), len(active_only) + len(dest_only) - len(before)))

# ② 逐件：每个 MOVE 源是否已离开活跃区、且以同 size 出现在归档区
bad = []
for rel, size in moves.items():
    if rel in active_only:
        bad.append("仍在活跃区: " + rel)
    d = "%s/%s" % (DEST, rel)
    if d not in dest:
        bad.append("归档区缺失: " + d)
    elif dest[d] != size:
        bad.append("size 不符: %s %d!=%d" % (d, dest[d], size))
print("② 逐件核对 %d 件：异常 %d" % (len(moves), len(bad)))
for b in bad[:20]:
    print("   !!", b)

# ③ 集合差：并行会话在扫描后新增/删除的文件（非本次移动造成）
dest_rel = {k[len(DEST) + 1:]: v for k, v in dest_only.items()}
gone = sorted(set(before) - set(active_only) - set(dest_rel))
new = sorted(set(active_only) - set(before))
print("③ 集合差（并行会话造成，非本次移动）：新增 %d / 消失 %d" % (len(new), len(gone)))
for x in new[:10]:
    print("   + %s" % x)
for x in gone[:10]:
    print("   - %s" % x)

# ④ 门禁项：归档集中不得有 <2h 或 `_m<数字>` 在途件
import re
now = datetime.datetime.now().timestamp()
hot = [k for k in dest_only if now - os.lstat(k).st_mtime <= 7200]
sess = [k for k in dest_only if re.search(r"_m\d+", os.path.basename(k))]
print("④ 归档集中 mtime<2h 在途件 = %d ；文件名带 _m<数字> = %d" % (len(hot), len(sess)))
for x in hot + sess:
    print("   !!", x)

# ⑤ 源文件（宿主）逐件仍在？
host_gone = []
for rel in moves:
    host = rel[:rel.find(".bak")]
    if host and not os.path.exists(host):
        host_gone.append(host)
print("⑤ 宿主文件不存在的归档件 = %d（历史备份，源已删；不影响守恒）" % len(host_gone))
ok = (not bad) and (not hot) and (not sess) and len(dest_only) == len(moves)
print("=" * 62)
print("结论：%s" % ("守恒 PASS" if ok else "守恒 FAIL"))
sys.exit(0 if ok else 1)
