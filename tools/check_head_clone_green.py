#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_head_clone_green.py —— 「HEAD 本身是绿的吗」验收器（判据 35ut 的落地器）

问题（2026-10-28 主人 m01130 ① 点名）：
    判据 35ut 立了「本机绿 ≠ HEAD 绿，唯一验收＝新克隆」，但**没人真去跑**。
    实证：主仓当时 `--gate-only` 全绿，而 `git worktree add --detach HEAD` 出来、
    只含**已跟踪文件**的新克隆里 **9 盏红灯**（同一手法对上一笔提交复跑同样那 9 盏）。
    ⇒ 「HEAD 是不是真绿」过去只是**谁的记忆**，不是机器结论；一旦换机器／别人克隆，
    第一批门禁就是红的，而谁都不知道为什么。

口径（本器的判定只有两种，⛔ 不许出现第三种）：
    · **未登记的红** —— HEAD 红了而没人认领 ⇒ `rc=1`（这就是「HEAD 不绿」）
    · **已登记的红** —— 到场豁免表 `tools/head_clone_exempt.json`，三条硬要求：
        ① `class` 只能是 `untracked-input`（生成器/检查器的输入本来就不入库）／
           `inflight`（并行会话的修复还没提交）／ `env`（需真机或外部依赖，克隆里跑不了）
        ② `reason` ≥10 字，写「为什么在新克隆里必然红」，⛔ 不许写「先放一放」
        ③ `inflight` **必须**带 `expires`（YYYY-MM-DD，默认只给 14 天）——
           到期仍红 ⇒ 判 `过期`，与未登记同等对待（rc=1）。⛔ 无限期豁免＝洗绿
    · 反向也查：登记了却**不再红**的条目 ⇒ `⚠ 可删`（不判红，但要点名，防豁免表腐烂）

为什么豁免必须到期：判据 35ul 族反复踩「豁免表变成墓地」。`untracked-input` 是结构性的
（美术定稿目录 641 个文件被 .gitignore 忽略，克隆里本就没有 ⇒ 那些器无事可做），
永不过期也安全；`inflight` 描述的是**别人的进度**，它一定会变，所以必须自己到期。

⛔ 本器只读：不 `git add`、不改任何产物、不写豁免表（豁免是人工裁定，判据 35ba）。
   克隆用完即删（`git worktree remove --force`；失败则 rmtree + `worktree prune`）。

用法：
    python tools/check_head_clone_green.py                 # 新建克隆跑 --gate-only（约 60s）
    python tools/check_head_clone_green.py --rev <sha>      # 指定提交
    python tools/check_head_clone_green.py --keep           # 保留克隆目录（排查用）
    python tools/check_head_clone_green.py --classify-only rows.json   # 离线判定（对照件用，⛔ 不碰 git）
    python tools/check_head_clone_green.py --json
退出码：0＝HEAD 全绿（红的都有未过期登记）；1＝有未登记/过期红；2＝用法错或豁免表结构坏；3＝ENV（无 git）
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8")            # check_encoding_guard 核 B（判据 35ld）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EXEMPT = os.path.join(ROOT, "tools", "head_clone_exempt.json")
CLASSES = ("untracked-input", "inflight", "env")
DEFAULT_INFLIGHT_DAYS = 14                          # `inflight` 没写 expires 时给的默认寿命
RUN_TIMEOUT = 900                                   # 克隆里跑 --gate-only 的上限（秒）
SUMMARY_WINDOW = 120                                # 报错时 tail 保留字数


# ─────────────────────────── 纯函数区（无 IO，对照件直接喂样本） ───────────────────────────
def collect_failures(rows):
    """从 `run_checks.py --json` 的数组里挑出红项（FAIL/CRASH）。

    ⛔ ENV 不算红（判据 35st：缺库＝环境不满足，不是违规）；
    ⛔ REVIEW 也不算红（筛查器候选，见 35vm：候选 ≠ 缺陷）。
    """
    out = []
    for r in rows or []:
        st = str(r.get("status") or "").upper()
        if st in ("FAIL", "CRASH", "TIMEOUT"):
            out.append({
                "file": str(r.get("file") or "?"),
                "status": st,
                "rc": r.get("rc"),
                "tail": " ".join(str(r.get("tail") or "").split())[:SUMMARY_WINDOW],
            })
    return out


