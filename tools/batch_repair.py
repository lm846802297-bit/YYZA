# -*- coding: utf-8 -*-
"""批量原地修复透明底立绘。
遍历目标目录下所有 PNG（排除备份/检查目录），调用 repair_alpha.repair 原地覆盖，
逐张写日志 CSV。用法：
  python batch_repair.py [--root <目录>] [--csv <日志.csv>] [--dry]
"""
import os, sys, io, time, csv, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from PIL import Image
from repair_alpha import repair

EXCLUDE_DIRS = {"_checks", "_修复前备份", "透明底人物立绘_修复前备份_20260914"}

def collect(root):
    files = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in EXCLUDE_DIRS]
        for n in fns:
            if n.lower().endswith(".png"):
                files.append(os.path.join(dp, n))
    files.sort()
    return files

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\美术\透明底人物立绘")
    ap.add_argument("--csv", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "_batch_repair_log.csv"))
    ap.add_argument("--dry", action="store_true", help="只统计不写图")
    ap.add_argument("--start", type=int, default=0, help="排序后起始下标(含)")
    ap.add_argument("--end", type=int, default=None, help="排序后结束下标(不含)")
    args = ap.parse_args()

    files = collect(args.root)
    if args.end is None:
        args.end = len(files)
    files = files[args.start:args.end]
    print(f"本批 {len(files)} 张（全局 {args.start}..{args.end}）")
    rows = []
    t0 = time.time()
    for i, fp in enumerate(files, 1):
        rel = os.path.relpath(fp, args.root)
        ts = time.time()
        try:
            img = Image.open(fp)
            if img.mode != "RGBA":
                # 无 alpha 的 PNG（如灰度/RGB）跳过
                if "A" not in img.getbands():
                    rows.append([rel, "skip_noalpha", "", "", "", 0.0])
                    print(f"[{i}/{len(files)}] skip(no alpha) {rel}")
                    continue
            fixed, log = repair(img)
            dt = time.time() - ts
            if not args.dry:
                fixed.save(fp, "PNG")
            rows.append([rel, "ok", log.get("residue",0), log.get("fjord",0),
                         log.get("hole",0), log.get("inner_semi",0),
                         log.get("detached",0), round(dt,1)])
            print(f"[{i}/{len(files)}] {dt:5.1f}s {log} {rel}", flush=True)
        except Exception as e:
            rows.append([rel, f"FAIL:{e}"])
            print(f"[{i}/{len(files)}] FAIL {rel}: {e}", flush=True)
    if not args.dry:
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as f:
            wr = csv.writer(f)
            wr.writerow(["file","status","residue","fjord","hole","inner_semi","detached","sec"])
            wr.writerows(rows)
    ok = sum(1 for r in rows if r[1] == "ok")
    fail = sum(1 for r in rows if str(r[1]).startswith("FAIL"))
    skip = sum(1 for r in rows if str(r[1]).startswith("skip"))
    print(f"完成：成功 {ok}，跳过 {skip}，失败 {fail}，总耗时 {time.time()-t0:.0f}s")

if __name__ == "__main__":
    main()
