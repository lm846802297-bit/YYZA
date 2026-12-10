#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/run_periodic.py —— 周期性门禁 runner（判据 35wb·补2；主人 m01383 ②）

为什么不是「再加一个 tier」（这是本设计最关键的决定）：
    `tier=slow` 的器（`check_head_clone_green.py`，约 50–60s ＋ 11,525 文件的 worktree）
    **天然不进日常档、也不进 `--closeout`**（`run_checks.py` 里 `include_slow` 只由
    `--slow`／`--all` 打开）——这一半需求本来就满足了。
    缺的是另一半：**没人会记得手动加 `--slow`**。而给 run_checks 加第 4 个 tier
    要同时改 `run_checks.py`（`VALID_TIERS`／档位过滤／标记）＋ `check_tier_parity.py`
    （`VALID_TIERS`＋包含关系 ③＋`SAMPLE_BY_TIER`）＋ `ctrl_tier_parity.py` 的层4 断言，
    改动面 3 个文件、风险落在**每一条既有回归的档位语义**上。
    ⇒ 正确做法是**不改档位机制**，另做这个外挂 runner：它按 `interval_hours` 判断「到点了没」，
      到点才跑一次 -> 于是 slow 档器也能有周期性结论，且不拖慢任何既有档位。

判据 35wb·补2（本器固化下来的三条）
    ① **别为「定时」改分档机制** —— 档位语义是全局的，外挂 runner 是局部的。
    ② **周期跑必须有锁**：`check_head_clone_green.py` 要写 11,525 个文件，两个会话同时跑
       ⇒ 磁盘与 git 索引互相踩（本项目多会话并行常态，判据 35ms 一族）。
    ③ **状态要能自愈**：锁只能靠 `os.O_CREAT|O_EXCL` 建，但进程被杀会留下死锁
       ⇒ `STALE_HOURS` 后允许接管，且接管时**明确打印**「接管了谁的锁」。

判定口径
    · 到点 ＝ 没有历史记录，或 `now - last_run >= interval_hours`
    · 锁占着（且未过期）⇒ **rc=3**：不是失败，是「别人在跑，本次跳过」
    · 单个 job 失败（rc≠0）⇒ 整体 **rc=1**（周期跑失败必须能被 cron/计划任务看见）

退出码
    0 = 全部到点的 job 成功（或本来就不到点／--dry）
    1 = 有 job 跑了但失败
    2 = 用法错／登记表坏
    3 = 锁被别的进程占着（本次跳过，⛔ 不当失败）

用法
    python tools/run_periodic.py --list                  # 看登记了什么、各自上次何时跑
    python tools/run_periodic.py --dry                   # 只报到点状态，不跑
    python tools/run_periodic.py                         # 到点的都跑
    python tools/run_periodic.py --force --only head_clone_green
    python tools/run_periodic.py --selftest              # 自证 8 情形（⛔ 不碰真仓状态）

状态文件（本地态，`.gitignore:28` 已排除 `.workbuddy/*`）
    `.workbuddy/state/periodic.lock`        —— 互斥锁：pid／host／started／job
    `.workbuddy/state/periodic_last.json`   —— 每个 job 上次 ts／rc／secs／when
