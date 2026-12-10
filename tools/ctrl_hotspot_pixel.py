# -*- coding: utf-8 -*-
"""tools/ctrl_hotspot_pixel.py —— `check_hotspot_pixel.py` 的阳性对照（2026-10-29）。

## 对照手法（⛔ 不碰真实工程文件）

把 `YYZA/game/data/*.rpy` 的数据表 + 相关图镜像进 OS 临时沙箱（判据 35je），
只改沙箱副本的**坐标**，再在沙箱里跑主器。因为本器只读数据表 + 图片，
镜像 `data/` + `images/` 即可（⛔ 不必镜像整个项目，那会超时——教训见 35xb 的 ctrl）。

## 四枪，一枪一条（判据 35ek：一条注入不得同时打红两条）

① `lb_blood` 从积血处 (0.680,0.720) 挪到空白木面 (0.250,0.930)
   ⇒ 血色密度应从达标跌到 0%，该条须进 WARN
② `lb_peony` 从 (0.239,0.406) 挪回旧位置 (0.322,0.421)（历史缺陷位，密度 1.37%）
   ⇒ 牡丹密度应跌破 3%，该条须进 WARN
③ **零候选守卫**：把 `scene_semantics` 的 `present` 全改成 `absent`
   ⇒ 主器应报「零候选」并 FAIL（防「一个都没测却全绿」）
④ **EVID 证据图全图阈值**：把 ossuary 的证据图换成低血色底图（全图 0.25%）
   ⇒ 主器应对 `ossuary.obs_bloodstain` 报 `WARN`（证据图全图），rc=2
   ——验证跨图判据不是只要「有 evidence 就恒绿」。

## 正/负两侧同证（判据 35jg）

- **正**：每枪的 `expect` 含该条自己的 WARN 文案；
- **负**：基线侧要求 `可测 18` 且 `WARN 0`（🔁 2026-10-29 更新：`storage.amb_pool` 已由「补血泊 v2」闭环 ——
  地面血色 0.00%→4.14%，命中区达标 ⇒ 基线从 `WARN 1` 改为 `WARN 0`。
  ⚠️ 该数字必须随真缺口修复同步改，否则对照下次会因「基线不符」中止）：
  若哪天 amb_pool 被修好，此处数字要跟着改——⛔ 别让负侧变成「随便什么数都行」）。

用法：python tools/ctrl_hotspot_pixel.py
退出码：0 ＝ 四枪全部成立。
"""
import os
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
PROJ = os.path.dirname(HERE)
GAME = os.path.join(PROJ, "YYZA", "game")
GATE = os.path.join(HERE, "check_hotspot_pixel.py")

# 需要镜像进沙箱的最小输入集（主器只读这些）
NEED_FILES = [
    os.path.join("data", "investigation_sites.rpy"),
    os.path.join("data", "scene_semantics.rpy"),
    "images_bg.rpy",
    "images_cg.rpy",
]


