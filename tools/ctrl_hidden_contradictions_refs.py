#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_hidden_contradictions_refs.py —— 阳性对照（判据 35dh④／35ek／35fg①）

被测门禁：`tools/check_hidden_contradictions_refs.py`
驱动方式：`ctrl_gate_common.run_control()` —— **沙箱式**（⛔ 不写任何真实工程文件；
          只把这 5 个输入镜像进 OS 临时目录，只改副本；收尾用 md5 快照自证真实文件零改动）。

━━ 为什么本对照的基线数**不能写死**（2026-10-26 实测教训）━━
被测门禁的判据2**本来就有一段红历史**：数据表 5 条矛盾共 13 个 `C_` 死 id。
若把「基线 = RED=13」硬编码进本对照，数据侧一修（本任务并行会话正在修），
对照立刻**全体假红**（实测：本文件首版写完 3 分钟后，数据被修成 RED=0）。
⇒ 本对照改为**运行时从真仓库实时导出基线**（跑一次被测门禁，解析它自己打印的
   `SUMMARY: RED=… 扫描面=… 判据1=… 判据2=… 判据3=… 判据4=…`），再在该基线上做
   「＋1 红／只涨一格」的**差分式**断言。
   ⭐ 好处：与「仓库当前红不红」**解耦**——数据没修时它验的是「在 13 条红之间再加 1 条」，
      数据修完它验的是「从全绿变成恰好 1 条红」，两种状态下**敏感性的证明力相同**。

━━ 每枪的断言口径（三重，专治互遮蔽 35ek）━━
    ① 总红数  注入后 RED == 基线 RED + N（N＝该枪注入的问题数）
    ② 分判据  四个判据的计数**只有被击中的那一格** +N，其余逐格不变
    ③ 具体条  注入后必须出现「矛盾 id ← 死 id」那一行 FAIL
    ⛔ 只看 ① 不够：一条红冒出来、另一条红消失时总数可能不变；
    ⛔ 只看 ② 不够：同一判据里可能换了一条红（枪③ 把字段红换成计数红）；
    ⇒ 三条同时断言 = 「一枪只打一条」。

━━ 枪⓪＋六枪（每枪一次独立沙箱运行，互不影响）━━
    枪⓪ 阴性基线：沙箱基线逐格 == 真仓库基线（顺带证明「判据3 的扫描面差异不影响基线」）
    枪① 判据2：`L4_bloodstain_pattern` 的 `["H16","H10","H06"]` → `["C_x1"]`
    枪② 判据1：同一条的 `required_clues` → `[]`（空列表 ⇒ 门控无门槛）
    枪③ 判据1：同一条的 `title` → `""`（空串，**保持 `"title":` 出现次数不变**）
    枪④ 判据4：`investigation_sites.rpy` 的 `contradiction_id` → `"L9_nonexistent"`
    枪⑤ 判据3：把某条 `unlock_clue` 改成未注册 id，并在剧本里补一句**裸**
               `unlock_clue("C_死锁未注册")` ⇒ 必须报「应改 unlock_clue_if_registered」
    枪⑥ 判据1：**整行删掉** `"title": "血迹分布的矛盾",`
               → 该枪**必然两红**（字段缺失 ＋ `"title":` 计数对账 6≠5），同源同因
                 ⇒ 显式断言两条都在（这是「一枪一条」的唯一例外，已在此声明）
               ⚠️ 任务书原例「删掉某条 title」必带计数对账红，为守住 +1 口径，
                  枪③ 改用**空串**，删行单独作枪⑥。

