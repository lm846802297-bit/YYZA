# -*- coding: utf-8 -*-
"""tools/archive_dedupe.py 的阳性对照（判据 35vm／35wq：先证明它能删对、也能拒删，再信它的清单）。

用例（全部自造夹具，⛔ 不碰真实归档区）：
  A 干跑：1 项同字节 ⇒ rc=1 且点名；**一个文件都没少**（干跑不可能删东西）
  A2 `--json`：`identical_total` ＝1、`applied`＝false
  B `--apply`：只删同字节那 1 项；differs／only-here 原样保留；仓库正本**字节不变**；日志落盘且含 DELETED
  B2 `--apply` 后复跑干跑：rc=0「没有可清退的同字节子集」（幂等）
  C 路径映射：`<…>_YYZA/game/x` 对到 `YYZA/game/x`（A 的夹具就是靠这条才可能 identical）
  D 🔴 **删前二次校验**：清单生成后仓库正本被改 ⇒ 该件**拒绝删除**、计入 skipped、快照文件仍在
  E 注入 verifier 恒 False ⇒ 一件都不删（证明开关真的在链路上，⛔ 不是摆设）
  F `--repo` 指向没有 YYZA/ 的目录 ⇒ rc=3（环境不满足，⛔ 不静默扫空）
  G `--root` 不存在 ⇒ rc=2
"""
import hashlib
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import io
import os
import shutil
import subprocess
import sys
import tempfile

NL = chr(10)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "archive_dedupe.py")

PASS, FAIL = [], []


