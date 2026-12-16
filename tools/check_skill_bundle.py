# -*- coding: utf-8 -*-
"""tools/check_skill_bundle.py —— `.dsh/skills/` 加载器可加载性门禁（Python 外壳 · 2026-10-28 登记）

## 为什么要有这一层（判据 35ki 同族：登记 ≠ 有人跑）
本体是 `tools/_verify_dsh_skills.cjs`（Node 器，复刻 DSH `app.asar` 里 skill 加载器的规则：
`<name>/SKILL.md` 目录束 ＋ kebab-case `name` ＋ 非空 `description` ＋ 双解析器一致）。
它此前**只能手工跑** ⇒ 实测结果：它已经红了几天没人知道（`e1-outro-expander` 退役后
目录里只剩 `.trash`，器把「退役残渣」误判成「缺 SKILL.md」红线，一直挂着）。

而 `tools/run_checks.py:239` 的调用形态是 `cmd = [PY, path] + list(entry.get("args") or [])`
（`PY`＝`sys.executable`）⇒ **只跑 .py**，`.cjs` 无法直接登记。所以本文件只做三件事：
「转调 node ／ 退出码映射 ／ 读数透出」，⛔ **不复制判定逻辑**（单点判据，
先例＝`check_hc_click_probe.py` 之于 `tests/_hc_click_probe.py`）。

## 退出码（判据 35st：缺依赖不算违规）
  · .cjs 0 ⇒ 0 通过
  · .cjs 1 ⇒ 1 有违规（回显不通过名单，点名到目录 ＋ 原因）
  · .cjs 3 ⇒ 3 环境不满足（找不到 node ／ yaml 库加载失败）⇒ 登记表 `env_rc: [3]`，
    判 ENV、⛔ 不计 FAIL、⛔ 不拦退出码
  · 其它 rc／超时／转调异常／**输出里没有「=== 结果: a/b 通过」摘要行**
    ⇒ 1（⛔ 不静默绿：器没给可核对的读数，就当它失效，不许 rc=0）

## 口径（与 .cjs 一致 · Lead 2026-10-28 定）
分母只算**真校验过**的目录；「只剩 `.trash`／`.bak_x` 等 dot 开头本地态」的退役残渣
**单列跳过、不计不通过、也不进分母** —— 但⛔ 不许静默：跳过数与名单每次都必须露出
（本项目铁律：打了勾不等于器有效／不可恒绿）。

## 已知盲区（诚实披露，⛔ 别当已覆盖）
  · 只验「加载器能不能装载」，⛔ 不验 skill 正文写得好不好、指针是否幽灵（另由
    `check_skill_sync.py` 一族管）。
  · `.cjs` 的 BASE 默认真实 `.dsh/skills`；本外壳支持 `DSH_SKILLS_BASE` 覆盖，
    阳性对照 `ctrl_skill_bundle.py` 靠它造 `%TEMP%` 夹具（⛔ 不靠真实目录自证器有效）。

跑法：`python tools/check_skill_bundle.py`（约 0.6–1.5 s；⛔ 不写工作区，判据 35fw）
阳性对照：`python tools/ctrl_skill_bundle.py`（3 段：全合法／退役残渣／真红）
"""
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 🔴 集成约束（本项目 `check_encoding_guard` 核 D／E）：spawn 子进程前模块级把 IO 定成 UTF-8；
#    父端 `subprocess.run(...)` 又显式给 `encoding=`（否则按本机 cp936 解码 ⇒ mojibake）。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VERIFIER = os.path.join(HERE, "_verify_dsh_skills.cjs")
SKILLS_DEFAULT = os.path.join(ROOT, ".dsh", "skills")
TIMEOUT = 180

# .cjs 的输出契约（改 .cjs 的打印格式必须同步改这里，⛔ 别让它静默退化成「无摘要」）
_RE_SUMMARY = re.compile(r"=== 结果: (\d+)/(\d+) 通过")
_RE_OTHER_SKIP = re.compile(r"另跳过 (\d+) 个退役残渣")
_RE_SKIPLIST = re.compile(r"^跳过（退役残渣）: (\d+) 个 -> (.*)$", re.M)
_RE_BAD = re.compile(r"^ {2}!! (\S+) -> (.*)$", re.M)


def _banner(base):
    print("check_skill_bundle：.dsh/skills/ 下每个 skill 目录能否被 DSH 加载器加载")
    print("  本体：tools/_verify_dsh_skills.cjs（Node；本器只转调，⛔ 不复制判定逻辑）")
    print("  skills 根：%s" % base)
    print("  口径：分母只算真校验过的目录；退役残渣单列跳过（⛔ 不许静默）")


def _env_out(msg):
    print("ENV %s" % msg)
    print("NOTE: 环境不满足不算违规（判据 35st）——装好 node／yaml 库后复跑即可")
    print("RESULT: ENV（%s）" % msg)
    return 3