def norm_exempts(data):
    """校验豁免表结构，返回 (by_gate, errors)。

    by_gate：{门禁文件名: {class, reason, owner, expires}}
    errors ：结构错误清单（有错 ⇒ rc=2，⛔ 不许带病判定）
    """
    errors = []
    by_gate = {}
    items = (data or {}).get("exemptions")
    if not isinstance(items, list):
        return {}, ["豁免表缺少 `exemptions` 数组"]
    for i, e in enumerate(items):
        if not isinstance(e, dict):
            errors.append("第 %d 条不是对象" % (i + 1))
            continue
        gate = str(e.get("gate") or "").strip()
        cls = str(e.get("class") or "").strip()
        reason = str(e.get("reason") or "").strip()
        if not gate:
            errors.append("第 %d 条缺 `gate`" % (i + 1))
            continue
        if cls not in CLASSES:
            errors.append("%s：`class` 必须是 %s 之一（实际 %r）" % (gate, "/".join(CLASSES), cls))
        if len(reason) < 10:
            errors.append("%s：`reason` 需 ≥10 字说清「为什么克隆里必然红」（实际 %d 字）"
                          % (gate, len(reason)))
        expires = str(e.get("expires") or "").strip()
        if cls == "inflight" and not expires:
            errors.append("%s：`class=inflight` 必须带 `expires`（⛔ 无限期豁免＝洗绿）" % gate)
        if expires and not _is_date(expires):
            errors.append("%s：`expires` 不是 YYYY-MM-DD（实际 %r）" % (gate, expires))
        if gate in by_gate:
            errors.append("%s：重复登记" % gate)
        by_gate[gate] = {
            "class": cls,
            "reason": reason,
            "owner": str(e.get("owner") or "").strip(),
            "expires": expires,
        }
    return by_gate, errors


