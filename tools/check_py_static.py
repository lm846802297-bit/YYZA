#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/check_py_static.py —— Python 静态筛查器（screen）：F821 / F811 / F601

为什么只挂这三条（2026-10-25 立 · 零假阳性筛查器）：
  现役 tools/*.py（本器默认扫描面，2026-10-28 实测 951 个 .py）在 ruff 0.17.2 下的历史噪音读数：
      F401 unused-import      57 处
      F841 unused-variable    39 处
      F541 f-string-no-placeholder 18 处
    ⇒ 全是历史噪音，且本项目**故意留着**（例如探针脚本刻意保留的 import）。
      把这些挂上去只会把真问题淹掉（判据 35jf：加规则必须同时管漏报与误报）。
  只留「高信号 · 命中即真错」三条：
      F821 undefined-name           引用未定义名 —— 运行时必然 NameError
      F811 redefinition-of-unused    同名重复定义遮蔽 —— 前一个定义被静默丢弃
      F601 repeated-key              字面量重复键（`x in (1, 1)` / dict 键写重）—— 判据必然写错
  基线（2026-10-28 实测，用于「本器是否还有效」的对照组）：
      F821 = 0  ／  F811 = 0  ／  F601 = 0（扫描面 951 个 .py；另有 1 处 F811 按白名单豁免）
    ⇒ F821 恰好 0 ＝ 本器不该有 F821 命中；出现 F821 命中先当**真 bug** 查
      （实证 2026-10-28：命中 `tools/audit_nohu_audio.py:259` 的 `_sys.path.insert`，
       确实是运行时必崩的 NameError，不是风格问题）。
    ⚠️ 这三个数字是**某次实测的快照**，⛔ 别当「永远如此」——每清一处就重测并就地更新（判据 35iu：
      计数别手抄）。原先挂着的「F601 = 2」在 2026-10-28 清账后已归零，本行即那次订正。

🔴 为什么走 `--output-format=concise` ＋ 相对路径（本仓实测的坑，⛔ 别改回 JSON）：
  本仓路径含中文（`有翼之暗开发项目（副本）`）。ruff 的 **JSON** 输出把 filename 按
  控制台 ANSI 代码页（本机 cp936）落字节 ⇒ 父进程按 UTF-8 解出「U+FFFD 一片」，
  拿不到可用路径（实测：JSON 里 filename 已是乱码，⛔ 换解码器救不回）。
  而 **concise** 输出对「传入的相对路径」原样回显 ⇒ 只要 `cwd=<target>` 且传相对路径，
  拿到的就是纯 ASCII 的 `文件:行:列: CODE 消息`，零编码风险。
  另有两个开关不是可选的：
    --no-cache  防止在仓库根生成 `.ruff_cache`（实测会生成，且 `.gitignore` 没覆盖 ⇒ 污染工作区）
    --isolated  让 `--select` 不可被将来出现的 pyproject.toml / ruff.toml 静默改掉（防静默失效）

扫描面（默认）：本脚本所在目录（＝`tools/`）下 `**/*.py`
  排除：`__pycache__` · `.trash` · `.ruff_cache` · `.git` · `node_modules`
        以及任何以 `_archive` 开头的**目录或文件**（归档不参与判定，判据：归档 ≠ 现役）
  ⚠️ 实测参考：`tools/_archive*` 里有 4 处 F821，那是历史归档 ⇒ ⛔ 不进结论。

ruff 定位顺序（判据 35st：缺依赖 ≠ 违规，⛔ 绝不判 FAIL）：
  ① 环境变量 `YYZA_RUFF`（指向 ruff 可执行文件；不存在则告警并继续回退）
  ② `C:\yyza_vendor\venv\Scripts\ruff.exe`（本机仓外 venv 实装 0.17.2）
  ③ `PATH` 里的 `ruff`
  ④ 都没有 ⇒ **rc=3（环境不满足）**，打印已尝试的路径

豁免白名单（2026-10-27 · 判据 35wi）：
  `tools/py_static_allowlist.json` 里登记「已人工复核、确属有意」的命中，本器扣除后不计入合计。
  键＝`file`（相对 `tools/`，正斜杠）＋`code`；⛔ **不锁行号**（行号会随改动漂移 ⇒ 白名单会静默失效）。
  · 每条必填 `reason`（一句话说明为什么不是 bug）与 `since`（登记日期）。
  · 白名单只用于「历史既存点」——⛔ 不用来盖新写代码的命中（判据 35vw 白名单口径）。
  · 失效条目（登记了但当前无命中）会打印 `NOTE: 白名单失效 …`，请顺手删掉，别攒成第二个 .trash。

退出码（全项目统一语义）：
  0 ＝ 零命中
  1 ＝ 有命中（逐条点名；配合 checkers.json 的 review_rc 作 REVIEW，不阻断门禁）
  2 ＝ 没查到（扫描面为空 / `--target` 不是目录）—— ⛔ 不是违规
  3 ＝ 环境不满足（ruff 缺失 / ruff 自身内部错误 / 命令行参数错）—— ⛔ 不是违规

用法：
  python tools/check_py_static.py                  # 扫 tools/**/*.py
  python tools/check_py_static.py --quiet          # 只打汇总计数（明细省掉）
  python tools/check_py_static.py --limit 10       # 明细只列前 10 条（计数仍给全量）
  python tools/check_py_static.py --target <目录>  # 改扫描面（阳性对照 ctrl_check_py_static.py 用）
  YYZA_RUFF=<ruff路径> python tools/check_py_static.py

配套阳性对照：`tools/ctrl_check_py_static.py`（项目惯例：新器必配 ctrl_*，判据 35u / 35pe）。
"""
import os
import re
import shutil
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
# 默认扫描面＝本脚本所在目录（tools/）。--target 可覆盖（供阳性对照注入样本）。
DEFAULT_TARGET = HERE

RULES = ("F821", "F811", "F601")

RULE_DESC = {
    "F821": "undefined-name（引用未定义名 ⇒ 运行时必 NameError）",
    "F811": "redefinition-of-unused（重复定义遮蔽前一个定义）",
    "F601": "repeated-key（字面量重复键 / `in (1, 1)`）",
}

EXCLUDE_DIRS = frozenset({
    "__pycache__", ".trash", ".ruff_cache", ".git", ".hg", ".svn", "node_modules",
})
# 归档前缀：目录与文件都排除（`_archive_bak_*` / `_archive_products_*` / `_archive_baks_*.py` …）
EXCLUDE_PREFIXES = ("_archive",)

DEFAULT_RUFF_CANDIDATES = (
    r"C:\yyza_vendor\venv\Scripts\ruff.exe",
)

CHUNK = 200          # 每次 ruff 调用的文件数（Windows 命令行长度上限的安全余量）
TIMEOUT_S = 600

# 豁免白名单（判据 35wi）：键＝(相对 tools/ 的路径, ruff 规则码)，⛔ 不含行号。
ALLOWLIST = os.path.join(HERE, "py_static_allowlist.json")

USAGE = "用法: python tools/check_py_static.py [--target 目录] [--quiet] [--limit N]"

# concise 行格式：`路径:行:列: F821 消息`（可修复项形如 `F811 [*] 消息`）
CONCISE_RE = re.compile(
    r"^(?P<path>.+?):(?P<row>\d+):(?P<col>\d+): "
    r"(?P<code>[A-Z]{1,3}\d{2,4}) (?:\[\*\] )?(?P<msg>.*)$"
)


# ---------------------------------------------------------------- 参数
def _parse_args(argv):
    """返回 (opts, err)。err 为 None 表示正常；"--help" 表示请求帮助。"""
    opts = {"target": None, "quiet": False, "limit": 0}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            return None, "--help"
        if a in ("-q", "--quiet"):
            opts["quiet"] = True
        elif a == "--target" or a.startswith("--target="):
            if "=" in a:
                opts["target"] = a.split("=", 1)[1]
            else:
                i += 1
                if i >= len(argv):
                    return None, "--target 缺少参数"
                opts["target"] = argv[i]
        elif a == "--limit" or a.startswith("--limit="):
            if "=" in a:
                raw = a.split("=", 1)[1]
            else:
                i += 1
                if i >= len(argv):
                    return None, "--limit 缺少参数"
                raw = argv[i]
            try:
                opts["limit"] = int(raw)
            except ValueError:
                return None, "--limit 需要整数：%r" % (raw,)
            if opts["limit"] < 0:
                return None, "--limit 不能为负：%d" % opts["limit"]
        elif a.startswith("-"):
            return None, "未知参数：%s" % a
        elif opts["target"] is None:
            opts["target"] = a        # 位置参数＝扫描目标（等价 --target）
        else:
            return None, "多余参数：%s" % a
        i += 1
    return opts, None


# ---------------------------------------------------------------- ruff 定位
def find_ruff():
    """按 YYZA_RUFF → 本机仓外 venv → PATH 的顺序定位 ruff。

    返回 (exe 或 None, tried 列表, warn 列表, err 字符串或 None)。
    """
    tried = []
    warn = []

    env = os.environ.get("YYZA_RUFF", "").strip()
    if env:
        tried.append("环境变量 YYZA_RUFF = %s" % env)
        if os.path.isfile(env):
            return env, tried, warn, None
        warn.append("YYZA_RUFF 指向的 ruff 不存在：%s（已按回退顺序继续查找）" % env)

    for cand in DEFAULT_RUFF_CANDIDATES:
        tried.append(cand)
        if os.path.isfile(cand):
            return cand, tried, warn, None

    which = shutil.which("ruff")
    tried.append("PATH 中的 ruff")
    if which:
        return which, tried, warn, None

    return None, tried, warn, "找不到 ruff（判据 35st：缺依赖＝环境不满足，⛔ 不是违规）"


def ruff_version(exe):
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, timeout=120)
    except Exception:
        return "未知"
    txt = r.stdout.decode("utf-8", "replace").strip()
    return txt or "未知"


# ---------------------------------------------------------------- 扫描面
def _skip_name(name):
    if name in EXCLUDE_DIRS:
        return True
    for pre in EXCLUDE_PREFIXES:
        if name.startswith(pre):
            return True
    return False


def iter_py_files(target):
    """枚举 target 下的 *.py（相对路径、`/` 分隔、已排序）。"""
    files = []
    for dirpath, dirnames, filenames in os.walk(target):
        dirnames[:] = sorted(d for d in dirnames if not _skip_name(d))
        for fn in sorted(filenames):
            if not fn.endswith(".py"):
                continue
            if _skip_name(fn):
                continue
            full = os.path.join(dirpath, fn)
            files.append(os.path.relpath(full, target).replace("\\", "/"))
    files.sort()
    return files


# ---------------------------------------------------------------- 跑 ruff
def _parse_concise(text):
    out = []
    for line in text.splitlines():
        m = CONCISE_RE.match(line.strip("\r"))
        if not m:
            continue
        code = m.group("code")
        if code not in RULES:
            continue
        path = m.group("path").replace("\\", "/")
        while path.startswith("./"):
            path = path[2:]
        out.append({
            "path": path,
            "row": int(m.group("row")),
            "col": int(m.group("col")),
            "code": code,
            "msg": m.group("msg").strip(),
        })
    return out


def run_ruff(exe, files, target):
    """返回 (results, err)。err 非 None ⇒ 环境类失败（→ rc=3），⛔ 不当违规。"""
    results = []
    for start in range(0, len(files), CHUNK):
        chunk = files[start:start + CHUNK]
        cmd = [exe, "check", "--select", ",".join(RULES),
               "--output-format=concise", "--no-cache", "--isolated"] + chunk
        try:
            r = subprocess.run(cmd, cwd=target, capture_output=True, timeout=TIMEOUT_S)
        except OSError as exc:
            return results, "调用 ruff 失败：%s" % exc
        except subprocess.TimeoutExpired:
            return results, "ruff 超时（> %d 秒，扫描面过大？）" % TIMEOUT_S
        if r.returncode not in (0, 1):
            # ruff rc=2 是它自己的内部错误（不是代码违规）⇒ 转成环境类失败
            err = r.stderr.decode("utf-8", "replace").strip()
            tail = err[-800:] if err else "（stderr 为空）"
            return results, "ruff 自身内部错误 rc=%d（⛔ 不是代码违规）：\n%s" % (
                r.returncode, tail)
        results.extend(_parse_concise(r.stdout.decode("utf-8", "replace")))
    return results, None


def _display_path(target, rel):
    """明细里显示的路径：优先相对当前工作目录（默认跑＝`tools/xxx.py`）。"""
    full = os.path.normpath(os.path.join(target, rel))
    try:
        rel_cwd = os.path.relpath(full, os.getcwd())
    except ValueError:
        return full.replace("\\", "/")
    if rel_cwd.startswith(".."):
        return full.replace("\\", "/")
    return rel_cwd.replace("\\", "/")


def _show(value):
    """Windows 控制台 fallback：极端情况下把不可编码字符换成 '?'（⛔ 不许因此崩）。"""
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        value.encode(enc)
        return value
    except (UnicodeEncodeError, LookupError):
        return value.encode(enc, "replace").decode(enc, "replace")


def _allow_key(target, path):
    """白名单键：相对 `tools/` 的正斜杠路径（`tools/` 外的文件退化为绝对路径）。

    ⚠️ ruff 回显的是**相对 target** 的路径（cwd=target），⛔ 不能直接拿来做 relpath——
    那样会被当成「相对当前工作目录」解析而落空（实测：白名单整表失效、还误报「条目失效」）。
    """
    if not os.path.isabs(path):
        path = os.path.join(target, path)
    try:
        rel = os.path.relpath(path, HERE)
    except ValueError:
        return os.path.abspath(path).replace("\\", "/")
    if rel.startswith(".."):
        return os.path.abspath(path).replace("\\", "/")
    return rel.replace("\\", "/")


def load_allowlist(path=ALLOWLIST):
    """读白名单 ⇒ ({(file, code): entry}, err)。⛔ 缺失＝空表（不是错误）。"""
    if not os.path.exists(path):
        return {}, None
    try:
        import json
        raw = json.loads(io_open_utf8(path))
    except Exception as exc:
        return {}, "白名单解析失败（%s）：%r" % (path, exc)
    entries = raw.get("allow") if isinstance(raw, dict) else raw
    out = {}
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        # 判据 35kn：⛔ 不用 lstrip("./") —— 字符集剥离会吃掉 `.workbuddy/…` 的前导点，
        # 使这类白名单条目永远对不上 `_allow_key()` 产出的相对路径（= 静默失效）。
        f = str(e.get("file", "")).replace("\\", "/")
        while f.startswith("./"):
            f = f[2:]
        code = str(e.get("code", ""))
        if not f or code not in RULES:
            continue
        out[(f, code)] = e
    return out, None


def io_open_utf8(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


# ---------------------------------------------------------------- 主流程
def main(argv):
    opts, err = _parse_args(argv)
    if err == "--help":
        print(USAGE)
        print("")
        print("只挂高信号三条：" + " / ".join("%s %s" % (c, RULE_DESC[c]) for c in RULES))
        print("退出码：0=零命中 1=有命中 2=没查到 3=环境不满足")
        return 0
    if err:
        print("⛔ %s" % err)
        print(USAGE)
        return 3

    target = os.path.abspath(opts["target"] or DEFAULT_TARGET)
    if not os.path.isdir(target):
        print("⛔ 扫描目标不是目录：%s" % target)
        print("   ⇒ rc=2（没查到；⛔ 不是违规）")
        return 2

    exe, tried, warn, ferr = find_ruff()
    for w in warn:
        print("⚠️  %s" % w)
    if ferr or not exe:
        print("⛔ %s" % (ferr or "找不到 ruff"))
        print("   已尝试：")
        for t in tried:
            print("     - %s" % t)
        print("   ⇒ rc=3（环境不满足；⛔ 不是违规，判据 35st）")
        return 3

    files = iter_py_files(target)
    if not files:
        print("⛔ 扫描面为空：%s 下没有可检的 .py" % target)
        print("   ⇒ rc=2（没查到；⛔ 不是违规）")
        return 2

    ver = ruff_version(exe)
    counts = {c: 0 for c in RULES}

    print("Python 静态筛查（screen）：%s" % " / ".join(RULES))
    print("ruff    : %s（%s）" % (exe, ver))
    print("扫描面  : %s —— %d 个 .py（已排除 __pycache__ / .trash / _archive*）"
          % (target, len(files)))

    results, rerr = run_ruff(exe, files, target)
    if rerr:
        print("⛔ %s" % rerr)
        print("   ⇒ rc=3（环境不满足；⛔ 不是违规）")
        return 3

    # 去重 + 只留扫描面内的文件（防 ruff 相对路径口径漂移带来幽灵条目）
    known = set(files)
    uniq = {}
    for r in results:
        if r["path"] not in known:
            continue
        key = (r["path"], r["row"], r["col"], r["code"])
        uniq.setdefault(key, r)
    hits = [uniq[k] for k in sorted(uniq)]

    # 豁免白名单（判据 35wi）：扣掉「已人工复核·确属有意」的历史既存点
    allow, aerr = load_allowlist()
    if aerr:
        print("⚠️  %s" % aerr)
    allowed, kept = [], []
    for r in hits:
        key = (_allow_key(target, r["path"]), r["code"])
        (allowed if key in allow else kept).append(r)
    stale = [k for k in allow if not any((_allow_key(target, r["path"]), r["code"]) == k for r in hits)]
    hits = kept
    for r in hits:
        counts[r["code"]] = counts.get(r["code"], 0) + 1

    if hits and not opts["quiet"]:
        limit = opts["limit"]
        shown = hits if limit <= 0 else hits[:limit]
        print("")
        print("── 命中明细（逐条点名 · 文件:行:规则:消息）──")
        for r in shown:
            print("%s:%d:%s: %s" % (_display_path(target, r["path"]), r["row"],
                                    r["code"], _show(r["msg"])))
        if limit > 0 and len(hits) > limit:
            print("…… 其余 %d 条已省略（`--limit 0` 看全部）" % (len(hits) - limit))

    print("")
    print("── 汇总 ──")
    for code in RULES:
        print("%-5s : %d 处    %s" % (code, counts.get(code, 0), RULE_DESC[code]))
    print("合计  : %d 处（扫描面 %d 个 .py）" % (len(hits), len(files)))
    if allowed:
        print("豁免  : %d 处（白名单 tools/py_static_allowlist.json，均已人工复核）" % len(allowed))
        for r in allowed:
            e = allow.get((_allow_key(target, r["path"]), r["code"]), {})
            print("   · %s:%d %s —— %s" % (_display_path(target, r["path"]), r["row"],
                                             r["code"], e.get("reason", "（无 reason，请补）")))
    for k in sorted(stale):
        print("NOTE: 白名单失效（登记了但当前零命中，请删条目）：%s %s" % (k[0], k[1]))

    if not hits:
        if allowed:
            print("✅ 零命中（另有 %d 处命中已按白名单豁免）⇒ rc=0" % len(allowed))
        else:
            print("✅ 零命中 ⇒ rc=0")
        return 0
    print("⚠️  有命中 ⇒ rc=1（REVIEW 级：逐条人工复核，⛔ 不是门禁红；"
          "F821 命中一律先当真 bug 查）")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
