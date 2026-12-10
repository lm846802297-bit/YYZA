# -*- coding: utf-8 -*-
"""tools/ctrl_probe_sandboxes.py —— `check_probe_sandboxes.py` 的阳性对照（判据 35u）。

⭐ 为什么必须有：本器的判据是「同一个探针族至多 1 份」，判错的两种形态都很贵——
   ① **假绿**（PAT／族归写错 ⇒ 22 GB 那种堆积扫不到）＝ 主人白清一次；
   ② **假红**（把文件、`__pycache__`、非 `_` 前缀目录也算成沙箱）＝ 每次回归无故报红。
   ⇒ 两头都要用对照钉死。

对照矩阵（临时目录各造一个 `tests/` 形态的空目录树，跑完即弃）：

   ① `empty`       0 个目录                       ⇒ rc=0（探针很久没跑属合法常态）
   ② `one_each`    3 个不同族各 1 份              ⇒ rc=0（⛔ 不可误伤「每族留一份」）
   ③ `dupe_ts`     同族 3 份（含 2 个时间戳副本） ⇒ rc=1，点名族 `_x_probe`
   ④ `dupe_fixed`  同族 2 份（`_fixed` + 时间戳） ⇒ rc=1，点名族 `_y_probe`
   ⑤ `skip_files`  `.py` 文件 + `__pycache__` + 非 `_` 目录 ⇒ rc=0（沙箱候选 0，⛔ 不可误伤）
   ⑥ `bad_root`    root 不存在                    ⇒ rc=2（扫描面不可信，⛔ 不许当绿）
   ⑦ `real_incident` 复刻 2026-10-29 真实事故：15 个 `_lakeboat_v2_probe*` 目录名
                    ⇒ rc=1，且必须点名「多余 14 个」（这是本器存在的理由）
   ⑧ `dupe_stale`  `_x_probe` + `_x_probe_stale_120000` ⇒ rc=1，且必须点名族
                    **`_x_probe`**（⛔ 不是 `_x_probe_stale`）——判据 35zn §三 盲区修复
   ⑨ `stale_only`  只有 1 份 `_x_probe_stale_120000`  ⇒ rc=0（单份残留不算堆积，⛔ 不可误伤）
   ⑩ `no_mismerge` `_rt` / `_rt_confront_010101` / `_rt_d5` / `_rt_d3` /
                    `_storage_shot_fixed` / `_tips_probe_rt` ⇒ rc=0 且**六个独立族**
                    （⛔ 通用形态会把 `_rt_confront_010101` 并成 `_rt` ⇒ 假红）
   ⑪ `family_sync` 门禁 `family_of` ≡ 清理器 `group_key` ≡ 期望族 key
                    （判据 35zn 第 ④ 条「同族口径三处必须一致」，漂移即假红）

⛔ 只读真实仓库：沙箱全部写临时目录，**永不**在 `tests/` 里造东西。
🔴 退出码：0＝全部对照符合预期；1＝有对照不符；2＝无法运行。
"""
import json
import os
import subprocess
import sys
import tempfile

# 🔴 35nn：stdout/stderr UTF-8 护栏**必须早于任何非 GBK 输出**
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHECKER = os.path.join(REPO, "tools", "check_probe_sandboxes.py")

# 2026-10-29 真实事故现场（22.92 GB / 15 个副本，主人 m00039 命清理）
REAL_INCIDENT = [
    "_lakeboat_v2_probe_fixed", "_lakeboat_v2_probe",
    "_lakeboat_v2_probe_014038", "_lakeboat_v2_probe_014224",
    "_lakeboat_v2_probe_014332", "_lakeboat_v2_probe_014612",
    "_lakeboat_v2_probe_014724", "_lakeboat_v2_probe_014915",
    "_lakeboat_v2_probe_014939", "_lakeboat_v2_probe_015100",
    "_lakeboat_v2_probe_015126", "_lakeboat_v2_probe_015156",
    "_lakeboat_v2_probe_015221", "_lakeboat_v2_probe_015337",
    "_lakeboat_v2_probe_015521",
]


def build(root, dirs=(), files=()):
    """造夹具：目录树用空目录（不计体积，跑得快）。"""
    os.makedirs(root, exist_ok=True)
    for d in dirs:
        os.makedirs(os.path.join(root, d), exist_ok=True)
    for f in files:
        with open(os.path.join(root, f), "w", encoding="utf-8") as fh:
            fh.write("x\n")
    return root


