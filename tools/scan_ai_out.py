#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""scan_ai_out.py —— AI 出图真机产物「自动入账」扫描器（元宝 t2i 等）

背景（主人 m00337 授权「元宝真机产物接入美术台账」）
----------------------------------------------------------------------------
元宝插件（`yuanbao_t2i`）真机出图落在 `tools/_archive_products_<日期>/yuanbao_*/`
这类运行产物目录里：**像素文件不入 git（单张 3–4MB，8 张≈30MB）**，
但「出过几批、每批几张、什么尺寸、什么时间、出处哪台机器」必须可核。

本器做**一件事**：扫描产物目录 → 把缺失的文件**追加**进登记表
`design/art-bible/AI出图产物登记.csv`（入库），再由
`tools/gen_art_ledger.py` 渲染进《美术需求与外发包总台账》§五。

🔴 关键设计（为什么不是台账直接扫目录）
----------------------------------------------------------------------------
`tools/check_gen_drift.py` 会「重跑生成器 ⟷ 比对已提交产物」，台账是**入库产物**。
若台账直接读本地像素目录 ⇒ 缺这批文件的机器上重跑必得不同文本 ⇒ 漂移门禁恒红。
⇒ **登记表 CSV 才是事实源**（入库、可 review、带出处），台账只读 CSV，
   ⛔ 台账不现算盘上在位（那会让产物随本地文件漂移）。

用法
----------------------------------------------------------------------------
    python tools/scan_ai_out.py             # 只报告（默认·⛔ 不写盘，判据 35nq）
    python tools/scan_ai_out.py --check     # 只报告，且有未登记文件 ⇒ rc=1
    python tools/scan_ai_out.py --apply     # 追加缺失行（⛔ 绝不改已有行/人工列）
    python tools/scan_ai_out.py --help      # ⛔ 探测不得触发写盘
退出码：0＝一致／1＝--check 有未登记／2＝异常
"""
import csv
import glob
import io
import os
import re
import struct
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "design", "art-bible", "AI出图产物登记.csv")

# 扫描根：① 归档产物里的元宝批次 ② 未来约定的常驻落点
# ⚠️ 批量管线会按「一个目标一个子目录」落盘（yuanbao_i2i_main2/<asset>/…）
#    ⇒ 第三条模式把这一层子目录也当独立批次（clean/ 由 scan() 内单独处理，不重复登记）
SCAN_PATTERNS = (
    "tools/_archive_products_*/yuanbao*",
    "tools/_archive_products_*/yuanbao*/*",
    "design/art-bible/ai_out/*",
    "design/art-bible/ai_out/*/*",
)

# 这些子目录名不作批次根（clean/ 会被父批次单独登记）
SKIP_DIR_NAMES = {"clean"}

EXTS = (".png", ".jpg", ".jpeg", ".webp")

HEADER = ["批次", "文件名", "宽", "高", "字节", "生成时间", "去水印版", "用途", "状态", "备注"]

# 元宝产物文件名自带毫秒时间戳：yuanbao-1792579757441-0.png
_TS_RE = re.compile(r"yuanbao-(\d{13})-(\d+)\.")

_USAGE_HINT = "（待填：拟用于哪张资产／哪个挂点）"


# ---------------------------------------------------------------- 图像元信息

def _png_size(fp):
    with open(fp, "rb") as f:
        head = f.read(33)
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", head[16:24])
    return int(w), int(h)


def _jpeg_size(fp):
    with open(fp, "rb") as f:
        data = f.read()
    if data[:2] != b"\xff\xd8":
        return None
    i, n = 2, len(data)
    while i + 9 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB,
                      0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return int(w), int(h)
        i += 2 + seg_len
    return None


def image_size(path):
    try:
        low = path.lower()
        if low.endswith(".png"):
            return _png_size(path)
        if low.endswith((".jpg", ".jpeg")):
            return _jpeg_size(path)
    except Exception:
        return None
    return None


def _stamp_from_name(name):
    m = _TS_RE.search(name)
    if not m:
        return ""
    import datetime
    try:
        dt = datetime.datetime.fromtimestamp(int(m.group(1)) / 1000.0)
    except (ValueError, OSError, OverflowError):
        return ""
    return dt.strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- 扫描

def scan():
    """返回 [{批次, 文件名, 宽, 高, 字节, 生成时间, 去水印版}]，按 (批次, 文件名) 排序。"""
    dirs = []
    for pat in SCAN_PATTERNS:
        for d in glob.glob(os.path.join(ROOT, pat)):
            if not os.path.isdir(d) or d in dirs:
                continue
            if os.path.basename(d).lower() in SKIP_DIR_NAMES:
                continue
            dirs.append(d)
    rows = []
    for d in sorted(dirs):
        clean_dir = os.path.join(d, "clean")
        for name in sorted(os.listdir(d)):
            fp = os.path.join(d, name)
            if not os.path.isfile(fp) or not name.lower().endswith(EXTS):
                continue
            rows.append(_row(d, name, fp, os.path.isfile(os.path.join(clean_dir, name))))
        # clean/ 子目录：单独登记（去水印版，属独立产物）
        if os.path.isdir(clean_dir):
            for name in sorted(os.listdir(clean_dir)):
                fp = os.path.join(clean_dir, name)
                if not os.path.isfile(fp) or not name.lower().endswith(EXTS):
                    continue
                rows.append(_row(clean_dir, name, fp, True))
    rows.sort(key=lambda r: (r["批次"], r["文件名"]))
    return rows


def _row(d, name, fp, has_clean):
    size = image_size(fp)
    w, h = (size if size else ("", ""))
    rel = os.path.relpath(d, ROOT).replace("\\", "/")
    is_clean = rel.replace("\\", "/").endswith("/clean")
    return {
        "批次": rel,
        "文件名": name,
        "宽": w,
        "高": h,
        "字节": os.path.getsize(fp),
        "生成时间": _stamp_from_name(name),
        "去水印版": "✅ 本行即去水印版" if is_clean else ("✅ 有 clean/ 版" if has_clean else "❌ 无"),
    }


# ---------------------------------------------------------------- 登记表读写

def read_registered():
    """读已有登记表 ⇒ (header, rows(list of dict))；表不存在 ⇒ (HEADER, [])。"""
    if not os.path.exists(CSV_PATH):
        return list(HEADER), []
    with io.open(CSV_PATH, "r", encoding="utf-8-sig", newline="") as f:
        rdr = csv.DictReader(f)
        rows = [dict(r) for r in rdr]
        header = list(rdr.fieldnames or HEADER)
    return header, rows


def append_rows(new_rows):
    """只追加：⛔ 不重写已有行（保人工列的原有措辞/列序）。返回实际追加条数。

    🔴 落盘走 `tools/wb_io.py` 的 `write_checked`（原子写＋写后校验＋失败回滚），
       满足 `check_write_guard.py`（判据 35hz：写完必须看）。
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import wb_io  # noqa: E402  （同目录工具，按需导入）

    old = ""
    if os.path.exists(CSV_PATH):
        with io.open(CSV_PATH, "r", encoding="utf-8-sig", newline="") as f:
            old = f.read().replace("\r\n", "\n")
        if old and not old.endswith("\n"):
            old += "\n"
    if not old:  # 首次建表：补表头
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerow(HEADER)
        old = buf.getvalue()

    payload = io.StringIO()
    w = csv.DictWriter(payload, fieldnames=HEADER, lineterminator="\n",
                       extrasaction="ignore")
    for r in new_rows:
        out = {k: r.get(k, "") for k in HEADER}
        out["用途"] = r.get("用途") or _USAGE_HINT
        out["状态"] = r.get("状态") or "🆕 待筛"
        out["备注"] = r.get("备注") or ""
        out["去水印版"] = r.get("去水印版") or "❌ 无"
        w.writerow(out)
    lines = payload.getvalue()

    must = tuple(sorted(set(r["文件名"] for r in new_rows[:3])))
    # BOM 作为一个字符保留在 text 里（wb_io 以 utf-8 编码 ⇒ EF BB BF），与既有 CSV 约定一致
    wb_io.write_checked(CSV_PATH, "\ufeff" + old + lines, "\n",
                        expect_delta=len(new_rows),
                        backup_tag="aiout", must_contain=must)
    return len(new_rows)