def main(argv):
    if any(a in ("-h", "--help") for a in argv):
        print("用法: python tools/check_skill_bundle.py")
        print("  转调 `node tools/_verify_dsh_skills.cjs`，校验 .dsh/skills/<name>/SKILL.md")
        print("  是否满足 DSH 加载器规则（目录束 ／ kebab-case name ／ description 非空 ／ 双解析器一致）。")
        print("  环境变量 DSH_SKILLS_BASE 可指向别的 skills 根（阳性对照用；⛔ 生产别设）。")
        print("退出码: 0 通过 ｜ 1 有违规 ｜ 3 环境不满足（缺 node 或 yaml 库）")
        return 0

    base = os.environ.get("DSH_SKILLS_BASE") or SKILLS_DEFAULT
    _banner(base)

    if not os.path.isdir(base):
        print("FAIL skills 根不存在：%s" % base)
        print("      （目录被删／路径写错 ⇒ ⛔ 不能当「没东西可查」静默通过）")
        print("RESULT: FAIL（skills 根不存在）")
        return 1
    if not os.path.isfile(VERIFIER):
        return _env_out("找不到验证器 %s" % VERIFIER)

    try:
        r = subprocess.run(["node", VERIFIER], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=TIMEOUT)
    except FileNotFoundError:
        return _env_out("PATH 里找不到 node ⇒ .cjs 无法执行")
    except subprocess.TimeoutExpired:
        print("FAIL .cjs 超过 %ss 未返回（挂死／等输入）" % TIMEOUT)
        print("RESULT: FAIL（超时 %ss）" % TIMEOUT)
        return 1
    except Exception as e:
        print("FAIL 转调 .cjs 异常：%r" % (e,))
        print("RESULT: FAIL（转调异常）")
        return 1

    out = (r.stdout or "").replace("\r\n", "\n").strip()
    err = (r.stderr or "").replace("\r\n", "\n").strip()
    print("--- .cjs 输出开始 ---")
    for line in (out.split("\n") if out else []):
        print("  " + line)
    if err:
        for line in err.split("\n"):
            print("  [stderr] " + line)
    print("--- .cjs 输出结束（rc=%d）---" % r.returncode)

    # 🔴 2026-12-16 修误判：rc=3 是 .cjs 的「环境不满足」契约——loadLib 在打印摘要行**之前**
    #    就 process.exit(3)，所以「无摘要行」检查若排在前面，缺 yaml 库会被报成 FAIL 而不是 ENV
    #    （与本文档退出码口径、判据 35st 及登记表 env_rc:[3] 都相悖）。⇒ rc=3 先走 _env_out。
    if r.returncode == 3:
        return _env_out(".cjs rc=3（yaml／js-yaml 加载失败，见上方 stderr）")

    m = _RE_SUMMARY.search(out)
    if not m:
        print("FAIL .cjs 输出里没有「=== 结果: a/b 通过」摘要行")
        print("      ⇒ 读数不可核对，按「器失效」处理（⛔ 不静默绿；判据 35jm 恒绿不可信）")
        print("RESULT: FAIL（无结果摘要行，rc=%d）" % r.returncode)
        return 1

    passed, checked = int(m.group(1)), int(m.group(2))
    skipped = 0
    names = ""
    ms = _RE_SKIPLIST.search(out)
    if ms:
        skipped = int(ms.group(1))
        names = ms.group(2).strip()
    else:
        ms = _RE_OTHER_SKIP.search(out)
        if ms:
            skipped = int(ms.group(1))

    rc = r.returncode
    if rc == 0:
        if checked <= 0:
            print("FAIL 一个目录都没真校验（checked=0）⇒ ⛔ 不能报 PASS（判据 35ny 射程自检）")
            print("RESULT: FAIL（0 个目录被真校验）")
            return 1
        print("NOTE: 守住了「目录束 SKILL.md 存在 ＋ kebab-case name ＋ description 非空 ＋ 双解析器一致」")
        print("RESULT: PASS（skill %d 个｜退役残渣跳过 %d%s）"
              % (checked, skipped, ("：" + names) if names else ""))
        return 0
    if rc == 1:
        bad = _RE_BAD.findall(out)
        n_bad = len(bad) if bad else max(checked - passed, 1)
        detail = ("、".join("%s(%s)" % (n, why) for n, why in bad)
                  if bad else "（无名单行，详见上方 .cjs 输出）")
        print("NOT OK 真校验 %d 个里有 %d 个不通过（另有 %d 个退役残渣跳过、未校验）"
              % (checked, n_bad, skipped))
        print("RESULT: FAIL（不通过 %s）" % detail)
        return 1

    print("FAIL .cjs 退出码 %d 不在映射表里（只认 0 通过／1 违规／3 环境）" % rc)
    print("RESULT: FAIL（非预期 rc=%d）" % rc)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
