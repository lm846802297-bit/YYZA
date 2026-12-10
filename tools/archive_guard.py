"""归档守卫：⛔ 别把「检查器的约束文件」当垃圾搬走／删掉。

背景（2026-10-29 实证，主人 m02297 第②条）
--------------------------------------------------------------
归档整理那一轮，两个 gate 的**约束文件**被搬进了 `tools/_archive_products_20261028/`：

* `tools/output_contract_allowlist.json` —— `check_output_contract.py` 的豁免表
  ⇒ 未登记候选 2 → 4（看着像「有新的违规」，其实是表没了）。
* `tools/archive_refs_exempt.json` —— `check_archive_refs.py` 的豁免表，且它**从未入过库**
  ⇒ 该 **gate**（`ok_rc=[0]`, `review_rc=[2]`）从 `✅ PASS` 静默退化成 `rc=2`，
  `run_checks` 把 `2` 记成 **REVIEW** ⇒ 14 条豁免全丢却长得像「有候选待复核」。

也就是说：**约束文件丢了，器不会红，它会变「温柔」**。所以两份保护：

1. `protected_paths()` —— 从 `tools/checkers.json` 收集「被登记引用」的路径
   （`file` / `mirror_review.ctrl` / `mirror_review.baselines[]`），
   供搬移/删除类工具在动手前 `block()` 自查。
2. `--report` —— 只读侦察：这些路径**现在还在不在**、若不在，归档区／回收站里
   有没有同名副本（有 ⇒ 一条命令拷回来，不用翻 git 历史）。

用法：
    python tools/archive_guard.py            # 只读报告（默认）
    python tools/archive_guard.py --quiet    # 只印问题行
    python tools/archive_guard.py --selftest # 守卫自检（⛔ 不碰真实归档区）

⛔ 本器不搬、不删任何文件；它是「别人动手前的刹车」和「出事后 10 秒定位」。
"""

import argparse
import glob
import io
import json
import os
import sys

# 编码护栏必须在**任何输出之前**（2026-10-29 实测：`ctrl_encoding_guard.py` 核 B 会抓
# 「护栏晚于首个非 GBK 输出」⇒ GBK 管道下第一个 ✅ 就把自己写崩，护栏形同不存在）。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join(ROOT, "tools", "checkers.json")
# 归档区/回收站的搜索根（只读扫描，别在这里加会写盘的东西）
ARCHIVE_GLOBS = ("tools/_archive", "tools/_rollback", ".trash")


def _posix(p):
    return p.replace("\\", "/")


def _normalize(rel, under_tools=True):
    """把登记表里的写法统一成「仓库相对、正斜杠」。

    ⚠️ 两类字段的基准**不同**（2026-10-29 实证，别一律加 `tools/`）：
    · `file` / `mirror_review.ctrl` ⇒ 相对 `tools/`（登记表里的写法就是裸文件名）；
    · `mirror_review.baselines[]`   ⇒ **相对仓库根**（实测有 `docs/…`、`.dsh/skills/…`、
      `design/art-bible/…` 这类条目，硬加 `tools/` 会造出 7 条假缺失）。
    """
    rel = _posix(str(rel or "")).strip()
    if not rel:
        return ""
    if rel.startswith("./"):
        rel = rel[2:]
    if under_tools and not rel.startswith("tools/"):
        rel = "tools/" + rel
    return rel


def load_entries(registry=None):
    """读 checkers.json；结构兼容 {checkers:[...]} 与裸 list。"""
    path = registry or REGISTRY
    with io.open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        return data.get("checkers") or data.get("entries") or []
    return data


def protected_paths(entries=None, registry=None):
    """返回 {仓库相对路径: 为什么受保护}。

    受保护 = 被 `checkers.json` **登记引用**的路径（⛔ 不是「所有 tools/*.py」）：
    登记表里的 `file`、`mirror_review.ctrl`、`mirror_review.baselines[]`。
    这些是「凭它才敢说这个 gate 没问题」的证据链 —— 它们丢了，器不会红，只会变温柔。
    """
    if entries is None:
        entries = load_entries(registry)
    out = {}
    # 登记表自身也算约束文件（它丢了，整个回归就只剩 0 条检查器）
    out[_posix(os.path.relpath(REGISTRY, ROOT))] = "checkers.json 登记表自身"
    for e in entries:
        f = _normalize(e.get("file"))
        if f:
            out.setdefault(f, "登记件（kind=%s）" % e.get("kind", "?"))
        mr = e.get("mirror_review") or {}
        ctrl = _normalize(mr.get("ctrl"))
        if ctrl:
            out.setdefault(ctrl, "对照件（%s 的 mirror_review.ctrl）" % _normalize(e.get("file")))
        for b in (mr.get("baselines") or []):
            bb = _normalize(b, under_tools=False)
            if bb:
                out.setdefault(bb, "基线文件（%s 的 mirror_review.baselines）" % _normalize(e.get("file")))
    return out


def block(rel, protected=None):
    """搬移/删除前的刹车：受保护 ⇒ 返回原因字符串，否则 None。

    调用方（`trash_retire.py --inner-files`）用它逐件拦截。
    """
    if protected is None:
        protected = protected_paths()
    return protected.get(_normalize(rel))