def _key(r):
    return (r.get("批次", ""), r.get("文件名", ""))


# ---------------------------------------------------------------- 入口

def main():
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:  # 判据 35nq：探测不得写盘
        print(__doc__)
        return 0
    apply = "--apply" in args
    check = "--check" in args

    header, reg = read_registered()
    seen = set(_key(r) for r in reg)
    scanned = scan()
    pending = [r for r in scanned if _key(r) not in seen]

    print("=" * 96)
    print("AI 出图真机产物入账扫描（登记表：%s）"
          % os.path.relpath(CSV_PATH, ROOT).replace("\\", "/"))
    print("=" * 96)
    print("  登记表已有：%d 行 ｜ 本轮扫到：%d 张 ｜ 未登记：%d 张"
          % (len(reg), len(scanned), len(pending)))
    if reg:
        batches = sorted(set(r.get("批次", "") for r in reg))
        print("  已登记批次：%d 个" % len(batches))
        for b in batches:
            print("    · %s（%d 张）" % (b, sum(1 for r in reg if r.get("批次") == b)))
    for r in pending:
        print("  🆕 %s/%s  %sx%s  %.1f MB  %s  去水印:%s" % (
            r["批次"], r["文件名"], r["宽"], r["高"],
            r["字节"] / 1048576.0, r["生成时间"] or "—", r["去水印版"]))

    if not pending:
        print("\n✅ 全部产物均已入账（无新增）")
        return 0
    if check:
        print("\n❌ --check：有 %d 张未入账 ⇒ 跑 `python tools/scan_ai_out.py --apply`"
              % len(pending))
        return 1
    if not apply:
        print("\nℹ️ 只报告模式（未写盘）。要入账：`python tools/scan_ai_out.py --apply`")
        return 0

    before = len(reg)
    n = append_rows(pending)
    _, after_rows = read_registered()
    assert len(after_rows) == before + n, "追加后行数不符：%d != %d" % (
        len(after_rows), before + n)
    for r in reg:  # 已有行必须原样还在（⛔ 不许被重写丢列）
        assert _key(r) in set(_key(x) for x in after_rows), "已有行丢失：" + str(_key(r))
    print("\n✍️  已追加 %d 行 → %s（现有 %d 行）"
          % (n, os.path.relpath(CSV_PATH, ROOT).replace("\\", "/"), len(after_rows)))
    print("   ⚠️ 「用途」「状态」两列请人工补（默认：待填／🆕 待筛）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
