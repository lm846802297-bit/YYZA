#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_check_clue_title_drift.py —— `check_clue_title_drift.py` 的阳性对照（封版档四牙）

🔴 为什么有它（判据 35xy／36al）：
  `check_clue_title_drift.py` 2026-11-01 新增「已封版」豁免档。**豁免就是后门**：
  只要「文件头写个 已封版」就能把 9 条冲突一起免掉，那这器从此再也抓不到复活。
  ⇒ 本对照件专门证明那四条牙**各自都有牙**，而不是摆着好看：

    D1 牙②（逐条对账）——对照表**缺一行** ⇒ 缺的那条仍红，其余放行
    D2 牙①（标记在场）——去掉「已封版」⇒ 两条全红、不进封版档
    D3 牙③（零引用）  ——另加 systems/consumer.rpy 用 `CLUE_VISIBILITY` ⇒ 全红并点名引用点
    D4 牙②（防烂）    ——主库 title 改掉 ⇒ 对照表自动过期、该条重新红
    D5 牙①（头部限定）——「已封版」写在文件**末尾**注释里 ⇒ 不算，两条全红
    D6 牙②（防敷衍）  ——对照表行只写编号不写主库 title ⇒ 不算对账，该条红

  基线 D0：四牙全过 ⇒ rc=0 且输出「对照表 2/2 ｜ 引用 0」（读数可见性本身也被断言）。

⛔ 射程：只测封版档与它依赖的三个零件（header_block／seal_symbols+seal_refs／eval_seal），
   不重测三档分类（那是 `--selftest` 的活）。夹具全部建在系统临时目录，⛔ 不碰真实仓库。

退出码：0＝全过｜1＝有 FAIL
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_clue_title_drift as mod  # noqa: E402

MAIN_DB = '''# 夹具：主库（只留两条，够判对账）
CLUES_H = {
    "H01": dict(title="伊都的无头尸", text="伊都：无头、双脚自踝切断。"),
}
CLUES_R = {
    "R01": dict(title="藏尸于尸", text="把尸体藏在另一具尸体里。"),
}
'''

MAIN_DB_H01_CHANGED = MAIN_DB.replace("伊都的无头尸", "伊都的头")

SEAL_NAME = {
    "H01": "蜡烛突然自己熄灭",
    "R01": "密室手法 = 丝线锁门",
}
SEAL_TITLE = {
    "H01": "伊都的无头尸",
    "R01": "藏尸于尸",
}


def build_sealed(rows=("H01", "R01"), marker=True, marker_at_end=False,
                 title_col=True):
    """造一个「已封版」候选文件。

    rows        对照表里写哪几行
    marker      头部是否写「已封版」
    marker_at_end  「已封版」挪到文件末尾注释（守「头部限定」这条牙）
    title_col   对照表是否带主库 title 列（False ⇒ 只写编号，守「防敷衍」）
    """
    head = ["# ════════════════════════════════════",
            "# data/sealed_fixture.rpy —— 夹具"]
    if marker and not marker_at_end:
        head.append("# ⛔⛔ 已封版（2026-10-02）——整表退役，勿恢复引用")
    head.append("#   编号 │ 本文件写的 │ 主库权威 │ 判定")
    for cid in rows:
        if title_col:
            head.append("#   %s  │ %s │ %s │ 🔴 冲突"
                        % (cid, SEAL_NAME[cid], SEAL_TITLE[cid]))
        else:
            head.append("#   %s  │ 冲突" % cid)
    body = ["init offset = -10",
            "define CLUE_VISIBILITY = {"]
    for cid in ("H01", "R01"):
        body.append('    "%s": {"name": "%s", "visible_week": [1]},'
                    % (cid, SEAL_NAME[cid]))
    body.append("}")
    if marker_at_end:
        body.append("# 附注：本文件已封版（写在末尾 ⇒ 不该被当成标记）")
    return "\n".join(head + body) + "\n"


