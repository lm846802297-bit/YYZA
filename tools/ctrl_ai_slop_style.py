#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_ai_slop_style.py —— `check_ai_slop_style.py` 的**阳性对照**（判据 35eg / 35fq）

为什么必须有
----------------------------------------------------------------------------
本器射程＝**全库 305 个 .rpy / 18401 条文案**。而「零命中」有两种可能：
  ① 真的干净   ② **扫描器根本没在扫**（路径错、模式错、全被 skip 掉）
⚠️ 本项目已多次被「静默空跑＝假绿」坑过（35dq / 35dn / 35ch）。
⇒ 唯一能区分 ① 与 ② 的手段＝**注入已知违规，断言必被命中**。

本脚本做两件事
----------------------------------------------------------------------------
A. **自证**（3 条）：扫描根可解析 / 扫到 .rpy > 0 / 受检文案 > 0
B. **阳性对照**（12 族 × 16 条注入）：把各族违规注入到临时 .rpy，
   跑真器，断言 16 条**全部**命中；还原后断言回到基线。
   ⚠️ 第 11 族（共情腔／情绪陈词）注 **2 条** —— 该族有「共情」与「情绪陈词」两类支干，
      只注 1 条无法证明另一支干在工作（判据 35fw①：恒绿＝最隐蔽的假绿）。
   ⚠️ 第 12 族（机制播报腔，2026-12-22 QA201）注 **4 条** —— 覆盖方括号播报、
      经验播报、代劳推理（你注意到…矛盾）、说教收束四支。

🔴🔴 沙箱式（2026-10-13 改造，治本 · 判据 35fq）
----------------------------------------------------------------------------
旧版把探针直接写进**真实仓库** `YYZA/game/`（被并行会话 git status 抓到、
崩溃会留残留、且与真机扫描根耦合）。现改为：
  · 把真实 `YYZA/game` 的全部 .rpy ＋ 原作小说 ＋ `check_ai_slop_style.py` 自身
    镜像到一个**临时沙箱目录**；
  · 沙箱里的真器副本会把 `ROOT` 解析为沙箱，从而 `rel` 路径与 ALLOW/DEAD 表天然一致
    （⛔ 不靠改 checker 一行代码——该文件属他人作品，保持不动）；
  · 探针只写进沙箱；跑完由 `cleanup_safe()` 整个清掉。
⚠️ 代价：每次跑镜像约 305 个 .rpy（判据 35fq：阳性对照必须沙箱式，
  不得以「代价大」退回写真实仓库）。

退出码：0=对照通过 / 1=对照失败
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe, remove_safe, rmdir_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, "tools", "check_ai_slop_style.py")
GAME = os.path.join(ROOT, "YYZA", "game")

# 沙箱里需要按 ROOT 相对结构落位的几处
SANDBOX_GAME = ("YYZA", "game")
# 判据 35gw：门禁的豁免语料已由**单源**改为**多源**（有翼之暗 + 鸦 + 密室庄）
#   ⇒ 沙箱必须把全部源都镜像进去，否则沙箱内 checker 的 orig_list() 缺源、
#     反向支干会假失败（⛔ 不是门禁坏了）。
SANDBOX_SRCS = [
    ("脚本", "原作", "有翼之暗.md"),
    ("脚本", "原作", "鸦_麻耶雄嵩.md"),
    ("脚本", "原作", "密室庄.md"),
]
SANDBOX_CHECKER = ("tools", "check_ai_slop_style.py")

# (族名, 注入行) —— 每族 1 条，全部为「裸引号旁白」（⛔ 非台词、⛔ 非 menu 选项）
INJECT = [
    ("顿悟腔", '    "（我忽然明白，这一切都是安排好的。）"'),
    ("终悟腔", '    "（你终于意识到了。）"'),
    ("初悟腔", '    "（第一次觉得，他不像表面上那样。）"'),
    ("接不住族", '    "（这句话，没有人接得住。）"'),
    ("真相金句", '    "（这就是全部真相。）"'),
    ("鸡汤腔", '    "（换个角度，才能看清。）"'),
    ("总结腔", '    "（直到这一刻我才明白。）"'),
    ("元认知自指", '    "（我突然意识到，自己一直站错了位置。）"'),
    ("醒悟式收束", '    "（只有换个角度，才看得见。）"'),
    ("最高级抒情", '    "（那口井底，压着最可怕的东西。）"'),
    # 第 11 族（2026-10-12 新增，主人 m10415）：共情腔／情绪陈词。
    #   ⚠️ 注入行须**同时**点亮该族的两类支干（共情 + 情绪陈词）才足以证明整族在工作；
    #   此处注入「接住你」＝主人点名的那一类（实测全库基线 0 处 ⇒ 注入即唯一命中）。
    ("共情腔／情绪陈词", '    "（他说，他会在那里接住你。）"'),
    ("共情腔／情绪陈词", '    "（他的问题，让我陷入沉思。）"'),
    # 第 12 族（2026-12-22 QA201）：机制播报腔。4 条覆盖四支。
    ("机制播报腔", '    "【矛盾捕捉】"'),
    ("机制播报腔", '    "+ 15 推理经验"'),
    ("机制播报腔", '    "你注意到木更津陈述的时间线存在矛盾。"'),
    ("机制播报腔", '    "死亡时间与移尸时间，根本不是你以为的那样。"'),
]