def run(root):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, CHECKER, "--root", root],
                       capture_output=True, timeout=180, env=env)
    out = (p.stdout or b"").decode("utf-8", "replace") + \
          (p.stderr or b"").decode("utf-8", "replace")
    return p.returncode, out


# ── ⑪ 族口径同步对照（判据 35zn 第 ④ 条）──────────────────────────────
#   族 key 的口径在**三个文件**里各有一份（门禁 `_TS` / 清理器 `FAM_STRIP`）。
#   两处只要漂移，就会出现「门禁说绿、清理器说红」⇒ 本表把**期望值**钉死。
EXPECT_FAMILY = {
    "_x_probe": "_x_probe",
    "_x_probe_010101": "_x_probe",
    "_x_probe_stale_120000": "_x_probe",              # ⭐ 本轮扩的 stale 变体
    "_lakeboat_v2_probe_fixed": "_lakeboat_v2_probe",
    "_storage_shot_fixed": "_storage_shot",
    "_rt_d5": "_rt_d5",
    "_rt_confront_010101": "_rt_confront",
    "_tips_probe_rt": "_tips_probe_rt",
}


def family_sync():
    """门禁 `family_of` ≡ 清理器 `group_key` ≡ 期望族 key。

    ⛔ 用 **subprocess** 跑（⛔ 不在本进程 import 门禁整器：模块级会打印）。
    ⛔ 只**读**两个模块的纯函数，⛔ 不碰真实 tests/。
    """
    names = list(EXPECT_FAMILY)
    code = (
        "import json, sys\n"
        "sys.path.insert(0, %r)\n"
        "import check_probe_sandboxes as K\n"
        "import clean_probe_sandboxes as C\n"
        "print('@@JSON@@' + json.dumps({n: [K.family_of(n), C.group_key(n)]"
        " for n in %r}, ensure_ascii=False))\n"
    ) % (os.path.join(REPO, "tools"), names)
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, "-c", code], capture_output=True,
                       timeout=180, env=env)
    out = (p.stdout or b"").decode("utf-8", "replace")
    payload = ""
    for ln in out.splitlines():
        if ln.startswith("@@JSON@@"):
            payload = ln[len("@@JSON@@"):]
    if not payload:
        err = (p.stderr or b"").decode("utf-8", "replace").strip().replace("\n", " ")
        return False, "子进程未产出对照数据（rc=%d, stderr=%s）" % (p.returncode, err[-140:])
    try:
        got = json.loads(payload)
    except Exception as e:
        return False, "对照数据解析失败：%r" % (e,)
    bad = []
    for n in names:
        k, c = got.get(n, (None, None))
        if k != c:
            bad.append("%s：门禁=%r / 清理器=%r（两口径漂移）" % (n, k, c))
        elif k != EXPECT_FAMILY[n]:
            bad.append("%s：族 key=%r，期望 %r" % (n, k, EXPECT_FAMILY[n]))
    if bad:
        return False, "；".join(bad)
    return True, "门禁 `family_of` ≡ 清理器 `group_key` ≡ 期望值（%d 个名字全对）" % len(names)


