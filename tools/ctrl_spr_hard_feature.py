# -*- coding: utf-8 -*-
"""ctrl_spr_hard_feature.py —— `check_spr_hard_feature.py` 的阳性对照（判据 35u）。

⭐ 为什么必须有它：检查器「打勾即绿」是最危险的假绿来源。本对照在**沙箱**里
   伪造 9 份核对表（7 类违规 ＋ 2 份合规），逐一断言主器的退出码与点名内容，
   从而证明：**它不是恒绿**，而且**每一类违规都被正确归因**。

对照矩阵：
   ① ghost          盘上不存在的资产名                ⇒ rc=1，须点名「盘上找不到 PNG」
   ② noproof        标「合格」但证据为空              ⇒ rc=1，须点名「缺签收日期或证据」
   ③ offbutused     标「已停用」但脚本仍引用          ⇒ rc=1，须点名「仍有 …实际引用」
   ④ badstate       状态值写「已签收」（非法值）      ⇒ rc=1，须点名「不合法」
   ⑤ nofeat         硬特征列留空                      ⇒ rc=1，须点名「缺「硬特征」列」
   ⑥ limitnocond    标「限用」但证据没写限定条件      ⇒ rc=1，须点名「未写明限定条件」
   ⑦ limitover      标「限用」声明「引用 5 处」实际 1  ⇒ rc=1，须点名「限用越界」
   ⑧ good           原表原样                          ⇒ rc=0（阴性对照，⛔ 不可误伤）
   ⑨ limitok        合法限用（条件＋引用数对得上）    ⇒ rc=0（阴性对照：⛔ 新档不许误判红）

⚠️ ⑥⑦⑨ 是 2026-11-01 新增「限用」档的自证件（判据 36al／35ve）：
   放宽门禁的同时必须证明**放宽是有牙的**——「标了限用但条件没写」「标了限用但引用扩散」
   这两类必须仍然红，否则新档就成了绕红灯的后门。
   🔴 另注 `good` 用例直接吃**真实基准表**：表本身有红时它会连带红（35vl 变体），
   此时先看主器输出定位是「表错」还是「器错」，⛔ 别直接判主器失效。

⛔ 本器只读：沙箱文件写在临时目录，跑完即弃；不碰 design/ 与 YYZA/。
🔴 退出码：0＝全部对照符合预期；1＝有对照不符（主器可能失效）；2＝无法运行（缺主器/表）。
"""
import copy
import csv
import io
import os
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(REPO, "tools", "check_spr_hard_feature.py")
TABLE = os.path.join(REPO, "design", "art-bible", "立绘硬特征核对表.csv")
GAME = os.path.join(REPO, "YYZA", "game")


def run(table_path):
    # 🔴 判据 35hk：spawn 子进程必须显式给 UTF-8 环境，否则子进程 stdout 落 GBK，
    #    主器一 print ✅/❌ 即 UnicodeEncodeError（本器自身曾因此被 check_encoding_guard 点名）。
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, CHECKER, "--table", table_path, "--game", GAME],
                       capture_output=True, timeout=180, env=env)
    out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    return p.returncode, out


def main():
    print("=" * 78)
    print("ctrl_spr_hard_feature —— 阳性对照（判据 35u）")
    print("=" * 78)

    if not os.path.exists(CHECKER):
        print("❌ 主器不存在: %s" % CHECKER)
        return 2
    if not os.path.exists(TABLE):
        print("❌ 核对表不存在: %s" % TABLE)
        return 2

    base = list(csv.DictReader(io.open(TABLE, encoding="utf-8-sig")))
    if not base:
        print("❌ 核对表零条目，无法构造对照")
        return 2
    fields = list(base[0].keys())
    print("基准表条目: %d ｜ 字段: %s" % (len(base), "／".join(fields)))

    cases = []

    r = copy.deepcopy(base); r[0]["资产名"] = "spr_nohu_ghost_999"
    cases.append(("ghost", r, 1, "盘上找不到 PNG"))

    r = copy.deepcopy(base); r[0]["证据"] = ""
    cases.append(("noproof", r, 1, "缺签收日期或证据"))

    r = copy.deepcopy(base)
    for x in r:
        if x["资产名"] == "spr_nohu_naganase_01":
            x["签收状态"] = "已停用"
    cases.append(("offbutused", r, 1, "实际引用"))

    r = copy.deepcopy(base); r[0]["签收状态"] = "已签收"
    cases.append(("badstate", r, 1, "不合法"))

    r = copy.deepcopy(base); r[0]["硬特征"] = ""
    cases.append(("nofeat", r, 1, "硬特征"))

    # ---- 限用档（2026-11-01 新增；判据 36al）----
    HID = "spr_nohu_naganase_01_hidden"

    def set_hidden(rows, ev):
        for x in rows:
            if x["资产名"] == HID:
                x["签收状态"] = "限用"
                x["证据"] = ev
        return rows

    cases.append(("limitnocond", set_hidden(copy.deepcopy(base),
                                            "手指糊成融团；引用 1 处"), 1, "未写明限定条件"))
    cases.append(("limitover", set_hidden(copy.deepcopy(base),
                                          "手指糊成融团；限用于 ch15 闪现；引用 5 处"), 1, "限用越界"))
    cases.append(("limitok", set_hidden(copy.deepcopy(base),
                                        "手指糊成融团；限用于 ch15 隐藏态闪现 2.4s；引用 1 处"),
                  0, None))

    cases.append(("good", copy.deepcopy(base), 0, None))

    tmpdir = tempfile.mkdtemp(prefix="ctrl_hardfeat_")
    fails = []
    for name, rows, want_rc, want_txt in cases:
        path = os.path.join(tmpdir, "ctrl_%s.csv" % name)
        with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for x in rows:
                w.writerow(x)
        rc, out = run(path)

        ok_rc = (rc == want_rc)
        ok_txt = True if want_txt is None else (want_txt in out)
        verdict = "✅" if (ok_rc and ok_txt) else "❌"
        print("   %s %-11s rc=%d(期望 %d)  点名「%s」%s"
              % (verdict, name, rc, want_rc, want_txt or "—", "" if ok_txt else " ⛔ 未命中"))
        if not (ok_rc and ok_txt):
            fails.append(name)
            for line in out.splitlines():
                if "❌" in line:
                    print("        ↳ %s" % line.strip()[:100])

    print("\n" + "=" * 78)
    total = len(cases)
    if fails:
        print("OVERALL: FAIL  （%d/%d 对照不符：%s）⇒ 主器可能已失效" % (len(fails), total, "、".join(fails)))
        print("=" * 78)
        return 1
    print("OVERALL: PASS  （%d/%d 对照全部符合：7 类违规均能 FAIL · 合规件不误伤）" % (total, total))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