def block_tree(rel, protected=None):
    """**整目录/整树**退役前的刹车（2026-10-29 补 · 主人 m02559 第①条）。

    和 `block()` 的区别：`block()` 问「这一件本身受不受保护」，而整目录退役时
    被删的是**整棵树** —— 只要树里有任何一个受保护件，整棵树都不能走。
    事故原型：`tools/output_contract_allowlist.json` 就是被「整目录归档」带走的，
    逐件闸门（`--inner-files`）当时根本没被走到。

    返回 `(原因字符串 or None)`；命中时原因里带上「树内第一个受保护件」的路径，
    方便人一眼看出是哪份证据链挡住的。
    """
    if protected is None:
        protected = protected_paths()
    # ⚠️ 整树退役传进来的是**仓库相对**路径（如 `tools/_archive_bak_20261020`）⇒
    #    这里必须 `under_tools=False`：否则裸 `tools` 会被再补一层变成 `tools/tools`
    #    （2026-10-29 实测，把「整棵 tools 目录」误放行）。
    rel = _normalize(rel, under_tools=False)
    why = protected.get(rel)
    if why:
        return why
    pref = rel.rstrip("/") + "/"
    for p in sorted(protected):
        if p == rel or p.startswith(pref):
            return "树内含受保护件 %s（%s）" % (p, protected[p])
    return None


def _walk_archives(root=None):
    """产出 (归档区相对路径, 文件名) —— 只读遍历，⛔ 不写盘。

    ⚠️ `ARCHIVE_GLOBS` 是**前缀**不是目录名（2026-10-29 对照相②抓到的真 bug）：
    真实归档区是 `tools/_archive_bak_20261020/`、`tools/_archive_products_20261028/`
    这类**同级兄弟目录**，并不存在名为 `tools/_archive` 的父目录 ⇒ 按字面 `os.path.isdir`
    判断会让本器「一个归档区都没扫」，于是永远报「无副本」——恒绿型假阴性。
    正解＝按前缀 glob（`tools/_archive*` 同时覆盖 `_archive_bak_*` / `_archive_products_*`）。
    """
    root = root or ROOT
    for pref in ARCHIVE_GLOBS:
        for base in sorted(glob.glob(os.path.join(root, pref.replace("/", os.sep) + "*"))):
            if not os.path.isdir(base):
                continue
            for dirpath, _dirnames, filenames in os.walk(base):
                for fn in filenames:
                    full = os.path.join(dirpath, fn)
                    try:
                        rel = _posix(os.path.relpath(full, root))
                    except ValueError:
                        # 2026-10-29 实测：`.trash/` 里有一个文件名就是 `\\.\nul` 的杂项
                        # （某个探针把 NUL 设备名当普通文件写出来了）⇒ `relpath` 抛
                        # `ValueError: path is on mount '\\\\.\\nul'`。⛔ 这不是本器该
                        # 处理的清理对象 —— 跳过并继续扫，别让一个怪名把整份报告打挂。
                        continue
                    yield rel, fn


def report(root=None, quiet=False, entries=None, registry=None):
    """只读报告：受保护路径是否在位；不在位时归档区有没有同名副本。"""
    root = root or ROOT
    prot = protected_paths(entries=entries, registry=registry)
    missing = []
    for rel in sorted(prot):
        if not os.path.exists(os.path.join(root, rel.replace("/", os.sep))):
            missing.append(rel)

    rescued = {}
    if missing:
        want = {os.path.basename(m): m for m in missing}
        for arch_rel, fn in _walk_archives(root):
            hit = want.get(fn)
            if hit:
                rescued.setdefault(hit, []).append(arch_rel)

    if not quiet:
        print("[archive-guard] 受保护路径 %d 条（来自 %s）"
              % (len(prot), _posix(os.path.relpath(registry or REGISTRY, root))))
        print("   在位 %d ｜ 缺失 %d" % (len(prot) - len(missing), len(missing)))

    for rel in missing:
        copies = rescued.get(rel) or []
        if copies:
            print("❌ 缺失但归档区有副本 ⇒ 拷回即可：%s" % rel)
            for c in copies[:3]:
                print("     副本：%s" % c)
        else:
            print("❌ 缺失且归档区无副本（须重建或补登记）：%s" % rel)

    if not quiet:
        print("结论：%s" % ("✅ 全部在位" if not missing else "⛔ %d 条缺失" % len(missing)))
    return 0 if not missing else 1


def _tree_stats(full):
    """只读统计：`(文件数, 总字节)`。⛔ 不跟随符号链接、⛔ 不读内容。"""
    n = 0
    nbytes = 0
    for dirpath, _dirnames, filenames in os.walk(full):
        for fn in filenames:
            try:
                nbytes += os.path.getsize(os.path.join(dirpath, fn))
            except OSError:
                continue
            n += 1
    return n, nbytes


