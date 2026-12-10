#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_my_text_style.py —— check_my_text_style 的**阳性对照**（沙箱式·可重跑）

⭐ 为什么必须有（判据 35dh④／35ek）：**每条新判据都必须有阳性对照**——
   否则「0 违规」可能是「判据是摆设」。
   ⚠️ 本案尤其要紧：本检查器用 `git diff BASE` 提取文案，
      若提取范围错（如 base 取太晚）⇒ **会漏掉大量文案却不报错**
      （我踩过：base 取 `4d71a84` ⇒ 只提到 25+168 条，而实际 80+293 条）。

⭐ 2026-10-12 **m03979 补反向对照**：本检查器新增「原作逐字引文 ⇒ 四类全豁免」判据
   （见 `check_my_text_style.py` 的 `in_source()`；先例＝`check_ai_slop_style.py`）。
   ⇒ 阳性对照必须**两侧都证**：① 自造长句（无语气词）**仍须判红**；
   ② 原作 L545 逐字引文注入后**不得**出现在 FAIL 明细里（⛔ 防豁免把真违规一起吞掉）。

⭐ 2026-10-13 **35gv 扩三条反向支干**（《鸦》DLC 落盘后本器报 3 红 ⇒ 查出两处门禁真缺陷）：
   · 阳性 ⑥＝`（这也太超好看了吧。）` ⇒ ④ 收窄 `巨/超/贼` 后**真口语腔仍须判红**
     （⛔ 收窄不得把判据改死）
   · 反向 ①＝`add "bg_ctrl_probe.png"` ⇒ **语句类**不是 NPC 台词（旧版会把它当台词判红）
   · 反向 ②＝《鸦》L279 长引文 ⇒ **多源豁免**（旧版只挂《有翼之暗》⇒ 判红）
   · 反向 ③＝《鸦》L8571 短引文（去标点 11 字）⇒ **短引文整串回退**
   ⚠️ 教训：**只证阳性＝可能把判据改成永绿**；三条反向支干正是抓「改死」的唯一手段。

🔴 2026-10-13 **35fq①：本对照改为「沙箱式」**（原为重建式 ⇒ 写真实文件）。
   实害（本轮实测）：重建式在 `run_checks.py` 顺序跑时，本对照正把注入写进
   `YYZA/game/script/d1_arrival.rpy`，**紧邻的筛查器 `check_displayable_refs.py` 恰好读到**
   那行 `add "bg_ctrl_probe.png"` ⇒ 报出 `🔍 REVIEW ① add-path: script\\d1_arrival.rpy:1174`
   ＝**假候选**（单跑该器 rc=0）。⇒ 沙箱式做法：
     ① 临时目录 `st_ctrl_<项目>_<hash>/check_my_text_style/`（OS 临时目录下·判据 35je）内建**独立 git 仓库**（`git init` ＋ 一次提交）；
     ② 把门禁脚本 ＋ 三部原作语料镜像进去（门禁按 `__file__` 解析 ROOT ⇒ 自然指向沙箱）；
     ③ 只改沙箱里的 `YYZA/game/script/_ctrl_probe.rpy`（**未提交** ⇒ 落进 `git diff HEAD`）；
     ④ `patch_gate` 把 `BASE = "7713d2d"` 换成 `"HEAD"`（沙箱里没有那个提交）；
     ⑤ 跑完 `rmtree` 沙箱。**真实工程零改动**（⛔ 不再需要 .bak／heal／finally 还原）。

用法：
    python tools/ctrl_my_text_style.py