def ck(ok, name, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  ✅ " if ok else "  ❌ ") + name + ((" ｜ " + str(detail)) if detail else ""))


def run(*args):
    p = subprocess.run([sys.executable, TOOL] + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=180,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def w(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, "wb") as f:
        f.write(data)


def md5(path):
    return hashlib.md5(io.open(path, "rb").read()).hexdigest()


def fixture(tmp):
    """造 repo ＋ snapshot：a 同字节／b 不同／d 仓库没有／junk 顶层无人认领／日志文件被跳过。"""
    repo = os.path.join(tmp, "repo")
    w(os.path.join(repo, "YYZA", "game", "a.png"), b"AAA-same")
    w(os.path.join(repo, "YYZA", "game", "b.png"), b"BBB-repo-version")
    snap = os.path.join(tmp, "snap", "tests_probe_YYZA")
    w(os.path.join(snap, "game", "a.png"), b"AAA-same")           # identical
    w(os.path.join(snap, "game", "b.png"), b"BBB-OLD")            # differs
    w(os.path.join(snap, "game", "d.png"), b"DDD-only-here")      # only-here
    w(os.path.join(snap, "junk.rpy.bak_cg7"), b"top-level junk")  # only-here
    w(os.path.join(snap, ".retire_log.tsv"), b"must be skipped")  # SKIP_FILES
    return repo, os.path.join(tmp, "snap")


print("【A】干跑：1 项同字节 ⇒ rc=1 且点名；⛔ 一个文件都不许少")
tmp = tempfile.mkdtemp(prefix="probe_dedupe_")
try:
    repo, snaproot = fixture(tmp)
    snap_dir = os.path.join(snaproot, "tests_probe_YYZA")
    snap_a = os.path.join(snap_dir, "game", "a.png")
    repo_a = os.path.join(repo, "YYZA", "game", "a.png")
    before = md5(repo_a)
    rc_a, out_a = run("--root", snaproot, "--repo", repo)
    ck(rc_a == 1 and "同字节可清退 1 项" in out_a, "A1 干跑 rc=1 且报「1 项」", rc_a)
    ck(os.path.exists(snap_a) and os.path.exists(repo_a), "A2 干跑后快照与仓库文件都在（⛔ 干跑不删）")

    print(NL + "【A2】--json 机器可读")
    rc_j, out_j = run("--root", snaproot, "--repo", repo, "--json")
    ck('"identical_total": 1' in out_j and '"applied": false' in out_j, "A2 json 计数与 applied 标志", rc_j)

    print(NL + "【C】路径映射 `<…>_YYZA/game/a.png` ⇒ `YYZA/game/a.png`")
    ck("tests_probe_YYZA/game/a.png" in out_a and "YYZA/game/a.png" in out_a,
       "C1 清单里两侧路径都点名（映射成立才可能判 identical）")

    print(NL + "【D】🔴 删前二次校验：仓库正本在清单后被改 ⇒ 必须拒删")
    sys.path.insert(0, HERE)
    import archive_dedupe as m
    log_d = os.path.join(tmp, "cleanup_d.tsv")          # ⛔ 别用默认日志路径：会写进真实归档区
    rep = m.classify(snaproot, repo)
    ck(len(rep["identical"]) == 1, "D1 前置：classify 判出 1 项同字节", len(rep["identical"]))
    w(repo_a, b"AAA-CHANGED-AFTER-SCAN")                            # 模拟「清单生成后正本被改」
    deleted, skipped, freed, logp = m.apply_identical(rep["identical"], snaproot, repo, log_path=log_d)
    ck(not deleted and len(skipped) == 1 and os.path.exists(snap_a),
       "D2 正本变了 ⇒ skipped 1 项、快照件仍在", [s[1][:18] for s in skipped])
    ck(freed == 0, "D3 未删 ⇒ freed 0 字节", freed)
    w(repo_a, b"AAA-same")                                          # 复原

    print(NL + "【E】注入 verifier 恒 False ⇒ 一件都不删")
    rep2 = m.classify(snaproot, repo)
    deleted2, skipped2, freed2, _ = m.apply_identical(
        rep2["identical"], snaproot, repo, log_path=os.path.join(tmp, "cleanup_e.tsv"),
        verifier=lambda a, b: False)
    ck(not deleted2 and len(skipped2) == 1 and os.path.exists(snap_a),
       "E1 verifier 拒绝 ⇒ 0 删除、1 skipped（开关真在链路上）")

    print(NL + "【B】--apply：只删同字节，其它原样，仓库正本字节不变")
    log_b = os.path.join(tmp, "cleanup_b.tsv")
    rc_b, out_b = run("--root", snaproot, "--repo", repo, "--apply", "--log", log_b)
    ck(rc_b == 0, "B1 apply rc=0", rc_b)
    ck(not os.path.exists(snap_a), "B2 同字节件已删")
    ck(os.path.exists(os.path.join(snap_dir, "game", "b.png"))
       and os.path.exists(os.path.join(snap_dir, "game", "d.png"))
       and os.path.exists(os.path.join(snap_dir, "junk.rpy.bak_cg7")),
       "B3 differs／only-here 全部保留（⛔ 只删 identical）")
    ck(md5(repo_a) == before, "B4 仓库正本 md5 不变（正本只读）")
    ck(os.path.exists(log_b), "B5 删除日志已落盘", log_b)
    txt = io.open(log_b, encoding="utf-8", errors="replace").read() if os.path.exists(log_b) else ""
    ck(txt.count("DELETED") == 1 and "game/a.png" in txt, "B6 日志逐条含 1 行 DELETED")

    print(NL + "【B2】apply 后复跑干跑 ⇒ rc=0（幂等）")
    rc_b2, out_b2 = run("--root", snaproot, "--repo", repo)
    ck(rc_b2 == 0 and "没有可清退" in out_b2, "B2 复跑 rc=0「没有可清退的同字节子集」", rc_b2)

    print(NL + "【F】--repo 不像仓库根 ⇒ rc=3")
    bogus = os.path.join(tmp, "notrepo")
    os.makedirs(bogus, exist_ok=True)
    rc_f, out_f = run("--root", snaproot, "--repo", bogus)
    ck(rc_f == 3 and "不像仓库根" in out_f, "F1 rc=3（环境不满足，⛔ 不静默扫空）", rc_f)

    print(NL + "【G】--root 不存在 ⇒ rc=2")
    rc_g, out_g = run("--root", os.path.join(tmp, "__no_such__"), "--repo", repo)
    ck(rc_g == 2 and "扫描根不存在" in out_g, "G1 rc=2", rc_g)

    print(NL + "【H】纯函数：备份后缀剥离 ＋ 扁平编码解码（判据 35wq·补 · 2026-10-28）")
    ck(m.strip_bak_suffix("fringefix/spr__cl__a.png.bak_fringefix20261025")
       == "fringefix/spr__cl__a.png", "H1 去掉末段 `.bak_<tag>` 后缀")
    ck(m.strip_bak_suffix("tools/x.py") == "tools/x.py", "H2 没有后缀的路径原样返回（⛔ 别当所有点号后缀）")
    ck(m.decode_flat_name("spr__cl__a.png") == "YYZA/game/images/spr/cl/a.png",
       "H3 `spr__<子目录>__<文件>` 解码成仓库路径")
    ck(m.decode_flat_name("spr__a.png") is None, "H4 🔴 `spr__` 缺子目录 ⇒ 解码失败（⛔ 别猜成 images/spr/a.png）")
    ck(m.decode_flat_name("bg__bgw.png") == "YYZA/game/images/bg/bgw.png", "H5 `bg__<文件>` 解码")
    ck(m.decode_flat_name("manor.rpy") is None, "H6 非编码名 ⇒ None")
    ck(m.repo_candidates(["fringefix", "spr__cl__a.png.bak_fringefix20261025"])[-1]
       == "YYZA/game/images/spr/cl/a.png", "H7 候选表末位是解码路径（前面几条按原样/去后缀试）")
    ck(m.repo_candidates(["tests_x_YYZA", "game", "a.png"])[:2] == ["game/a.png", "YYZA/game/a.png"],
       "H8 整树快照的两条老口径没被破坏")

    print(NL + "【I】端到端：扁平编码的立绘备份也要能判「同字节」（判据 35wq·补）")
    repo2 = os.path.join(tmp, "repo2")
    w(os.path.join(repo2, "YYZA", "game", "images", "spr", "cl", "a.png"), b"SPR-CL-SAME")
    w(os.path.join(repo2, "YYZA", "game", "images", "bg", "bgw.png"), b"BG-SAME")
    snap2 = os.path.join(tmp, "snap2")
    ff = os.path.join(snap2, "fringefix")
    w(os.path.join(ff, "spr__cl__a.png.bak_fringefix20261025"), b"SPR-CL-SAME")   # identical（带后缀）
    w(os.path.join(ff, "bg__bgw.png"), b"BG-SAME")                                # identical（无后缀）
    w(os.path.join(ff, "spr__cl__zzz.png.bak_fringefix20261025"), b"SPR-ZZZ")     # only_here（无正本）
    w(os.path.join(ff, "spr__nosub.png.bak_fringefix20261025"), b"SPR-NOSUB")     # only_here（缺子目录）
    rc_i, out_i = run("--root", snap2, "--repo", repo2)
    ck(rc_i == 1 and "同字节可清退 2 项" in out_i, "I1 两个扁平编码件都判成同字节", rc_i)
    ck("YYZA/game/images/spr/cl/a.png" in out_i and "YYZA/game/images/bg/bgw.png" in out_i,
       "I2 清单点名解码后的仓库路径（人一眼能核对）")
    ck("仓库没有 2 项" in out_i, "I3 🔴 缺子目录的名字不算解码成功 ⇒ 仍是「仓库没有」，⛔ 不瞎猜")
    rc_i2, out_i2 = run("--root", snap2, "--repo", repo2, "--apply", "--log", os.path.join(tmp, "cl_i.tsv"))
    ck(os.path.exists(os.path.join(ff, "spr__cl__zzz.png.bak_fringefix20261025"))
       and not os.path.exists(os.path.join(ff, "spr__cl__a.png.bak_fringefix20261025")),
       "I4 apply 只删解码成功的两项、认不出的留着")
finally:
    # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
    #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
    if not rmtree_safe(tmp, tries=3):
        print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

def md5_of_bytes(b):
    import hashlib
    return hashlib.md5(b).hexdigest()


# ───────────────── 层 K：退役两问法（判据 35wq·补3） ─────────────────
import archive_dedupe as AD  # noqa: E402

# K1–K3：分档规则（② git 可还原与否决定位图能否进 B 档）
ck(AD.retire_bucket("x/gui.rpyc", False) == "A", u"K1 .rpyc ⇒ A 档（编译产物可重生成）", AD.retire_bucket("x/gui.rpyc", False))
ck(AD.retire_bucket("x/spr.png", True) == "B" and AD.retire_bucket("x/spr.png", False) == "NONE",
   u"K2 .png 只有 git 可还原才进 B 档，否则 NONE")
ck(AD.retire_bucket("x/d5.rpy", True) == "C" and AD.retire_bucket("x/a.ogg", True) == "NONE",
   u"K3 .rpy ⇒ C 档保留；.ogg ⇒ NONE 保留（⛔ 别把任意后缀当可退役）")

# K4：mtime 问答（① 是否已被后来版本取代）
ck(AD.mtime_status(100.0, 200.0) == "repo_newer"
   and AD.mtime_status(200.0, 100.0) == "snap_newer"
   and AD.mtime_status(150.0, 150.0) == "same_mtime"
   and AD.mtime_status(None, 1.0) == "unknown",
   u"K4 mtime_status 四态")

# K5：git blob sha 与真 git 对齐（⛔ 自造算法必须与 git hash-object 对一次）
_tmpk = tempfile.mkdtemp(prefix="_ctrl_dedupe_k_")
try:
    _f = os.path.join(_tmpk, "blob.bin")
    with io.open(_f, "wb") as fh:
        fh.write(b"hello blob\n")
    _out = ""
    try:
        _p = subprocess.run(["git", "hash-object", _f], capture_output=True, text=True)
        _out = (_p.stdout or "").strip()
    except OSError:
        _out = ""
    if _out:
        ck(AD.git_blob_sha(_f) == _out, u"K5 git_blob_sha 与 git hash-object 一致", _out[:8])
    else:
        ck(bool(AD.git_blob_sha(_f)), u"K5（无 git 可用）改用长度校验 blob sha 非空")
finally:
    # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
    #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 用 rmtree_safe。
    if not rmtree_safe(_tmpk, tries=3):
        print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(_tmpk))

# K6：apply_retire 真搬移（判据 35tu：搬移≠删除）＋ 大小不符必跳过
_tmpk2 = tempfile.mkdtemp(prefix="_ctrl_dedupe_k2_")
try:
    _root = os.path.join(_tmpk2, "snapk")
    _repo = os.path.join(_tmpk2, "repok")
    w(os.path.join(_repo, "YYZA", "game", "a.png"), b"REPO-A")
    w(os.path.join(_root, "tests_YYZA", "game", "a.png"), b"SNAP-A")
    w(os.path.join(_root, "tests_YYZA", "game", "x.rpyc"), b"COMPILED")
    w(os.path.join(_root, "tests_YYZA", "game", "y.rpy"), b"SOURCE")
    w(os.path.join(_root, "tests_YYZA", "game", "zzz.png"), b"SMALL")  # 清单说 99 字节 ⇒ 必须判「大小变了」
    _plan = [
        {"rel": "tests_YYZA/game/a.png", "repo_rel": "YYZA/game/a.png", "size": 6,
         "status": "repo_newer", "ext": ".png", "git_ok": True, "bucket": "B"},
        {"rel": "tests_YYZA/game/x.rpyc", "repo_rel": "YYZA/game/x.rpyc", "size": 8,
         "status": "snap_newer", "ext": ".rpyc", "git_ok": False, "bucket": "A"},
        {"rel": "tests_YYZA/game/y.rpy", "repo_rel": "YYZA/game/y.rpy", "size": 6,
         "status": "repo_newer", "ext": ".rpy", "git_ok": False, "bucket": "C"},
        {"rel": "tests_YYZA/game/zzz.png", "repo_rel": "YYZA/game/zzz.png", "size": 99,
         "status": "repo_newer", "ext": ".png", "git_ok": True, "bucket": "B"},
    ]
    _dest = os.path.join(_tmpk2, "retire_dest")
    _log = os.path.join(_tmpk2, "retire.tsv")
    _moved, _skip, _bytes, _d = AD.apply_retire(_plan, _root, buckets=("A", "B"),
                                                repo=_repo, dest_root=_dest, log_path=_log)
    ck(len(_moved) == 2 and _bytes == 14, u"K6a 只搬 A／B 档（%d 项／%d 字节）" % (len(_moved), _bytes), _moved)
    ck(os.path.exists(os.path.join(_dest, "tests_YYZA", "game", "a.png"))
       and os.path.exists(os.path.join(_dest, "tests_YYZA", "game", "x.rpyc"))
       and not os.path.exists(os.path.join(_root, "tests_YYZA", "game", "x.rpyc")),
       u"K6b 件已离开快照、落到目标（⛔ 未删除）")
    ck(os.path.exists(os.path.join(_root, "tests_YYZA", "game", "y.rpy")),
       u"K6c 🔴 C 档（旧源码）⛔ 一件不动")
    ck(os.path.exists(os.path.join(_root, "tests_YYZA", "game", "zzz.png"))
       and any(u"大小变了" in str(x[1]) for x in _skip),
       u"K6d 🔴 大小与清单不符 ⇒ 跳过不搬（防清单生成后被改）", _skip)
    ck(os.path.exists(os.path.join(_repo, "YYZA", "game", "a.png"))
       and md5(os.path.join(_repo, "YYZA", "game", "a.png")) == md5_of_bytes(b"REPO-A"),
       u"K6e 仓库正本一字节未动")
    ck(os.path.exists(_log) and u"退役搬移" in io.open(_log, encoding="utf-8").read(),
       u"K6f 逐条 TSV 日志已落盘")
finally:
    # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
    #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 用 rmtree_safe。
    if not rmtree_safe(_tmpk2, tries=3):
        print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(_tmpk2))

print(NL + "=" * 70)
print("阳性对照总结：PASS %d ｜ FAIL %d" % (len(PASS), len(FAIL)))
print("结论：%s" % ("✅ 全部成立" if not FAIL else "❌ 有失败项：" + ", ".join(FAIL)))
sys.exit(0 if not FAIL else 1)
