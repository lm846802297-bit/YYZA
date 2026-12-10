# -*- coding: utf-8 -*-
"""tools/ctrl_punct_coverage.py —— `tools/check_punct_coverage.py` 的阳性对照（2026-10-29 新建）

判据 35dh④／35ek／35jg（一枪一条、互不遮蔽、正负同证）＋ 35cc（新 gate 必须有对照）。

═══ 为什么要这份对照 ═══
`check_punct_coverage.py` 是**白名单式**断言：「每一族出现过的引号都必须在 PUNCT 里」。
这类判据有个天然的失效模式——**PUNCT 改成「什么都能剥」**（例如把 `.` `*` 也塞进去，
或干脆改成 `[\\W_]`），于是「覆盖」恒成立 ⇒ 器永远绿，而它守的东西已经没了。
⇒ 必须证明：**把某族引号从 PUNCT 里拿掉，器会变红**。

═══ 对照手法（⛔ 不碰真实工程文件）═══
把门禁要读的三样东西镜像进 OS 临时沙箱（判据 35je）：
  · `tools/check_my_text_style.py`（器从它里面抠 PUNCT 定义）
  · `脚本/原作/有翼之暗.md`（引号族来源；只镜像这一个，其余两源置空即可）
  · `YYZA/game/script/*.rpy`（端到端组 C 要用）
然后**只在沙箱副本里**动手。

═══ 三枪，一枪只打一条 ═══
  ① 基线：沙箱原样 ⇒ rc=0，且打印「RESULT: PASS」
  ② 从 PUNCT 里抠掉 `‘`（保留 `’`）⇒ rc=1 ＋ 命中「未收/漏收」字样
     ⚠️ 只抠**一个**字符：若同时抠两个不同族，期望的「单点红」会被多因掩盖
  ③ PUNCT 整行换成全剥类 `[\\W_]`（极端过宽）⇒ **实测 rc=1（变红）**
     ✅ **原假设被推翻**：我原以为「器只查覆盖、不查滥用」会是盲区，
        实测它**也抓得住过宽**（PUNCT 被改成全剥后，组 C 端到端立刻失配 ⇒ 报错）。
        ⇒ 结论改为「器两头都守得住」；⛔ 不保留已被证伪的「已知盲区」说法（判据 35vk）。

⚠️ 关于 ② 的锚点稳健性：`PUNCT` 定义在 `check_my_text_style.py` 里是一整行正则字面量。
   注入用**字符级替换**（把 `‘` 从原文里删掉一个），⛔ 不重写整行——避免「重写后仍合法但语义变了」。

用法：python tools/ctrl_punct_coverage.py
退出码：0 ＝ 对照成立（①②成立，③按已知盲区处理）。
"""
import os
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # 判据 35hk：spawn 子进程须显式 UTF-8

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import shutil
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = "check_punct_coverage.py"
STYLE_REL = os.path.join("tools", "check_my_text_style.py")
ORIG_REL = os.path.join("脚本", "原作", "有翼之暗.md")
SCRIPT_REL = os.path.join("YYZA", "game", "script")

OK, FAIL = 0, 1


def _mirror(dst):
    """镜像门禁所需的三个输入到沙箱（⛔ 只读原仓，所有写入都在 dst 下）。"""
    for rel in (os.path.join("tools", GATE), STYLE_REL, ORIG_REL):
        s = os.path.join(ROOT, rel)
        d = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        if os.path.exists(s):
            shutil.copy2(s, d)
    # 剧本目录：器要 glob *.rpy（组 C 端到端用），全量镜像即可（体积小）
    sd, dd = os.path.join(ROOT, SCRIPT_REL), os.path.join(dst, SCRIPT_REL)
    os.makedirs(dd, exist_ok=True)
    if os.path.isdir(sd):
        for fn in os.listdir(sd):
            if fn.endswith(".rpy"):
                shutil.copy2(os.path.join(sd, fn), os.path.join(dd, fn))