HEAD = "# -*- coding: utf-8 -*-\n# 阳性对照临时探针（⛔ 由 tools/ctrl_ai_slop_style.py 建，跑完即删）\n\n\nlabel _ctrl_ai_slop_probe:\n"

# ── 反向支干（判据 35gv②：只证阳性 ＝ 可能把判据改成**永绿**）──────────────
# 2026-10-13 新增（判据 35gw）：本器豁免面刚由「单源 ＋ <12 字直接 False」改为
#   「多源 ＋ 短引文整串回退」⇒ **必须同时证明它没有变宽**：
#   · MUST_EXEMPT＝《鸦》逐字引文（长／短各一）⇒ 注入后**不得**出现在命中输出里；
#   · MUST_FLAG  ＝在《鸦》引文**基础上添加了 11 族违规词**的句子
#                  ⇒ 注入后**必须**仍被报红（豁免的粒度是「原句」，⛔ 不是「含该片段即豁免」）。
#   ⚠️ 原建议里的「`add "…"` 类语句不得判红」经实测**不适用本器**：本器只检含 CJK 的
#      引号串，而本工程 image 名全为 ASCII（`add "bg_nohu_village"` 无 CJK ⇒ 天然跳过）。
MUST_EXEMPT = [
    ("《鸦》长引文（12 字窗）", '    "（不过，这里以前似乎被称作野户。）"'),
    ("《鸦》短引文（整串回退）", '    "（门上刻着巨大的四格菱纹。）"'),
]
MUST_FLAG = [
    ("引文加料后仍须报红", '    "（门上刻着巨大的四格菱纹，那里压着最可怕的东西。）"'),
]


