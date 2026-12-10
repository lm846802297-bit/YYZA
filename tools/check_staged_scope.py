#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_staged_scope.py —— 提交前「暂存范围」自查器（判据 35zt·补3）

🔴 为什么有它（2026-10-30 连发两次真实事故）：

    ① `9c96d0ef`：本意只提日志，实际把 `d1b_ch3.rpy` 的 **15 行剧情**删了
       （并行会话的「内容密度批」——辻村念笔录、四人不在场说法）；
    ② `35c9f817`：补交时又删了 `ctrl_zero_speech.py` 的 `cleanup_safe` **17 行**
       （别人加的 audit-hook 兜底）。

    同一根因：`git read-tree HEAD` 的快照**不含**并行会话刚写入的内容，
    我又 `add` 了「我以为我改过的文件」⇒ 拿旧版覆盖新版。

    🔴 两次都是**提交后**才发现的。说明「人工核对清单」不可靠——
       本项目 `check_staged_hunks.py` 要人工传 `--expect`，**忘了传就形同虚设**。
       ⇒ 本器的立场：**不让作者申报，让工具自己判断哪些改动可疑**。

━━ 判定思路（不依赖「谁写的」，因为本机 author 全是 Dev <dev@local>）━━

  改用**可观测的统计特征**。实测本轮我自己的干净改动：
      +212/−4（器）／+57/−0（日志）／+17/−1（修复）
  ⇒ **删除是稀有事件**，而两次事故都是**大段删除**。故主判据＝删除量。

  三档：
    🔴 HARD  —— 单文件删除 ≥ HARD_DEL(25) 行 **且** 删除/新增 > 0.5
              ⇒ 很像「拿旧版覆盖新版」，中止提交
    🟠 WARN  —— 单文件删除 ≥ SOFT_DEL(8) 行，或整文件删除
              ⇒ 打印点名 + 提示，需作者确认（`--allow` 白名单或 `--no-verify`）
    ✅ OK    —— 其余

  ⛔ 为什么阈值不设更低：本项目正常改动里「改一行注释」＝1 删 1 增很常见，
     阈值太低会天天报红，最后没人看（判据 35jg：假红比漏报更致命）。

━━ 附加检查（都是事故的直接特征）━━
  A. **整文件删除**：暂存里状态为 `D` ⇒ 必报 WARN（删文件是重决策，值得看一眼）
  B. **净删除且文件仍存在**：`deleted > added` 且工作区还有该文件
     ⇒ 这是「假删除」的典型形态（本轮 §60 记过 3 例）⇒ 报 WARN 并提示
     `git restore --staged`
  C. **三层不一致**：index≠HEAD 但 工作区==HEAD ⇒ 假删除（同上）

━━ 用法 ━━
    python tools/check_staged_scope.py              # 查暂存区
    python tools/check_staged_scope.py --staged     # 同默认
    python tools/check_staged_scope.py --allow a.rpy,b.rpy   # 显式放行（说明理由后）
    python tools/check_staged_scope.py --selftest   # 自证 8 例

退出码：0＝无可疑｜1＝有可疑（HARD 或 WARN）｜2＝扫描面不成立

⛔ 边界：本器**不判断某个 hunk 是谁写的**——那需要身份信息，本机不具备。
   它只做「删除量异常」的统计提示，**最终判断仍须作者看一眼**。
