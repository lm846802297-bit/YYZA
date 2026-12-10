# -*- coding: utf-8 -*-
"""check_watermark_game.py — 新增上屏图「真水印模板匹配」筛查器（screen）。

背景（2026-10-20 判据 35oh）：启发式水印判据会把白裙／雪地误判成水印，
因此任何水印结论必须先过【真水印模板匹配】＋【阳性对照硬门禁】。
本器把该要求做成回归里的筛查器：游戏内新增/变更的上屏图自动过一遍。

校准（⛔ 阈值来自实测，别拍脑袋改）：
  · 模板＝鸦 DLC 带水印原图右下角水印，短边缩到 512 后 TM_CCOEFF_NORMED 全图检索。
  · 池 cg：模板 cg_nohu_attic_doll.jpg；阳性对照 3 张 CG 带水印实测 0.94–0.95；
    干净游戏 CG 实测 ≈0.42 ⇒ POS_MIN=0.85，HIT≥0.90，待核 0.70–0.90。
  · 池 bg：模板 bg_nohu_attic.jpg；阳性对照 3 张 BG 带水印实测 0.63–0.68；
    干净游戏 BG 502 张实测 max=0.531、中位 0.456、0 张 ≥0.60
    ⇒ POS_MIN=0.58，HIT≥0.58，待核 0.55–0.58。
  · 池 spr：⛔ 未纳入 —— spr 是 RGBA（白裙/紫裙），与中灰合成后模板匹配无法与
    水印分开（干净 spr_mitsue_01=0.42、BG 水印模板 0.46；2026-10-20 已目检+匹配
    证伪 spr 9 张假阳性）。若需覆盖 spr 请另立检测器。

增量设计（保住回归时长，TIMEOUT=300s）：状态文件 `outputs/wm_game_state.json`
记每池每张图的 size+mtime_ns。首跑只建基线（⛔ 不评分 —— 游戏内图已于 2026-10-20
用同法证明全干净）；之后每次只评「新增/变更」的图，评完回写状态。

退出码（登记表语义）：0＝通过；1＝有候选（HIT／待核，需人工复核）；2＝方法失效
或源库缺失（⛔ 不算失败，提示人工复核）。

判据锚：MEMORY.md 35oh「水印／视觉判据必须先过阳性对照」；skill `watermark-remover`。
"""
import json
import os
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

WR, HR = 0.0781, 0.0462          # 水印宽/高 = 短边比例（wm_remove_art 同源）
TGT = 512
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 仓库根
SRC = os.path.join("美术", "鸦dlc美术", "带水印原图")

# 每池配置：模板、阳性对照、门禁与阈值（实测校准，见模块 docstring）
POOLS = {
    "cg": {
        "game_dir": "YYZA/game/images/cg",
        "tpl": os.path.join(SRC, "CG第一批8张", "cg_nohu_attic_doll.jpg"),
        "pos": ["cg_nohu_body.jpg", "cg_nohu_faceless.jpg", "cg_nohu_toi_entry.jpg"],
        "pos_sub": "CG第一批8张",
        "pos_min": 0.85, "thr_hit": 0.90, "thr_mid": 0.70,
    },
    "bg": {
        "game_dir": "YYZA/game/images/bg",
        "tpl": os.path.join(SRC, "bg_A组13张", "bg_nohu_attic.jpg"),
        "pos": ["bg_nohu_heron_pond.jpg", "bg_nohu_old_well.jpg",
                "bg_nohu_ruin.jpg"],
        "pos_sub": "bg_A组13张",
        "pos_min": 0.58, "thr_hit": 0.58, "thr_mid": 0.55,
    },
}
SKIP_DIR = "thumbs"
SKIP_SUB = ("_check_",)
SKIP_SUFFIX = ("_corner.png",)
STATE = os.path.join("outputs", "wm_game_state.json")