"""
import argparse
import datetime
import io
import json
import os
import socket
import subprocess
import sys
import time

# 🔴 2026-10-31 收尾清理由 cleanup_safe 兜底（判据 35xo）：
#    `shutil.rmtree(p, ignore_errors=True)` 在本机 audit hook 拦截时**仍会抛**
#    （异常在 sys.audit 里，早于 ignore_errors 处理）⇒ 写在 finally 里会把
#    已算好的结果整个作废。⚠️ 空目录常侥幸通过，有内容才稳定复现。
try:
    from safe_rmtree import cleanup_safe  # noqa: E402
except Exception:                       # noqa: BLE001
    def cleanup_safe(p, on_fail="silent", tries=4):
        import shutil as _sh
        try:
            _sh.rmtree(p, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(p)


sys.stdout.reconfigure(encoding="utf-8")            # check_encoding_guard 核 B（判据 35ld）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join(ROOT, "tools", "periodic_jobs.json")
STATE_DIR = os.path.join(ROOT, ".workbuddy", "state")
LOCK = os.path.join(STATE_DIR, "periodic.lock")
LAST = os.path.join(STATE_DIR, "periodic_last.json")

STALE_HOURS = 2.0        # 锁活过这么久 ⇒ 视为死锁，可以接管（并打印接管了谁）
TAIL_LINES = 6           # 每个 job 只回显最后 6 行（门禁全文进日志不进口水）
MAX_RUN_SEC = 1800       # 单 job 上限 30 分钟（克隆门禁实测 50s，留足余量）


# ── 纯函数区（判据 35vi：对照/自证靠它，⛔ 不依赖真实文件系统状态）──────────────
def norm_registry(data):
    """登记表校验 ⇒ (jobs, errors)。任一 job 不合法 ⇒ errors 非空（调用方 rc=2）。"""
    errs = []
    if not isinstance(data, dict):
        return [], ["登记表顶层必须是对象"]
    jobs = data.get("jobs")
    if not isinstance(jobs, list):
        return [], ["登记表缺 `jobs` 列表"]
    out, seen = [], set()
    for i, j in enumerate(jobs):
        tag = "jobs[%d]" % i
        if not isinstance(j, dict):
            errs.append("%s 不是对象" % tag)
            continue
        name = str(j.get("name") or "").strip()
        if not name:
            errs.append("%s 缺 name" % tag)
            continue
        tag = name
        if name in seen:
            errs.append("%s 重复登记" % tag)
            continue
        seen.add(name)
        cmd = j.get("cmd")
        if not isinstance(cmd, list) or not cmd or not all(isinstance(c, str) for c in cmd):
            errs.append("%s 的 cmd 必须是非空字符串列表（⛔ 别写 shell 串，会被转义坑）" % tag)
            continue
        try:
            hours = float(j.get("interval_hours"))
        except (TypeError, ValueError):
            errs.append("%s 的 interval_hours 必须是数字" % tag)
            continue
        if hours <= 0:
            errs.append("%s 的 interval_hours 必须 > 0" % tag)
            continue
        out.append({"name": name, "cmd": cmd, "interval_hours": hours,
                    "note": str(j.get("note") or "")})
    return out, errs


def load_state(path):
    """读 last.json ⇒ dict（坏/缺 ⇒ {}；⛔ 状态坏不许拦住跑，只是会重跑一次）。"""
    try:
        with io.open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:                                     # noqa: BLE001
        return {}


def due(job, state, now_ts):
    """到点了没 ⇒ (bool, 说明)。无历史 ⇒ 到点；否则按 interval_hours 比。"""
    rec = state.get(job["name"])
    if not isinstance(rec, dict) or not rec.get("ts"):
        return True, "无历史记录 ⇒ 首跑"
    try:
        last = float(rec["ts"])
    except (TypeError, ValueError):
        return True, "历史 ts 坏 ⇒ 重跑"
    age_h = (now_ts - last) / 3600.0
    if age_h >= job["interval_hours"]:
        return True, "距上次 %.1fh ≥ %.1fh" % (age_h, job["interval_hours"])
    return False, "距上次 %.1fh < %.1fh ⇒ skip" % (age_h, job["interval_hours"])


def lock_fresh(path, now_ts, stale_hours=STALE_HOURS):
    """锁是否仍然有效 ⇒ (fresh, info)。文件不存在 ⇒ (False, {})。"""
    try:
        with io.open(path, encoding="utf-8") as f:
            info = json.load(f)
    except Exception:                                     # noqa: BLE001
        if os.path.exists(path):
            # 锁文件存在但读不了：无法判断归属 ⇒ 按「新鲜的」处理（保守，不抢）
            return True, {"_unreadable": True}
        return False, {}
    try:
        age_h = (now_ts - float(info.get("started"))) / 3600.0
    except (TypeError, ValueError):
        return True, {"_unreadable": True}
    return age_h < stale_hours, {"age_h": age_h, "info": info}


def merge_state(state, updates, now_ts):
    """把本次结果并进状态 ⇒ 新 dict（只动 name 命中的键）。"""
    out = dict(state)
    for name, rc, secs in updates:
        out[name] = {"ts": now_ts, "rc": rc, "secs": round(secs, 2),
                     "when": datetime.datetime.fromtimestamp(now_ts).strftime("%Y-%m-%d %H:%M:%S")}
    return out


# ── 副作用区 ────────────────────────────────────────────────────────────────
def acquire_lock(path, job_names):
    """建锁 ⇒ (True, None) 或 (False, 持有人说明)。用 O_CREAT|O_EXCL，⛔ 不覆盖别人的锁。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = json.dumps({"pid": os.getpid(), "host": socket.gethostname(),
                          "started": time.time(),
                          "jobs": list(job_names)}, ensure_ascii=False)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        fresh, info = lock_fresh(path, time.time())
        if fresh:
            return False, "锁仍有效（%s）" % json.dumps(info.get("info", {}), ensure_ascii=False)[:200]
        # 过期锁：先删再抢（中间有竞态窗口，但 O_EXCL 会挡住第二个抢占者）
        try:
            os.remove(path)
        except OSError:
            return False, "过期锁删不掉（权限？）"
        print("🟡 接管了过期锁（%s）" % json.dumps(info.get("info", {}), ensure_ascii=False)[:200])
        return acquire_lock(path, job_names)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(payload)
    return True, None


