#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ctrl_persistent_only_add.py —— `check_persistent_only_add.py` 的阳性对照（2026-11-14）

判据（AGENTS 35u / 35dh④ / game-bug-hunt §四）：**新检查器必须自带阳性对照**——
「跑出 0 违规」只证明它没崩，不证明它会报警。

本对照**不碰真仓**：用 `YYZA_CHECK_ROOT` 把检查器指到 `tempfile.mkdtemp()` 造的合成夹具，
逐条断言「该报的报、不该报的不报、扫描面读成 0 就 rc=2」。三例（skill §四·落地四条）：

  例1 干净夹具 rc=0  —— 四类只增写入全部已注册 ⇒ PASS（这是**基线枪**，非「假设基线干净」）
  例2 注入未注册容器 rc=1 —— 加一个 `.add(` 未注册字段 ⇒ 违规且**输出点名该字段**
  例3 空注册面 rc=2 —— variables.rpy 里 register_persistent 抽到 0 个 ⇒ 不可信

⭐ 关键的「四类形态齐备」断言（本轮 bug 的根因，判据 36cd 家族）：
  合成夹具里**四类形态各造一个已注册字段**（counter += / .add / .append / [key]=True），
  例1 要求这四个**全部判绿** ⇒ 防「只扫 set/list、漏 dict」的回归（批2 漏 unlocked_cg 的根因）。
  另设例2b：注入未注册 **dict `[key]=True`** 字段（正是批2 漏掉的形态）⇒ 必须报 MISSING_REG。

跑法：`python tools/ctrl_persistent_only_add.py`（零依赖，秒级，自造夹具）
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_persistent_only_add.py")
PY = sys.executable

# 基线枪：断言「干净夹具确实 rc==0」—— 自建沙箱型的基线侧验证（元门禁 ⑨ 要求）
BASE_EXPECT = 0

_VARRP = "data/variables.rpy"

# 四类形态各一个已注册字段（例1 要求全绿）
_CLEAN_WRITE_FILES = {
    "scripts/a.rpy": (
        'default persistent = persistent\n'
        '$ persistent.cnt_ach += 1\n'              # W1 counter，已注册
        '$ persistent.seen_set.add("x")\n'         # W2 set，已注册
        '$ persistent.seen_list.append("y")\n'     # W3 list，已注册
        '$ persistent.cg_seen["cg_a"] = True\n'    # W4 dict，已注册
    ),
}
_CLEAN_VAR = (
    "init python:\n"
    "    for _fld in (\n"
    '        "cnt_ach",\n'
    '        "seen_set",\n'
    '        "seen_list",\n'
    '        "cg_seen",\n'
    "    ):\n"
    "        renpy.register_persistent(_fld, _merge)\n"
)


