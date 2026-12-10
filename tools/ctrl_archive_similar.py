# -*- coding: utf-8 -*-
"""阳性对照：`tools/archive_similar.py`（判据 35wq·补6「改名换位对账」）。

它要证的是六件事：
  ① 头 md5 只用来**粗筛**：头同尾不同必须判 `near`，⛔ 绝不能进 identical；
  ② 尺寸不同 ⇒ 直接不出候选（`classify_pair` 返回 None）；
  ③ 仓库索引**跳过归档区/中转区**（否则快照件会跟归档区里自己的副本配成对）；
  ④ 分档：正本被 git 跟踪 ⇒ A（可退役）、未跟踪 ⇒ C（❌ 不算零损失）；
  ⑤ `--apply` 只搬 A：C 与 near 一个都不能动；正本在两次运行之间被改 ⇒ 必须跳过；
  ⑥ 退出码：有候选=1／无事=0／`--repo` 不成仓库根=3／无根=2。

夹具尺寸取 `SZ = 8192`（> `MIN_SIZE = 4096`，否则索引会把夹具全过滤掉 —— 这一条本身也是对照的意义）。

跑法：python tools/ctrl_archive_similar.py     （末行 RESULT，rc 同语义）
"""
import hashlib
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

# 核 D（check_encoding_guard）：本器要 spawn python 子进程（run_cli）⇒ 子进程也必须有 UTF-8 环境，
# 否则它自己一 print 非 GBK 字符就崩（与判据 35nn 同族）。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import archive_similar as AS                                      # noqa: E402

NL = "\n"
HEAD = 1024
SZ = 8192
LAYERS = []
FAILS = []


def ck(name, cond, detail=""):
    LAYERS.append((name, bool(cond), detail))
    if not cond:
        FAILS.append("%s%s" % (name, ("｜" + detail) if detail else ""))
    print("%s %s%s" % ("✅" if cond else "❌", name, ("｜" + detail) if detail else ""))
    return bool(cond)


def blob(head_byte, tail_byte):
    return head_byte * HEAD + tail_byte * (SZ - HEAD)


