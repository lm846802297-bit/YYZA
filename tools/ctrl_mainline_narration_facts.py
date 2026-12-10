# -*- coding: utf-8 -*-
"""阳性对照：`tools/check_mainline_narration_facts.py`（判据 35fc 的第 88 条筛查器）。

为什么必须有它：判据 35ek（聚合计数漏 `if o` ＝恒绿）＋35ev（改判据须两侧阳性对照）
⇒ 任何新增/改动的扫描器都必须当场证明「红得起来、绿得下去」。

⚠️ 基线 **rc=0**（2026-10-12 m05476 起）：原先 `pending` 段留的 1 条
   `d2_encounter.rpy` 加奈绘内嵌台词（原作零命中）已按主人 m05476 裁定「偏离原作 ⇒ 下屏」，
   允许清单回归全绿。因此：
   · 基线断言＝「rc=0 且无未登记候选、无陈旧条目」；
   · 若日后又出现未登记候选或陈旧条目，本对照的基线断言会变红 ⇒ 届时同步更新（有意的失败，不是静默）。

六组注入（每组都必须命中，否则本对照 rc=1）：
  INJ1 A 类：主线旁白内嵌引语（「…」＋说话动词）         ⇒ 必成候选（rc=1）
  INJ2 B 类：主线独白物证级新事实（水泥墙/划痕…）         ⇒ 必成候选（rc=1）
  INJ3 A 类 ＋ 允许清单**登记该文案**（含 pending 一并登记）⇒ 必绿（rc=0，登记可豁免）
  INJ4 A 类 ＋ 允许清单**文案失配**的合成条目             ⇒ 必红（报「陈旧」）
  INJ5 A 类塞进**分支文件**（`*_branch_*`）               ⇒ 必不进候选（EXCL 生效·负对照）
  INJ6 允许清单写成坏 JSON                                ⇒ 必 rc=2（扫描面/解析守卫）

全部注入都在 `try/finally` 内复原，并对 3 个被改文件做 md5 复验（⛔ 不留脏改动）。
"""
import hashlib
import io
import json
import os
import subprocess
import sys
from safe_rmtree import remove_safe, rmdir_safe  # 判据 35tw：os.remove/rmdir 同样触发 audit hook
# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(ROOT, "tools", "check_mainline_narration_facts.py")
TARGET = os.path.join(ROOT, "YYZA", "game", "script", "d4_sizuma.rpy")
BRANCH = os.path.join(ROOT, "YYZA", "game", "script", "d4_branch_snow.rpy")
ALLOW = os.path.join(ROOT, "tools", "mainline_narration_allowlist.json")
# ⭐ 2026-10-14 批 1：门禁的 `EXCL` 新加 `nohu`（《鸦》DLC 文件族）⇒ 本对照同步加
#   **正课／反课**（判据 35ev）。⛔ NOHU 是临时新建文件，用后删除。
NOHU = os.path.join(ROOT, "YYZA", "game", "script", "nohu_ctrl_probe.rpy")
ANCHOR = '    kisarazu "是啊。我总觉得存在某个巨大的盲点。"\n'
FAKE_A = "「这不可能。」他说。"
FAKE_B = "走廊尽头的水泥墙上有几道痕。"
REL_T = "YYZA/game/script/d4_sizuma.rpy"
REL_B = "YYZA/game/script/d4_branch_snow.rpy"


def md5(p):
    return hashlib.md5(io.open(p, "rb").read()).hexdigest()


def read(p):
    return io.open(p, encoding="utf-8", newline="").read()


def write(p, s):
    with io.open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s)
SIDE = ".bak_ctrl35uv"          # 磁盘旁路快照后缀（判据 35uv：finally 活不过 kill）
SIDE_ABSENT = "#<absent>"


def side_of(p):
    return p + SIDE


