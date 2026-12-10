# -*- coding: utf-8 -*-
r"""check_md_control_chars.py —— 指令层文档的「控制符化石」门禁（gate · 2026-10-14 判据 35gs）

【为什么存在】
2026-10-14 体检 18 份 SKILL.md 时发现：某次写盘把**反引号写成反斜杠**、把 `` `35hy` `` 里的
「35」当八进制转义吞成 **0x1D** ⇒ 该 skill 全文 grep「35hy」查不到（判据号蒸发）、
`` `\b[A-Z]\d{1,2}\b` `` 的 `\b` 被吞成 **0x08**（照抄必错）。同一形态在 `MEMORY_DETAIL.md` 也有。
⇒ **控制符＝转义 mishap 的化石**，且它毁掉的是"给所有 agent 读的指令"，静默、无门禁可抓 ⇒ 本器补射程。

【射程＝指令层（当前基线全部 0 控制符 ⇒ 可作硬门禁）】
  - `.dsh/skills/*/SKILL.md`（现取，⛔ 不硬编码份数）
  - `AGENTS.md`、`.workbuddy/memory/MEMORY.md`、`.workbuddy/memory/MEMORY_DETAIL.md`
  - ⛔ 跳过 `.bak_*`／`.trash`／`_archive*`（历史态不判红）
【仓库其余 .md（看板／日志／报告）】2026-10-14 实测有 8 处化石，属他人在途文件 ⇒ 只报 **ℹ 不计红**，
  等其主责会话自行清；判据 35gs 记了逐处反腐蚀的做法（⛔ 不能整体回滚）。

【恒绿防线】
  - 打印**扫描面**（文件数／字节数）；扫描面 < 期望下限 ⇒ 判红（同 35gq：登记了也可能零射程）
  - `--selftest`：注入已知控制符必须抓到（已知真＋已知假各测一次，判据 35gs 发现 3）
  - ⛔ 本器**只读**，不改任何文件（判据 35fw）
【退出码】0＝指令层干净；N＝违规文件数（封顶 255）；⛔ 输出行首不写 "FAIL"（阳性对照驱动器只认行首 FAIL）
用法：python tools/check_md_control_chars.py [--selftest|--json]
"""
import io
import json
import os
import re
import sys

os.environ.setdefault("PYTHONIOENCODING", "utf-8")      # 判据 35hk：给子进程/自身统一编码
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CTL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")        # ⛔ 不含 0x09 TAB（代码块里合法）
# 🔴 2026-10-15 修（判据 35ki 第二次实证）：原写死 `MIN_FILES = 15`（注释「18 份 skill + 3 份记忆/入口」）。
#    并行会话一次退役 11 个 skill（18→7）后扫描面＝10 < 15 ⇒ **恒判「扫描面异常」**，
#    凭 rc=1 要人「修」一个**不是问题**的东西（内容层违规数＝0，红的是计数）。
#    ⚠️ 教训：**下限不能设在「常态」量级**——15 恰是「任一次批量退役＋少量新增」后的常见面，
#    设在那里必然被击穿。⇒ 下限改为「保射程非空」的最小值，另设**降幅告警**（见 collect 之后的 WARN）。
MIN_FILES = 4
# 扫描面较本器登记时的规模下降逾此比例 ⇒ 只告警不判红（批量退役是正常动作，不是内容违规）。
SHRINK_WARN = 0.5
# 登记时的规模（2026-10-14：7 份 SKILL.md 尚未退役前的 18 份 + 3 份记忆 = 21）。仅用于告警基线。
BASELINE_FILES = 21


def collect(root):
    """扫描面＝现取，⛔ 不硬编码 skill 份数（新增第 19 个 skill 自动进射程）。"""
    files = []
    d = os.path.join(root, ".dsh", "skills")
    if os.path.isdir(d):
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name, "SKILL.md")
            if os.path.isfile(p):
                files.append(p)
    for rel in ("AGENTS.md",
                os.path.join(".workbuddy", "memory", "MEMORY.md"),
                os.path.join(".workbuddy", "memory", "MEMORY_DETAIL.md")):
        p = os.path.join(root, rel)
        if os.path.isfile(p):
            files.append(p)
    return files


