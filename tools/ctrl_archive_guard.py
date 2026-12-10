"""`tools/archive_guard.py` 的阳性对照（判据 35gb：新器必须自证能红）。

为什么要对照
------------
`archive_guard.py` 的结论是「✅ 全部在位」——**恒绿型输出**最危险：它一旦坏掉
（比如登记表路径一个都没收进来、`protected_paths()` 空集），报告仍然一片 ✅，
而真实缺失会被静默放过。所以这里逐相造**反向**证据：

| 相 | 造什么 | 期望 |
| --- | --- | --- |
| ① | 真仓库 | rc=0，含「全部在位」 |
| ② | 受保护件缺失，但归档区有同名副本 | rc=1，点名「归档区有副本」＋副本路径 |
| ③ | 受保护件缺失，归档区也没有 | rc=1，点名「归档区无副本」 |
| ④ | `baselines[]` 是仓库根相对 | 收成 `docs/x.md`，⛔ 不是 `tools/docs/x.md` |
| ⑤ | `block()` 三个方向 | 命中声明路径／放过无关件／放过 `.bak` 副本 |
| ⑥ | 器自带 `--selftest` | rc=0 |
| ⑦ | 登记表不存在 | 抛异常即可（⛔ 不许静默返回「全部在位」） |

⛔ 全部在临时目录里造，不碰真实归档区、不写仓库。
"""

import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import json
import os
import shutil
import subprocess
import sys
import tempfile

# 🔴 编码护栏必须放在**首个非 GBK 输出之前**：本文件 L60+ 就要 print '✅'，
#    原先写在 `__main__` 里（文件末尾）⇒ `ctrl_encoding_guard.py` 核 B 判
#    「护栏晚于首个非 GBK 输出 ⇒ 护栏没生效」（2026-10-29 实测）。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import archive_guard as ag  # noqa: E402

PASS = 0


def _fake_root(tmp, entries, *, put=(), archive_copies=()):
    """造一个假仓库根：`tools/checkers.json` ＋ `put` 里列的文件 ＋ 归档区副本。"""
    root = os.path.join(tmp, "repo")
    os.makedirs(os.path.join(root, "tools"), exist_ok=True)
    reg = os.path.join(root, "tools", "checkers.json")
    with io.open(reg, "w", encoding="utf-8") as f:
        json.dump({"checkers": entries}, f, ensure_ascii=False, indent=1)
    for rel in put:
        p = os.path.join(root, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with io.open(p, "w", encoding="utf-8") as f:
            f.write("x\n")
    for rel, content in archive_copies:
        p = os.path.join(root, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(content)
    return root, reg


def _check(label, cond, extra=""):
    global PASS
    if cond:
        PASS += 1
        print("  ✅ %s" % label)
    else:
        print("  ❌ %s %s" % (label, extra))


def main():
    # ① 真仓库
    real = ag.report(quiet=True)
    _check("① 真仓库全部在位 ⇒ rc=0", real == 0, "rc=%r" % (real,))

    tmp = tempfile.mkdtemp(prefix="_ctrl_ag_")
    try:
        entries = [{"file": "check_a.py", "kind": "screen"},
                   {"file": "check_b.py", "kind": "screen",
                    "mirror_review": {"ctrl": "ctrl_b.py", "baselines": ["docs/base_b.md"]}}]
        # ② 缺失但有归档副本
        root2, reg2 = _fake_root(
            tmp, entries, put=("tools/check_a.py",),
            archive_copies=(("tools/_archive_products_20991231/check_b.py", "old\n"),))
        buf = io.StringIO()
        _stdout, sys.stdout = sys.stdout, buf
        try:
            rc2 = ag.report(root=root2, registry=reg2)
        finally:
            sys.stdout = _stdout
        out2 = buf.getvalue()
        _check("② 缺失＋归档区有副本 ⇒ rc=1 且点名副本", rc2 == 1 and "归档区有副本" in out2
               and "_archive_products_20991231" in out2, "rc=%r out=%r" % (rc2, out2[-160:]))

        # ③ 缺失且无副本
        root3, reg3 = _fake_root(tmp, entries, put=("tools/check_a.py", "docs/base_b.md"),)
        # 故意不建 tools/ctrl_b.py ⇒ 缺失且归档区没有
        buf = io.StringIO()
        _stdout, sys.stdout = sys.stdout, buf
        try:
            rc3 = ag.report(root=root3, registry=reg3)
        finally:
            sys.stdout = _stdout
        out3 = buf.getvalue()
        _check("③ 缺失且无副本 ⇒ rc=1 且点名无副本", rc3 == 1 and "归档区无副本" in out3,
               "rc=%r out=%r" % (rc3, out3[-160:]))

        # ④ baselines 基准＝仓库根
        prot = ag.protected_paths(entries=entries)
        _check("④ baselines 收成仓库根相对", "docs/base_b.md" in prot
               and "tools/docs/base_b.md" not in prot, "prot_keys=%r" % sorted(prot)[:6])
        _check("④b file→tools/、ctrl→tools/", "tools/check_a.py" in prot and "tools/ctrl_b.py" in prot)

        # ⑤ block() 三方向
        ok5 = (ag.block("check_a.py", prot) is not None
               and ag.block("tools/unrelated.py", prot) is None
               and ag.block("tools/check_a.py.bak_x", prot) is None)
        _check("⑤ block() 命中／放过／放过 .bak 副本", ok5)

        # ⑥ 器自带自检
        r = subprocess.run([sys.executable, os.path.join(HERE, "archive_guard.py"), "--selftest"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        _check("⑥ 器自带 --selftest rc=0", r.returncode == 0, "rc=%r %s" % (r.returncode, r.stdout[-120:]))

        # ⑦ 登记表缺失 ⇒ 必须炸，⛔ 不许静默「全部在位」
        raised = False
        try:
            ag.report(root=root3, registry=os.path.join(tmp, "no_such_registry.json"))
        except Exception:
            raised = True
        _check("⑦ 登记表缺失 ⇒ 抛异常（不静默）", raised)

        # ⑧ block_tree()：整树退役的刹车（2026-10-29 补 · 主人 m02559 第①条）
        #    ⚠️ 必须 `block_tree("tools")` 就能拦住 —— 事故原型正是「整目录被带走」，
        #    逐件闸门（--inner-files）当时根本没走到。反向：归档区那种不含契约件的树必须放过。
        bt_hit = ag.block_tree("tools", prot)
        bt_bare = ag.block_tree("tools/", prot)
        bt_miss = ag.block_tree("tools/_archive_bak_20991231", prot)
        bt_file = ag.block_tree("tools/check_a.py", prot)
        ok8 = (bt_hit is not None and "树内含受保护件" in bt_hit
               and bt_bare is not None
               and bt_miss is None and bt_file is not None)
        _check("⑧ block_tree 整树命中／裸 tools 不双写前缀／不含契约件的树放过／单件仍命中",
               ok8, "hit=%r bare=%r miss=%r file=%r" % (bt_hit, bt_bare, bt_miss, bt_file))
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    total = 9
    print("=" * 70)
    if PASS == total:
        print("✅ 阳性对照全部通过（%d/%d）" % (PASS, total))
        return 0
    print("❌ 阳性对照未全部通过（%d/%d）" % (PASS, total))
    return 1


if __name__ == "__main__":
    sys.exit(main())