def snapshot(p):
    """写前把原内容落到磁盘旁路快照；文件不存在则写缺位标记（复原时删目标）。"""
    body = read(p) if os.path.exists(p) else SIDE_ABSENT
    with io.open(side_of(p), "w", encoding="utf-8", newline="") as f:
        f.write(body)


def drop_side(*paths):
    """复原完成后删快照（⛔ 留快照＝下次启动会误判成「被 kill」）。"""
    for p in paths:
        try:
            if os.path.exists(side_of(p)):
                os.remove(side_of(p))
        except OSError:
            pass


def heal_leftover(paths):
    """启动自愈：上次被 kill 会留下快照 ⇒ 先按快照把真实文件恢复原样。"""
    healed = []
    for p in paths:
        s = side_of(p)
        if not os.path.exists(s):
            continue
        body = io.open(s, encoding="utf-8", newline="").read()
        if body == SIDE_ABSENT:
            if os.path.exists(p):
                remove_safe(p)
        else:
            with io.open(p, "w", encoding="utf-8", newline="") as f:
                f.write(body)
        remove_safe(s)
        healed.append(os.path.basename(p))
    if healed:
        print("⚠ 上次运行未收尾（进程被 kill？）⇒ 已从磁盘旁路快照自愈：%s"
              % "／".join(healed))




def run():
    r = subprocess.run([sys.executable, CHECKER], capture_output=True)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def inject_after_first_label(s):
    """把一行旁白插到第一个 `label ` 行的下一行（供分支文件负对照用）。"""
    lines = s.split("\n")
    for i, l in enumerate(lines):
        if l.startswith("label "):
            lines.insert(i + 1, '    "%s"' % FAKE_A)
            return "\n".join(lines)
    raise AssertionError("分支文件里找不到 label 行")


