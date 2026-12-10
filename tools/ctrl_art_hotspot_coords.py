# -*- coding: utf-8 -*-
"""tools/ctrl_art_hotspot_coords.py —— check_art_hotspot_coords.py 阳性对照

18 情形（全部只写 tempfile 沙箱，⛔ 不碰真实仓库）：
  ① 当前执行单＋sites → rc=0，读出「5 个现场 / 10 个热点」
  ② 执行单 H29 x 0.48→0.49 → rc=1，点名 hs_h29 坐标漂移
  ③ 删掉执行单 H36 行 → rc=1，点名 storage / hs_h36 漏项
  ④ 改 sites 的 hs_h16 x 0.862→0.870 → rc=1，证明权威在 sites（执行单需跟着改）
  ⑤ 执行单插入一行重复 hs_h29 → rc=1，点名重复行
  ⑥ 在无 required 的 arima_room 塞 H 热点 → rc=1，证 H/R 现场也必须进执行单
  ⑦ 执行单 hotspot 改成 hs_nope → rc=1，点名 hotspot 不存在
  ⑧ 执行单 A1 线索 H29→H16 → rc=1，点名线索不符
  ⑨ 执行单 A1 x 0.48→1.48 → rc=1，点名坐标越界
  ⑩ sites 的 hellgate required 加 H99（无对应行）→ rc=1，点名 required 漏行
  ⑪ §八 分隔行 8 列→7 列 → rc=2，点名分隔行列数不符
  ⑫ 删掉 §八 分隔行 → rc=2，点名缺少分隔行
  ⑬ 交换表头 x/y 列序 → rc=2，点名表头列序不符
  ⑭ 执行单 R08 线索列清空 → rc=1，点名 mk_jpbook 线索为空
  ⑮ sites hs_h29 缺 x → rc=2，点名源数据缺 x
  ⑯ sites 同现场重复 hs_h29 → rc=1，点名重复 hotspot id
  ⑰ sites amb_desk x 越界到 1.410 → rc=1，点名越界（ambient 也守 0–1）
  ⑱ sites arima_room 塞小写 type=h 热点 → rc=1，证小写也按 H/R 抓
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

CHECKER = os.path.join(HERE, "check_art_hotspot_coords.py")
REL_SITES = os.path.join("YYZA", "game", "data", "investigation_sites.rpy")
REL_DOC = os.path.join("design", "art-bible", "案发现场CG_补图执行单_20260915.md")


def write_text(path, text):
    """对照件写盘统一过 wb_io（写完自检）。"""
    wb_io.write_checked(path, text, "\n")


def run(root):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    r = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    root = tempfile.mkdtemp(prefix="ctrl_art_hotspot_coords_")
    ok = 0
    try:
        for rel in (REL_DOC, REL_SITES):
            dst = os.path.join(root, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(HERE, "..", rel), dst)
        doc_path = os.path.join(root, REL_DOC)
        sites_path = os.path.join(root, REL_SITES)
        doc_src = open(doc_path, encoding="utf-8").read()
        sites_src = open(sites_path, encoding="utf-8").read()

        # ① 基线
        rc, out = run(root)
        if rc == 0 and "5 个现场 / 10 个热点" in out and "PASS" in out:
            ok += 1
            print("① 基线 rc=0：5 现场 / 10 热点")
        else:
            print("① ❌ rc=%s\n%s" % (rc, out))

        # ② 执行单坐标漂移
        a1 = "| H29 | 0.48 | 0.82 |"
        mutated = doc_src.replace(a1, "| H29 | 0.49 | 0.82 |", 1)
        if mutated == doc_src:
            print("② ❌ 找不到 H29 坐标行")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 1 and "hs_h29" in out and "坐标漂移" in out:
                ok += 1
                print("② 执行单坐标漂移被抓：rc=1，点名 hs_h29")
            else:
                print("② ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ③ 删掉 H36 行
        h36 = ("| B8 `cg_unebi_storage` | `storage` | `cg_unebi_storage` | `hs_h36` | H36 | "
               "0.500 | 0.800 | 畝傍的尸体 |\n")
        mutated = doc_src.replace(h36, "", 1)
        if mutated == doc_src:
            print("③ ❌ 找不到 H36 行")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 1 and "storage" in out and "未列" in out:
                ok += 1
                print("③ 执行单漏列被抓：rc=1，点名 storage 未列")
            else:
                print("③ ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ④ 改 sites 的 hs_h16，验证权威在 sites
        sites_line = '{"id": "hs_h16", "x": 0.862, "y": 0.5,'
        mutated = sites_src.replace(sites_line, '{"id": "hs_h16", "x": 0.870, "y": 0.5,', 1)
        if mutated == sites_src:
            print("④ ❌ 找不到 hs_h16 坐标")
        else:
            write_text(sites_path, mutated)
            rc, out = run(root)
            if rc == 1 and "hs_h16" in out and "0.862" in out and "0.870" in out:
                ok += 1
                print("④ sites 权威被抓：rc=1，点名 hs_h16 两值")
            else:
                print("④ ❌ rc=%s\n%s" % (rc, out))
            write_text(sites_path, sites_src)

        # ⑤ 执行单重复行
        a1_full = ("| A1 `cg_ito_room_scene` | `ito_room` | `bg_ito_room`（CG 未挂时回退 BG） | "
                   "`hs_h29` | H29 | 0.48 | 0.82 | 未拆的信 |")
        mutated = doc_src.replace(a1_full, a1_full + "\n" + a1_full, 1)
        if mutated == doc_src:
            print("⑤ ❌ 找不到 A1 完整行")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 1 and "重复行" in out and "hs_h29" in out:
                ok += 1
                print("⑤ 重复行被抓：rc=1")
            else:
                print("⑤ ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ⑥ 在无 required 的 arima_room 塞一个 H 热点：现场必须因 H/R 进执行单
        arima_tail = '        ],\n    },\n    # ---- 现场5：入殓所·置棺室'
        probe_hs = ('            {"id": "hs_new_probe", "x": 0.5, "y": 0.5, "type": "H", '
                    '"clue_id": "H99"},\n')
        mutated = sites_src.replace(arima_tail, probe_hs + arima_tail, 1)
        if mutated == sites_src:
            print("⑥ ❌ 找不到 arima_room 收尾锚点")
        else:
            write_text(sites_path, mutated)
            rc, out = run(root)
            if rc == 1 and "arima_room" in out and "H/R" in out:
                ok += 1
                print("⑥ 无 required 的 H 热点现场被抓：rc=1，点名 arima_room")
            else:
                print("⑥ ❌ rc=%s\n%s" % (rc, out))
            write_text(sites_path, sites_src)

        # ⑦ hotspot 不存在
        a1_row = "| `hs_h29` | H29 | 0.48 | 0.82 | 未拆的信 |"
        mutated = doc_src.replace(a1_row, "| `hs_nope` | H29 | 0.48 | 0.82 | 未拆的信 |", 1)
        if mutated == doc_src:
            print("⑦ ❌ 找不到 A1 hotspot 行")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 1 and "hs_nope" in out and "不在现场" in out:
                ok += 1
                print("⑦ 不存在的 hotspot 被抓：rc=1")
            else:
                print("⑦ ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ⑧ 线索不符
        mutated = doc_src.replace("| `hs_h29` | H29 | 0.48 | 0.82 | 未拆的信 |",
                                  "| `hs_h29` | H16 | 0.48 | 0.82 | 未拆的信 |", 1)
        if mutated == doc_src:
            print("⑧ ❌ 找不到 A1 线索列")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 1 and "hs_h29" in out and "线索不符" in out:
                ok += 1
                print("⑧ 线索不符被抓：rc=1，点名 hs_h29")
            else:
                print("⑧ ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ⑨ 坐标越界
        mutated = doc_src.replace("| `hs_h29` | H29 | 0.48 | 0.82 | 未拆的信 |",
                                  "| `hs_h29` | H29 | 1.48 | 0.82 | 未拆的信 |", 1)
        if mutated == doc_src:
            print("⑨ ❌ 找不到 A1 坐标列")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 1 and "坐标越界" in out and "hs_h29" in out:
                ok += 1
                print("⑨ 坐标越界被抓：rc=1")
            else:
                print("⑨ ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ⑩ required 线索没有对应执行单行
        old_req = '"required": ["H16", "H18", "H19"],'
        mutated = sites_src.replace(old_req, '"required": ["H16", "H18", "H19", "H99"],', 1)
        if mutated == sites_src:
            print("⑩ ❌ 找不到 hellgate required")
        else:
            write_text(sites_path, mutated)
            rc, out = run(root)
            if rc == 1 and "H99" in out and "required" in out:
                ok += 1
                print("⑩ required 线索漏行被抓：rc=1，点名 H99")
            else:
                print("⑩ ❌ rc=%s\n%s" % (rc, out))
            write_text(sites_path, sites_src)

        # ⑪ §八 分隔行少一列（7 组）⇒ 解析失败，⛔ 不许静默按 8 列读
        sep8 = "|---|---|---|---|---|---:|---:|---|"
        sep7 = "|---|---|---|---|---:|---:|---|"
        mutated = doc_src.replace(sep8, sep7, 1)
        if mutated == doc_src:
            print("⑪ ❌ 找不到 §八 8 列分隔行")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 2 and "分隔行" in out:
                ok += 1
                print("⑪ 分隔行列数不符被抓：rc=2")
            else:
                print("⑪ ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ⑫ 删掉 §八 分隔行 ⇒ 表结构不成立，必须 rc=2，不许把数据行当表头后直接读
        mutated = doc_src.replace(sep8 + "\n", "", 1)
        if mutated == doc_src:
            print("⑫ ❌ 找不到 §八 8 列分隔行")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 2 and "缺少分隔行" in out:
                ok += 1
                print("⑫ 缺分隔行被抓：rc=2")
            else:
                print("⑫ ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ⑬ 交换表头 x/y 列序 ⇒ 必须 rc=2，防止按旧列号读错坐标
        old_header = "| 执行单卡 | site_id | 当前现场 CG | hotspot | 线索 | x | y | 点位 |"
        bad_header = "| 执行单卡 | site_id | 当前现场 CG | hotspot | 线索 | y | x | 点位 |"
        mutated = doc_src.replace(old_header, bad_header, 1)
        if mutated == doc_src:
            print("⑬ ❌ 找不到 §八 表头")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 2 and "表头列序不符" in out:
                ok += 1
                print("⑬ 表头列序漂移被抓：rc=2")
            else:
                print("⑬ ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ⑭ 执行单把 R08 的线索列清空 ⇒ 必须 rc=1，不能因“空线索跳过核对”而漏过
        old_r08_row = "| `mk_jpbook` | R08 | 0.75 | 0.85 | 翻旧的日文书 |"
        blank_r08_row = "| `mk_jpbook` |  | 0.75 | 0.85 | 翻旧的日文书 |"
        mutated = doc_src.replace(old_r08_row, blank_r08_row, 1)
        if mutated == doc_src:
            print("⑭ ❌ 找不到 mk_jpbook / R08 行")
        else:
            write_text(doc_path, mutated)
            rc, out = run(root)
            if rc == 1 and "mk_jpbook" in out and "线索为空" in out:
                ok += 1
                print("⑭ 空线索被抓：rc=1，点名 mk_jpbook")
            else:
                print("⑭ ❌ rc=%s\n%s" % (rc, out))
            write_text(doc_path, doc_src)

        # ⑮ 源数据 hs_h29 缺 x ⇒ 结构性错误 rc=2，不能默认成 x=0 再比对
        old_h29 = '{"id": "hs_h29", "x": 0.48, "y": 0.82, "clue_id": "H29", "type": "H",'
        missing_x = '{"id": "hs_h29", "y": 0.82, "clue_id": "H29", "type": "H",'
        mutated = sites_src.replace(old_h29, missing_x, 1)
        if mutated == sites_src:
            print("⑮ ❌ 找不到 hs_h29 源行")
        else:
            write_text(sites_path, mutated)
            rc, out = run(root)
            if rc == 2 and "hs_h29" in out and "缺 x" in out:
                ok += 1
                print("⑮ 源数据缺 x 被抓：rc=2，点名 hs_h29")
            else:
                print("⑮ ❌ rc=%s\n%s" % (rc, out))
            write_text(sites_path, sites_src)

        # ⑯ 源数据同现场重复 hs_h29 ⇒ rc=1，避免 dict 后者覆盖前者后静默通过
        dup_h29 = '{"id": "hs_h29", "x": 0.48, "y": 0.82, "clue_id": "H29", "type": "H"},'
        mutated = sites_src.replace(old_h29, dup_h29 + "\n" + old_h29, 1)
        if mutated == sites_src:
            print("⑯ ❌ 找不到 hs_h29 源行")
        else:
            write_text(sites_path, mutated)
            rc, out = run(root)
            if rc == 1 and "hs_h29" in out and "重复" in out:
                ok += 1
                print("⑯ 源数据重复 hotspot id 被抓：rc=1，点名 hs_h29")
            else:
                print("⑯ ❌ rc=%s\n%s" % (rc, out))
            write_text(sites_path, sites_src)

        # ⑰ 源数据 amb_desk 越界（不进入执行单的 ambient 也必须守住 0–1）
        old_amb = '{"id": "amb_desk", "x": 0.410, "y": 0.735'
        bad_amb = '{"id": "amb_desk", "x": 1.410, "y": 0.735'
        mutated = sites_src.replace(old_amb, bad_amb, 1)
        if mutated == sites_src:
            print("⑰ ❌ 找不到 amb_desk 源行")
        else:
            write_text(sites_path, mutated)
            rc, out = run(root)
            if rc == 1 and "amb_desk" in out and "越界" in out:
                ok += 1
                print("⑰ ambient 坐标越界被抓：rc=1，点名 amb_desk")
            else:
                print("⑰ ❌ rc=%s\n%s" % (rc, out))
            write_text(sites_path, sites_src)

        # ⑱ type 写成小写 h ⇒ 仍按 H/R 处理，arima_room 必须因此进执行单
        lower_probe = ('            {"id": "hs_case_probe", "x": 0.5, "y": 0.5, '
                       '"type": "h", "clue_id": "H99"},\n')
        mutated = sites_src.replace(arima_tail, lower_probe + arima_tail, 1)
        if mutated == sites_src:
            print("⑱ ❌ 找不到 arima_room 收尾锚点")
        else:
            write_text(sites_path, mutated)
            rc, out = run(root)
            if rc == 1 and "arima_room" in out and "H/R" in out:
                ok += 1
                print("⑱ 小写 h 类型仍按 H/R 抓：rc=1，点名 arima_room")
            else:
                print("⑱ ❌ rc=%s\n%s" % (rc, out))
            write_text(sites_path, sites_src)

        print("RESULT: %d/18" % ok)
        return 0 if ok == 18 else 1
    finally:
        try:
            shutil.rmtree(root, ignore_errors=True)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