def main():
    print("=" * 78)
    print("ctrl_probe_sandboxes —— 阳性对照（判据 35u / 35ny）")
    print("=" * 78)

    if not os.path.isfile(CHECKER):
        print("❌ 主器不存在：%s" % CHECKER)
        return 2

    tmp = tempfile.mkdtemp(prefix="ctrl_pbs_")

    cases = [
        # name, dirs, files, want_rc, want_txt
        ("empty", (), (), 0, None),
        ("one_each", ("_a_probe", "_b_probe_fixed", "_c_sweep"), (), 0, None),
        ("dupe_ts", ("_x_probe", "_x_probe_010101", "_x_probe_020202"), (), 1, "_x_probe"),
        ("dupe_fixed", ("_y_probe_fixed", "_y_probe_030303"), (), 1, "_y_probe"),
        ("skip_files", ("__pycache__", "normal_dir"), ("_z_probe.py",), 0, "沙箱候选 0 个"),
        ("bad_root", None, None, 2, "扫描面不可信"),
        ("real_incident", tuple(REAL_INCIDENT), (), 1, "多余 14 个"),
        # ⑧ stale 族反例（本轮扩族的**核心**对照）：`_x_probe` + `_x_probe_stale_120000`
        #    ⇒ **同族 2 份** ⇒ rc=1，且族名必须是 `_x_probe`（⛔ 不是 `_x_probe_stale`）
        #    ⇒ 旧口径（不剥 `_stale_HHMMSS`）在这里会 rc=0 ⇒ 本例是**真阳性对照**。
        ("dupe_stale", ("_x_probe", "_x_probe_stale_120000"), (), 1,
         ("\u274c _x_probe ", "\u591a\u4f59 1 \u4e2a")),
        # ⑨ 单份 stale 残留 ⇒ **不是**堆积 ⇒ rc=0（⛔ 不可把 stale 一律判红）。
        ("stale_only", ("_x_probe_stale_120000",), (), 0, "\u2713 _x_probe "),
        # ⑩ 真实基名**不许**被并族：`_rt` 与 `_rt_confront_010101` 必须分属两族
        #    （⛔ 通用形态 `_[a-z]+_\d{6}` 会把后者并成 `_rt` ⇒ 大面积假红）；
        #    `_rt_d5`／`_rt_d3`／`_storage_shot_fixed`／`_tips_probe_rt` 各自独立。
        ("no_mismerge", ("_rt", "_rt_confront_010101", "_rt_d5", "_rt_d3",
                         "_storage_shot_fixed", "_tips_probe_rt"), (), 0,
         ("\u2713 _rt ", "\u2713 _rt_confront ", "\u2713 _rt_d5 ",
          "\u2713 _rt_d3 ", "\u2713 _storage_shot ", "\u2713 _tips_probe_rt ")),
    ]

    fails = []
    for name, dirs, files, want_rc, want_txt in cases:
        root = os.path.join(tmp, name)
        if dirs is None:
            root = os.path.join(tmp, name, "_does_not_exist")   # 故意不存在
        else:
            build(root, dirs, files or ())
        rc, out = run(root)
        # want_txt 可为 str（1 个子串）或 tuple（**全部**须命中）⇒ 家族名逐个点名
        want_list = ([] if want_txt is None
                     else [want_txt] if isinstance(want_txt, str) else list(want_txt))
        ok_rc = (rc == want_rc)
        ok_txt = all(s in out for s in want_list)
        label = "、".join(want_list) or "—"
        print("   %s %-12s rc=%d(期望 %d)  命中「%s」%s"
              % ("✅" if (ok_rc and ok_txt) else "❌", name, rc, want_rc,
                 label, "" if ok_txt else "  ⛔ 未命中"))
        if not (ok_rc and ok_txt):
            fails.append(name)
            for line in out.splitlines():
                if "RESULT" in line or "❌" in line or "沙箱候选" in line:
                    print("        ↳ %s" % line.strip()[:100])

    # 追加：真实仓库必须 rc=0（当前已清理干净；若此处红＝真堆积，不是对照缺陷）
    print("\n   —— 真实仓库快检（⛔ 不是对照，只报读数）——")
    rc_real, out_real = run(os.path.join(REPO, "tests"))
    for line in out_real.splitlines():
        if line.startswith("枚举") or line.startswith("RESULT"):
            print("   %s" % line)

    # ⑪ family_sync：门禁族 key 与清理器族 key 必须**逐字一致**（判据 35zn 第 ④ 条）
    ok_sync, sync_detail = family_sync()
    print("   %s %-12s %s"
          % ("✅" if ok_sync else "❌", "family_sync", sync_detail))
    if not ok_sync:
        fails.append("family_sync")

    total = len(cases) + 1
    print("\n" + "=" * 78)
    if fails:
        print("OVERALL: FAIL  （%d/%d 对照不符：%s）⇒ 主器可能已失效"
              % (len(fails), total, "、".join(fails)))
        print("=" * 78)
        return 1
    print("OVERALL: PASS  （%d/%d 对照全部符合：时间戳堆积能报 · **stale 改名残留能报** · "
          "每族一份不误伤 · 文件与非沙箱目录不计入 · root 缺失判 rc=2 · "
          "门禁与清理器族口径一致）" % (total, total))
    print("   真实仓库 tests/ 现值：rc=%d（0＝当前干净）" % rc_real)
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