def _is_date(s):
    try:
        time.strptime(s, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def classify(failures, exempts, today):
    """把红项分成四桶：未登记 / 已登记且未过期 / 已登记但过期 / 登记了却已不红。

    ⛔ 纯函数（判据 35vi）：对照件靠它验证「能不能红」，不必真去建克隆。
    """
    unexplained, explained, expired = [], [], []
    seen = set()
    for f in failures:
        gate = f["file"]
        seen.add(gate)
        e = exempts.get(gate)
        if not e:
            unexplained.append(f)
        elif e["expires"] and e["expires"] < today:
            item = dict(f)
            item["expired_on"] = e["expires"]
            item["owner"] = e["owner"]
            expired.append(item)
        else:
            item = dict(f)
            item.update({"class": e["class"], "reason": e["reason"],
                         "owner": e["owner"], "expires": e["expires"]})
            explained.append(item)
    stale = [g for g in exempts if g not in seen]
    return {"unexplained": unexplained, "explained": explained,
            "expired": expired, "stale": stale}


def verdict(result, struct_errors):
    """0＝全绿；1＝有未登记/过期红；2＝豁免表结构坏（⛔ 带病不许判定）。

    纯函数 ⇒ 对照件逐情形断言退出码（判据 35uu：自证必须能被喂样本）。
    """
    if struct_errors:
        return 2
    if result["unexplained"] or result["expired"]:
        return 1
    return 0


# ─────────────────────────── 取数与跑克隆 ───────────────────────────
def _git(args, cwd, timeout=300):
    p = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, (p.stdout or ""), (p.stderr or "")


def make_clone(rev):
    """`git worktree add --detach <tmp> <rev>` ⇒ (path, None) 或 (None, 错误文本)。

    ⚠️ 克隆**只含已跟踪文件**（这正是本器的要点：被 .gitignore 忽略的资产不在里面）。
    """
    base = os.path.join(tempfile.gettempdir(), "yyza_headclone_%d_%d"
                        % (os.getpid(), int(time.time())))
    rc, out, err = _git(["worktree", "add", "--detach", base, rev], ROOT, timeout=600)
    if rc != 0:
        return None, ("git worktree add 失败（rc=%d）：%s" % (rc, (err or out).strip()[:400]))
    return base, None


def drop_clone(path):
    """删克隆：先让 git 收摊（删 `.git/worktrees` 记录），失败再 rmtree ＋ prune。"""
    rc, out, err = _git(["worktree", "remove", "--force", path], ROOT, timeout=300)
    if rc != 0:
        warnings = []
        try:
            shutil.rmtree(path, ignore_errors=True)
        except OSError as exc:                      # pragma: no cover
            warnings.append(str(exc))
        _git(["worktree", "prune"], ROOT, timeout=120)
        warn = ("git worktree remove 失败（rc=%d）⇒ 已 rmtree＋prune：%s"
                % (rc, (err or out).strip()[:200]))
        return None if not warnings else warn
    return None


def run_gates_in(workdir, timeout=RUN_TIMEOUT):
    """在克隆里跑 `run_checks.py --gate-only --json` ⇒ (rows, err)。

    ⚠️ `--json` 时 stdout **只含 JSON**（判据 29ey·补8 的口径），人类可读行走 stderr。
    """
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"               # 子进程别在 GBK 控制台炸（判据 35vf 家族）
    env["PYTHONUTF8"] = "1"
    cmd = [sys.executable, "-X", "utf8", "tools/run_checks.py", "--gate-only", "--json"]
    try:
        p = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, "克隆里跑 --gate-only 超时（>%ds）" % timeout
    raw = (p.stdout or "").strip()
    try:
        rows = json.loads(raw)
    except ValueError as exc:
        return None, ("`--json` 输出解析失败（%s）；前 300 字：%s" % (exc, raw[:300]))
    return rows, None


def load_rows(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def load_exempts(path=EXEMPT):
    if not os.path.exists(path):
        return {}, []                                # 没有豁免表＝空表（全红都算未登记）
    with io.open(path, encoding="utf-8") as f:
        return norm_exempts(json.load(f))


# ─────────────────────────── 输出 ───────────────────────────
def render(result, rev, workdir, struct_errors, secs, as_json):
    rc = verdict(result, struct_errors)
    payload = {
        "rev": rev, "clone": workdir, "secs": round(secs, 1), "verdict_rc": rc,
        "unexplained": [f["file"] for f in result["unexplained"]],
        "expired": [{"gate": f["file"], "expired_on": f["expired_on"], "owner": f["owner"]}
                    for f in result["expired"]],
        "explained": [{"gate": f["file"], "class": f["class"], "expires": f["expires"]}
                      for f in result["explained"]],
        "stale": result["stale"],
        "struct_errors": struct_errors,
    }
    if as_json:
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        return rc

    print("=" * 100)
    print("HEAD 新克隆门禁验收（判据 35ut 落地器）｜rev=%s ｜耗时 %.1fs" % (rev, secs))
    print("克隆目录：%s" % (workdir or "（--classify-only，未建克隆）"))
    print("=" * 100)
    if struct_errors:
        print("⛔ 豁免表结构有问题（%d 条）—— 结构坏就不许判定（rc=2）：" % len(struct_errors))
        for e in struct_errors:
            print("   - %s" % e)
        print("=" * 100)
        print("OVERALL: rc=2（豁免表 %s 需修）" % os.path.relpath(EXEMPT, ROOT).replace("\\", "/"))
        return rc

    for f in result["unexplained"]:
        print("❌ 未登记  %-30s rc=%-4s %s" % (f["file"], f["rc"], f["tail"][:60]))
    for f in result["expired"]:
        print("⏰ 登记过期 %-29s 到期 %s（owner=%s）⇒ 要么推进，要么真修"
              % (f["file"], f["expired_on"], f["owner"] or "未署名"))
    for f in result["explained"]:
        exp = f["expires"] or "结构性·长期"
        print("🟡 已登记  %-30s [%s｜%s] %s" % (f["file"], f["class"], exp, f["reason"][:44]))
    for g in result["stale"]:
        print("⚠ 可删    %-30s 登记了却不再红（豁免表会腐烂，建议删掉这条）" % g)

    n_bad = len(result["unexplained"]) + len(result["expired"])
    print("─" * 100)
    print("  未登记 %d ｜ 过期 %d ｜ 已登记 %d ｜ 可删 %d"
          % (len(result["unexplained"]), len(result["expired"]),
             len(result["explained"]), len(result["stale"])))
    if result["explained"]:
        kinds = {}
        for f in result["explained"]:
            kinds[f["class"]] = kinds.get(f["class"], 0) + 1
        print("  已登记构成：%s" % "／".join("%s %d" % (k, v) for k, v in sorted(kinds.items())))
    if n_bad == 0:
        print("✅ HEAD 是绿的：所有红都有未过期的登记（判据 35ut 的机器结论）")
    else:
        print("❌ HEAD 不绿：%d 盏红没人认领或登记已过期 ⇒ 换机器克隆第一批门禁就红" % n_bad)
    print("=" * 100)
    print("OVERALL: %s（rc=%d）" % ("PASS" if rc == 0 else "FAIL", rc))
    return rc


# ─────────────────────────── main ───────────────────────────
def main(argv):
    rev = "HEAD"
    keep = False
    as_json = False
    classify_only = None
    exempt_path = EXEMPT
    timeout = RUN_TIMEOUT
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--rev" and i + 1 < len(argv):
            rev = argv[i + 1]
            i += 2
        elif a.startswith("--rev="):
            rev = a.split("=", 1)[1]
            i += 1
        elif a == "--classify-only" and i + 1 < len(argv):
            classify_only = argv[i + 1]
            i += 2
        elif a == "--exempt" and i + 1 < len(argv):
            exempt_path = argv[i + 1]
            i += 2
        elif a == "--timeout" and i + 1 < len(argv):
            try:
                timeout = int(argv[i + 1])
            except ValueError:
                print("⛔ --timeout 需要整数秒")
                return 2
            i += 2
        elif a == "--keep":
            keep = True
            i += 1
        elif a == "--json":
            as_json = True
            i += 1
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            print("⛔ 未知参数：%s（--help 看用法）" % a)
            return 2

    exempts, struct_errors = load_exempts(exempt_path)
    today = time.strftime("%Y-%m-%d")

    if classify_only:
        # 离线判定：只吃一份已有的 `--json` 行，⛔ 不建克隆（对照件与排查都用它）
        t0 = time.time()
        try:
            rows = load_rows(classify_only)
        except (OSError, ValueError) as exc:
            print("⛔ 读不到/解析不了 rows 文件：%s" % exc)
            return 2
        result = classify(collect_failures(rows), exempts, today)
        return render(result, "%s（离线 rows）" % rev, None, struct_errors,
                      time.time() - t0, as_json)

    if shutil.which("git") is None:
        print("🟡 ENV：本机没有 git ⇒ 无法建克隆（判据 35st：环境不满足不是违规）")
        return 3

    t0 = time.time()
    clone, err = make_clone(rev)
    if err:
        print("⛔ %s" % err)
        print("OVERALL: rc=2（克隆建不起来 ⇒ 不知道也判红，判据 35pd）")
        return 2
    try:
        rows, err = run_gates_in(clone, timeout)
        if err:
            print("⛔ %s" % err)
            print("OVERALL: rc=1（克隆里跑不出干净的 --json ⇒ 视作 HEAD 未验证）")
            return 1
        result = classify(collect_failures(rows), exempts, today)
        rc = render(result, rev, clone, struct_errors, time.time() - t0, as_json)
        return rc
    finally:
        if keep:
            print("ℹ --keep：保留克隆 %s（用完记得 git worktree remove --force）" % clone)
        else:
            warn = drop_clone(clone)
            if warn:
                print("⚠ %s" % warn, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
