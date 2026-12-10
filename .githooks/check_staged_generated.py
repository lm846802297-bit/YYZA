# -*- coding: utf-8 -*-
""".githooks/check_staged_generated.py —— 提交前「生成物 = 生成器现在会产出的东西」门（门控 D）

为什么要有这一档（2026-10-25 主人「按你建议」批准）：
  本仓有 11 条「源 → 生成物」链路（`tools/generators.json`）。源改完忘了重跑生成器时，
  产物会带着旧数据被提交；`tools/check_gen_drift.py` 只在**收尾全量回归**时才发现，
  而那时可能已经过去几十分钟、中间还被别的会话重跑覆盖过（2026-10-25 实测：系数表就这样丢过）。

为什么口径是「**只判本次暂存**」（判据 35gf）：
  全量漂移检查会把并行会话在途改动算成你的红灯。门控 D 只看：**你这次提交里动了哪个产物**，
  就现场重跑那一个生成器，比对你**暂存的那一版**——一致才放行。

判据：
  rc=0 PASS   本次暂存里没有生成物；或暂存的生成物 == 生成器现在跑出来的字节
  rc=1 FAIL   暂存的生成物 ≠ 生成器现在跑出来的字节（产物过期）；或生成器崩溃
  rc=3 ENV    找不到登记表／不在 git 仓库

安全约束（都踩过）：
  ① 重跑前把产物原字节整份存内存，比对完**还原**（⛔ 不把重跑结果留在工作区）；
  ② 还原前复核「当前 md5 是否仍等于刚生成的那份」——若期间有并行会话写入，**放弃还原**并提示
     （宁可留在工作区让人看见，也不覆盖别人的写）；
  ③ ⛔ 不动 `idempotent: false` 的生成器（重跑比对法对其无效）。

**非幂等生成器（`idempotent: false`）走弱判**（2026-10-25 补，主人「先只报 REVIEW 不拦」）：
  这类生成器每跑一次字节都不同 ⇒ md5 比对无效。改为：现场重跑 → 用 `difflib` 算「暂存版 vs 现产出」的
  **行级相似度**，低于 `WEAK_SIMILARITY_MIN` 只打印 ⚠️ REVIEW（**不阻断提交**，rc 仍 0）。
  另附一条 mtime 弱信号：产物 mtime 早于生成器脚本 mtime ⇒ 提示「改了生成器没重跑产物」。
  ⛔ 弱判的证据力天然低于 md5 判据，因此**永远不拦**；要拦必须先把它做成幂等生成器。

用法：
  python .githooks/check_staged_generated.py                  # 钩子里的用法
  python .githooks/check_staged_generated.py --paths a,b      # 自测：假装暂存了这些路径
  python .githooks/check_staged_generated.py --gens <json>    # 自测：换一份登记表
"""
import argparse
import difflib
import hashlib
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# 非幂等生成器的弱判门槛：行级相似度低于它 ⇒ 报 REVIEW（不拦）。
# 依据：2026-10-25 用构造夹具实测，健康产物的相似度 > 0.85，被换过的产物 ≈ 0.0~0.3。
WEAK_SIMILARITY_MIN = 0.60


def md5b(b):
    return hashlib.md5(b).hexdigest()


def _as_lines(b):
    """字节 → 行列表；含 NUL 视为二进制返回 None。"""
    if bytes([0]) in b:
        return None
    return b.decode("utf-8", "replace").splitlines()


def _line_similarity(a, b):
    """行级相似度（0~1）。任一侧是二进制 ⇒ 返回 0.0（宁可报 REVIEW）。"""
    la, lb = _as_lines(a), _as_lines(b)
    if la is None or lb is None:
        return 0.0
    if not la and not lb:
        return 1.0
    return difflib.SequenceMatcher(None, la, lb).ratio()


def git(*args, binary=False):
    """统一拿 bytes 再按需解码（⛔ 别用 text=True 又 decode 一次）。"""
    r = subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True)
    out = r.stdout or b""
    if binary:
        return r.returncode, out
    return r.returncode, out.decode("utf-8", "replace")


def staged_paths():
    rc, out = git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    if rc != 0:
        return None
    return [p.strip() for p in out.splitlines() if p.strip()]


def load_gens(path):
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    gens = data.get("generators") if isinstance(data, dict) else data
    if not isinstance(gens, list):
        return None
    return [g for g in gens if isinstance(g, dict) and g.get("gen") and g.get("out")]


