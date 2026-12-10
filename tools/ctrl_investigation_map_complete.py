# -*- coding: utf-8 -*-
"""tools/ctrl_investigation_map_complete.py —— check_investigation_map_complete.py 阳性对照

5 情形：
  ① 当前仓库数据（21 张 required 卡）→ rc=0
  ② 把一张 hellgate 卡退回单线索 has('H18') → rc=1 且点名 hellgate
  ③ 还原 → rc=0
  ④ storage_room 去掉 site_id 并退回 has('H36') → rc=1（未登记 id 靠线索归属兜底抓）
  ⑤ 改回 wrong-site 的 required_all('hellgate')（storage 卡）→ rc=1（口径不匹配也抓）
⛔ 只写 tempfile 沙箱，不碰真实仓库。
"""
import os
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wb_io  # noqa: E402

CHECKER = os.path.join(HERE, "check_investigation_map_complete.py")
REL_MAP = os.path.join("YYZA", "game", "data", "investigation_map.rpy")
REL_SITES = os.path.join("YYZA", "game", "data", "investigation_sites.rpy")


def write_text(path, text):
    """对照件写盘统一过 wb_io（判据 35hz/35ia：写完必须自检）。"""
    wb_io.write_checked(path, text, "\n")


def run(root):
    r = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    root = tempfile.mkdtemp(prefix="ctrl_map_complete_")
    ok = 0
    try:
        for rel in (REL_MAP, REL_SITES):
            dst = os.path.join(root, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(HERE, "..", rel), dst)

        # ① 基线
        rc, out = run(root)
        if rc == 0 and "21 张" in out:
            ok += 1
            print("① 基线 rc=0，21 张 required 卡")
        else:
            print("① ❌ rc=%s\n%s" % (rc, out))

        # ② hellgate 退回单线索
        map_path = os.path.join(root, REL_MAP)
        src = open(map_path, encoding="utf-8").read()
        mutated = src.replace("investigation_required_all('hellgate')", "has('H18')", 1)
        if mutated == src:
            print("② ❌ 找不到 hellgate 的 required_all")
        else:
            write_text(map_path, mutated)
            rc, out = run(root)
            if rc == 1 and "hellgate" in out and "H18" in out:
                ok += 1
                print("② 单线索退回被抓：rc=1，点名 hellgate/H18")
            else:
                print("② ❌ rc=%s\n%s" % (rc, out))
            # ③ 还原
            write_text(map_path, src)
            rc, out = run(root)
            if rc == 0:
                ok += 1
                print("③ 还原后 rc=0")
            else:
                print("③ ❌ rc=%s\n%s" % (rc, out))

        # ④ storage 去 site_id + 单线索
        line = '         "site_id": "storage",   # 卡 id 是 UI 名，现场数据表键是 storage（全收齐判定用）\n'
        src = open(map_path, encoding="utf-8").read()
        mutated = src.replace(line, "", 1).replace(
            "investigation_required_all('storage')", "has('H36')", 1)
        if line not in src or mutated == src:
            print("④ ❌ 找不到 storage 的 site_id/required_all")
        else:
            write_text(map_path, mutated)
            rc, out = run(root)
            if rc == 1 and "storage" in out:
                ok += 1
                print("④ 未登记 site_id 的单线索被抓：rc=1")
            else:
                print("④ ❌ rc=%s\n%s" % (rc, out))

        # ⑤ 错 site 的 required_all
        open(map_path, "w", encoding="utf-8", newline="").write(src)
        mutated = src.replace("investigation_required_all('storage')",
                              "investigation_required_all('hellgate')", 1)
        if mutated == src:
            print("⑤ ❌ 找不到 storage 的 required_all")
        else:
            write_text(map_path, mutated)
            rc, out = run(root)
            if rc == 1 and "storage" in out:
                ok += 1
                print("⑤ 错 site 的 required_all 被抓：rc=1")
            else:
                print("⑤ ❌ rc=%s\n%s" % (rc, out))

        print("RESULT: %d/5" % ok)
        return 0 if ok == 5 else 1
    finally:
        try:
            shutil.rmtree(root, ignore_errors=True)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
