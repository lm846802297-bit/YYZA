# -*- coding: utf-8 -*-
"""check_ctrl_mirror_census.py 的阳性对照（判据 35vm：先证明器能报，再相信它的「零」）。

用例（全部内存级，⛔ 不动仓库文件）：
  A 基线：真实仓库 ⇒ 应报出 `ctrl_kanban_index.py` 已镜像、**不**把它算候选（它是 35vl 的修复样本）
  B 注入：把 kanban 对照源码里那行 `"tools/kanban_order_baseline.json",` 去掉 ⇒ 该对照必须变成候选
  C 射程：把登记表路径指向不存在的文件 ⇒ 必须 rc=2（射程自检失败，不许静默通过）
"""
import importlib.util
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(HERE, "check_ctrl_mirror_census.py")

# 🔴 判据 35vl（自己先照做）：被测门禁读 `tools/checkers.json`（登记表＝它的唯一输入），
#   本对照虽然用 import + monkeypatch（不建沙箱目录），也必须显式声明镜像了这份基线，
#   否则普查器会把自己报成「缺镜像」候选（自指噪音）。
MIRROR = ["tools/checkers.json"]

spec = importlib.util.spec_from_file_location("census", TOOL)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PASS, FAIL = [], []


def ck(ok, name, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  ✅ " if ok else "  ❌ ") + name + ((" ｜ " + str(detail)) if detail else ""))


print("【A】真实仓库：kanban 对照已镜像基线 ⇒ 不该出现在候选里")
rc, rows = mod.census()
gates = {r["ctrl"] for r in rows}
ck("ctrl_kanban_index.py" not in gates, "A1 kanban 对照不在候选里", sorted(gates)[:3])
ck(rc in (0, 1), "A2 退出码合法（0/1）", rc)

print("【B】注入：抽掉对照里那行基线镜像 ⇒ 必须变候选")
_orig_read = mod.read
KANBAN = "tools/kanban_order_baseline.json"


def fake_read(p):
    src = _orig_read(p)
    if os.path.basename(p) == "ctrl_kanban_index.py":
        line = '            "tools/kanban_order_baseline.json",'
        assert line.strip() in src, "锚点行找不到（对照件被改过？）"
        src = src.replace(line, "", 1)
    return src


mod.read = fake_read
rc2, rows2 = mod.census()
hits = [r for r in rows2 if r["ctrl"] == "ctrl_kanban_index.py"]
ck(bool(hits), "B1 抽掉镜像后 kanban 对照被点名", [r["missing"] for r in hits])
ck(any(KANBAN in r["missing"] for r in hits), "B2 点名指出 kanban_order_baseline.json",
   [p for h in hits for p in h["missing"]])
mod.read = _orig_read

print("\n【D】`mirror_review`（已裁定无害）：生效时不该再算待查，且必须能被推翻")
_orig_waivers = mod.waivers
_wv = _orig_waivers()
rc5, rows5 = mod.census()
ck(not rows5 and rc5 == 0, "D1 真实仓库 18 对全部已裁定 ⇒ 待查 0 对、rc=0", (len(_wv), rc5))
ck(len(_wv) >= 18, "D2 登记表里有 ≥18 条 mirror_review", len(_wv))

# D3：撤掉一条结论（模拟「有人新加了一份基线却没复核」）⇒ 必须立刻退回待查
_drop = sorted(_wv)[0]
_wv2 = {k: v for k, v in _wv.items() if k != _drop}
mod.waivers = lambda: _wv2
rc6, rows6 = mod.census()
ck(rc6 == 1 and any(r["gate"] == _drop for r in rows6), "D3 撤掉一条豁免 ⇒ 该门禁退回待查", _drop)

# D4：篡改基线集合（少列一份）⇒ 集合不等 ⇒ 也必须退回待查（不是橡皮图章）
_wv3 = dict(_wv)
_k = sorted(_wv3)[0]
_bad = dict(_wv3[_k])
_bad["baselines"] = (_bad.get("baselines") or [])[:-1]
_wv3[_k] = _bad
mod.waivers = lambda: _wv3
rc7, rows7 = mod.census()
ck(rc7 == 1 and any(r["gate"] == _k for r in rows7), "D4 基线集合不符 ⇒ 退回待查", _k)
mod.waivers = _orig_waivers

print("\n【C】射程自检：登记表不存在 ⇒ rc=2")
_orig_reg = mod.REGISTRY
mod.REGISTRY = os.path.join(HERE, "__no_such_registry__.json")
rc3, _ = mod.census()
ck(rc3 == 2, "C1 登记表缺失 ⇒ rc=2", rc3)


class _Shim:
    pass


# 配对过少也要判 2
mod.REGISTRY = _orig_reg
_orig_pairs = mod.pairs
mod.pairs = lambda: [(os.path.join(HERE, "check_kanban_index.py"), os.path.join(HERE, "ctrl_kanban_index.py"))]
rc4, _ = mod.census()
ck(rc4 == 2, "C2 配对过少（< MIN_PAIRS）⇒ rc=2", rc4)
mod.pairs = _orig_pairs

print("\n" + "=" * 70)
print("阳性对照总结：PASS %d ｜ FAIL %d" % (len(PASS), len(FAIL)))
print("结论：%s" % ("✅ 全部成立" if not FAIL else "❌ 有失败项：" + ", ".join(FAIL)))
sys.exit(0 if not FAIL else 1)
