# -*- coding: utf-8 -*-
"""ctrl_allow_aging.py —— `tools/check_allow_aging.py` 的**阳性对照器**（⛔ 不叫 check_ · 判据 35uy）。

它只做一件事：在 `%TEMP%` 造一组夹具，证明 `check_allow_aging.py` 的三类判定**真的会响**，
而不是恒绿：

  ① **未登记**：表存在但 sidecar 里没登记 ⇒ 必须报未登记且 rc=1；
  ② **超期**：条目 `checked` 超过 30 天 ⇒ 必须计入超期；
  ③ **失效**：条目指向的文件不存在 ⇒ 必须计入失效（含「相对 tools/ 解析」这一基准差异）；
  ④ **rc 契约**：全绿=0 ｜ 有事=1 ｜ 一张表都没有=2；
  ⑤ **未登记片段**（2026-11-03 补 · 主人 m01230 第③条）：明细档必须打印可粘贴的 `tables` 片段
     （两张表都在、日期＝当天、`why`／`owner` 留空），且 `--quiet` 档⛔ 不得打印整块 JSON。

用法：`python tools/ctrl_allow_aging.py`（⛔ 无参数；写完自行清理临时目录）
退出码：0＝对照全过｜1＝有断言失败。
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.stdout.reconfigure(encoding="utf-8", errors="replace") if hasattr(sys.stdout, "reconfigure") else None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "tools", "check_allow_aging.py")
SEP = "=" * 88
bad = []
RECENT = (date.today() - timedelta(days=1)).isoformat()
OLD = (date.today() - timedelta(days=45)).isoformat()


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, "w", encoding="utf-8", newline="\n").write(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def run(root, *extra):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["DSH_SESSION_ID"] = "session-0000-0000-0000-ctrlcheck"   # 固定夹具会话号，盖章断言可复现
    r = subprocess.run([sys.executable, TARGET, "--root", root, "--quiet"] + list(extra),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return r.returncode, r.stdout + r.stderr


def run_detail(root, *extra):
    """不带 --quiet 跑一次（用于验「未登记 ⇒ 可粘贴片段」这类只在明细档打印的内容）。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["DSH_SESSION_ID"] = "session-0000-0000-0000-ctrlcheck"
    r = subprocess.run([sys.executable, TARGET, "--root", root] + list(extra),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return r.returncode, r.stdout + r.stderr


def build(base):
    """造一张放行表 + 一张豁免表，返回 (root, good_sidecar)。"""
    root = os.path.join(base, "aged")
    tools = os.path.join(root, "tools")
    os.makedirs(tools)
    io.open(os.path.join(tools, "present.rpy"), "w", encoding="utf-8").write("# 在位\n")
    # 表 A：entries 列表；一条正常、一条过期、一条失效（路径相对仓库根）
    write_json(os.path.join(tools, "demo_allowlist.json"), {
        "_README": "夹具",
        "entries": [
            {"file": "tools/present.rpy", "checked": RECENT, "why": "在位"},
            {"file": "tools/present.rpy", "checked": OLD, "why": "过期"},
            {"file": "tools/gone_file.rpy", "checked": RECENT, "why": "已删"},
        ]})
    # 表 B：字典式（键＝文件名），路径相对 tools/
    write_json(os.path.join(tools, "demo_exempt.json"), {
        "_README": "夹具", "demo_script.py": {"why": "相对 tools/ 解析"}})
    io.open(os.path.join(tools, "demo_script.py"), "w", encoding="utf-8").write("x = 1\n")
    # 已自带独立老化器的表：本器必须跳过它
    write_json(os.path.join(tools, "scale_claims_allow.json"), {"allow": [{"checked": OLD}]})
    return root


def main():
    base = tempfile.mkdtemp(prefix="ctrl_allow_aging_")
    try:
        root = build(base)
        # ── ① 未登记：无 sidecar ⇒ 两张表都应报未登记，rc=1 ──
        rc, out = run(root)
        print(SEP)
        print("[① 未登记] rc=%d（期望 1）｜输出末段：%s" % (rc, out.strip().splitlines()[-1][:80] if out.strip() else "空"))
        if rc != 1:
            bad.append("① 无 sidecar 应 rc=1")
        if "未登记 2" not in out:
            bad.append("① 未登记数应＝2（scale_claims_allow 必须被跳过）：%s" % out.strip()[:200])

        # ── ② 登记齐全后：超期 1 · 失效 1 ⇒ 仍 rc=1；缺 checked 的继承表级 ──
        write_json(os.path.join(root, "tools", "allow_aging.json"), {"tables": {
            "tools/demo_allowlist.json": {"checked": RECENT, "why": "夹具表 A"},
            "tools/demo_exempt.json": {"checked": RECENT, "why": "夹具表 B"},
        }})
        rc, out = run(root)
        print("[② 全登记] rc=%d（期望 1）｜%s" % (rc, out.strip().splitlines()[-1][:100] if out.strip() else "空"))
        want = "超期 1 ｜ 失效 1 ｜ 未登记 0"
        if want not in out:
            bad.append("② 期望「%s」，实得末行 = %s" % (want, out.strip().splitlines()[-1][:160] if out.strip() else "空"))
        if rc != 1:
            bad.append("② 有超期/失效应 rc=1")
        # 相对 tools/ 解析那条不能被误判成失效（失效数只能是 1，不是 2）
        if "失效 2" in out:
            bad.append("② tools/ 相对路径被误判失效")

        # ── ③ 只留正常条目 ⇒ rc=0（证明①②不是恒红）──
        good = os.path.join(base, "good")
        shutil.copytree(root, good)
        write_json(os.path.join(good, "tools", "demo_allowlist.json"), {
            "_README": "夹具",
            "entries": [{"file": "tools/present.rpy", "checked": RECENT, "why": "在位"}]})
        write_json(os.path.join(good, "tools", "demo_exempt.json"), {
            "_README": "夹具", "demo_script.py": {"why": "相对 tools/ 解析"}})
        rc, out = run(good)
        print("[③ 全绿] rc=%d（期望 0）｜%s" % (rc, out.strip().splitlines()[-1][:110] if out.strip() else "空"))
        if rc != 0:
            bad.append("③ 全绿应 rc=0")

        # ── ④ rc 契约：空目录（一张表都没有）⇒ 2 ──
        empty = os.path.join(base, "empty")
        os.makedirs(os.path.join(empty, "tools"))
        rc, out = run(empty)
        print("[④ 空目录] rc=%d（期望 2）" % rc)
        if rc != 2:
            bad.append("④ 无表应 rc=2")

        # ── ⑤ 真仓：10 张表全部已登记、rc=0 ──
        rc, out = run(ROOT)
        print("[⑤ 真仓] rc=%d（期望 0）｜%s" % (rc, out.strip().splitlines()[-1][:110] if out.strip() else "空"))
        if rc != 0:
            bad.append("⑤ 真仓应 rc=0（若刚新增放行表，请先在 tools/allow_aging.json 登记）")
        # ── ⑥ 失责与盖章（2026-11-03 · 主人 m01068 第③条）──
        #    侧车只留 why（无 owner、无 reviewed_by_session）⇒ 默认档只报读数不红，
        #    `--strict`（收尾档会自动带）才 rc=1；`--stamp-owner` 自动盖会话号后转绿。
        only_why = {"tables": {
            "tools/demo_allowlist.json": {"checked": RECENT, "why": "夹具表 A"},
            "tools/demo_exempt.json": {"checked": RECENT, "why": "夹具表 B"},
        }}
        write_json(os.path.join(good, "tools", "allow_aging.json"), only_why)
        rc_d, out_d = run(good)
        rc_s, out_s = run(good, "--strict")
        print("[⑥ 缺 owner] 默认 rc=%d（期望 0，⛔ 日常档不吵）｜strict rc=%d（期望 1）｜%s"
              % (rc_d, rc_s, out_d.strip().splitlines()[-1][:110] if out_d.strip() else "空"))
        if "缺 owner 2" not in out_d:
            bad.append("⑥ 缺 owner 数应＝2：%s" % (out_d.strip().splitlines()[-1][:160] if out_d.strip() else "空"))
        if rc_d != 0:
            bad.append("⑥ 缺 owner 在默认档不该红（那是收尾档的事）")
        if rc_s != 1:
            bad.append("⑥ strict 下缺 owner 应 rc=1")

        st = os.path.join(base, "stamp")
        shutil.copytree(good, st)
        write_json(os.path.join(st, "tools", "allow_aging.json"), only_why)
        rc_st, out_st = run(st, "--stamp-owner")
        rc_after, out_after = run(st, "--strict")
        print("[⑥b 盖章] stamp rc=%d（期望 0）｜盖章后 strict rc=%d（期望 0）｜%s"
              % (rc_st, rc_after, out_after.strip().splitlines()[-1][:110] if out_after.strip() else "空"))
        if rc_st != 0 or rc_after != 0:
            bad.append("⑥b --stamp-owner 后 strict 应转绿")
        if "缺 owner 0" not in out_after:
            bad.append("⑥b 盖章后缺 owner 应＝0")
        if "ctrlchec" not in io.open(os.path.join(st, "tools", "allow_aging.json"),
                                     encoding="utf-8").read():
            bad.append("⑥b 盖章写进的会话号应来自 DSH_SESSION_ID")

        # ── ⑧ 坏表与 BOM（2026-11-03 实测补：本轮自己跑 demo 才炸出来的两个真缺陷）──
        #    ⑧a 表 JSON 带 BOM（PowerShell 产出常态）⇒ ⛔ 不许报「解析失败」；
        #    ⑧b 表 JSON 真坏 ⇒ 必须报解析失败且 rc=1，⛔ 不许 traceback（坏表不该打死整个器）。
        brk = os.path.join(base, "broken")
        os.makedirs(brk)
        root_b = build(brk)
        io.open(os.path.join(root_b, "tools", "demo_exempt.json"), "w",
                encoding="utf-8-sig").write(json.dumps(
                    {"_README": "BOM 表", "demo_script.py": {"why": "相对 tools/ 解析"}},
                    ensure_ascii=False, indent=2) + "\n")
        rc_b, out_b = run(root_b)
        # ⚠️ 判据别用裸 "解析失败"（汇总行常驻「解析失败 N」⇒ 恒真）——认「标记 + 计数」两处。
        bom_bad = ("⚠️ 解析失败" in out_b) or ("解析失败 0" not in out_b)
        print("[⑧a BOM 表] rc=%d ｜解析失败=%s（期望 0）" % (rc_b, "有" if bom_bad else "无"))
        if bom_bad:
            bad.append("⑧a 带 BOM 的表被误报成解析失败（读表须用 utf-8-sig）")
        io.open(os.path.join(root_b, "tools", "demo_allowlist.json"), "w",
                encoding="utf-8").write("{oops 不是 JSON\n")
        rc_c, out_c = run(root_b)
        rc_cd, out_cd = run_detail(root_b)
        print("[⑧b 坏表] rc=%d（期望 1）｜汇总报解析失败=%s ｜明细报解析失败=%s ｜无 traceback=%s"
              % (rc_c, "解析失败 1" in out_c, "解析失败" in out_cd, "Traceback" not in out_cd))
        if "Traceback" in out_cd:
            bad.append("⑧b 坏表把检查器打成了 traceback（须降级成一行读数）")
        if "解析失败 1" not in out_c:
            bad.append("⑧b 汇总行未计入解析失败（--quiet 档必须能看见）")
        if "解析失败" not in out_cd:
            bad.append("⑧b 明细档未报解析失败")
        if rc_c != 1:
            bad.append("⑧b 有坏表应 rc=1")

        # ── ⑦ 未登记 ⇒ 明细档必须给出「可粘贴的 sidecar 片段」（2026-11-03 · 主人 m01230 第③条）──
        #    要验的是三件事：①两张未登记表都出现在片段里；②日期＝当天（不是写死的旧日期）；
        #    ③ why／owner 留空（⛔ 不许替人写死责任）。
        fresh = os.path.join(base, "fresh")
        os.makedirs(fresh)
        root_f = build(fresh)
        rc_f, out_f = run_detail(root_f)
        today = date.today().isoformat()
        snip_ok = ('"tools/demo_allowlist.json": { "checked": "%s", "why": "", "owner": "" }' % today) in out_f
        snip_ok = snip_ok and ('"tools/demo_exempt.json": { "checked": "%s"' % today) in out_f
        print("[⑦ 片段] 明细 rc=%d（期望 1）｜片段断言=%s｜当天=%s" % (rc_f, "通过" if snip_ok else "失败", today))
        if rc_f != 1:
            bad.append("⑦ 未登记应 rc=1")
        if not snip_ok:
            bad.append("⑦ 未打印可粘贴的 tables 片段（含表名＋当天日期＋空 why/owner）")
        if "未登记 2" in out_f and "demo_allowlist.json" not in out_f:
            bad.append("⑦ 片段里缺表名")
        if '"owner": ""' not in out_f:
            bad.append("⑦ 片段不该替人写死 owner")
        # ⑦b 明细档与 --quiet 档的片段不该互相污染：--quiet 只出提示行，不出整块 JSON
        rc_q, out_q = run(root_f)
        if '-  "' in out_q or '"why": ""' in out_q:
            bad.append("⑦b --quiet 档不该打印整块片段（会污染回归尾部）")
        if "未登记 2" not in out_q:
            bad.append("⑦b --quiet 档仍须报未登记数")
    finally:
        try:
            shutil.rmtree(base, ignore_errors=True)
        except Exception:
            pass

    print("\n" + SEP)
    if bad:
        for b in bad:
            print("⛔ " + b)
        print("❌ 对照未通过（%d 项）" % len(bad))
        return 1
    print("✅ 对照通过：未登记 2/2 ｜ 超期 1/1 ｜ 失效 1/1（tools/ 相对路径不误报）｜ 缺 owner 2/2 ＋ strict 才红 ＋ --stamp-owner 转绿 ｜ 未登记片段 2/2（当天日期＋空 why/owner，⛔ 不污染 --quiet）｜ BOM 表不误报 ＋ 坏表只报读数不 traceback（rc=1）｜ rc 契约 0/1/2 全部成立 ｜ 真仓 10 张全绿")
    return 0


if __name__ == "__main__":
    sys.exit(main())