def _mk(root, var, files):
    os.makedirs(os.path.join(root, "data"), exist_ok=True)
    os.makedirs(os.path.join(root, "scripts"), exist_ok=True)
    with open(os.path.join(root, _VARRP.replace("/", os.sep)), "w", encoding="utf-8") as f:
        f.write(var)
    for rel, body in files.items():
        p = os.path.join(root, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(body)


def _run(root):
    env = dict(os.environ)
    env["YYZA_CHECK_ROOT"] = root
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([PY, CHECKER], capture_output=True, text=True, env=env, timeout=60)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_persist_oa_")
    results = []

    def chk(label, ok, detail=""):
        results.append((label, ok, detail))
        print("  [%s] %s%s" % ("PASS" if ok else "FAIL", label,
                               ("  " + detail) if detail else ""))

    try:
        # ── 例1：干净夹具（四类形态齐备且全注册）⇒ rc=0 —— 基线枪 ──
        root1 = os.path.join(tmp, "clean")
        _mk(root1, _CLEAN_VAR, _CLEAN_WRITE_FILES)
        rc1, out1 = _run(root1)
        chk("例1 干净夹具(四类形态全注册) rc==0", rc1 == 0,
            "实际 rc=%d" % rc1)
        chk("例1b 基线侧验证 rc==BASE_EXPECT(%d)" % BASE_EXPECT, rc1 == BASE_EXPECT,
            "自建沙箱基线枪：干净夹具须真跑出 0，非假设")

        # ── 例2：注入未注册 set（.add）字段 ⇒ rc=1 且点名 ──
        root2 = os.path.join(tmp, "inj_set")
        _mk(root2, _CLEAN_VAR,
            dict(_CLEAN_WRITE_FILES, **{"scripts/b.rpy": '$ persistent.ghost_set.add("z")\n'}))
        rc2, out2 = _run(root2)
        chk("例2 注入未注册 .add ⇒ rc==1", rc2 == 1, "实际 rc=%d" % rc2)
        chk("例2b 输出点名 ghost_set（不空泛报警）",
            "ghost_set" in out2, "ghost_set in out=%s" % ("ghost_set" in out2))
        chk("例2c 标注 MISSING_REG（容器丢记录级）",
            "MISSING_REG" in out2, "MISSING_REG in out=%s" % ("MISSING_REG" in out2))

        # ── 例2d：注入未注册 dict [key]=True（批2 漏掉的形态）⇒ rc=1 ──
        root2d = os.path.join(tmp, "inj_dict")
        _mk(root2d, _CLEAN_VAR,
            dict(_CLEAN_WRITE_FILES, **{"scripts/c.rpy": '$ persistent.ghost_dict["cg_x"] = True\n'}))
        rc2d, out2d = _run(root2d)
        chk("例2d 注入未注册 dict[key]=True ⇒ rc==1", rc2d == 1, "实际 rc=%d" % rc2d)
        chk("例2e 点名 ghost_dict（dict 形态不再逃过）",
            "ghost_dict" in out2d, "ghost_dict in out=%s" % ("ghost_dict" in out2d))

        # ── 例2f：计数器未注册 ⇒ 仍报（MISSING_COUNTER，rc=1）──
        root2f = os.path.join(tmp, "inj_cnt")
        _mk(root2f, _CLEAN_VAR,
            dict(_CLEAN_WRITE_FILES, **{"scripts/d.rpy": '$ persistent.ghost_cnt += 1\n'}))
        rc2f, out2f = _run(root2f)
        chk("例2f 注入未注册 counter ⇒ rc==1", rc2f == 1, "实际 rc=%d" % rc2f)
        chk("例2g 标注 MISSING_COUNTER",
            "MISSING_COUNTER" in out2f, "MISSING_COUNTER in out=%s" % ("MISSING_COUNTER" in out2f))

        # ── 例3：空注册面（variables.rpy 抽到 0 个注册）⇒ rc=2 不可信 ──
        root3 = os.path.join(tmp, "empty_reg")
        _mk(root3, "init python:\n    pass\n", _CLEAN_WRITE_FILES)
        rc3, out3 = _run(root3)
        chk("例3 空注册面 ⇒ rc==2（恒绿不可信）", rc3 == 2, "实际 rc=%d" % rc3)

        # ── 例3b：注释里的 register_persistent 不算注册（判据 35mi 同源）──
        root3b = os.path.join(tmp, "comment_reg")
        _mk(root3b,
            '# renpy.register_persistent("seen_set", f)\n'   # 注释形态，⛔ 不算注册
            "init python:\n    pass\n",
            _CLEAN_WRITE_FILES)
        rc3b, out3b = _run(root3b)
        chk("例3b 注释注册不被当成已注册 ⇒ rc==1", rc3b == 1, "实际 rc=%d" % rc3b)

    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass

    fails = [r for r in results if not r[1]]
    print()
    if fails:
        print("❌ CTRL: FAIL — %d/%d 项未过" % (len(fails), len(results)))
        for label, _, detail in fails:
            print("   · %s  %s" % (label, detail))
        return 1
    print("✅ CTRL: PASS — %d/%d 项（例1 基线枪 rc==0；注入容器/dict/counter 均点名；空面 rc==2）" % (
        len(results), len(results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())