def tree_report(rel_dir, root=None, entries=None, registry=None):
    """整树退役**预演**（只读）：这棵树会不会被拦、拦在哪几件（2026-10-29 · 主人 m02538 第①条）。

    动机：`trash_retire.py` 的顶层分支虽然已经接了闸门，但**跑完 `--apply` 才发现整批被跳过**
    仍然很糟——尤其是「整目录归档」这种一次性动作，被跳过的目录会让人误以为已经清完。
    本函数把这步提前成一句命令：⛔ 不动任何文件，只回答「会不会拦 / 拦在哪」。

    退出码：0＝不拦（可以走退役流程，但仍受 §六.5 的天数口径约束）｜1＝会被拦｜2＝预演不了
    （目录不存在等 ⇒ ⛔ 别把「预演不了」读成「可以退役」）。
    """
    root = root or ROOT
    rel = _normalize(rel_dir, under_tools=False)
    full = os.path.join(root, rel.replace("/", os.sep))
    if not os.path.exists(full):
        print("⛔ 预演不了：目录不存在 %s（rc=2，⛔ 别读成「可以退役」）" % rel)
        return 2
    prot = protected_paths(entries=entries, registry=registry)
    pref = rel.rstrip("/") + "/"
    why = prot.get(rel)
    inside = [p for p in sorted(prot) if p == rel or p.startswith(pref)]
    n_files, n_bytes = _tree_stats(full)
    print("[archive-guard] 整树预演：%s（%d 个文件／%.1f MB）"
          % (rel, n_files, n_bytes / 1048576.0))
    if why or inside:
        print("⛔ 会被拦下 —— %s" % (why or ("树内含受保护件 %d 件" % len(inside))))
        for p in inside[:12]:
            print("     受保护：%-58s %s" % (p, prot[p]))
        if len(inside) > 12:
            print("     …另有 %d 件（用 --list 看全表）" % (len(inside) - 12))
        print("   ⇒ 先把这些件按 §六.6 收进 tools/_rollback_<对象>_<日期>/、或改登记指向，"
              "再退役整树。")
        return 1
    print("✅ 不拦（树内无登记引用件）—— 但仍受 §六.5 的退役口径约束（默认 14 天），"
          "⛔ 预演≠已退役")
    return 0


def selftest():
    """自检：用**假登记表**验证解析与刹车，⛔ 不读真实归档区、不写盘。"""
    cases = []
    fake = [
        {"file": "check_a.py", "kind": "gate",
         "mirror_review": {"ctrl": "ctrl_a.py", "baselines": ["tools/base_a.json"]}},
        {"file": "tools/check_b.py", "kind": "screen"},
    ]
    prot = protected_paths(entries=fake)
    cases.append(("file 归一化", "tools/check_a.py" in prot))
    cases.append(("已带 tools/ 前缀不重复加", "tools/tools/check_b.py" not in prot and "tools/check_b.py" in prot))
    cases.append(("mirror_review.ctrl 收进来", "tools/ctrl_a.py" in prot))
    cases.append(("baselines 收进来", "tools/base_a.json" in prot))
    cases.append(("block() 命中受保护路径", block("check_a.py", prot) is not None))
    cases.append(("block() 放过未登记路径", block("tools/whatever.py", prot) is None))
    cases.append(("block() 放过 .bak 副本", block("tools/check_a.py.bak_x", prot) is None))
    # 整树闸门（2026-10-29 补 · 主人 m02559 第①条）——⛔ 只断言语义，不碰真实归档区
    cases.append(("block_tree() 命中树内含受保护件", block_tree("tools", prot) is not None))
    cases.append(("block_tree() 放过树内无受保护件的子树", block_tree("tools/_nothing_here", prot) is None))
    cases.append(("block_tree() 本身是受保护件也命中", block_tree("tools/check_a.py", prot) is not None))
    # 整树预演（主人 m02538 第①条）：目录不存在 ⇒ rc=2（⛔ 别读成「可以退役」）
    # ⚠️ 预演会打印「⛔ 预演不了…」，自检里要吞掉这行噪声，⛔ 别让它混进 PASS 日志
    import contextlib
    import io as _io
    with contextlib.redirect_stdout(_io.StringIO()):
        _rc_missing = tree_report("tools/_no_such_tree_dir_xyz", entries=fake)
    cases.append(("tree_report() 目录不存在 ⇒ rc=2", _rc_missing == 2))

    ok = 0
    for name, good in cases:
        if good:
            ok += 1
        else:
            print("❌ %s" % name)
    print("SELFTEST: %d/%d 通过" % (ok, len(cases)))
    return 0 if ok == len(cases) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="归档守卫（只读）：检查器的约束文件是否在位")
    ap.add_argument("--quiet", action="store_true", help="只印问题行")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--list", action="store_true", help="列出全部受保护路径")
    ap.add_argument("--tree-report", metavar="REL_DIR",
                    help="整树预演（只读）：这棵树退役会不会被拦、拦在哪几件")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.tree_report:
        return tree_report(a.tree_report)
    if a.list:
        for rel, why in sorted(protected_paths().items()):
            print("%-58s %s" % (rel, why))
        return 0
    return report(quiet=a.quiet)


if __name__ == "__main__":
    sys.exit(main())