def run_case(sealed_text, main_db=MAIN_DB, consumer=False):
    """建临时仓库 → 跑真器 → 返回 (rc, stdout)。"""
    tmp = tempfile.mkdtemp(prefix="_ctd_")
    try:
        g = os.path.join(tmp, "game")
        os.makedirs(os.path.join(g, "data"))
        os.makedirs(os.path.join(g, "systems"))
        with io.open(os.path.join(g, "data", "clues.rpy"), "w",
                     encoding="utf-8") as f:
            f.write(main_db)
        with io.open(os.path.join(g, "data", "sealed_fixture.rpy"), "w",
                     encoding="utf-8") as f:
            f.write(sealed_text)
        if consumer:
            with io.open(os.path.join(g, "systems", "consumer.rpy"), "w",
                         encoding="utf-8") as f:
                f.write("# 夹具：复活引用\ndefault cv_copy = CLUE_VISIBILITY\n")
        old_game, old_main = mod.GAME, mod.MAIN
        mod.GAME = g
        mod.MAIN = os.path.join(g, "data", "clues.rpy")
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = mod.main()
        finally:
            mod.GAME, mod.MAIN = old_game, old_main
        return rc, buf.getvalue()
    finally:
        # 判据 35xo：finally 里的 rmtree 必须自带内层 try —— `ignore_errors=True` 挡不住
        # 本机 audit hook（它在 sys.audit 阶段就抛），清理抛错会把已算好的结果整个作废。
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return 0
    extra = [a for a in sys.argv[1:] if a not in ("--help", "-h")]
    if extra:  # 判据 36as：拒收未知参数
        print("未知参数：%s（本器只认 --help）" % " ".join(extra))
        return 2

    results = []

    def case(label, want_rc, must, no_prefix, **kw):
        # run_case 的参数与夹具参数分开取，⛔ 别把 main_db/consumer 喂给 build_sealed
        run_kw = {k: kw.pop(k) for k in ("main_db", "consumer") if k in kw}
        sealed = kw.pop("sealed_text", None)
        if sealed is None:
            sealed = build_sealed(**kw)
        rc, out = run_case(sealed, **run_kw)
        ok = (rc == want_rc)
        for s in must:
            ok &= (s in out)
        # ⚠️ 判据 36ar：⛔ 不能用「整份输出含 X」——修法② 正文里就有「转 ℹ」，
        #    按全文断言会恒红（首版真栽在这）。必须**按行取**：没有一行以它开头。
        lines = [ln.strip() for ln in out.splitlines()]
        for s in no_prefix:
            ok &= not any(ln.startswith(s) for ln in lines)
        results.append(ok)
        print("  %-46s rc=%d%-6s %s" % (label, rc, "/期望%d" % want_rc,
                                       "✅" if ok else "🔴"))
        if not ok:
            print("      ── 实际输出 ──")
            for ln in out.splitlines():
                if ln.strip():
                    print("      " + ln)
            print("      ── 期望含 %r ／ 无行以 %r 开头 ──" % (must, no_prefix))
        return ok

    print("D0 基线：四牙全过")
    case("D0 已封版＋对照表 2/2＋零引用 ⇒ rt0 放行", 0,
         ["对照表 2/2 ｜ 引用 0", "✅"], [])

    print()
    print("D1 牙②逐条对账：对照表缺一行")
    case("D1 缺 R01 行 ⇒ R01 红、H01 放行 1/2", 1,
         ["封版对照表缺此行", "对照表 1/2"], ["H01「"], rows=("H01",))

    print()
    print("D2 牙①标记在场：去掉「已封版」")
    case("D2 无标记 ⇒ 两条全红、不进封版档", 1,
         ["🔴 冲突 2 处"], ["ℹ"], marker=False)

    print()
    print("D3 牙③零引用：别处消费 CLUE_VISIBILITY")
    case("D3 被 systems/consumer.rpy 引用 ⇒ 全红点名", 1,
         ["封版失效", "consumer.rpy", "🔴 冲突 2 处"], ["ℹ"], consumer=True)

    print()
    print("D4 牙②防烂：主库 title 改了")
    case("D4 主库 H01 改为「伊都的头」⇒ 该条过期复红", 1,
         ["封版对照表已过期", "伊都的头", "对照表 1/2"], [],
         main_db=MAIN_DB_H01_CHANGED)

    print()
    print("D5 牙①头部限定：标记写在末尾")
    case("D5 末尾注释写「已封版」⇒ 不算，两条全红", 1,
         ["🔴 冲突 2 处"], ["ℹ"], marker_at_end=True)

    print()
    print("D6 牙②防敷衍：对照表只写编号不写 title")
    case("D6 无 title 列 ⇒ 两条都过期复红", 1,
         ["封版对照表已过期", "🔴 冲突 2 处"], ["ℹ"], title_col=False)

    print()
    good = sum(1 for r in results if r)
    print("CTRL: %s (%d/%d)" % ("PASS" if good == len(results) else "FAIL",
                                good, len(results)))
    return 0 if good == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