def wm_python():
    """本机主解释器无 cv2 ⇒ 用 WorkBuddy 辅助 env（判据 35hx）。找不到返回 None。"""
    try:
        import cv2  # noqa: F401
        return None
    except ImportError:
        pass
    base = os.path.expanduser("~/.workbuddy/binaries/python/envs")
    for env in ("wm", "default", "imgproc", "ocr"):
        p = os.path.join(base, env, "Scripts", "python.exe")
        if os.path.exists(p) and subprocess.run([p, "-c", "import cv2"],
                                                capture_output=True,
                                                env=dict(os.environ, PYTHONIOENCODING="utf-8")).returncode == 0:
            return p
    return None


def rd(path):
    """按内容解码（源侧 .jpg 常为 PNG 字节），⛔ 不看扩展名。"""
    import cv2
    import numpy as np
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)


def wm_box(w, h):
    s = min(w, h)
    return (int(w - 0.0269 * s - WR * s), int(h - 0.0306 * s - HR * s),
            int(w - 0.0269 * s), int(h - 0.0306 * s))


def load_gray(img):
    import cv2
    import numpy as np
    if img is None:
        return None
    if img.ndim == 2:
        return img
    if img.shape[2] == 4:
        b = img[:, :, :3].astype(np.float32)
        a = img[:, :, 3:4].astype(np.float32) / 255.0
        img = (b * a + 128 * (1 - a)).astype(np.uint8)
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def score(img, tpl_gray):
    """对单张图做模板匹配，返回得分或 None（尺寸无法匹配）。"""
    import cv2
    import numpy as np
    g = load_gray(img)
    if g is None:
        return None
    s = min(g.shape[:2])
    if s > TGT:
        sc = TGT / s
        g = cv2.resize(g, (max(1, int(g.shape[1] * sc)), max(1, int(g.shape[0] * sc))),
                       interpolation=cv2.INTER_AREA)
        s = min(g.shape[:2])
    ntw = max(8, int(round(WR * s)))
    nth = max(6, int(round(HR * s)))
    if ntw >= g.shape[1] or nth >= g.shape[0]:
        return None
    t = cv2.resize(tpl_gray, (ntw, nth), interpolation=cv2.INTER_AREA)
    if t.shape[0] >= g.shape[0] or t.shape[1] >= g.shape[1]:
        return None
    return float(cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED).max())


def walk_imgs(root):
    out = []
    for dp, _dn, fn in os.walk(root):
        for n in fn:
            if n.lower().endswith(IMG_EXT):
                out.append(os.path.join(dp, n))
    return out


def is_skin(p):
    """是不是真正的上屏图（排除缩略图／QA 小图）。"""
    rel = p.replace("\\", "/")
    if ("/" + SKIP_DIR + "/") in rel or rel.endswith("/" + SKIP_DIR):
        return False
    b = os.path.basename(p)
    if any(b.startswith(x) for x in SKIP_SUB):
        return False
    if b.lower().endswith(SKIP_SUFFIX):
        return False
    return True