def w(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = "wb" if isinstance(data, bytes) else "w"
    with io.open(path, mode, newline="" if mode == "w" else None) as f:
        f.write(data)
    return path


def fixture(tmp):
    """repo + 两个快照根；返回 (repo_root, snap1, snap2, rel)。"""
    repo = os.path.join(tmp, "repo")
    YY = os.path.join(repo, "YYZA")
    spr = os.path.join(YY, "game", "images", "spr", "expr")
    w(os.path.join(spr, "spr_a_01.png"), blob(b"A", b"T"))                      # 已跟踪资产
    w(os.path.join(spr, "spr_b_01.png.bak_fullbody"), blob(b"B", b"U"))         # 未跟踪备份＝C 档正本
    w(os.path.join(spr, "spr_c_01.png"), blob(b"A", b"X"))                      # 头同尾异对照
    w(os.path.join(YY, "tools", "_archive_bak_20990101", "spr_a_01.png"), blob(b"A", b"T"))  # 归档区，⛔ 不索引
    snap1 = os.path.join(tmp, "snap1")
    fx = os.path.join(snap1, "fringefix")
    w(os.path.join(fx, "spr__expr__spr_a_99.png.bak_fringefix20991231"), blob(b"A", b"T"))  # A 档
    w(os.path.join(fx, "spr__expr__spr_b_99.png.bak_fringefix20991231"), blob(b"B", b"U"))  # C 档
    w(os.path.join(fx, "spr__expr__spr_c_99.png.bak_fringefix20991231"), blob(b"A", b"Y"))  # near
    w(os.path.join(fx, "tg__unique.png.bak_x"), b"Z" * (SZ + 77))                            # 未匹配
    # 夹具必须是**真 git 仓库**：CLI 层靠 `git ls-files` 判 A／C 档，非仓库时全落 C 档（⛔ 会漏测）
    subprocess.run(["git", "init", "-q", repo], capture_output=True)
    subprocess.run(["git", "-C", repo, "add", "--",
                    "YYZA/game/images/spr/expr/spr_a_01.png"], capture_output=True)
    snap2 = os.path.join(tmp, "snap2")
    w(os.path.join(snap2, "tiny.txt"), b"n" * 10)                                            # 低于 min_size
    return repo, snap1, snap2, {
        "tracked": "game/images/spr/expr/spr_a_01.png",
        "untracked": "game/images/spr/expr/spr_b_01.png.bak_fullbody",
        "near": "game/images/spr/expr/spr_c_01.png",
        "a_snap": "fringefix/spr__expr__spr_a_99.png.bak_fringefix20991231",
        "b_snap": "fringefix/spr__expr__spr_b_99.png.bak_fringefix20991231",
        "near_snap": "fringefix/spr__expr__spr_c_99.png.bak_fringefix20991231",
    }


def run_cli(*args):
    p = subprocess.run([sys.executable, os.path.join(HERE, "archive_similar.py")] + list(args),
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=300)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_sim_")
    old_repo = AS.DEFAULT_REPO
    try:
        repo, snap1, snap2, rel = fixture(tmp)
        YY = os.path.join(repo, "YYZA")
        p_t = os.path.join(repo, "YYZA", rel["tracked"])
        p_b = os.path.join(repo, "YYZA", rel["untracked"])
        old = AS.DEFAULT_REPO
        AS.DEFAULT_REPO = repo

        # ---------------------------------------------------------------- 层 1 纯函数
        same = w(os.path.join(tmp, "same.bin"), blob(b"A", b"T"))
        nearp = w(os.path.join(tmp, "near.bin"), blob(b"A", b"Z"))
        ck("层1-① 头 md5 同、全 md5 不同 ⇒ near（⛔ 不算 identical）",
           AS.classify_pair(nearp, p_t, SZ) == "near")
        ck("层1-② 全等 ⇒ identical", AS.classify_pair(same, p_t, SZ) == "identical")
        ck("层1-③ 尺寸不符 ⇒ None", AS.classify_pair(same, p_t, SZ - 1) is None)
        ck("层1-④ head_md5 字节数可配（1024 与 512 结果不同）",
           AS.head_md5(p_t, 1024) != AS.head_md5(p_t, 512))

        # ---------------------------------------------------------------- 层 2 索引射程
        idx = AS.index_repo(repo, min_size=AS.MIN_SIZE)   # 索引用「含 YYZA/ 的仓库根」
        relp = dict((k, "YYZA/" + v) for k, v in rel.items())
        all_rel = [r for v in idx.values() for r, _h in v]
        ck("层2-① 索引含已跟踪资产", relp["tracked"] in all_rel, "idx=%d" % len(all_rel))
        ck("层2-② 索引含未跟踪备份（否则 C 档判不出来）", relp["untracked"] in all_rel)
        ck("层2-③ 索引⛔ 不含归档区（_archive_ 标记）",
           not any("_archive_" in r for r in all_rel))
        ck("层2-④ min_size 拦掉小文件（8192 进／小于 4096 不进）",
           all(os.path.getsize(os.path.join(repo, r)) >= AS.MIN_SIZE for r in all_rel)
           and relp["tracked"] in all_rel)

        # ---------------------------------------------------------------- 层 3 分档
        rep = AS.classify_similar(snap1, idx, tracked=set([relp["tracked"]]))
        buckets = {r["snap"]: r["bucket"] for r in rep["identical"]}
        ck("层3-① 改名换位共 2 件 ＋ near 1 件",
           len(rep["identical"]) == 2 and len(rep["near"]) == 1,
           "identical=%d near=%d only=%d" % (len(rep["identical"]), len(rep["near"]),
                                             len(rep["only_here"])))
        ck("层3-② 正本已跟踪 ⇒ A 档", buckets.get(rel["a_snap"]) == "A", str(buckets))
        ck("层3-③ 正本未跟踪 ⇒ C 档", buckets.get(rel["b_snap"]) == "C")
        ck("层3-④ near 件⛔ 不进 identical", rel["near_snap"] not in buckets)
        s3 = AS.plan_summary(rep)
        ck("层3-⑤ 汇总只把 A 档计入可清退字节",
           s3["a_items"] == 1 and s3["a_bytes"] == SZ and s3["c_bytes"] == SZ,
           "a=%d/%d c=%d/%d" % (s3["a_items"], s3["a_bytes"], s3["c_items"], s3["c_bytes"]))
        ck("层3-⑥ 独有尺寸件落 only_here（⛔ 不误配）",
           any("tg__unique" in r for r, _s in rep["only_here"]))

        # ---------------------------------------------------------------- 层 4 CLI 干跑
        rc, out = run_cli("--root", snap1, "--repo", repo)
        ck("层4-① 干跑有候选 ⇒ rc=1", rc == 1, "rc=%d" % rc)
        ck("层4-② 输出点名 A 档可清退", "可清退" in out and "RESULT: CANDIDATES" in out)
        rc, out = run_cli("--root", snap1, "--repo", repo, "--json")
        try:
            js = json.loads(out[out.index("{"):out.rindex("}") + 1])
            keys_ok = (js.get("a_items") == 1 and js.get("applied") is False
                       and len(js.get("roots") or []) == 1)
        except Exception as exc:                                    # noqa: BLE001
            keys_ok = False
            js = {"err": str(exc)}
        ck("层4-③ --json 结构（a_items=1／applied=false／roots=1）", keys_ok,
           json.dumps(js, ensure_ascii=False)[:90])
        rc, out = run_cli("--root", snap1, "--repo", repo, "--min-size", "999999")
        ck("层4-④ --min-size 调大后无候选 ⇒ rc=0", rc == 0 and "RESULT: PASS" in out,
           "rc=%d" % rc)

        # ---------------------------------------------------------------- 层 5 --apply
        dest = os.path.join(tmp, "retire")
        log = os.path.join(tmp, "log.tsv")
        rep2 = AS.classify_similar(snap1, idx, tracked=set([relp["tracked"]]))
        moved, skipped, freed, dest_root, log_path = AS.apply_identical(
            rep2, snap1, log_path=log, dest_root=dest)
        ck("层5-① 只搬 A 档 1 件／8192 字节",
           moved == 1 and skipped == 0 and freed == SZ,
           "moved=%d skipped=%d freed=%d" % (moved, skipped, freed))
        ck("层5-② A 档件已离快照、落进目标（保留相对路径）",
           not os.path.isfile(os.path.join(snap1, rel["a_snap"]))
           and os.path.isfile(os.path.join(dest, rel["a_snap"])))
        ck("层5-③ 🔴 C 档件一个不动", os.path.isfile(os.path.join(snap1, rel["b_snap"])))
        ck("层5-④ 🔴 near 件一个不动", os.path.isfile(os.path.join(snap1, rel["near_snap"])))
        ck("层5-⑤ 仓库正本 md5 未变",
           AS.full_md5(p_t) == hashlib.md5(blob(b"A", b"T")).hexdigest())
        ck("层5-⑥ 日志落盘且只 1 行「已搬移」",
           os.path.isfile(log)
           and io.open(log, encoding="utf-8", newline="").read().count("已搬移") == 1)

        # ---------------------------------------------------------------- 层 6 二次校验
        snap3 = os.path.join(tmp, "snap3")
        src = w(os.path.join(snap3, rel["a_snap"]), blob(b"A", b"T"))
        rep3 = AS.classify_similar(snap3, idx, tracked=set([relp["tracked"]]))
        moved, skipped, _f, _d, _l = AS.apply_identical(
            rep3, snap3, log_path=os.path.join(tmp, "log3.tsv"),
            dest_root=os.path.join(tmp, "retire3"),
            verifier=lambda a, b: False)
        ck("层6-① 注入 verifier=False ⇒ 0 搬 1 跳过（⛔ 不许硬搬）",
           moved == 0 and skipped == 1, "moved=%d skipped=%d" % (moved, skipped))
        ck("层6-② 跳过时快照件仍在", os.path.isfile(src))
        rep4 = AS.classify_similar(snap3, idx, tracked=set([relp["tracked"]]))
        w(p_t, blob(b"A", b"M"))                                     # 正本被改（md5 变）
        moved, skipped, _f, _d, _l = AS.apply_identical(
            rep4, snap3, log_path=os.path.join(tmp, "log4.tsv"),
            dest_root=os.path.join(tmp, "retire4"))
        ck("层6-③ 🔴 正本两次运行间被改 ⇒ md5 变了必跳过",
           moved == 0 and skipped == 1, "moved=%d skipped=%d" % (moved, skipped))
        w(p_t, blob(b"A", b"T"))                                     # 还原，避免影响后层

        # ---------------------------------------------------------------- 层 7 退出码
        rc, out = run_cli("--root", snap2, "--repo", repo)
        ck("层7-① 无可做的事 ⇒ rc=0", rc == 0, "rc=%d" % rc)
        rc, out = run_cli("--root", snap2, "--repo", os.path.join(tmp, "nope"))
        ck("层7-② --repo 不成仓库根 ⇒ rc=3", rc == 3, "rc=%d" % rc)
        rc, out = run_cli("--root", os.path.join(tmp, "no_such_root"), "--repo", repo)
        ck("层7-③ 根都不存在 ⇒ rc=2", rc == 2, "rc=%d" % rc)
        rc, out = run_cli("--root", snap2, "--repo", repo, "--bogus")
        ck("层7-④ 未知参数 ⇒ rc=2", rc == 2, "rc=%d" % rc)
        AS.DEFAULT_REPO = old
    finally:
        AS.DEFAULT_REPO = old_repo
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    bad = [n for n, ok, _d in LAYERS if not ok]
    print(NL + "=" * 70)
    if bad:
        print("RESULT: FAIL（%d 项未通过，共 %d 项）" % (len(bad), len(LAYERS)))
        for n in bad:
            print("  ❌ " + n)
        return 1
    print("RESULT: PASS（层 1 四项 ＋ 层 2 四项 ＋ 层 3 六项 ＋ 层 4 四项 ＋ "
          "层 5 六项 ＋ 层 6 三项 ＋ 层 7 四项 ＝ %d 项全绿）" % len(LAYERS))
    return 0


if __name__ == "__main__":
    sys.exit(main())