def main():
    ap = argparse.ArgumentParser(description="暂存生成物 = 生成器现产出门")
    ap.add_argument("--paths", default="", help="自测用：逗号分隔的仓库相对路径")
    ap.add_argument("--gens",
                    default=os.environ.get("STAGED_GENS_FILE")
                    or os.path.join("tools", "generators.json"),
                    help="自测用：生成器登记表路径（仓库相对或绝对）；"
                         "也可用环境变量 STAGED_GENS_FILE（端到端测钩子用）")
    args = ap.parse_args()

    gens_path = args.gens if os.path.isabs(args.gens) else os.path.join(ROOT, args.gens)
    if not os.path.exists(gens_path):
        print("ENV 找不到生成器登记表：%s" % gens_path)
        return 3
    gens = load_gens(gens_path)
    if gens is None:
        print("ENV 登记表结构不对（需要 {\"generators\": [...]} 或裸数组）：%s" % gens_path)
        return 3

    if args.paths:
        changed = [p.strip() for p in args.paths.split(",") if p.strip()]
    else:
        changed = staged_paths()
        if changed is None:
            print("ENV 取不到暂存区改动（不在 git 仓库？）")
            return 3

    hit = []
    for g in gens:
        out_norm = g["out"].replace("\\", "/")
        if out_norm in changed:
            hit.append(g)
    if not hit:
        return 0        # 本次提交没动生成物，零开销放行

    print("生成物门：本次暂存含 %d 个受管产物 ⇒ 现场重跑对应生成器核对" % len(hit))
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("PYTHONUTF8", "1")
    py = sys.executable

    bad, checked, warn = [], [], []
    for g in hit:
        out_rel = g["out"].replace("/", os.sep)
        out_abs = os.path.join(ROOT, out_rel)
        weak = not g.get("idempotent", False)
        if not os.path.exists(out_abs):
            print("  ⏭ %-34s 跳过（产物不在工作区）" % g["gen"])
            continue
        saved = open(out_abs, "rb").read()
        saved_md5 = md5b(saved)
        rc, staged_blob = git("show", ":" + g["out"].replace("\\", "/"), binary=True)
        if rc != 0:
            print("  ⏭ %-34s 跳过（该产物未在暂存区）" % g["gen"])
            continue
        try:
            r = subprocess.run([py, g["gen"]], cwd=ROOT, capture_output=True,
                               text=True, encoding="utf-8", errors="replace",
                               timeout=300, env=env)
            gen_rc = r.returncode
        except Exception as exc:                              # noqa: BLE001
            gen_rc = -1
            print("  💥 %-34s 生成器异常：%r" % (g["gen"], exc))
        fresh = open(out_abs, "rb").read() if os.path.exists(out_abs) else b""
        fresh_md5 = md5b(fresh)
        # 还原（仅当没有被并行会话写入过）
        if os.path.exists(out_abs) and md5b(open(out_abs, "rb").read()) == fresh_md5:
            if fresh_md5 != saved_md5:
                with open(out_abs, "wb") as fh:
                    fh.write(saved)
        else:
            print("  ⚠️ %-34s 重跑期间产物被外部改写 ⇒ 放弃还原（请人工检查）" % g["gen"])
        if gen_rc != 0:
            bad.append((g, "生成器退出码 %d" % gen_rc))
            print("  💥 %-34s rc=%s" % (g["gen"], gen_rc))
            continue
        if fresh_md5 == md5b(staged_blob):
            checked.append(g)
            print("  ✅ %-34s 暂存产物 == 现产出（md5 %s）" % (g["gen"], fresh_md5[:8]))
            continue
        if weak:
            # 非幂等：字节必然不同 ⇒ 只看「结构上还像不像同一份东西」
            sim = _line_similarity(staged_blob, fresh)
            older = ""
            gen_abs = os.path.join(ROOT, g["gen"].replace("/", os.sep))
            try:
                if (os.path.exists(gen_abs)
                        and os.path.getmtime(out_abs) < os.path.getmtime(gen_abs)):
                    older = "；产物 mtime 早于生成器（改了生成器没重跑？）"
            except OSError:
                pass
            if sim < WEAK_SIMILARITY_MIN:
                warn.append((g, "弱判相似度 %.2f < %.2f%s" % (sim, WEAK_SIMILARITY_MIN, older)))
                print("  ⚠️ %-34s 弱判：相似度 %.2f（非幂等，只提示不拦）%s"
                      % (g["gen"], sim, older))
            else:
                checked.append(g)
                print("  ✅ %-34s 弱判通过：相似度 %.2f（非幂等，字节必不同）" % (g["gen"], sim))
            continue
        bad.append((g, "暂存 md5 %s ≠ 现产 md5 %s" % (md5b(staged_blob)[:8], fresh_md5[:8])))
        print("  ❌ %-34s 暂存产物 ≠ 现产出" % g["gen"])

    if bad:
        print("FAIL 有 %d 个生成物与生成器现在跑出来的不一致（产物过期）：" % len(bad))
        for g, why in bad:
            print("    %s → %s ｜ %s" % (g["gen"], g["out"], why))
        print("    修法：重跑生成器后 `git add` 产物再提交 ——")
        print("        %s" % " && ".join(sorted({g["gen"] for g, _ in bad})))
        print("    说明：本门只判**本次暂存**的产物（判据 35gf：并行会话的在途产物不挡你的提交）。")
        return 1

    if warn:
        print("REVIEW 有 %d 个**非幂等**生成物弱判存疑（⛔ 不阻断提交，须人工复核）：" % len(warn))
        for g, why in warn:
            print("    %s → %s ｜ %s" % (g["gen"], g["out"], why))
        print("    说明：非幂等生成器每次跑字节都不同，只能用行级相似度弱判（门槛 %.2f）。"
              % WEAK_SIMILARITY_MIN)
    print("PASS 生成物与源一致（核过 %d 个：%s%s）"
          % (len(checked), "、".join(g["out"] for g in checked),
             "；弱判存疑 %d 个待人工复核" % len(warn) if warn else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