def scan_text(text):
    """返回 (违规控制符数, [(行号, 码位, 片段预览), ...])。⛔ 纯内存，不落盘（判据 35fw）。"""
    hits = []
    n = 0
    for i, line in enumerate(text.split("\n"), 1):
        for m in CTL.finditer(line):
            n += 1
            if len(hits) < 5:
                pos = m.start()
                seg = line[max(0, pos - 26):pos + 26]
                hits.append((i, "0x%02X" % ord(m.group()), seg))
    return n, hits


def scan_file(path):
    raw = io.open(path, "rb").read()
    return scan_text(raw.decode("utf-8", "replace"))


def check(root=None):
    root = root or ROOT
    files = collect(root)
    n_skill = len([p for p in files if "skills" in p.replace("\\", "/")])
    total_bytes = sum(os.path.getsize(p) for p in files)
    out = ["扫描面：%d 个文件／%d 字节（其中 SKILL.md %d 份）｜下限 MIN_FILES=%d"
           % (len(files), total_bytes, n_skill, MIN_FILES)]
    # 🔴 2026-10-15 修（35ki 第二次实证）：批量退役属正常动作 ⇒ 降幅**只告警不判红**。
    #    旧的「扫不到 15 份就判红」把常态变动当成内容问题，rc=1 驱人去做无谓修复。
    if files and BASELINE_FILES and len(files) < BASELINE_FILES * (1.0 - SHRINK_WARN):
        out.append("⚠️ WARN：扫描面较基线 %d 下降逾 %d%%（现 %d）——请确认是**有意退役**"
                   "而非误删；有意则忽略本行，⛔ 别为消红去改射程"
                   % (BASELINE_FILES, int(SHRINK_WARN * 100), len(files)))
    bad = 0
    dead = 0 if len(files) >= MIN_FILES else 1
    for p in files:
        n, hits = scan_file(p)
        rel = os.path.relpath(p, root).replace("\\", "/")
        if n:
            bad += 1
            for (ln, code, seg) in hits:
                out.append("⛔ %s L%d 控制符 %s ｜ …%s…" % (rel, ln, code, seg.replace("\n", " ")))
    return bad, dead, out


def _selftest():
    """反向自证：已知注入必须抓到；已知干净不许报（判据 35gs 发现 3）。
    🔴 全部在内存里做，⛔ 不建临时目录、不写任何文件（判据 35fw：检查器不得改工作区）。"""
    ok = True
    cases = [("clean", "正文含 35hy 字样与 `code` 反引号，无控制符。", 0),
             ("gs", "实证产出 \x1dhy\x1d 吞进控制符", 2),
             ("bs", "补 ID 模式（\x08[A-Z]）", 1),
             ("tab", "TAB 不算：\x09here", 0),
             ("esc", "单反斜杠是合法的：\\b[A-Z]\\d{1,2}\\b", 0)]
    for name, text, want in cases:
        got, hits = scan_text(text)
        verdict = "PASS" if got == want else "FAIL"
        if verdict == "FAIL":
            ok = False
        print("  例 %s：期望抓到 %d 处 ⇒ 实抓 %d ｜预览条数=%d ⇒ %s"
              % (name, want, got, len(hits), verdict))
    # 扫描面归零必须可检出：root 指向不存在的目录 ⇒ collect() 空 ⇒ dead=1（恒绿防线）
    bad, dead, lines = check(os.path.join(ROOT, "_selftest_no_such_root_"))
    print("  例 deadscope：扫描面=0 ⇒ dead=%d（期望 1） ⇒ %s" % (dead, "PASS" if dead == 1 else "FAIL"))
    if dead != 1:
        ok = False
    print("selftest：", "✅ 全部通过" if ok else "❌ 有例失败")
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    bad, dead, lines = check()
    for l in lines:
        print(l)
    if dead:
        print("⛔ 扫描面异常（低于下限 MIN_FILES=%d）⇒ 结果不可信（判据 35gq/35id）" % MIN_FILES)
    n = bad + dead
    print("RESULT: %s（指令层违规文件 %d 个｜扫描面异常 %d）" % ("PASS" if n == 0 else "FAIL", bad, dead))
    print("ℹ 射程外（看板/日志/报告）化石不计红——2026-10-14 实测 8 处／5 个文件；清法见 MEMORY_DETAIL 35gs")
    sys.exit(min(n, 255))


if __name__ == "__main__":
    main()