def release_lock(path):
    try:
        os.remove(path)
    except OSError:
        pass


def write_state(path, state):
    """原子写状态（走 wb_io.write_checked：快照→备份→原子写→写后强校验，判据 35hz/35ia）。

    ⚠️ 状态文件是**本地态**（`.workbuddy/state/`，`.gitignore:28` 排除）⇒ 用同一 tag 备份，
       同 tag 只留最近一次（判据 35uo），不会堆 .bak。
    写失败只告警：状态丢了最多下次重跑一次，⛔ 不许因为它让本次门禁结论丢失。
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    nl = chr(10)
    text = json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True) + nl
    try:
        import wb_io
        wb_io.write_checked(path, text, nl, backup_tag="periodic", must_contain=('"ts"',))
    except Exception as e:                                # noqa: BLE001
        print("⚠️ 状态写盘失败（本次结论仍然有效）：%s" % e)


def run_job(job):
    """跑一个 job ⇒ (rc, secs, tail)。失败也算结果，⛔ 不抛。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, "-X", "utf8"] + job["cmd"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=MAX_RUN_SEC)
        rc = p.returncode
        text = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
    except subprocess.TimeoutExpired:
        rc = 124
        text = ["⛔ TIMEOUT（>%ds）" % MAX_RUN_SEC]
    except Exception as e:                                # noqa: BLE001
        rc = 125
        text = ["⛔ 起不来：%s" % e]
    return rc, time.time() - t0, text[-TAIL_LINES:]