def main():
    SIDED = (TARGET, BRANCH, ALLOW, NOHU)   # 本对照会写这 4 个（NOHU 常不存在）
    heal_leftover(SIDED)
    src0, br0, allow0 = read(TARGET), read(BRANCH), read(ALLOW)
    m0 = (md5(TARGET), md5(BRANCH), md5(ALLOW))
    for _p in SIDED:                # 第一笔写盘**之前**把原文落盘（kill 也救得回来）
        snapshot(_p)
    assert src0.count(ANCHOR) == 1, "锚点必须唯一命中（锚点若随裁定消失 ⇒ 本对照会静默失效）"
    assert 'label ' in br0, "分支负对照需要 label 行"
    inj_line = src0[: src0.index(ANCHOR)].count("\n") + 2   # 注入行＝锚点行的下一行
    INJ = ANCHOR + '    "%s"\n' % FAKE_A
    INJ_B = ANCHOR + '    "%s"\n' % FAKE_B

    d0 = json.loads(allow0)
    base_entries = list(d0.get("entries", []))
    pend = [e for e in d0.get("pending", [])]

    def manifest(entries):
        d = dict(d0)
        d["entries"] = entries
        return json.dumps(d, ensure_ascii=False, indent=2) + "\n"

    def ent(text):
        return {"file": REL_T, "text": text, "category": "（对照注入）", "status": "ok",
                "reason": "（对照注入，用后复原）", "basis": "tools/ctrl_mainline_narration_facts.py"}

    results = []
    try:
        base_rc, base_out = run()
        results.append(("基线 rc=0 且无未登记候选／无陈旧（m05476 下屏后清单全绿）",
                        base_rc == 0 and "无未登记候选" in base_out
                        and "⚠️ 陈旧" not in base_out))

        # INJ1 A 类
        write(TARGET, src0.replace(ANCHOR, INJ, 1))
        rc, out = run()
        results.append(("INJ1 A 类旁白内嵌引语 ⇒ 必红", rc == 1 and FAKE_A in out
                        and ("%s:%d" % (REL_T, inj_line)) in out))

        # INJ2 B 类
        write(TARGET, src0.replace(ANCHOR, INJ_B, 1))
        rc, out = run()
        results.append(("INJ2 B 类物证级独白 ⇒ 必红", rc == 1 and FAKE_B in out))

        # INJ3 A 类 ＋ 登记该文案（pending 一并登记 ⇒ 全绿）
        write(TARGET, src0.replace(ANCHOR, INJ, 1))
        write(ALLOW, manifest(base_entries + pend + [ent(FAKE_A)]))
        rc, out = run()
        results.append(("INJ3 登记该文案（含 pending 转登记）⇒ 必绿 rc=0",
                        rc == 0 and "无未登记候选" in out))

        # INJ4 文案失配 ⇒ 报陈旧
        write(ALLOW, manifest(base_entries + pend + [ent("（对照注入：故意改错的文案）")]))
        rc, out = run()
        results.append(("INJ4 合成条目文案失配 ⇒ 必红（报陈旧·rc=1）",
                        rc == 1 and "陈旧允许清单" in out))

        # INJ5 分支文件 ⇒ 不进候选（EXCL 负对照）
        write(TARGET, src0)
        write(ALLOW, allow0)
        write(BRANCH, inject_after_first_label(br0))
        rc, out = run()
        results.append(("INJ5 同一句塞进分支文件 ⇒ 必不进候选（EXCL 生效）",
                        ("%s:" % REL_B) not in out and rc == base_rc))

        # INJ6 坏 JSON
        write(BRANCH, br0)
        write(ALLOW, "{ this is not json")
        rc, out = run()
        results.append(("INJ6 允许清单坏 JSON ⇒ 必 rc=2", rc == 2 and "不可解析" in out))

        # ---- 2026-10-14 批 1：EXCL 加 `nohu` 的正课／反课（判据 35ev）----
        write(ALLOW, allow0)
        # INJ7（正课）：同一句放进 `nohu_*` 文件 ⇒ 必**不进候选**
        write(NOHU, '# ctrl 临时注入（用后删除）\nlabel nohu_ctrl_probe:\n    "%s"\n    return\n' % FAKE_B)
        rc, out = run()
        results.append(("INJ7 同一句放进 nohu_* 文件 ⇒ 必不进候选（EXCL 新增 nohu 生效）",
                        rc == base_rc and FAKE_B not in out and "nohu_ctrl_probe" not in out))
        # INJ7 反课（⛔ 防「整个文件族被漏扫」的假绿）：放进主线文件 ⇒ 必须**红**
        remove_safe(NOHU)
        write(TARGET, src0.replace(ANCHOR, ANCHOR + '    "%s"\n' % FAKE_B, 1))
        rc, out = run()
        results.append(("INJ7 反课：同一句放进主线文件 ⇒ 必成候选（上面的绿不是「扫不到」）",
                        rc == 1 and FAKE_B in out))
    finally:
        write(TARGET, src0)
        write(BRANCH, br0)
        write(ALLOW, allow0)
        if os.path.exists(NOHU):
            remove_safe(NOHU)
        drop_side(TARGET, BRANCH, ALLOW, NOHU)

    m1 = (md5(TARGET), md5(BRANCH), md5(ALLOW))
    for name, ok in results:
        print("   %s %s" % ("✅" if ok else "❌", name))
    hit = sum(1 for _, ok in results if ok)
    print("注入命中：%d/%d" % (hit, len(results)))
    same = m0 == m1
    print("   %s 复原：%s md5 一致" % ("✅" if same else "❌", "3 个文件"))
    rc2, out2 = run()
    print("   %s 复原后基线：rc=%d（未登记 %s）"
          % ("✅" if rc2 == 0 else "❌", rc2,
             "0 条（m05476 后清单全绿）" if "无未登记候选" in out2 else "非 0"))
    ok_all = hit == len(results) and same and rc2 == 0
    print("结论：%s" % ("✅ 阳性对照通过（红得起来、绿得下去、复原无脏改动）"
                        if ok_all else "❌ 阳性对照失败"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