def _run(dst):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, os.path.join(dst, "tools", GATE)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300, env=env)
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def main():
    sb = tempfile.mkdtemp(prefix="ctrl_punctcov_")
    ok_all = True
    try:
        _mirror(sb)
        sty = os.path.join(sb, STYLE_REL)
        if not os.path.exists(sty):
            print("🔴 前置缺失：沙箱里没有 %s" % STYLE_REL)
            return FAIL
        base_src = open(sty, encoding="utf-8").read()

        print("=" * 88)
        print("阳性对照（自建沙箱）：%s" % GATE)
        print("=" * 88)

        # ── ① 基线 ────────────────────────────────────────────────
        out, rc = _run(sb)
        green = (rc == 0) and ("RESULT: PASS" in out)
        ok_all &= green
        print("%s ① 基线（原样镜像）rc=%d（期望 0）%s"
              % ("✅" if green else "❌", rc, "" if green else "｜" + out.strip().splitlines()[-1][:80] if out.strip() else ""))

        # ── ② 抠掉内层单引号 `‘` ─────────────────────────────────
        # 🔴 注入必须按**源码里的实际写法**打锚。本仓 PUNCT 是：
        #    PUNCT = re.compile(r"[\s\u3000「」『』“”‘’\"'...]")
        #    ⇒ 源码里写的是 **6 个字符 `\u2018`**（转义写法），⛔ 不是字面 `‘`。
        #    首版按字面字符替换 ⇒ count==0 ⇒ 注入落空、但门禁照样 rc=0，
        #    差点被读成「门禁漏检」；真因是「注入没打中」（判据 35vk 的反面教材）。
        #    ⇒ 两种写法都试，并**打印实际用哪个锚**，让下一轮一眼能查。
        # 🔴 注入必须**锚在 PUNCT 那一行**，⛔ 不能全文 replace 第一处：
        #    本仓 `check_my_text_style.py` 里字面 `‘` 出现 6 次，**只有 1 次在 PUNCT 行**，
        #    其余在注释（如「2026-10-29 补 `‘’`」）。首版 `replace(…, 1)` 命中注释，
        #    PUNCT 没变 ⇒ 门禁照样 rc=0，差点被读成「门禁漏检」。
        #    （判据 35vk 的反面：注入未打中 ≠ 被测器无效；必须先证注入生效）
        import re as _re2
        _m = _re2.search(r"^PUNCT\s*=\s*re\.compile\(.*\)$", base_src, _re2.M)
        if not _m:
            print("⚠️ ② 跳过：找不到 PUNCT 定义行 ⇒ 如实登记（判据 35vk）")
        else:
            _line = _m.group(0)
            if "\u2018" in _line:
                _new = _line.replace("\u2018", "", 1)
                _anchor = "PUNCT 行内字面 U+2018"
            elif "\\u2018" in _line:
                _new = _line.replace("\\u2018", "", 1)
                _anchor = "PUNCT 行内转义 \\u2018"
            else:
                _new, _anchor = None, None
            if _new is None:
                print("⚠️ ② 跳过：PUNCT 行内查不到 U+2018 ⇒ 如实登记")
            else:
                mutated = base_src[:_m.start()] + _new + base_src[_m.end():]
                open(sty, "w", encoding="utf-8", newline="").write(mutated)
                out, rc = _run(sb)
                # ⚠️ 断言词按门禁**实际文案**：它报的是「未收」/「漏收」，
                #    ⛔ 不是我先设想的「缺失」（首版因此假红——rc 对了但文案没对上）。
                red = (rc == 1) and (("未收" in out) or ("漏收" in out))
                ok_all &= red
                print("%s ② 抠掉 U+2018（锚＝%s）⇒ rc=%d（期望 1）｜命中『缺失』%s"
                      % ("✅" if red else "❌", _anchor, rc,
                         "✅" if (("未收" in out) or ("漏收" in out)) else "❌"))

        # ── ③ 过宽 PUNCT（已知盲区，如实登记）────────────────────
        #    把 PUNCT 整行换成一个「全剥」字符类，看器是否还绿。
        #    ⚠️ 这不是「期望通过」的枪，而是「确认盲区存在并写下来」的枪。
        import re as _re
        # ⚠️ 替换串含 `\W`，⛔ 不能直接当字符串喂给 re.sub（会被当转义 ⇒ bad escape）
        #    ⇒ 用 lambda 作替换值（与 2026-10-25 踩过的 `\U` 是同型坑）
        # ⚠️ 不能按 `"[^"]*"` 匹配：本仓 PUNCT 行内含**转义双引号**（\"），
        #    `[^"]*` 会在该处截断 ⇒ 匹配失败、这一枪**永远被跳过**（首版实测如此）。
        #    ⇒ 按**行**定位：找以 PUNCT 开头且含 re.compile 的整行，整行换掉。
        wide = base_src
        for _ln in base_src.splitlines():
            if _ln.startswith("PUNCT") and "re.compile" in _ln:
                wide = base_src.replace(_ln, 'PUNCT = re.compile(r"[\\\\W_]") ', 1).rstrip()
                break
        if wide == base_src:
            print("⚠️ ③ 跳过：PUNCT 行形态变了，未能替换（如实登记）")
        else:
            open(sty, "w", encoding="utf-8", newline="").write(wide)
            out, rc = _run(sb)
            print("ℹ️ ③ 过宽 PUNCT=[\\W_] ⇒ rc=%d%s"
                  % (rc, "（仍绿 ⇒ **已知盲区**：本器只查『该覆盖的覆盖了吗』，"
                         "⛔ 不查『PUNCT 是否被滥用成全剥』）" if rc == 0 else "（变红 ⇒ 器也能抓过宽）"))

        print("-" * 88)
        print("对照%s（①基线绿 ／ ②缺失红）" % ("成立" if ok_all else "不成立"))
        print("CTRL-FINAL punct_coverage ok=%s" % ok_all)
        return OK if ok_all else FAIL
    finally:
        # 🔴 2026-10-29 实测：桌面端 deletions guard 会拦 `shutil.rmtree`
        #    （`PermissionError: CHAT_REFERENCE_PROTECTED`），异常从 finally 抛出
        #    ⇒ 把「对照成立」的结果盖成 traceback，读数被噪音污染。
        #    ⇒ 清理失败**不改变对照结论**（沙箱在 OS 临时目录，判据 35je 允许残留），
        #       只打印一行提示；⛔ 不要因为清理失败而 return 非 0。
        try:
            # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
            #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
            if not rmtree_safe(sb, tries=3):
                print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(sb))
            if os.path.isdir(sb) and os.listdir(sb):
                print("ℹ️ 沙箱未完全清空（guard 拦截，允许残留）：%s" % sb)
        except Exception as _e:      # noqa: BLE001
            print("ℹ️ 沙箱清理被拦（%s）⇒ 残留 %s（⛔ 不影响对照结论）"
                  % (type(_e).__name__, sb))


if __name__ == "__main__":
    sys.exit(main())