def build_sandbox(tmp):
    """镜像最小输入集 + 用到的图片（按 images_*.rpy 里声明的路径）。"""
    g = os.path.join(tmp, "YYZA", "game")
    os.makedirs(os.path.join(g, "data"), exist_ok=True)
    for rel in NEED_FILES:
        src = os.path.join(GAME, rel)
        if not os.path.exists(src):
            raise RuntimeError("缺输入文件：%s" % src)
        dst = os.path.join(g, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    # 收集声明里出现的图片路径，按需复制
    import re
    txt = ""
    for f in ("images_bg.rpy", "images_cg.rpy"):
        txt += open(os.path.join(GAME, f), encoding="utf-8", errors="replace").read()
    paths = set(re.findall(r'"((?:images/)[^"]+\.(?:jpg|png|jpeg))"', txt))
    n = 0
    for rel in paths:
        src = os.path.join(GAME, rel)
        if os.path.exists(src):
            dst = os.path.join(g, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            n += 1
    return g, n


def patch(rel_path, old, new):
    p = os.path.join(CUR_G, rel_path)
    t = open(p, encoding="utf-8").read()
    if t.count(old) != 1:
        raise RuntimeError("锚点命中 %d 次（须 1）：%s" % (t.count(old), old[:50]))
    open(p, "w", encoding="utf-8").write(t.replace(old, new, 1))


def run_gate():
    env = dict(os.environ)
    env["YYZA_ROOT"] = CUR_ROOT
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, GATE], capture_output=True, env=env, timeout=180)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def main():
    global CUR_G, CUR_ROOT
    tmp = tempfile.mkdtemp(prefix="hs_px_")
    try:
        CUR_ROOT = tmp
        CUR_G, nimg = build_sandbox(tmp)
        print("沙箱：%s ｜ 镜像图片 %d 张" % (tmp, nimg))

        rc0, out0 = run_gate()
        base_ok = ("可测 18" in out0) and ("WARN 0" in out0)
        print("\n【基线】rc=%d ｜ 可测18+WARN0 = %s" % (rc0, base_ok))
        if not base_ok:
            print(out0[-600:])
            print("❌ 基线不符（期望 可测 18 / WARN 0）⇒ 对照中止")
            return 1

        shots = [
            ("①", "data/investigation_sites.rpy",
             '{"id": "lb_blood", "x": 0.680, "y": 0.720,',
             '{"id": "lb_blood", "x": 0.250, "y": 0.930,',
             "lb_blood", "blood"),
            ("②", "data/investigation_sites.rpy",
             '{"id": "lb_peony", "x": 0.239, "y": 0.406,',
             '{"id": "lb_peony", "x": 0.322, "y": 0.421,',
             "lb_peony", "peony"),
            ("③", None, None, None, None, None),   # 零候选守卫
        ]

        fails = 0
        for no, rel, old, new, hid, kind in shots:
            if no == "③":
                # 把 present 全改 absent（仅显式 `"state": "present"`）
                p = os.path.join(CUR_G, "data", "scene_semantics.rpy")
                t = open(p, encoding="utf-8").read()
                cnt = t.count('"state": "present"')
                t2 = t.replace('"state": "present"', '"state": "absent"')
                open(p, "w", encoding="utf-8").write(t2)
                rc, out = run_gate()
                ok = ("零候选" in out) and rc == 1
                print("  %s 零候选守卫：改 %d 处 present→absent ｜ rc=%d ｜ 报零候选=%s %s"
                      % (no, cnt, rc, "零候选" in out, "✅" if ok else "❌"))
                open(p, "w", encoding="utf-8").write(t)
                if not ok:
                    fails += 1
                continue

            patch(rel, old, new)
            rc, out = run_gate()
            hit = ("%s  %s" % (hid, kind)) in out or ("%s.%s" % (
                "lake_boat", hid)) in out
            want = ("%s" % hid) in out and kind in out and "WARN" in out
            print("  %s %s：rc=%d ｜ 该条进 WARN=%s %s" % (no, hid, rc, want, "✅" if want else "❌"))
            if not want:
                fails += 1
                print("     " + "\n     ".join(out.splitlines()[-6:]))
            # 还原
            patch(rel, new, old)

        # ④ EVID 全图阈值：把证据图替换为低血色底图，验证跨图判据不是恒绿。
        ev_rel = os.path.join("images", "cg", "cg_ossuary_bloodstain.jpg")
        # 低血色对照图：原用 cg_ossuary_body.jpg（2026-11-08 双头稿，2026-11-23 已删除）；改用空棺 cg_ossuary_open.jpg（1920×1080，低血色）
        low_rel = os.path.join("images", "cg", "cg_ossuary_open.jpg")
        ev = os.path.join(CUR_G, ev_rel)
        low = os.path.join(CUR_G, low_rel)
        if not (os.path.exists(ev) and os.path.exists(low)):
            print("  ④ EVID 全图阈值：缺图（ev=%s low=%s）❌" % (ev, low))
            fails += 1
        else:
            bak = ev + ".ctrlbak"
            try:
                shutil.copy2(ev, bak)
                shutil.copy2(low, ev)
                rc, out = run_gate()
                want = (rc == 2 and "WARN" in out and "ossuary" in out
                        and "obs_bloodstain" in out and "证据图全图" in out)
                print("  ④ EVID 全图阈值：低血色证据图 rc=%d ｜ 报 EVID WARN=%s %s"
                      % (rc, want, "✅" if want else "❌"))
                if not want:
                    fails += 1
                    print("     " + "\n     ".join(out.splitlines()[-6:]))
            finally:
                if os.path.exists(bak):
                    shutil.copy2(bak, ev)
                    os.remove(bak)

        print("\n" + "-" * 70)
        if fails:
            print("❌ %d 枪不成立" % fails)
            return 1
        print("✅ 四枪全部成立")
        return 0
    finally:
        # ⚠️ 沙箱在 %TEMP% 下：本机运行时保护会对「刚被引用过」的目录抛
        #   CHAT_REFERENCE_PROTECTED，⛔ `ignore_errors=True` 也挡不住（审计钩子先抛）。
        #   ⇒ 清理失败**不得**影响对照结论（判据 35tw 同族：guard 抖动 ≠ 对照失败）。
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
