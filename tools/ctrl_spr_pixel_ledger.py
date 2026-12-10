#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ctrl_spr_pixel_ledger.py —— `check_spr_pixel_ledger.py` 的阳性对照（判据 35pe/35jh）

为什么要有它
------------
一个「只看像素」的检查器最容易变成两盏假绿灯：
  · **恒绿**：条件写反／差异阈值写成 0 也照样 PASS（35nh）；
  · **恒红**：任何编码差异都报候选 ⇒ 人开始忽略它。
所以本对照件自己**造 PNG**（独立编码器，⛔ 不 import 被测器、⛔ 不借它的解码器自证），
五种情形各钉一颗钉子：

  ① md5 相同            ⇒ rc=0（快路径真的走了，不需要解码）
  ② 1 像素真差异         ⇒ rc=1，且报出的坐标必须是**我注入的那个**（不是随便报一个）
  ③ 像素相同、编码不同    ⇒ rc=0 且状态＝像素同（解码正确＋编码差异不算差异，35uk）
  ④ 已登记但差得更多      ⇒ rc=1（登记不是「一键洗绿」，35vw）
  ⑤ 登记带了坐标白名单    ⇒ 换个像素（同数量同通道差）也必须 rc=1

批次快照（2026-10-27 加 · 主人 m00708）再加四颗钉子：

  ⑥ 同一读数连跑两次      ⇒ 历史账只 1 行（不重复记账）
  ⑦ 改 1 像素后再跑        ⇒ 历史账 2 行，且 `--trend` 报出「像素 md5 变化」＋副本名
  ⑧ 历史账超上限           ⇒ 只留最近 MAX_HISTORY 行（裁最旧，⛔ 不许整本清空）
  ⑨ `--only` 的行           ⇒ 记进历史但**不参与趋势对比**（否则「筛选范围」会被读成「少了 6 对」）