# ── 自证（判据 35uu：自证必须挂元门禁；本器由 check_gate_controls ⑥ 覆盖 mem_sink，暂不重复挂）──
def selftest():
    """8 个情形，全部在临时目录里跑，⛔ 不碰真仓 lock/state。"""
    import shutil
    import tempfile

    tmp = tempfile.mkdtemp(prefix="periodic_selftest_")
    fails = []

    def ck(name, ok, detail=""):
        print("%s %s%s" % ("✅" if ok else "❌", name, "" if ok else "  ← " + detail))
        if not ok:
            fails.append(name)

    try:
        reg = {"jobs": [{"name": "a", "cmd": ["md"], "interval_hours": 24}]}
        jobs, errs = norm_registry(reg)
        ck("①合法登记⇒无错", not errs and len(jobs) == 1, str(errs))

        # 三个独立的坏法各留一个样本（⛔ 别让一条坏样本 continue 掉后面的校验 —— 首版就这么误判过）
        bad = {"jobs": [{"name": "a", "cmd": "echo hi", "interval_hours": 1},
                        {"name": "b", "cmd": ["x"], "interval_hours": 0},
                        {"name": "a", "cmd": ["y"], "interval_hours": 1}]}
        _, errs = norm_registry(bad)
        ck("②坏登记⇒≥3 错", len(errs) >= 3, str(errs))

        now = 1000000.0
        ck("③无历史⇒到点", due(jobs[0], {}, now)[0] is True)
        st_old = {"a": {"ts": now - 25 * 3600}}
        ck("④超过 interval⇒到点", due(jobs[0], st_old, now)[0] is True)
        st_new = {"a": {"ts": now - 23 * 3600}}
        ck("⑤未到 interval⇒skip", due(jobs[0], st_new, now)[0] is False)

        lock = os.path.join(tmp, "t.lock")
        ok, why = acquire_lock(lock, ["a"])
        ck("⑥首抢锁成功", ok and why is None, str(why))
        ok2, why2 = acquire_lock(lock, ["a"])
        ck("⑦新鲜锁⇒抢不到且给持有人", (not ok2) and "有效" in (why2 or ""), str(why2))
        release_lock(lock)
        # 造一把 3 小时前的老锁 ⇒ 应当被接管
        with io.open(lock, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"pid": 999999, "started": time.time() - 3 * 3600}))
        ok3, why3 = acquire_lock(lock, ["a"])
        ck("⑧过期锁⇒可接管", ok3, str(why3))

        merged = merge_state({}, [("a", 0, 1.5)], now)
        ck("⑨merge_state 保留键", merged["a"]["rc"] == 0 and merged["a"]["ts"] == now)
    finally:
        cleanup_safe(tmp)

    print("─" * 78)
    print("通过 %d / %d" % (9 - len(fails), 9))
    return 0 if not fails else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="周期性门禁 runner（判据 35wb·补2）")
    ap.add_argument("--registry", default=REGISTRY)
    ap.add_argument("--state", default=LAST)
    ap.add_argument("--lock", default=LOCK)
    ap.add_argument("--only", default=None, help="只处理某个 job（逗号分隔）")
    ap.add_argument("--force", action="store_true", help="忽略 interval，强制跑")
    ap.add_argument("--dry", action="store_true", help="只报到点状态，不跑不写状态")
    ap.add_argument("--list", action="store_true", help="列登记与上次运行")
    ap.add_argument("--interval-hours", type=float, default=None, help="覆盖所有 job 的间隔")
    ap.add_argument("--selftest", action="store_true", help="自证 9 情形（⛔ 不碰真仓状态）")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if not os.path.exists(args.registry):
        print("⛔ 登记表不存在：%s" % args.registry)
        return 2
    try:
        with io.open(args.registry, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:                                # noqa: BLE001
        print("⛔ 登记表 JSON 坏：%s" % e)
        return 2

    jobs, errs = norm_registry(data)
    if errs:
        print("⛔ 登记表不合法（%d 条）：" % len(errs))
        for e in errs:
            print("   · %s" % e)
        return 2

    if args.only:
        want = {s.strip() for s in args.only.split(",") if s.strip()}
        unknown = want - {j["name"] for j in jobs}
        if unknown:
            print("⛔ --only 里有未登记的 job：%s" % ", ".join(sorted(unknown)))
            return 2
        jobs = [j for j in jobs if j["name"] in want]

    if args.interval_hours is not None:
        for j in jobs:
            j["interval_hours"] = args.interval_hours

    now_ts = time.time()
    state = load_state(args.state)
    pending = []
    for j in jobs:
        hit, why = due(j, state, now_ts)
        if args.force:
            hit, why = True, "‑‑force 强制"
        print("%s %-24s %s" % ("▶" if hit else "·", j["name"], why))
        if hit:
            pending.append(j)

    if args.list or args.dry:
        print("─" * 78)
        print("共 %d 个 job｜到点 %d" % (len(jobs), len(pending)))
        return 0

    if not pending:
        print("✅ 没有到点的 job（⛔ 不白跑）")
        return 0

    ok, why = acquire_lock(args.lock, [j["name"] for j in pending])
    if not ok:
        print("🟡 另一个进程正在跑周期任务 ⇒ 本次跳过（⛔ 不是失败，rc=3）：%s" % why)
        return 3
    updates, failed = [], 0
    try:
        for j in pending:
            print("▶ 跑 %s …" % j["name"])
            rc, secs, tail = run_job(j)
            updates.append((j["name"], rc, secs))
            print("  %s %s  rc=%d  %.1fs" % ("✅" if rc == 0 else "⛔", j["name"], rc, secs))
            for line in tail:
                print("    │ %s" % line)
            if rc != 0:
                failed += 1
    finally:
        release_lock(args.lock)
        if updates:
            write_state(args.state, merge_state(load_state(args.state), updates, now_ts))

    print("─" * 78)
    print("跑了 %d 个｜失败 %d" % (len(updates), failed))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