def mirror_into(sandbox):
    """把真实 game 的 .rpy、原作小说、checker 镜像进沙箱。

    只拷 .rpy（跳过 __pycache__/cache/saves），其余文件真器不读，不拷省时。
    返回拷贝的 .rpy 个数。
    """
    copied = 0
    for dirpath, dirnames, filenames in os.walk(GAME):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "cache", "saves")]
        for fn in filenames:
            if not fn.endswith(".rpy"):
                continue
            src = os.path.join(dirpath, fn)
            rel = os.path.relpath(src, GAME)
            dst = os.path.join(sandbox, *SANDBOX_GAME, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
    # 原作小说（原作比对用，只读）——判据 35gw：**多源**全部镜像
    for _rel in SANDBOX_SRCS:
        src = os.path.join(ROOT, *_rel)
        if os.path.exists(src):
            dst = os.path.join(sandbox, *_rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
    # checker 自身（使其在沙箱里把 ROOT 解析成沙箱，rel 路径与 ALLOW/DEAD 一致）
    dst = os.path.join(sandbox, *SANDBOX_CHECKER)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(CHECKER, dst)
    return copied


def run_in(sandbox):
    """在沙箱里跑真器副本，返回 (rc, stdout)"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    checker_in_sandbox = os.path.join(sandbox, *SANDBOX_CHECKER)
    p = subprocess.run([sys.executable, checker_in_sandbox], capture_output=True, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def probe_path(sandbox, name):
    return os.path.join(sandbox, *SANDBOX_GAME, name)


def main():
    fails = []
    sandbox = tempfile.mkdtemp(prefix="ctrl_ai_slop_")
    try:
        n = mirror_into(sandbox)

        def ck(name, ok, extra=""):
            print(("  PASS " if ok else "  FAIL ") + name + ((" | " + extra) if extra else ""))
            if not ok:
                fails.append(name)

        print("=" * 88)
        print("阳性对照 · check_ai_slop_style.py（判据 35eg / 沙箱式 35fq）")
        print("=" * 88)
        print("  沙箱根：%s" % sandbox)
        print("  镜像 .rpy %d 个（真实仓库零写入）" % n)

        # ── A. 自证 3 条 ────────────────────────────────────────────────
        print("[A] 自证（防静默空跑）")
        ck("① 扫描器存在（沙箱内副本）",
           os.path.exists(os.path.join(sandbox, *SANDBOX_CHECKER)))
        ck("② 扫描根可解析（沙箱 game）",
           os.path.isdir(os.path.join(sandbox, *SANDBOX_GAME)))
        rc0, o0 = run_in(sandbox)
        m = re.search(r"扫描 \.rpy (\d+) 个 ｜ 受检文案 (\d+) 条", o0)
        ck("③ 扫到 .rpy > 0 且受检文案 > 0", bool(m) and int(m.group(1)) > 0
           and int(m.group(2)) > 0, (m.group(0) if m else "未解析到计数行"))

        # ── B. 基线 ─────────────────────────────────────────────────────
        print("[B] 基线（未注入）")
        ck("基线 rc=0", rc0 == 0, "rc=%d" % rc0)

        # ── C. 注入各族 ─────────────────────────────────────────────────
        print("[C] 注入 %d 条违规 ⇒ 断言全部命中" % len(INJECT))
        probe = probe_path(sandbox, "_ctrl_ai_slop_probe.rpy")
        try:
            body = HEAD + "".join(l + "\n" for _n, l in INJECT)
            # 判据 35gw：同一探针里再注入「豁免面」样本（长引文／短引文／引文加料）
            body += "".join(l + "\n" for _n, l in MUST_EXEMPT)
            body += "".join(l + "\n" for _n, l in MUST_FLAG)
            body += "    return\n"
            io.open(probe, "w", encoding="utf-8", newline="\n").write(body)
            rc1, o1 = run_in(sandbox)
            ck("注入后 rc=1", rc1 == 1, "rc=%d" % rc1)
            hit = 0
            for name, line in INJECT:
                # 判据：该族的**注入行文本**出现在命中输出里
                snippet = re.search(r'"([^"]*)"', line).group(1)
                if snippet in o1:
                    hit += 1
                else:
                    print("       ⛔ 漏检 [%s] %s" % (name, snippet))
            ck("%d 条全部命中" % len(INJECT), hit == len(INJECT),
               "命中 %d/%d" % (hit, len(INJECT)))
            ck("命中行号指向探针文件",
               "_ctrl_ai_slop_probe.rpy" in o1)

            # ── C2. 反向支干（判据 35gv②：证明豁免面没被改成「永绿」）──────
            print("[C2] 反向支干（判据 35gw：豁免面不得过宽）")
            ck("门禁本体自试出现（35gv③）", "自试通过" in o1,
               "输出未含「自试通过」")
            for name, line in MUST_EXEMPT:
                snippet = re.search(r'"([^"]*)"', line).group(1)
                ck("须豁免 [%s]" % name, snippet not in o1,
                   "被误报 ⇒ 豁免面失效")
            for name, line in MUST_FLAG:
                snippet = re.search(r'"([^"]*)"', line).group(1)
                ck("引文加料仍报红 [%s]" % name, snippet in o1,
                   "被豁免 ⇒ 豁免粒度过宽")
        finally:
            if os.path.exists(probe):
                remove_safe(probe)

        # ── D. 还原后回基线 ─────────────────────────────────────────────
        print("[D] 还原后复跑")
        rc2, o2 = run_in(sandbox)
        ck("还原后 rc=0", rc2 == 0, "rc=%d" % rc2)
        ck("探针文件已删", not os.path.exists(probe))

        # ── E. 死文件豁免自证（恢复 call ⇒ 豁免须立刻失效）────────────────
        print("[E] 死文件豁免自证（⛔ 不允许「登记后永不复查」）")
        ck("基线：死文件豁免生效",
           "死文件豁免生效" in o2 and "week3_identity_reveal" in o2)
        call_probe = probe_path(sandbox, "_ctrl_deadcall_probe.rpy")
        try:
            io.open(call_probe, "w", encoding="utf-8", newline="\n").write(
                "# -*- coding: utf-8 -*-\n\n\nlabel _ctrl_deadcall_probe:\n"
                "    call week3_identity_reveal\n    return\n")
            rc3, o3 = run_in(sandbox)
            ck("恢复 call 后 rc=1", rc3 == 1, "rc=%d" % rc3)
            ck("豁免失效并指名调用点",
               "死文件豁免失效" in o3 and "_ctrl_deadcall_probe.rpy" in o3)
        finally:
            if os.path.exists(call_probe):
                remove_safe(call_probe)
        rc4, o4 = run_in(sandbox)
        ck("撤 call 后 rc 回 0", rc4 == 0, "rc=%d" % rc4)

        print()
        if fails:
            print("⛔ 阳性对照失败 %d 项：%s" % (len(fails), " / ".join(fails)))
            return 1
        print("✅ 阳性对照通过 —— 自证 3/3 ＋ 注入命中 %d/%d ＋ 反向支干 %d 条"
              "（%d 须豁免 / %d 须报红）＋ 还原回基线（全程零写入真实仓库）"
              % (len(INJECT), len(INJECT), len(MUST_EXEMPT) + len(MUST_FLAG),
                 len(MUST_EXEMPT), len(MUST_FLAG)))
        return 0
    finally:
        cleanup_safe(sandbox)


if __name__ == "__main__":
    sys.exit(main())