退出码：0 全部符合预期｜1 有情形不符（打印差异）
"""
import json
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(TOOLS, "check_spr_pixel_ledger.py")
PY = sys.executable

W, H = 64, 48


def make_png(path, w, h, px, level=6, filt=0):
    """独立最小 PNG 编码器（8bit RGBA，单 filter 类型，可指定 zlib level）。

    ⛔ 不 import 被测器 —— 对照件若借被测器的解码器，等于让它自己出题自己判卷（35nh）。
    """
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(filt)
        line = bytes(px[y * stride:(y + 1) * stride])
        if filt == 0:
            raw.extend(line)
        elif filt == 2:                      # Up（让解读侧也走一条非 0 分支）
            prev = px[(y - 1) * stride:y * stride] if y else bytes(stride)
            raw.extend(bytes((line[i] - prev[i]) & 255 for i in range(stride)))
        else:
            raise ValueError("本对照件只需 filter 0/2")
    comp = zlib.compress(bytes(raw), level)

    def chunk(typ, data):
        return (struct.pack(">I", len(data)) + typ + data
                + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b"IDAT", comp))
        f.write(chunk(b"IEND", b""))


def base_pixels(w, h):
    """确定性像素（不随机，读数可复现）：渐变底色 ＋ 一块不透明方块。"""
    px = bytearray()
    for y in range(h):
        for x in range(w):
            if 8 <= x < 24 and 8 <= y < 24:
                px.extend((200, 40, 40, 255))
            else:
                px.extend((x * 3 % 256, y * 5 % 256, (x + y) % 256, 128))
    return bytes(px)


def mutate(px, w, x, y, delta):
    px = bytearray(px)
    i = (y * w + x) * 4
    px[i] = (px[i] + delta) % 256
    return bytes(px)


def run(game_dir, src_dir, known=None, only=None, history=None, extra=None):
    cmd = [PY, "-X", "utf8", CHECKER, "--game-dir", game_dir, "--src-dir", src_dir, "--json"]
    if known:
        cmd += ["--known", known]
    if only:
        cmd += ["--only", only]
    if history:
        # 🔴 必须换历史账：`--json` 会落账，⛔ 不许对照件往真仓账本里写
        cmd += ["--history", history]
    if extra:
        cmd += list(extra)
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    out = (p.stdout or "") + (p.stderr or "")
    body = None
    # `--json` 是 indent=2 的多行块 ⇒ ⛔ 不能「找最后一行以 { 开头」：
    # 嵌套对象也是 `{`，会解到半个片段（本对照件第一版就踩了）。改：定位顶层 `{` 再整体 decode。
    lines = (p.stdout or "").splitlines()
    for i, ln in enumerate(lines):
        if ln.strip() == "{":
            try:
                body, _ = json.JSONDecoder().raw_decode("\n".join(lines[i:]))
            except Exception:
                body = None
            break
    return p.returncode, out, body


def main():
    tmp = tempfile.mkdtemp(prefix="pixledger_ctrl_", dir=TOOLS)

    def hist_path(name):
        return os.path.join(tmp, name)

    ok, fails = 0, []
    try:
        gd = os.path.join(tmp, "game")
        sd = os.path.join(tmp, "src")
        os.makedirs(gd)
        os.makedirs(sd)
        px = base_pixels(W, H)

        # ① md5 相同 ⇒ rc=0（两文件字节完全一致）
        make_png(os.path.join(gd, "a1.png"), W, H, px)
        shutil.copy(os.path.join(gd, "a1.png"), os.path.join(sd, "a1.png"))
        rc, out, body = run(gd, sd, history=hist_path("h1.jsonl"))
        if rc == 0 and body and body["pairs"][0]["status"] == "same_file":
            ok += 1
            print("① md5 相同 ⇒ rc=0 ✅")
        else:
            fails.append("① md5 相同未按快路径 PASS（rc=%s）" % rc)

        # ② 1 像素真差异 ⇒ rc=1，且坐标＝(y=10, x=30)
        make_png(os.path.join(gd, "b1.png"), W, H, px)
        make_png(os.path.join(sd, "b1.png"), W, H, mutate(px, W, 30, 10, 12))
        rc, out, body = run(gd, sd, only="b1", history=hist_path("h2.jsonl"))
        row = (body or {}).get("pairs", [{}])[0] if body else {}
        s0 = (row.get("samples") or [{}])[0]
        if (rc == 1 and row.get("n") == 1 and s0.get("x") == 30 and s0.get("y") == 10):
            ok += 1
            print("② 1 像素差异 ⇒ rc=1 且坐标命中 (y=10, x=30) ✅")
        else:
            fails.append("② 1 像素差异未如实报出（rc=%s row=%s）" % (rc, row))

        # ③ 像素相同、编码不同（zlib level 与 filter 都换）⇒ rc=0 且状态=像素同
        make_png(os.path.join(gd, "c1.png"), W, H, px, level=1, filt=0)
        make_png(os.path.join(sd, "c1.png"), W, H, px, level=9, filt=2)
        rc, out, body = run(gd, sd, only="c1", history=hist_path("h3.jsonl"))
        row = (body or {}).get("pairs", [{}])[0] if body else {}
        if rc == 0 and row.get("status") == "same_px":
            ok += 1
            print("③ 编码不同但像素相同 ⇒ rc=0（像素 md5 相等）✅")
        else:
            fails.append("③ 编码差异被当成内容差异（rc=%s status=%s）" % (rc, row.get("status")))

        # ④ 已登记 px=1/通道差 10，但实测通道差 25 ⇒ 仍 rc=1（登记≠洗绿）
        make_png(os.path.join(gd, "d1.png"), W, H, px)
        make_png(os.path.join(sd, "d1.png"), W, H, mutate(px, W, 30, 10, 25))
        kp = os.path.join(tmp, "known.json")
        with open(kp, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"known": {"d1.png": {"px": 1, "max_delta": 10,
                                            "note": "对照：登记得比实测小"}}},
                      f, ensure_ascii=False)
        rc, out, body = run(gd, sd, known=kp, only="d1", history=hist_path("h4.jsonl"))
        if rc == 1:
            ok += 1
            print("④ 登记值小于实测 ⇒ 仍 rc=1（⛔ 登记不是一键洗绿）✅")
        else:
            fails.append("④ 登记把更差的差异洗成 PASS（rc=%s）" % rc)

        # ⑤ 登记带了坐标白名单 `where` ⇒ 换个像素差（同数量同通道差）也必须 rc=1
        make_png(os.path.join(gd, "e1.png"), W, H, px)
        make_png(os.path.join(sd, "e1.png"), W, H, mutate(px, W, 41, 21, 25))
        with open(kp, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"known": {"e1.png": {"px": 1, "max_delta": 25, "where": [[10, 30]],
                                            "note": "对照：坐标白名单"}}},
                      f, ensure_ascii=False)
        rc, out, body = run(gd, sd, known=kp, only="e1", history=hist_path("h5.jsonl"))
        if rc == 1:
            ok += 1
            print("⑤ 登记坐标是 (10,30)、实测 (21,41) ⇒ 仍 rc=1（⛔ 坐标白名单不是数量白名单）✅")
        else:
            fails.append("⑤ 登记坐标不符却被放过（rc=%s）" % rc)
        # ⑥ 同一读数连跑两次 ⇒ 历史账只 1 行（不重复记账）
        h6 = hist_path("h6.jsonl")
        make_png(os.path.join(gd, "f1.png"), W, H, px)
        make_png(os.path.join(sd, "f1.png"), W, H, px)
        run(gd, sd, only="f1", history=h6)
        run(gd, sd, only="f1", history=h6)
        n6 = len([l for l in open(h6, encoding="utf-8") if l.strip()]) if os.path.exists(h6) else 0
        if n6 == 1:
            ok += 1
            print("⑥ 同一读数连跑两次 ⇒ 历史账 1 行（不重复记账）✅")
        else:
            fails.append("⑥ 历史账重复记账：%d 行（应 1）" % n6)

        # ⑦ 改 1 像素后再跑 ⇒ 历史 2 行，且 --trend 报出「像素 md5 变化」＋副本名
        h7 = hist_path("h7.jsonl")
        make_png(os.path.join(gd, "g1.png"), W, H, px)
        make_png(os.path.join(sd, "g1.png"), W, H, px)
        run(gd, sd, only="g1", history=h7)
        make_png(os.path.join(gd, "g1.png"), W, H, mutate(px, W, 5, 7, 40))
        rc7, out7, _ = run(gd, sd, only="g1", history=h7, extra=["--trend"])
        n7 = len([l for l in open(h7, encoding="utf-8") if l.strip()]) if os.path.exists(h7) else 0
        if n7 == 2 and "像素 md5 变化" in out7 and "g1.png" in out7:
            ok += 1
            print("⑦ 改 1 像素 ⇒ 历史 2 行 且 --trend 报出像素 md5 变化＋副本名 ✅")
        else:
            fails.append("⑦ 趋势未报像素变化（行数 %d；含变化字样=%s）"
                         % (n7, "像素 md5 变化" in out7))

        # ⑧ 历史账超上限 ⇒ 只留最近 400 行（裁最旧，⛔ 不许整本清空）
        h8 = hist_path("h8.jsonl")
        with open(h8, "w", encoding="utf-8", newline="\n") as f:
            for i in range(405):
                f.write(json.dumps({"date": "2020-01-%02d" % (i % 28 + 1),
                                    "ts": "00:00:%02d" % (i % 60), "only": "", "pairs": 0,
                                    "same_file": 0, "same_px": 0, "known": 0,
                                    "candidates": 0, "rows": {}}, ensure_ascii=False) + "\n")
        make_png(os.path.join(gd, "h1.png"), W, H, px)
        make_png(os.path.join(sd, "h1.png"), W, H, px)
        run(gd, sd, only="h1", history=h8)
        n8 = len([l for l in open(h8, encoding="utf-8") if l.strip()])
        if n8 == 400:
            ok += 1
            print("⑧ 历史账超上限 ⇒ 裁到 400 行（只裁最旧）✅")
        else:
            fails.append("⑧ 上限裁剪不对：%d 行（应 400）" % n8)

        # ⑨ `--only` 的行记进历史但不参与趋势对比（否则「筛选范围」会被读成「少了 N 对」）
        h9 = hist_path("h9.jsonl")
        make_png(os.path.join(gd, "i1.png"), W, H, px)
        make_png(os.path.join(sd, "i1.png"), W, H, px)
        make_png(os.path.join(gd, "i2.png"), W, H, px)
        make_png(os.path.join(sd, "i2.png"), W, H, px)
        run(gd, sd, history=h9)                    # 全量：2 对
        run(gd, sd, only="i1", history=h9)         # 只跑 1 对（这行⛔ 不许被当成上一批）
        rc9, out9, _ = run(gd, sd, history=h9, extra=["--trend"])
        n9 = len([l for l in open(h9, encoding="utf-8") if l.strip()])
        if n9 == 3 and "配对 +0" in out9:
            ok += 1
            print("⑨ --only 行入账但不参与趋势（对比的是上一批全量：配对 +0）✅")
        else:
            fails.append("⑨ --only 行污染了趋势（行数 %d；未见「配对 +0」）" % n9)

    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    total = 9
    print("=" * 80)
    print("ctrl_spr_pixel_ledger：%d/%d 通过" % (ok, total))
    for f in fails:
        print("  ❌ " + f)
    print("=" * 80)
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
