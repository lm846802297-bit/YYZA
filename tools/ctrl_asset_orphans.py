# -*- coding: utf-8 -*-
"""tools/ctrl_asset_orphans.py —— `check_asset_orphans.py` 的阳性对照（2026-10-30）。

## 为什么补这一份

`check_gate_controls.py` 判据 ②/③ 要求「每个门禁都有对照件」（缺则 FAIL：
`未覆盖且未入白名单`）。`check_asset_orphans.py` 2026-10-29 新建时漏了对照，
本轮补上——⛔ 不是为了消红灯，是因为**没有对照的判据等于没验证**（判据 35ek 同族）。

## 对照手法（⛔ 不碰真实工程文件）

`check_asset_orphans.py` 支持 `YYZA_ROOT` 环境变量指定根目录 ⇒ 在 OS 临时
沙箱里造一个**最小假工程**（`YYZA/game/images/{cg,bg,spr}` + 少量 `.rpy`），
只动沙箱副本（判据 35je）。主器只扫 `images/{cg,bg,spr}` 下 `cg_/bg_/spr_` 前缀
的图 + 全库 `.rpy` 文本，故沙箱只需这两样。

## 四枪，一枪一条（判据 35ek：一条注入不得同时打红两条）

① **零样本守卫**（判据 35ga④）：`images/` 下**一张图都不放**
   ⇒ 主器应报「已认领 0 ｜ 孤儿 0」却仍 rc=0？——**不**。本器无「零候选」
   守卫能力（它是清单器，0 张图时 rc=0 是合理的），故此枪改为：
   **图在场且已被声明** ⇒ 必须 0 孤儿、rc=0（**阴性对照**，证明不误报）。
② **真孤儿**：放一张 `cg_ctrl_orphan.png`，`.rpy` 里**不声明**
   ⇒ 必须报 1 个孤儿、rc=1（**阳性对照**，证明真能抓到）。
③ **path 声明认领**：给图补 `image cg_ctrl_orphan = "images/cg/cg_ctrl_orphan.png"`
   ⇒ 孤儿应消失、rc=0（证明 ①类认领形态有效）。
④ **元组表认领**：换一张 `spr_ctrl_tuple.png`，用 `("spr_ctrl_tuple","spr",(1,1))`
   元组表形态声明 ⇒ 孤儿应消失、rc=0（证明 ②-b 类认领形态有效；
   ⚠️ 这是 2026-10-29 实测误报 441 个的根因形态，⛔ 必须单独守）。

## 正/负两侧同证（判据 35jg）

- **负**：①②③④ 里 ①③④ 都是「必须 0 孤儿」，任何一条报孤儿都算对照失败；
- **正**：② 必须报出 `cg_ctrl_orphan` 且 rc=1，否则说明判据失效（假绿）。

用法：python tools/ctrl_asset_orphans.py
退出码：0 ＝ 四枪全部成立；1 ＝ 有枪不成立。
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
GATE = os.path.join(HERE, "check_asset_orphans.py")

# 1x1 透明 PNG（最小合法图，⛔ 不必真图——本器只看文件名与声明，不解码像素）
PNG_1PX = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def build_sandbox(tmp):
    """造最小假工程：images/{cg,bg,spr} + 一个声明文件。"""
    g = os.path.join(tmp, "YYZA", "game")
    for sub in ("cg", "bg", "spr"):
        os.makedirs(os.path.join(g, "images", sub), exist_ok=True)
    os.makedirs(os.path.join(g, "data"), exist_ok=True)
    # 基线图：一张已用 path 声明认领的 cg
    with open(os.path.join(g, "images", "cg", "cg_ctrl_base.png"), "wb") as f:
        f.write(PNG_1PX)
    with open(os.path.join(g, "images_bg.rpy"), "w", encoding="utf-8", newline="\n") as f:
        f.write('image cg_ctrl_base = "images/cg/cg_ctrl_base.png"\n')
    return g


def run_gate(root):
    env = dict(os.environ)
    env["YYZA_ROOT"] = root
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, GATE], capture_output=True, env=env, timeout=120)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def orphan_count(out):
    m = re.search(r"孤儿\s*(\d+)", out)
    return int(m.group(1)) if m else -1


def shot(no, label, want_rc, want_orphan, root):
    rc, out = run_gate(root)
    n = orphan_count(out)
    ok = (rc == want_rc) and (n == want_orphan)
    print("  %s %-22s rc=%d（期望 %d）｜ 孤儿=%d（期望 %d）%s"
          % (no, label, rc, want_rc, n, want_orphan, "✅" if ok else "❌"))
    if not ok:
        print("     " + "\n     ".join(out.splitlines()[-8:]))
    return ok


def main():
    tmp = tempfile.mkdtemp(prefix="as_orph_")
    try:
        g = build_sandbox(tmp)
        print("沙箱：%s" % tmp)

        fails = 0

        # ① 阴性对照：只有已声明的图 ⇒ 0 孤儿
        if not shot("①", "已声明图（阴性）", 0, 0, tmp):
            fails += 1

        # ② 阳性对照：加一张未声明的图 ⇒ 1 孤儿、rc=1
        orphan_png = os.path.join(g, "images", "cg", "cg_ctrl_orphan.png")
        with open(orphan_png, "wb") as f:
            f.write(PNG_1PX)
        if not shot("②", "未声明图（阳性）", 1, 1, tmp):
            fails += 1
        rc2, out2 = run_gate(tmp)
        if "cg_ctrl_orphan" not in out2:
            print("     ❌ 孤儿清单里没点名 cg_ctrl_orphan（判据点不出是谁＝不可用）")
            fails += 1

        # ③ path 声明认领 ⇒ 孤儿消失
        decl = os.path.join(g, "images_bg.rpy")
        t0 = open(decl, encoding="utf-8").read()
        with open(decl, "a", encoding="utf-8", newline="\n") as f:
            f.write('image cg_ctrl_orphan = "images/cg/cg_ctrl_orphan.png"\n')
        if not shot("③", "path 声明认领", 0, 0, tmp):
            fails += 1
        with open(decl, "w", encoding="utf-8", newline="\n") as f:
            f.write(t0)   # 还原声明
        # ⚠️ 还原声明后该图又成孤儿 ⇒ ⛔ 必须把图也移走，否则 ④ 会数到 2 个孤儿，
        #   把「④ 自己那一枪」和「③ 的残留」混在一起（判据 35ek：一枪只打一条）。
        os.remove(orphan_png)

        # ④ 元组表认领 ⇒ 孤儿消失
        with open(os.path.join(g, "images", "spr", "spr_ctrl_tuple.png"), "wb") as f:
            f.write(PNG_1PX)
        rc, out = run_gate(tmp)
        n = orphan_count(out)
        ok4a = (rc == 1) and (n == 1) and ("spr_ctrl_tuple" in out)
        print("  %s %-22s rc=%d｜孤儿=%d｜点名=%s %s"
              % ("④a", "元组图未声明（阳性）", rc, n, "spr_ctrl_tuple" in out,
                 "✅" if ok4a else "❌"))
        if not ok4a:
            fails += 1
        with open(decl, "a", encoding="utf-8", newline="\n") as f:
            f.write('("spr_ctrl_tuple", "spr", (1, 1)),\n')
        if not shot("④b", "元组表认领", 0, 0, tmp):
            fails += 1

        print("\n" + "-" * 70)
        if fails:
            print("❌ %d 项不成立" % fails)
            return 1
        print("✅ 四枪全部成立（含 1 正 2 负，且两种认领形态各守一条）")
        return 0
    finally:
        # ⚠️ %TEMP% 下的目录可能被运行时保护拦截（CHAT_REFERENCE_PROTECTED），
        #   清理失败**不得**影响对照结论（判据 35tw 同族）。
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