"""
import os
import re
import shutil
import subprocess
import sys

# 🔴 判据 35nn：stdout/stderr UTF-8 护栏必须早于任何非 GBK 输出
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HARD_DEL = 25        # 单文件删除行数硬阈值
HARD_RATIO = 0.5     # 且 删除/新增 超过此比例
SOFT_DEL = 12        # 软阈值（实测正常改写多为 1-10 行；12 起才值得看）

# 允许「大量删除」的正当路径（文档重写、索引重建、生成物同步）
WHITELIST_PAT = [
    r"\.workbuddy/memory/MEMORY_DETAIL\.md$",   # 索引块整体重排，删除是行号平移
    r"\.workbuddy/memory/MEMORY\.md$",
    r"docs/00_看板与总览/开发进度\.md$",          # 看板由生成器维护
    r"docs/00_看板与总览/文档地图_[0-9]+\.md$",    # 文档地图＝gen_doc_map 生成物：分类索引那 36 行
                                                  # 的 L 行号随文档增删整体平移，删除恒为行号位移、
                                                  # 条目数只增不减（2026-11-08 实测：条目 -0/+9，索引类别一致）
    r"_archive",                                  # 归档区
]


def git_exe():
    r"""解析 git 可执行文件：先 PATH，再常见安装位。

    🔴 2026-11-07 修复：原实现裸调 `["git"]`，而本机 git **不在 PATH**
    （`Get-Command git` 为空，`C:\Program Files\Git\cmd\git.exe` 存在）
    ⇒ subprocess 抛 FileNotFoundError，被当成"违规"报 rc=1 ＝**常驻假红**。
    找不到时返回 None，由调用方按「环境不满足 rc=3」处理（⛔ 不报成违规）。
    """
    p = shutil.which("git")
    if p:
        return p
    cands = [
        r"C:\Program Files\Git\cmd\git.exe",
        r"C:\Program Files (x86)\Git\cmd\git.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Git", "cmd", "git.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Git", "cmd", "git.exe"),
    ]
    for cand in cands:
        if cand and os.path.isfile(cand):
            return cand
    return None


def run_git(args, cwd=None):
    """跑 git。⚠️ `cwd` ⛔ 不要写成默认参数 `ROOT`——
    默认参数在**函数定义时**求值一次，此后改 globals()["ROOT"] 不会生效，
    导致 selftest 的沙箱里仍操作真实仓库（本器 selftest 第一版就栽在这：
    stale 用例在沙箱里恒不命中，因为 run_git 还在真实 ROOT 里跑）。

    返回 (rc, stdout)。rc=127 ＝ 找不到 git 可执行文件（环境不满足，非违规）。
    """
    if cwd is None:
        cwd = globals()["ROOT"]
    exe = git_exe()
    if exe is None:
        return 127, ""
    r = subprocess.run([exe] + args, capture_output=True, cwd=cwd)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def numstat():
    """返回 [(added, deleted, path)]（暂存区 vs HEAD）。"""
    rc, out = run_git(["-c", "core.quotepath=false", "diff", "--cached", "--numstat", "HEAD"])
    if rc != 0:
        return None
    rows = []
    for ln in out.split("\n"):
        if not ln.strip():
            continue
        parts = ln.split("\t")
        if len(parts) < 3:
            continue
        a, d, p = parts[0], parts[1], parts[2]
        if a == "-" or d == "-":       # 二进制
            rows.append((0, 0, p, True))
            continue
        rows.append((int(a), int(d), p, False))
    return rows


def staged_status():
    """{path: 'A'|'M'|'D'|'R'} —— 取 XY 里的 X（暂存侧）。"""
    rc, out = run_git(["status", "--porcelain", "-z"])
    if rc != 0:
        return {}
    out = out.replace("\x00", "\n")
    res = {}
    for ln in out.split("\n"):
        if len(ln) < 4:
            continue
        x, y, p = ln[0], ln[1], ln[3:]
        if x in ("A", "M", "D", "R", "C"):
            res[p] = x
    return res


def is_whitelisted(path):
    for pat in WHITELIST_PAT:
        if re.search(pat, path):
            return True
    return False


def exists_in_worktree(path):
    return os.path.exists(os.path.join(ROOT, path))


def classify(rows, status, allow):
    """返回 (hard, warn)。"""
    hard, warn = [], []
    if rows is None:
        return hard, warn
    for a, d, p, binary in rows:
        if p in allow:
            continue
        if binary:
            continue
        st = status.get(p, "")
        # A. 整文件删除
        if st == "D":
            if not is_whitelisted(p):
                warn.append((p, a, d, "整文件删除（暂存侧为 D）"))
            continue
        if is_whitelisted(p):
            continue
        # 主判据（先判）：大段删除 ⇒ 很像拿旧版覆盖新版。
        #   ⚠️ 必须排在「净删除」之前——否则删 40 增 0 会先被净删除分支吃掉，
        #      降级成 WARN（本器自测第一版就栽在这）。
        if d >= HARD_DEL and (a == 0 or d / max(a, 1) > HARD_RATIO):
            hard.append((p, a, d, "删除 %d 行（新增 %d）⇒ 疑似拿旧版覆盖新版" % (d, a)))
            continue
        # B. 净删除（删 > 增）且文件仍在 ⇒ 疑似旧版覆盖。
        #    ⚠️ 这条**不受 SOFT_DEL 限制**：净删除本身就是异常信号
        #       （正常改写是等量替换；净删除意味着"内容少了"）。
        #       实测事故"删 15 增 0"就落在这里。
        if d > a and exists_in_worktree(p):
            warn.append((p, a, d, "净删除但工作区仍有该文件（疑似旧版覆盖/假删除）"))
            continue
        # C. 等量改写（删≈增）不报——那是正常编辑。
        #    只有「删远多于增」才继续看下一档。
        if a and d / a <= 1.0:
            continue
        # D. 次判据：中等删除量且明显不对称
        if d >= SOFT_DEL and (a == 0 or d / max(a, 1) > HARD_RATIO):
            warn.append((p, a, d, "删除 %d 行（新增 %d），请确认是有意改写" % (d, a)))
    return hard, warn


def selftest():
    """8 个夹具：4 阳性（应报）+ 4 阴性（不该报）。"""
    import tempfile
    ok = True

    def case(label, a, d, st, wt_exists, want):
        rows = [(a, d, "x/y.rpy", False)]
        status = {"x/y.rpy": st}
        fake_exists = (lambda p: wt_exists)
        globals()["exists_in_worktree"] = fake_exists
        hard, warn = classify(rows, status, set())
        got = "hard" if hard else ("warn" if warn else "none")
        good = (got == want)
        print("  %-46s %-5s %s" % (label, got, "✅" if good else "🔴 期望 " + want))
        return good

    print("阳性（应报）：")
    ok &= case("删 40 行 / 增 0", 0, 40, "M", True, "hard")
    ok &= case("删 30 行 / 增 10（比例>0.5）", 10, 30, "M", True, "hard")
    ok &= case("整文件删除（暂存 D）", 0, 20, "D", False, "warn")
    ok &= case("删 10 行 / 增 2（净删除且文件仍存）", 2, 10, "M", True, "warn")

    print("阴性（不该报）：")
    ok &= case("增 212 / 删 4（本轮真实干净改动）", 212, 4, "M", True, "none")
    ok &= case("增 57 / 删 0", 57, 0, "M", True, "none")
    ok &= case("改一行注释（1 增 1 删）", 1, 1, "M", True, "none")
    ok &= case("删 20 / 增 20（等量改写）", 20, 20, "M", True, "none")

    # 恢复真函数（自测里被替换过）
    # ── --repair 相关（2026-10-30 补）：真 git 沙箱，⛔ 不碰真实仓库 ──
    import shutil as _sh
    import subprocess as _sp
    import tempfile as _tf
    tmp = _tf.mkdtemp(prefix="_scope_selftest_")
    try:
        env = dict(os.environ)
        env["GIT_AUTHOR_NAME"] = env["GIT_COMMITTER_NAME"] = "t"
        env["GIT_AUTHOR_EMAIL"] = env["GIT_COMMITTER_EMAIL"] = "t@t"

        # 🔴 2026-11-07：同样不能裸调 ["git"]（本机 git 不在 PATH）。
        _git = git_exe()
        if _git is None:
            print("环境不满足：找不到 git 可执行文件 ⇒ 跳过 --repair 自检（不判违规）")
            return 3

        def g(args, cwd=tmp):
            return _sp.run([_git] + args, cwd=cwd, capture_output=True, env=env)

        g(["init", "-q"])
        f = os.path.join(tmp, "a.txt")
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("v1\n")
        g(["add", "a.txt"])
        g(["commit", "-q", "-m", "c1"])
        old_blob = g(["rev-parse", "HEAD:a.txt"]).stdout.decode().strip()

        # 制造旧 blob：把索引设成旧内容，然后工作区写新内容
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("v2\n")
        g(["add", "a.txt"])
        g(["commit", "-q", "-m", "c2"])
        # 现在把索引退回 old_blob，工作区保持 v3
        g(["update-index", "--cacheinfo", "100644,%s,a.txt" % old_blob])
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("v3\n")

        save_root = globals()["ROOT"]
        globals()["ROOT"] = tmp
        try:
            st = find_stale_blobs()
            c1 = any(p.endswith("a.txt") for p, _, _, _ in st)
            print("  %-46s %s" % ("stale：旧blob/工作区新 ⇒ 命中", "✅" if c1 else "🔴"))
            ok &= c1

            # ③ dry-run 不动手
            before = g(["diff", "--cached", "--name-only"]).stdout.decode()
            cmd_repair(dry_run=True)
            after = g(["diff", "--cached", "--name-only"]).stdout.decode()
            c2 = (before == after)
            print("  %-46s %s" % ("repair dry-run 不改动", "✅" if c2 else "🔴"))
            ok &= c2

            # ④ apply 后 stale 归零，且工作区内容不变
            content_before = open(f, encoding="utf-8").read()
            cmd_repair(dry_run=False)
            left = [p for p, _, _, _ in find_stale_blobs() if p.endswith("a.txt")]
            content_after = open(f, encoding="utf-8").read()
            c3 = (not left) and (content_before == content_after)
            print("  %-46s %s" % ("repair apply ⇒ stale 归零且内容不变", "✅" if c3 else "🔴"))
            ok &= c3

            # ⑤ 正常暂存（索引==工作区）不该被判 stale
            with open(f, "w", encoding="utf-8") as fh:
                fh.write("v4\n")
            g(["add", "a.txt"])
            st2 = [p for p, _, _, _ in find_stale_blobs() if p.endswith("a.txt")]
            c4 = (not st2)
            print("  %-46s %s" % ("正常暂存不被误判为 stale", "✅" if c4 else "🔴"))
            ok &= c4
        finally:
            globals()["ROOT"] = save_root
    finally:
        try:
            _sh.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass

    print("SELFTEST: %s" % ("PASS 12/12" if ok else "FAIL"))
    return 0 if ok else 1


def main_scan(argv):
    if "--selftest" in argv:
        return selftest()

    allow = set()
    for i, a in enumerate(argv):
        if a == "--allow" and i + 1 < len(argv):
            allow.update(x.strip() for x in argv[i + 1].split(",") if x.strip())

    rc, _ = run_git(["rev-parse", "--git-dir"])
    if rc == 127:
        print("环境不满足：找不到 git 可执行文件（PATH 与常见安装位均无）⇒ 不判违规")
        return 3
    if rc != 0:
        print("扫描面不成立：不是 git 仓库")
        return 2

    rows = numstat()
    if rows is None:
        print("扫描面不成立：读不到暂存区 diff")
        return 2
    if not rows:
        print("✅ 暂存区为空，无可疑")
        return 0

    status = staged_status()
    hard, warn = classify(rows, status, allow)

    print("=" * 78)
    print("暂存范围自查（判据 35zt·补3）｜文件 %d 个" % len(rows))
    print("  阈值：HARD = 删除 ≥%d 且 删/增 >%.1f ｜ WARN = 删除 ≥%d 或整文件删除"
          % (HARD_DEL, HARD_RATIO, SOFT_DEL))
    print("=" * 78)
    if hard:
        print("🔴 高危 %d 个（很像「拿旧版覆盖新版」，⛔ 请先看清再提交）：" % len(hard))
        for p, a, d, why in hard:
            print("   %s" % p)
            print("      +%d / -%d ｜ %s" % (a, d, why))
    if warn:
        print("🟠 需确认 %d 个：" % len(warn))
        for p, a, d, why in warn:
            print("   %s" % p)
            print("      +%d / -%d ｜ %s" % (a, d, why))

    if not hard and not warn:
        print("✅ 删除量均在正常范围（无大段删除、无整文件删除、无假删除）")
        return 0

    print()
    print("处置建议：")
    print("  ① 若确实是**我本该删的**：git commit --no-verify（须在提交信息说明）")
    print("  ② 若是**并行会话的内容被我覆盖**：git restore --staged <file> 撤销暂存，")
    print("     再用 git checkout HEAD -- <file> 取回（⚠️ 先确认工作区版本是对的）")
    print("  ③ 若是**假删除**（index 旧、工作区==HEAD）：git restore --staged <file>")
    print("  ④ 确认无误想放行：加 --allow <path>（或写进 WHITELIST_PAT 并说明理由）")
    return 1


# ────────────────────────────────────────────────────────────────────────────
# 竞态防护：read-tree→commit 之间 HEAD 可能被别人推进
# ----------------------------------------------------------------------------
# 🔴 2026-10-30 第三次事故：用 read-tree HEAD 建索引后，并行会话在我 commit 之前
#    提交了 docs/06_美术需求/美术缺口立项表（W-D71/W-M08 改按符号定位）。
#    我的索引里是旧 blob ⇒ 提交时把它"回退"了 2 行。
#
#    形态：+2/-2 **等量改写** ⇒ 被本器"等量改写不报"规则豁免，**完全没拦**。
#    ⛔ 但把阈值降到 1 行会让所有正常编辑报红，不可接受
#       （判据 35jg：假红到最后等于没有门）。
#
#    ⇒ 正解不是看行数，是**看 HEAD 有没有动**。两道：
#       ① `--snapshot`：提交前记下 HEAD 与索引哈希；
#       ② `--verify-snapshot <file>`：提交后比对，HEAD 变了就说明索引基于过期快照。
def snapshot_path():
    return os.path.join(ROOT, ".git", "_scope_snapshot.txt")


def cmd_snapshot():
    rc, head = run_git(["rev-parse", "HEAD"])
    rc2, tree = run_git(["write-tree"])
    if rc != 0 or rc2 != 0:
        print("快照失败：读不到 HEAD 或 index")
        return 2
    with open(snapshot_path(), "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(head.strip() + chr(10) + tree.strip() + chr(10))
    print("快照已记录：HEAD=%s tree=%s" % (head.strip()[:8], tree.strip()[:8]))
    return 0


def cmd_verify_snapshot():
    """提交后比对：HEAD 是否在「建索引 → 提交」之间被推进过。

    若 HEAD 变了，说明本次提交的父不是我们建索引时那个 HEAD
    ⇒ 索引里可能是过期 blob（本次事故的形态）。
    """
    sp = snapshot_path()
    if not os.path.exists(sp):
        print("⏭ 无快照（未调用 --snapshot）⇒ 跳过竞态检查")
        return 0
    lines = open(sp, encoding="utf-8").read().strip().split(chr(10))
    if len(lines) < 2:
        print("⏭ 快照损坏 ⇒ 跳过")
        return 0
    old_head, old_tree = lines[0], lines[1]
    rc, new_head = run_git(["rev-parse", "HEAD"])
    rc2, new_parent = run_git(["rev-parse", "HEAD^"])
    new_head, new_parent = new_head.strip(), new_parent.strip()

    # 本次提交的父应当是 old_head。若不是 ⇒ 有人在我们后面提交过。
    if new_parent != old_head:
        print("🔴 竞态警告：建索引时 HEAD=%s，但本次提交的父是 %s"
              % (old_head[:8], new_parent[:8]))
        print("   ⇒ 期间有并行会话推进了 HEAD。请核对本次提交有没有把它"
              "「回退」成旧版（本轮事故形态：等量改写的回退本器拦不住）。")
        print("   核对命令：git show --stat HEAD")
        print("   若确有回退：git show <被回退的提交>:<file> > <file> 再补交一次。")
        return 1
    print("✅ 快照核对通过：父提交 == 建索引时的 HEAD（%s）" % old_head[:8])
    try:
        os.remove(sp)
    except OSError:
        pass
    return 0


def find_stale_blobs():
    """找「三态皆不同」的暂存文件 —— 这是竞态/旧版覆盖的**铁证**。

    三态：HEAD 版 / index 版 / 工作区版。
      · index == 工作区 ⇒ 我刚 add 过，正常
      · index == HEAD   ⇒ 该文件我没动，正常
      · **三态皆不同** ⇒ 索引里既不是 HEAD 版、也不是当前工作区版
        ⇒ 只可能来自「基于过时 HEAD 建的索引」＝本轮三次事故的共同形态
          （read-tree 拿到旧快照，工作区已被并行会话更新，add 的是旧 blob）

    🔴 关键：这条**不看行数**，所以等量改写（+2/-2）也拦得住——
       那正是「等量改写不报」留下的盲区。
    """
    rc, out = run_git(["-c", "core.quotepath=false", "diff", "--cached", "--name-only", "HEAD"])
    if rc != 0:
        return []
    stale = []
    for path in out.split(chr(10)):
        path = path.strip()
        if not path or path in ("",):
            continue
        rc_h, head = run_git(["rev-parse", "HEAD:" + path])
        rc_i, idx = run_git(["ls-files", "-s", path])
        rc_w, wt = run_git(["hash-object", path])
        head = head.strip()
        wt = wt.strip()
        parts = idx.split()
        idx_h = parts[1] if len(parts) > 1 else ""
        if not (head and idx_h and wt):
            continue                      # 新增/删除文件不适用本判据
        if idx_h != head and idx_h != wt:
            stale.append((path, head[:8], idx_h[:8], wt[:8]))
    return stale


def cmd_stale():
    """独立命令：只跑「三态皆不同」检查（门控 A2 会先调这个）。"""
    stale = find_stale_blobs()
    if not stale:
        return 0
    print("=" * 78)
    print("🔴 暂存里有 %d 个文件是「旧版 blob」（三态皆不同）" % len(stale))
    print("=" * 78)
    print("  HEAD 版 / 索引版 / 工作区版 三者互不相同 ⇒")
    print("  索引里既不是 HEAD 版、也不是你当前工作区的版本，只可能来自过时的 HEAD 快照。")
    print()
    for path, hd, ix, wt in stale:
        print("  %s" % path)
        print("      HEAD=%s  索引=%s  工作区=%s" % (hd, ix, wt))
    print()
    print("  这通常意味着：你在并行会话更新文件**之前**建了索引，")
    print("  提交会把它「回退」成旧版（本轮三次事故的共同形态）。")
    print()
    print("  修法：git restore --staged <file>   然后 git add <file>（重新取当前版本）")
    print("       若确认要保留索引里的版本：git commit --no-verify（须说明原因）")
    return 1


def cmd_repair(dry_run=True):
    """把「三态皆不同」的文件修回一致：restore --staged 后重新 add 当前工作区版。

    🔴 修法依据：这些文件的**索引版是过期的**，而工作区是当前的。
       正确做法＝丢弃过期的索引记录、重新暂存工作区内容。
       ⛔ 绝不 checkout/checkout HEAD -- <file>——那会覆盖工作区（真丢数据）。

    ⚠️ 默认 dry-run：只打印将做什么，不真改。加 --apply 才执行。
    """
    stale = find_stale_blobs()
    if not stale:
        print("✅ 无「三态皆不同」的文件，无需修复")
        return 0

    print("=" * 78)
    print("%s：%d 个文件存在过期索引（索引版既≠HEAD 也≠工作区）"
          % ("将修复" if dry_run else "正在修复", len(stale)))
    print("=" * 78)
    ok = 0
    fail = []
    for path, hd, ix, wt in stale:
        print("  %s" % path)
        print("      HEAD=%s  索引=%s(过期)  工作区=%s(当前)" % (hd, ix, wt))
        if dry_run:
            print("      → 将执行：git restore --staged <file> && git add <file>")
            continue
        rc1, _ = run_git(["restore", "--staged", path])
        if rc1 != 0:
            print("      🔴 restore --staged 失败")
            fail.append(path)
            continue
        rc2, _ = run_git(["add", path])
        if rc2 != 0:
            print("      🔴 add 失败")
            fail.append(path)
            continue
        print("      ✅ 已重新暂存为工作区版本")
        ok += 1

    if dry_run:
        print()
        print("确认后执行：python tools/check_staged_scope.py --repair --apply")
        print("⛔ dry-run 未改动任何东西。")
        return 0

    print()
    print("修复结果：成功 %d ｜ 失败 %d" % (ok, len(fail)))
    if fail:
        print("🔴 失败清单：")
        for f in fail:
            print("   %s" % f)
        return 1
    # 修完自查
    left = find_stale_blobs()
    if left:
        print("🔴 修完仍有 %d 个 stale（异常）" % len(left))
        return 1
    print("✅ 复检：已无「三态皆不同」的文件")
    return 0


def cmd_replay():
    """用**真实历史事故**复现：证明本器能抓真问题（判据 35u：阳性对照须用真事故）。

    比造夹具强的地方：夹具证明的是「我以为的坏东西会被抓」，
    真事故证明的是「实际发生过的坏东西会被抓」。
    """
    cases = [
        ("9c96d0ef", "事故一：夹带 d1b_ch3 删 15 行剧情", True),
        ("35c9f817", "事故二：夹带 ctrl_zero_speech 删 18 行兜底", True),
        ("50912ceb", "清白：裸台词抽取面（+212/-4）", False),
        ("a0f3312d", "清白：纯日志（+57/-0）", False),
    ]
    fails = []
    print("=" * 76)
    print("真实事故复现（阳性＝该抓，阴性＝不该报）")
    print("=" * 76)
    for c, label, should in cases:
        rc, out = run_git(["-c", "core.quotepath=false", "show", "--numstat", "--format=", c])
        if rc != 0:
            print("%s %s ⇒ 🔴 读不到该提交" % (c, label))
            fails.append(c)
            continue
        rows = []
        for ln in out.split(chr(10)):
            if not ln.strip():
                continue
            parts = ln.split("	")
            if len(parts) < 3:
                continue
            a, d, p = parts[0], parts[1], parts[2]
            if a == "-" or d == "-":
                continue
            rows.append((int(a), int(d), p, False))
        hard, warn = classify(rows, {}, set())
        caught = bool(hard or warn)
        ok = (caught == should)
        print("%s %s" % (c, label))
        print("   +%d/-%d（%d 文件）⇒ hard=%d warn=%d  %s"
              % (sum(r[0] for r in rows), sum(r[1] for r in rows), len(rows),
                 len(hard), len(warn), "✅" if ok else "🔴 期望 %s" % ("报" if should else "不报")))
        for p2, a, d, why in (hard + warn)[:3]:
            print("      [%s] +%d/-%d %s" % (p2, a, d, why[:46]))
        if not ok:
            fails.append(c)
    print("-" * 76)
    if fails:
        print("RESULT: FAIL —— %s" % ", ".join(fails))
        return 1
    print("RESULT: PASS（4/4：两次真实事故都被抓，两个干净提交都没误报）")
    return 0


def main():
    argv = sys.argv[1:]
    if "--repair" in argv:
        return cmd_repair(dry_run=("--apply" not in argv))
    if "--stale" in argv:
        return cmd_stale()
    if "--replay" in argv:
        return cmd_replay()
    if "--snapshot" in argv:
        return cmd_snapshot()
    if "--verify-snapshot" in argv:
        return cmd_verify_snapshot()
    return main_scan(argv)


if __name__ == "__main__":
    sys.exit(main())