def main():
    py = wm_python()
    if py is not None:
        return subprocess.run([py, os.path.abspath(__file__)] + sys.argv[1:],
                              env=dict(os.environ, PYTHONIOENCODING="utf-8")).returncode

    try:
        import cv2  # 判据 35hx；本机无 cv2 时按 ENV 退出
    except ImportError:
        print("[水印门禁] ENV：本机无 cv2（WorkBuddy env 已不存在；⛔ 未装库，须主人批准）")
        return 3
    from wb_io import write_checked  # 写状态走 wb_io（判据 35hz/35ia）

    state = None
    if os.path.exists(os.path.join(ROOT, STATE)):
        try:
            with open(os.path.join(ROOT, STATE), "r", encoding="utf-8") as f:
                state = json.load(f)
        except Exception:
            state = None

    print("[水印门禁] 模板匹配筛查器（判据 35oh：必须先过阳性对照）")
    first = state is None
    hi_all, mid_all, inv_total = [], [], 0
    new_state = {}

    for pool, cfg in POOLS.items():
        tpl_path = os.path.join(ROOT, cfg["tpl"])
        gdir = os.path.join(ROOT, cfg["game_dir"])
        if not (os.path.exists(tpl_path) and os.path.isdir(gdir)):
            print("⛔ 池 %s：模板或游戏目录缺失（%s）—— 本器无法评分。" % (pool, tpl_path))
            return 2
        tpl = rd(tpl_path)
        if tpl is None:
            return 2
        tpl_gray = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)
        x0, y0, x1, y1 = wm_box(tpl_gray.shape[1], tpl_gray.shape[0])  # 只取水印框
        tpl_gray = tpl_gray[y0:y1, x0:x1]

        pos = {}
        for n in cfg["pos"]:
            p = os.path.join(ROOT, SRC, cfg["pos_sub"], n)
            if not os.path.exists(p):
                print("⛔ 池 %s：阳性对照缺失 %s。" % (pool, p))
                return 2
            pos[n] = score(rd(p), tpl_gray)
        worst = min(v for v in pos.values() if v is not None)
        print("[池 %s] 阳性对照 " % pool
              + "  ".join("%s=%.3f" % (n, v) for n, v in pos.items())
              + " ｜ 门禁 %.2f" % cfg["pos_min"])
        if worst is None or worst < cfg["pos_min"]:
            print("⛔ 池 %s 阳性对照 %.3f < %.2f —— 方法未校准，拒绝出结论。" % (pool, worst, cfg["pos_min"]))
            return 2

        inv = []
        for p in walk_imgs(gdir):
            if not is_skin(p):
                continue
            st = os.stat(p)
            inv.append((p, os.path.relpath(p, gdir), st.st_size, st.st_mtime_ns))
        inv_total += len(inv)
        pool_state = (state or {}).get(pool) if state else None

        hi, mid, n_new = [], [], 0
        if pool_state is None:
            print("[池 %s] 首次运行：已建基线（入账 %d 张上屏图，⛔ 未逐张评分）。" % (pool, len(inv)))
        else:
            for p, rel, size, mt in inv:
                prev = pool_state.get(rel)
                if prev is not None and prev[0] == size and prev[1] == mt:
                    continue
                n_new += 1
                v = score(rd(p), tpl_gray)
                if v is None:
                    continue
                if v >= cfg["thr_hit"]:
                    hi.append((rel, v))
                elif v >= cfg["thr_mid"]:
                    mid.append((rel, v))
            print("[池 %s] 上屏图 %d 张 ｜ 新增/变更 %d 张：带水印 %d ｜ 待核 %d ｜ 干净 %d"
                  % (pool, len(inv), n_new, len(hi), len(mid), n_new - len(hi) - len(mid)))
            for rel, v in sorted(hi, key=lambda x: -x[1]):
                print("   ⛔ 带水印：%s  %.3f" % (rel, v))
                hi_all.append((pool, rel, v))
            for rel, v in sorted(mid, key=lambda x: -x[1]):
                print("   ⚠️ 待核：%s  %.3f" % (rel, v))
                mid_all.append((pool, rel, v))

        new_state[pool] = {rel: [size, mt] for p, rel, size, mt in inv}

    print("[水印门禁] 上屏图合计 %d 张（池 cg＋bg）｜ 新增/变更里 带水印 %d ｜ 待核 %d"
          % (inv_total, len(hi_all), len(mid_all)))
    print("[水印门禁] ⛔ 池 spr 未纳入（RGBA 白裙/紫裙与模板匹配无法分开，2026-10-20 已目检证伪假阳性）")
    if first:
        print("   依据：2026-10-20 已用同法（wm_tmcheck.py）证明游戏内 bg/cg/spr 全干净；"
              "后续每次回归只评「新增/变更」的上屏图。")

    write_checked(os.path.join(ROOT, STATE), json.dumps(new_state, ensure_ascii=False, indent=0),
                  "\n", must_contain=["\""], must_not_contain=())
    return 1 if (hi_all or mid_all) else 0


if __name__ == "__main__":
    sys.exit(main())