退出码：0=全部断言都能命中（工具有效）／1=有断言抓不到（摆设）
"""
import io
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import sandbox_base  # noqa: E402
from safe_rmtree import cleanup_safe  # noqa: E402  判据 35tw：audit hook 会打断裸 rmtree
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 🔴 判据 35je（2026-10-15）：沙箱在 OS 临时目录下（safe-delete 批量守卫白名单），
#    ⛔ 不在项目内 —— 项目内 rmtree 会被护栏按「本工具调用删除数 ≥50」拦成 SystemExit(1)。
SB = os.path.join(sandbox_base(ROOT), "check_my_text_style")

# 本对照只应写沙箱；这几个真文件用来证明「真仓库零改动」
_REAL_WATCH = ['tools/check_my_text_style.py']


def _md5_real(snapshot_note=""):
    """真实仓库「关键输入」快照 —— 证明本对照只在沙箱里折腾，没碰真文件。

    为什么这两个 ctrl 需要单独一份（2026-10-21 加）：
    它们不走 `ctrl_gate_common.run_control`（那里面有统一的 md5 零改动断言），
    自己 import `sandbox_base` 建沙箱、自己 `io.open(..., "w")` 写盘。
    ⇒ 声明式承诺「⛔ 不写真实工程文件」在这两个文件里**同样没有机械断言**。
    """
    import hashlib

    def _h(p):
        return hashlib.md5(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None

    # 只盯「本对照会读写的那几个真文件」——不是全仓，零成本且精准
    return {rel: _h(os.path.join(ROOT, rel)) for rel in _REAL_WATCH}


def _md5_verify_real(snapshot):
    """比对并打印；返回变化列表（空＝真文件零改动）。"""
    import hashlib

    def _h(p):
        return hashlib.md5(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None

    changed = []
    for rel, before in snapshot.items():
        now = _h(os.path.join(ROOT, rel))
        if now != before:
            changed.append((rel, before, now))
    if changed:
        print("\U0001f534 真实工程文件被改动 —— 本对照承诺「⛔ 不写真实文件」被破坏：")
        for rel, b, a in changed:
            print("   %s  期望 md5=%s  实得 md5=%s" % (rel, b, a))
    else:
        print("\u2705 真实工程文件零改动（%d 个监视输入 md5 一致）" % len(snapshot))
    return changed

PY = sys.executable
BASE_OLD = '"7713d2d"'

# 沙箱里「已提交」的探针内容（基线必须有一行合法文案，否则 ⓪git diff 非空 自证会红）
PROBE_COMMITTED = "# [ctrl] check_my_text_style 阳性对照探针\n"
# 未提交的**合法**行：让 `git diff HEAD` 非空、且不触任何判据
PROBE_LEGIT = '    "（夜色沉下去了。）"\n'

INJECT = '''
# ══ [阳性对照注入 · 临时] ══
    makkato "这话说得倒是很长然而并没有什么语气词收尾"
    "（我想起一些事情。）"
    "（只有一扇是暗的。）"
    "（监控录像。）"
    # 🔴 2026-10-29：原「就是／挺」已于 10-23 主人裁定移出禁词表 ⇒ 换仍判红的组合
    # 🔴 35gv 支干：④收窄后**仍须判红**
    # 🔴 2026-10-31 修（m02719 ⑤·修正诊断）：注释必须独立成行——门禁
    #    `NAR_RE = r'^"([^"]+)"$'` 不容行尾注释，行内注释会让下面两行
    #    **根本不被提取成旁白** ⇒ ④阳性对照静默失效（实害：ctrl 实跑 rc=1）。
    #    ⛔ 不是「判据收窄后不再命中」——COLLOQ 至今仍匹配「巨贵／超好看」（实测正则）。
    "（这道具巨贵。）"
    "（这也太超好看了吧。）"
    add "bg_ctrl_probe.png"                            # 🔴 35gv 反向：语句类 ⇒ ⛔ 不得判红
    tsujimura "不过，这里以前似乎被称作野户。"          # 🔴 35gv 反向：《鸦》L279 逐字 ⇒ 豁免
    "（门上刻着巨大的四格菱纹。）"                      # 🔴 35gv 反向：《鸦》L8571（短引文回退）
    tsujimura "初次见面请多多关照。我是府警的辻村。"   # 原作 L545 逐字 ⇒ 须被豁免
'''

# 🔴 2026-10-29 修（判据 35xs 族 · 连带失效）：原先这里写死断言**全名**
#   `("④旁白 ⛔ 口语化词", ...)`，而我后来把断言名改成了
#   `④旁白 ⛔ 现代口语腔（超级／巨超贼+褒贬；挺/特别已按原作取证撤回）`
#   ⇒ 名称对不上 ⇒ `any(name in f for f in fails)` 恒 False ⇒ `allhit` 恒 False
#   ⇒ **对照件永远报「对照不成立」**，而每一项打印都还是 ✅（打印用的是同一判断，
#     只是 -22s 截断显示让人以为对上了）。这就是「改了被测器的标签，忘了改对照件」的连带失效。
#   ⇒ 改为**稳定的短标识**（与断言名的可读后缀解耦）：只要求前缀命中。
EXPECT = [
    ("①NPC 长句须带语气词", "这话说得倒是很长"),
    ("②旁白 ⛔ Q-I 禁词", "我想起"),
    ("③旁白 ⛔ 假线索", "只有一扇"),
    ("③旁白 ⛔ 出戏词", "监控"),
    ("④旁白", "巨贵"),                      # 前缀命中：断言名后缀可自由改
    ("④旁白", "超好看"),                     # 🔴 35gv：收窄只砍书面复合词，⛔ 不砍真口语腔
]

# 🔴 35gv 反向对照：这些注入**必须不出现**在 FAIL 明细里（判据 35ek：只证阳性＝可能把判据改死）
#   ① `add "…"` ⇒ 语句类，不是 NPC 台词（旧版会把 `bg_ctrl_probe.png` 当台词判红）
#   ② 《鸦》L279 逐字 ⇒ 多源豁免（旧版只挂《有翼之暗》⇒ 会判红）
#   ③ 《鸦》L8571 去标点仅 11 字 ⇒ 短引文整串回退（旧版 `len<12` 直接返回 False ⇒ 判红）
NEG = [
    ("语句类 `add` 不得当台词", "bg_ctrl_probe"),
    ("《鸦》长引文须豁免", "野户"),
    ("《鸦》短引文须豁免", "四格菱纹"),
]

SOURCES = ("有翼之暗.md", "鸦_麻耶雄嵩.md", "密室庄.md")

# 🔴 2026-10-14 **批 1 新增支干**：`git diff` **不含未跟踪文件**（真盲区，本轮实测）。
#   来历：《鸦》DLC 第一批写成 `YYZA/game/script/nohu_ch00-01.rpy`（新建、未 `git add`）
#   ⇒ 该器 `git diff 7713d2d` 只报「新增行 9887」，**这个文件一条正文都没进去**
#   ⇒ 161 条旁白整份不被扫，报表却写 PASS；等它进库后会**突然现身**并可能判红。
#   ✅ 修法＝`git ls-files --others --exclude-standard` 并入扫描面。
#   ⭐ 本支干就是这条修法的阳性对照：沙箱里放一个**永不提交**的违规文件，
#     门禁**必须**报出它（⛔ 旧版看不见它 ⇒ 本支干在旧版必红）。
UNTRACKED_PROBE = 'YYZA/game/script/ctrl_untracked_probe.rpy'
UNTRACKED_INJECT = ('# ══ [阳性对照 · 未跟踪文件支干] ══\n'
                    '    "（我想起一件不该被漏检的事。）"\n')
UNTRACKED_EXPECT = ("②旁白 ⛔ Q-I 禁词", "不该被漏检")


def _rd(p):
    return io.open(p, encoding="utf-8", newline="").read()


def _wr(p, s):
    io.open(p, "w", encoding="utf-8", newline="").write(s)


def _on_rmerror(func, path, _exc):
    """Windows：git 的 `.git/objects/*` 是**只读**的 ⇒ `rmtree` 失败（本器首跑实害）。

    ⚠️ 陷阱：`shutil.rmtree(ignore_errors=True, onerror=cb)` 的 `onerror` **永远不会被调用**
    ——CPython 源码里若 `ignore_errors` 为真就把 `onerror` 换成了 no-op。⇒ 必须
    **不带 `ignore_errors`** 调用，并自己 try/except（判据 35fq：沙箱必须真的能清干净）。
    """
    try:
        os.chmod(path, 0o700)
        func(path)
    except OSError:
        pass


def _rmtree(sb):
    for _ in range(5):
        if not os.path.exists(sb):
            return True
        # 先全量清只读位（`.git/objects/*` 为 `-r--`），否则 rmtree 静默失败
        for _dp, _ds, _fns in os.walk(sb):
            for _n in list(_ds) + list(_fns):
                try:
                    os.chmod(os.path.join(_dp, _n), 0o700)
                except OSError:
                    pass
        cleanup_safe(sb)   # 判据 35tw：audit hook 会打断裸 rmtree；重试吸收瞬时抖动
        if not os.path.exists(sb):
            return True
        time.sleep(0.4)
    return not os.path.exists(sb)


def _preclean():
    return _rmtree(SB)


def _git(args, cwd=None):
    return subprocess.run(["git"] + args, cwd=cwd or SB, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def _run_gate(env_extra=None):
    # 🔴 判据 35wl·补3（2026-10-29）：沙箱里的注入天然是「刚写的脏文件」——
    #   在途窗口若开着，阳性会被降级成 ⏳ ⇒ **对照假绿**。
    #   ⇒ 默认把窗口关掉（`YYZA_INFLIGHT_MINUTES=0`＝关闭）；要测降级分支由调用方显式开大窗口。
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env["YYZA_INFLIGHT_MINUTES"] = "0"
    if env_extra:
        env.update(env_extra)
    r = subprocess.run([PY, os.path.join(SB, "tools", "check_my_text_style.py")],
                       cwd=SB, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def main():
    # 🔴 真实文件零改动快照（⛔ 光声明「只写沙箱」不算，必须可证）
    _real_snap = _md5_real()
    global SB
    if not _preclean():
        # 🔴 2026-10-29（判据 35xs）：预清理失败⛔ 不直接退出——沙箱路径是**确定性**的
        #   （`sandbox_base` 的 tag＝项目路径 sha1 前 10 位），一旦被运行时 audit 钩子锁住
        #   （`CHAT_REFERENCE_PROTECTED`，实测 218 MB / 40 项，`rmtree_safe(tries=5)` 也清不掉），
        #   就会**永久卡死** ⇒ 本对照件再也跑不起来 ⇒ 元门禁恒红。
        #   ⇒ 换一个带时间戳的新基名重试（只在锁死这一种情形下换，⛔ 不改正常路径语义）。
        _old = SB
        _alt = os.path.join(sandbox_base(ROOT) + "_" + time.strftime("%Y%m%d%H%M%S"),
                            "check_my_text_style")
        print("⚠️ 原沙箱被环境锁定，清不掉：%s" % _old)
        print("   ⇒ 改用新基名重试：%s" % _alt)
        print("   ⛔ 旧目录未删（运行时保护，绕过＝违规）；它成为孤儿，请择机手动清")
        SB = _alt
        if not _preclean():
            print("🔴 换基名后仍无法建沙箱，对照无法开始：%s" % SB)
            print("   原因：多为运行时 CHAT_REFERENCE_PROTECTED 锁定（环境态，⛔ 非代码缺陷）")
            return 1
    try:
        for d in ("tools", os.path.join("YYZA", "game", "script"),
                  os.path.join("脚本", "原作")):
            os.makedirs(os.path.join(SB, d), exist_ok=True)

        # ① 镜像门禁脚本 + patch BASE（沙箱里没有 7713d2d）
        gate_src = _rd(os.path.join(ROOT, "tools", "check_my_text_style.py"))
        if BASE_OLD not in gate_src:
            print("🔴 patch 锚点未命中：%s" % BASE_OLD)
            return 1
        _wr(os.path.join(SB, "tools", "check_my_text_style.py"),
            gate_src.replace(BASE_OLD, '"HEAD"'))
        print("① 已镜像门禁并 patch BASE → HEAD")

        # ①b 🔴 判据 35wl·补3：门禁现在 `import gate_inflight`（在途窗口）——
        #    沙箱只镜像门禁本身 ⇒ 沙箱内 import 失败 ⇒ **基线必红**（本轮实测）。
        _gi_rel = os.path.join("tools", "gate_inflight.py")
        _gi_src = os.path.join(ROOT, _gi_rel)
        if not os.path.exists(_gi_src):
            print("🔴 缺 %s（门禁 import 它，沙箱会 ImportError）" % _gi_rel)
            return 1
        shutil.copy2(_gi_src, os.path.join(SB, _gi_rel))
        print("①b 已镜像 gate_inflight.py（在途窗口 helper）")

        # ② 镜像三部原作语料（门禁按 __file__ 解析 ROOT ⇒ 读沙箱内副本）
        got = 0
        for s in SOURCES:
            sp = os.path.join(ROOT, "脚本", "原作", s)
            if os.path.exists(sp):
                shutil.copy2(sp, os.path.join(SB, "脚本", "原作", s))
                got += 1
        print("② 已镜像原作语料 %d/%d 部" % (got, len(SOURCES)))
        if got == 0:
            print("🔴 一部原作都没有 ⇒ 豁免类断言无意义")
            return 1

        # ③ 建独立 git 仓库并提交探针的基线内容
        probe = os.path.join(SB, "YYZA", "game", "script", "_ctrl_probe.rpy")
        _wr(probe, PROBE_COMMITTED)
        _git(["init", "-q"])
        _git(["-c", "user.email=ctrl@local", "-c", "user.name=ctrl",
              "add", "-A"])
        _git(["-c", "user.email=ctrl@local", "-c", "user.name=ctrl",
              "commit", "-q", "-m", "ctrl base"])
        if _git(["rev-parse", "HEAD"]).returncode != 0:
            print("🔴 沙箱 git 仓库建立失败")
            return 1
        print("③ 沙箱 git 仓库就绪（HEAD 已提交探针基线）")

        # ④ 基线：只有一行合法文案 ⇒ 须 FAIL=0 且 rc=0
        _wr(probe, PROBE_COMMITTED + PROBE_LEGIT)
        out0, rc0 = _run_gate()
        base_ok = (rc0 == 0 and "FAIL=0" in out0)
        print("④ 基线：rc=%d ｜ %s" % (rc0, "✅ FAIL=0" if base_ok else "🔴 基线不干净"))

        # ⑤ 注入 ⇒ 须 FAIL 且标题命中，反向项须**不**出现
        _wr(probe, PROBE_COMMITTED + PROBE_LEGIT + INJECT)
        # 🔴 2026-10-14 批 1：未跟踪文件支干 —— 写一个**永不提交**的违规文件。
        #   ⛔ 不 `git add` ⇒ 它只在 `git ls-files --others` 里可见（正是被测路径）。
        _wr(os.path.join(SB, *UNTRACKED_PROBE.split("/")), UNTRACKED_INJECT)
        out, rc = _run_gate()
        fails = [l.strip() for l in out.split("\n") if l.strip().startswith("FAIL")]

        print()
        print("=" * 84)
        print("阳性对照结果（沙箱式）")
        print("=" * 84)
        allhit = True
        for name, kw in EXPECT:
            hit = any(name in f for f in fails)
            allhit = allhit and hit
            print("  %s %-22s（须命中「%s」）" % ("✅" if hit else "🔴", name, kw))
        # 🔴 35gv：反向对照**逐条**打印（⛔ 不只查一条「初次见面」）
        allneg = True
        for label, kw in NEG:
            bad = [f for f in fails if kw in f]
            ok = not bad
            allneg = allneg and ok
            print("  %s 反向：%-24s（须**不**出现「%s」）"
                  % ("✅" if ok else "🔴", label, kw))
        neg = [f for f in fails if "初次见面" in f]
        print("  %s 反向对照：原作逐字引文**未被**判红（须无「初次见面」）"
              % ("✅" if not neg else "🔴"))
        allneg = allneg and not neg

        # 🔴 2026-10-14 批 1：**未跟踪文件支干**（`git diff` 不含未跟踪 ⇒ 旧版静默漏检）
        _un_name, _un_kw = UNTRACKED_EXPECT
        _un_hit = any(_un_name in f and _un_kw in f for f in fails)
        print("  %s 未跟踪文件支干：%s（须命中「%s」）"
              % ("✅" if _un_hit else "🔴", _un_name, _un_kw))
        allhit = allhit and _un_hit

        rc_ok = (rc == 1)
        print("  注入后 rc=%d（期望 1）%s" % (rc, "" if rc_ok else "  ⚠️"))

        # ⑥ 🔴 判据 35wl·补3 双向：同一批注入，把窗口开到 999 分钟 ⇒ 必须**不再判红**，
        #    而是落进「⏳ 在途文件上的违规」并给 rc=0。
        #    ⛔ 只测「关窗口能红」不测「开窗口会降级」＝单向假绿（正是本轮补救的那类）。
        out_w, rc_w = _run_gate({"YYZA_INFLIGHT_MINUTES": "999"})
        fails_w = [l.strip() for l in out_w.split("\n") if l.strip().startswith("FAIL")]
        _leaked = [n for n, _k in EXPECT if any(n in f for f in fails_w)]
        infl_ok = ("在途文件上的违规" in out_w) and not _leaked and (rc_w == 0)
        print("  %s 在途窗口双向：大窗口(999) ⇒ 同一注入降级为 ⏳（须 rc=0 ／ 须无同名 FAIL）"
              % ("✅" if infl_ok else "🔴"))
        if not infl_ok:
            print("     rc=%d ｜ 仍在判红：%s" % (rc_w, ", ".join(_leaked) or "（无）"))
            for f in fails_w[:6]:
                print("     FAIL行: %s" % f[:100])

        if not allhit:
            print("\n  实际 FAIL:")
            for f in fails:
                print("     %s" % f[:104])
    finally:
        # ⚠️ Windows：git 子进程刚退出时句柄可能未释放 ＋ `.git/objects/*` 带只读位
        #   ⇒ 单次 `rmtree(ignore_errors=True)` 会静默留下残片（本器首跑实害）
        #   ⇒ 用 `_rmtree()`（重试 5 次 ＋ 每次清只读位）。
        if not _rmtree(SB):
            print("   ⚠️ 沙箱残留未清：%s" % SB)

    print()
    _sb_left = os.path.exists(SB)
    # 🔴 2026-10-29（判据 35xs）：**收尾清理失败 ⛔ 不该决定对照是否成立**。
    #   案发：本器跑完后残留 218 MB 沙箱，`rmtree_safe` 重试 5 次仍失败；
    #   实测根因是运行时 audit 钩子抛 `CHAT_REFERENCE_PROTECTED`
    #   （`shutil.rmtree(d)` 直接 `PermissionError`），属**环境锁定**不是代码缺陷。
    #   而旧逻辑把 `not os.path.exists(SB)` 并进 `ok` ⇒ **环境锁定被判成「对照不成立」**，
    #   进而让 `check_gate_controls` 这个元门禁变红 —— 与被测判据毫无关系。
    #   修法：残留**单独成档**，⛔ 不并进 ok；但仍**显式打印**（⛔ 不静默掩盖）。
    if not _sb_left:
        print("  沙箱: ✅ 已清理")
    else:
        print("  沙箱: ⚠️ 残留（⛔ 不影响对照结论，属环境锁定）：%s" % SB)
        print("         ⇒ 多为运行时 CHAT_REFERENCE_PROTECTED 拦截；请手动清或换会话再清")
    # 🔴 真实工程零改动：⛔ 原先这里是一句**写死**的 print「✅ 零改动」——
    #    它是「恒真的声明」，不看实际（§35oy）。改成真实 md5 校验。
    _real_changed = _md5_verify_real(_real_snap)
    # 🔴 2026-10-29：⛔ 不再把 `not os.path.exists(SB)` 并进 ok（见上方说明，判据 35xs）。
    #   沙箱残留属**环境锁定**，与「对照是否成立」无关；它已单独显式打印（⛔ 不静默）。
    ok = (base_ok and allhit and allneg and rc_ok and infl_ok
          and not _real_changed)
    print("  总结: %s" % ("✅ 对照成立" if ok else "🔴 对照不成立"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