退出码：0＝全部成立 ｜ 1＝任一枪不成立（含基线不可解析／锚点命中数不符／沙箱基线≠真仓库基线）
"""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/🔴 会崩 ⇒ 假红）
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
GATE = "check_hidden_contradictions_refs.py"

# 镜像进沙箱的输入：门禁只读这 5 个（数据表／两张注册表／热点表／判据3 的扫描样本）
FILES = [
    "YYZA/game/data/hidden_contradictions.rpy",
    "YYZA/game/data/clues.rpy",
    "YYZA/game/data/clue_combinations.rpy",
    "YYZA/game/data/investigation_sites.rpy",
    "YYZA/game/script/d4_contradictions.rpy",
]

HC = "YYZA/game/data/hidden_contradictions.rpy"
SITES = "YYZA/game/data/investigation_sites.rpy"
SCRIPT = "YYZA/game/script/d4_contradictions.rpy"

# 每条锚点在沙箱副本里必须**唯一命中**（run_control 的 count 校验会判红）
ANCHOR_REQ = '"required_clues": ["H16", "H10", "H06"],'
ANCHOR_TITLE = '"title": "血迹分布的矛盾",'
ANCHOR_TITLE_LINE = '        "title": "血迹分布的矛盾",\n'
ANCHOR_UNLOCK = '"unlock_clue": "C_kisa_骨室异常",'
ANCHOR_SITE = '"contradiction_id": "L4_bloodstain_pattern",'

SUMMARY_RE = re.compile(
    r"SUMMARY: RED=(\d+) 扫描面=(\d+) 判据1=(\d+) 判据2=(\d+) 判据3=(\d+) 判据4=(\d+)")
IDX = {"扫描面": 1, "判据1": 2, "判据2": 3, "判据3": 4, "判据4": 5}

GUNS = [
    {
        "no": "枪⓪",
        "note": "阴性基线核对：沙箱基线与真仓库基线逐格一致（含 rc）——注入前先证明对照不是空转",
        "injections": [],
        "delta": {},
        "expect": (),
    },
    {
        "no": "枪①",
        "note": "判据2：required_clues 指向未注册 id ⇒ 该矛盾不可捕捉",
        "injections": [{"rel": HC, "old": ANCHOR_REQ,
                        "new": '"required_clues": ["C_x1"],'}],
        "delta": {"判据2": 1},
        "expect": (
            "FAIL [判据2·required_clues 未注册] L4_bloodstain_pattern ← C_x1",
        ),
    },
    {
        "no": "枪②",
        "note": "判据1：required_clues 改成空列表 ⇒ 门控无门槛（永不设限或永假，都必须报）",
        "injections": [{"rel": HC, "old": ANCHOR_REQ,
                        "new": '"required_clues": [],'}],
        "delta": {"判据1": 1},
        "expect": (
            "FAIL [判据1·required_clues 缺失或为空] L4_bloodstain_pattern",
        ),
    },
    {
        "no": "枪③",
        "note": "判据1：title 改成空串（保持 `\"title\":` 出现次数不变 ⇒ 只该新增字段红一条）",
        "injections": [{"rel": HC, "old": ANCHOR_TITLE,
                        "new": '"title": "",'}],
        "delta": {"判据1": 1},
        "expect": (
            "FAIL [判据1·title 缺失或为空] L4_bloodstain_pattern",
        ),
    },
    {
        "no": "枪④",
        "note": "判据4：热点引用一个不存在的矛盾 id ⇒ obs_bloodstain 热点永久失效",
        "injections": [{"rel": SITES, "old": ANCHOR_SITE,
                        "new": '"contradiction_id": "L9_nonexistent",'}],
        "delta": {"判据4": 1},
        "expect": (
            "FAIL [判据4·热点引用不存在] L9_nonexistent",
        ),
    },
    {
        "no": "枪⑤",
        "note": "判据3：未注册 id 出现裸 unlock_clue 调用 ⇒ 玩家面会看见开发 id（两处注入，只涨 1 条红）",
        "injections": [
            {"rel": HC, "old": ANCHOR_UNLOCK,
             "new": '"unlock_clue": "C_死锁未注册",'},
            {"rel": SCRIPT, "append": '\n    $ unlock_clue("C_死锁未注册")\n'},
        ],
        "delta": {"判据3": 1},
        "expect": (
            "FAIL [判据3·裸 unlock_clue 调用] L3_kisa_time ← C_死锁未注册",
        ),
    },
    {
        "no": "枪⑥",
        "note": '判据1：整行删掉 title ⇒ 字段缺失 ＋ `"title":` 计数对账 6≠5（同源双报，两条都断言）',
        "injections": [{"rel": HC, "old": ANCHOR_TITLE_LINE, "new": ""}],
        "delta": {"判据1": 2},
        "expect": (
            "FAIL [判据1·title 缺失或为空] L4_bloodstain_pattern",
            "FAIL [判据1·计数对账] 顶层条目 6 条 ≠ 块内",
        ),
    },
]


def fmt_summary(t):
    return ("SUMMARY: RED=%d 扫描面=%d 判据1=%d 判据2=%d 判据3=%d 判据4=%d" % t)


def live_baseline():
    """跑一次被测门禁（真仓库）→ (计数六元组, rc, 原始输出)。

    ⛔ 不许写死基线数：数据侧随时可能被并行会话修（本任务实测发生过），
       写死会让对照在数据修好后**全体假红**（＝逼着后人把对照注释掉，35vd 的同族病）。
    """
    r = subprocess.run([sys.executable, str(ROOT / "tools" / GATE)],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    m = SUMMARY_RE.search(out)
    if not m:
        return None, r.returncode, out
    return tuple(int(x) for x in m.groups()), r.returncode, out


def with_delta(base, delta):
    t = list(base)
    for group, n in delta.items():
        t[IDX[group]] += n
        t[0] += n
    return tuple(t)


def main():
    base, base_rc, raw = live_baseline()
    print("=" * 92)
    print("阳性对照（沙箱式）：%s" % GATE)
    print("=" * 92)
    if base is None:
        print("🔴 被测门禁的 SUMMARY 行不可解析 ⇒ 无法建立基线（⛔ 不写死数字，宁可直接失败）")
        print("   rc=%d ｜ 输出尾部：" % base_rc)
        for l in raw.strip().split("\n")[-6:]:
            print("   | %s" % l[:110])
        return 1
    print("⚑ 真仓库实时基线（运行时导出，⛔ 非硬编码）：")
    print("   rc=%d ｜ %s" % (base_rc, fmt_summary(base)))
    print("   ⇒ 每枪只允许让自己那一格 +N、总红数同步 +N；其余各格逐格不变。")

    results = []
    for gun in GUNS:
        want = with_delta(base, gun["delta"])
        print("")
        print("#" * 92)
        print("# %s ｜ %s" % (gun["no"], gun["note"]))
        print("#" * 92)
        expect = ((fmt_summary(want),) + tuple(gun["expect"])) if gun["expect"] \
            else ()
        rc = run_control(
            gate=GATE,
            files=FILES,
            injections=[dict(x) for x in gun["injections"]],
            expect=expect,
            base_rc=base_rc,        # 与真仓库基线同码（数据修好＝0，未修＝1）
            mut_rc=None,            # ⛔ 不用 rc 判敏感性（基线本来就红时 rc 全程=1）
            base_allow_fail=True,   # 基线可能自带红（判据2 的历史数据）⇒ 不算脏基线
            base_expect=(fmt_summary(base),),   # 阴性基线断言：沙箱 == 真仓库
            note=gun["note"],
        )
        results.append((gun["no"], rc, want))

    print("")
    print("=" * 92)
    bad = [(no, want) for no, rc, want in results if rc != 0]
    print("阳性对照汇总：%d 枪 ｜ 成立 %d ｜ 不成立 %d %s"
          % (len(results), len(results) - len(bad), len(bad),
             "✅" if not bad else "🔴"))
    if bad:
        for no, want in bad:
            print("  🔴 %s 不成立（期望 %s）" % (no, fmt_summary(want)))
        return 1
    print("  ✅ 全部成立：判据1（字段／计数对账）、判据2（死 id）、判据3（裸 unlock_clue）、"
          "判据4（热点引用）各自单独可红，且每枪只涨自己那一格")
    print("     基线 rc=%d ｜ %s" % (base_rc, fmt_summary(base)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
