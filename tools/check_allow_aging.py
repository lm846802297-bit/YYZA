# -*- coding: utf-8 -*-
"""check_allow_aging.py ——「放行表（allowlist／exempt／waive）是不是在悄悄老化」筛查器（screen · 非门禁）。

🔴 定位：豁免/放行表天生是「当时判定合规」的快照。表放久了会出现三种腐烂：
  ① **超期**：判定日期（`checked`）距今 > `MAX_AGE_DAYS`，读数早就不可信；
  ② **失效**：条目指向的文件已经不存在（登记还在，被豁免的东西没了）；
  ③ **未登记**：仓库里又冒出一张新的放行表，没有任何人给它判定日期。

本器只报读数、⛔ 不改任何表、⛔ 不判业务对错（那是各器自己的事），与 `check_scale_claims.py`
的「白名单老化」是同一范式在**全部放行表**上的推广（判据 35wu）。

用法：
    python tools/check_allow_aging.py             # 逐表读数（默认）
    python tools/check_allow_aging.py --quiet     # 只打汇总行
    python tools/check_allow_aging.py --strict    # 缺 checked 也算问题（rc=1）
    python tools/check_allow_aging.py --stamp-owner  # 把当前会话号盖进 sidecar（reviewed_by_session）
    python tools/check_allow_aging.py --root <目录>  # 供阳性对照指向夹具

退出码：0＝全部已登记且无超期/失效｜1＝有未登记表、超期条目或失效条目｜2＝一张放行表都没找到。
④ **失责**（2026-11-03 补 · 主人 m01068 第③条）：`owner`／`reviewed_by_session` 缺失 ⇒ 报读数，
   `--strict`（收尾档由 run_checks 自动带）时计入 rc=1；`--stamp-owner` 自动盖会话号。
⑤ **未登记 ⇒ 直接给可粘贴片段**（2026-11-03 补 · 主人 m01230 第③条）：非 `--quiet` 时打印
   整块 `tables` 片段（含当天日期，`why`／`owner` 留空待填），把「发现 → 登记」压成一次复制。
判据：表格里的「判定日期」必须能过期——否则「放行」的下一步就是恒绿（35wu）。
"""
import glob
import io
import json
import os
import sys
from datetime import date

if sys.stdout.encoding is None or "utf" not in (sys.stdout.encoding or "").lower():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                    # noqa: BLE001
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGING_REL = "tools/allow_aging.json"
MAX_AGE_DAYS = 30
# 表内「条目容器」的候选键（不同器历史上用了不同名字）
ENTRY_KEYS = ("entries", "allow", "exemptions", "waive", "waiver", "list")
# 已有独立老化器的表 → 本器不再重复度量（避免双份读数打架）
OWN_AGING = ("tools/scale_claims_allow.json",)
PATH_KEYS = ("path", "file", "script", "target")
CHECK_EXTS = (".rpy", ".md", ".py", ".json", ".rpyc")


def session_tag():
    """当前 DSH 会话号的短标识（供 sidecar 记录「这一轮是谁复核的」· 判据 35wu·补）。

    🔴 为什么要它：`checked` 只回答「什么时候复核的」，不回答「谁该为这条登记负责」。
       下次它超期/失效时，人得先知道找谁 ⇒ owner＋会话号一起落 sidecar（自动带）。
    """
    sid = os.environ.get("DSH_SESSION_ID", "") or ""
    if not sid:
        return ""
    return (sid.split("-")[-1] if "-" in sid else sid)[:8]


def missing_owner(root, aging=None, tables=None):
    """已登记但缺 owner／reviewed_by_session 的表（失责追踪的读数，⛔ 不判对错）。"""
    aging = load_aging(root)[0] if aging is None else aging
    tables = discover(root) if tables is None else tables
    out = []
    for rel in tables:
        meta = aging.get(rel)
        if not isinstance(meta, dict):
            continue
        if not str(meta.get("owner", "")).strip() or not str(meta.get("reviewed_by_session", "")).strip():
            out.append(rel)
    return out


def stamp_owner(root, tag=None):
    """把当前会话号写进 sidecar 的 `reviewed_by_session`（⛔ 只加这一个字段，不动 checked/why）。"""
    tag = tag or session_tag() or "unknown"
    path = os.path.join(root, AGING_REL)
    raw = io.open(path, encoding="utf-8-sig", newline="").read()   # utf-8-sig：容忍 BOM（PS 写过的 JSON 常带）
    crlf = "\r\n" in raw
    data = json.loads(raw.replace("\r\n", "\n"))
    tbl = data.get("tables", {})
    changed = []
    for rel in discover(root):
        if rel in tbl and isinstance(tbl[rel], dict):
            need = False
            if not str(tbl[rel].get("owner", "")).strip():
                # 🔴 判据 35wu·补：只盖会话号不够——缺 owner 时连「谁负责」一起补，
                #    否则 `缺 owner` 读数照旧红（实测踩过：盖章后 strict 仍 rc=1）。
                tbl[rel]["owner"] = "lead " + tag
                need = True
            if tbl[rel].get("reviewed_by_session") != tag:
                tbl[rel]["reviewed_by_session"] = tag
                need = True
            if need:
                changed.append(rel)
    if not changed:
        return [], tag
    txt = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    # 🔴 判据 35hz／35ia：本仓脚本写盘**必须**走 wb_io.write_checked（自查＋备份＋原子写＋回滚）。
    #    ⛔ 别用 io.open(..., "w")——check_write_guard 会按「写盘特征」点名，且那样没有回滚。
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import wb_io                                          # noqa: PLC0415
    wb_io.write_checked(path, txt, "\r\n" if crlf else "\n", backup_tag="allowaging",
                        must_contain=('"reviewed_by_session"',))
    return changed, tag


def discover(root):
    """找出所有放行表（相对路径，含子目录 tools/ 下）。"""
    pats = ["tools/*allowlist*.json", "tools/*_exempt*.json", "tools/*allow*.json",
            "tools/*waive*.json"]
    seen, out = set(), []
    for pat in pats:
        for p in glob.glob(os.path.join(root, pat)):
            rel = os.path.relpath(p, root).replace("\\", "/")
            if ".bak" in rel or rel in seen:
                continue
            if rel == AGING_REL or rel in OWN_AGING:
                continue
            seen.add(rel)
            out.append(rel)
    return sorted(out)


def entries_of(data):
    """返回 (容器名, [(key, entry)])。dict 型表把非 `_` 开头的键当条目。"""
    if isinstance(data, list):
        return "list", [(str(i), e) for i, e in enumerate(data)]
    if not isinstance(data, dict):
        return "?", []
    for k in ENTRY_KEYS:
        v = data.get(k)
        if isinstance(v, list):
            return k, [(str(i), e) for i, e in enumerate(v)]
        if isinstance(v, dict):
            return k, list(v.items())
    pairs = [(k, v) for k, v in data.items()
             if str(k).find(".") > 0 or (not str(k).startswith("_") and isinstance(v, (dict, list)))]
    return "(顶层键)", pairs


def _age_days(raw):
    """checked 距今天数；缺/坏 ⇒ None（＝按超期处理）。"""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return (date.today() - date.fromisoformat(raw.strip())).days
    except ValueError:
        return None


def stale_entry(entry, root):
    """条目指向的文件已不存在 ⇒ 失效。只认明确的路径类键，⛔ 不猜。"""
    if isinstance(entry, list):
        vals = [v for v in entry if isinstance(v, str)]
    elif isinstance(entry, dict):
        vals = [v for k, v in entry.items() if str(k).lower() in PATH_KEYS
                and isinstance(v, str)]
    else:
        vals = []
    for v in vals:
        s = v.strip().replace("\\", "/")
        if not s or "*" in s or "?" in s or "<" in s:
            continue
        if not s.lower().endswith(CHECK_EXTS):
            continue
        # 各表路径基准不统一（多数相对仓库根，`py_static_allowlist` 相对 tools/）
        if not any(os.path.exists(os.path.join(root, base, s))
                   for base in ("", "tools")):
            return s
    return ""


def load_aging(root):
    p = os.path.join(root, AGING_REL)
    if not os.path.exists(p):
        return {}, "（无 sidecar：所有表都算未登记）"
    try:
        # utf-8-sig：容忍 BOM（PS 写过的 JSON 常带；⛔ 用 utf-8 会判成 sidecar 解析失败）
        d = json.load(io.open(p, encoding="utf-8-sig"))
    except Exception as e:                               # noqa: BLE001
        return {}, "⚠️ sidecar 解析失败：%s" % e
    tbl = d.get("tables", d) if isinstance(d, dict) else {}
    return (tbl if isinstance(tbl, dict) else {}), ""


def register_snippet(rels, today=None):
    """把「未登记的表」渲染成**可直接粘贴**进 sidecar 的 `tables` 片段（发现 → 登记压成一次复制）。

    🔴 为什么要它：本条读数只回答「谁没登记」，人手抄表名进 JSON 既慢又容易抄错路径
       （路径写成 `tools\\x.json` 或漏掉 `tools/` 前缀 ⇒ 下次照样判未登记）。片段里
       `why`／`owner` 故意留空并带当天日期：日期可省事，**责任与理由⛔ 不许省**（35wu·补2）。
    """
    today = today or date.today().isoformat()
    out = ["{"]
    for i, rel in enumerate(rels):
        out.append('  "%s": { "checked": "%s", "why": "", "owner": "" }%s'
                   % (rel, today, "," if i < len(rels) - 1 else ""))
    out.append("}")
    return "\n".join(out)


def audit(root, strict=False):
    aging, note = load_aging(root)
    tables = discover(root)
    rows, unregistered, overdue, stale = [], [], [], []
    for rel in tables:
        meta = aging.get(rel, {})
        if not rel in aging:
            unregistered.append(rel)
        checked = meta.get("checked", "") if isinstance(meta, dict) else ""
        try:
            # 🔴 utf-8-sig：本仓 JSON 常由 PowerShell `Set-Content`/`Out-File -Encoding utf8` 产出（带 BOM）
            #    ⇒ 用 utf-8 读会 JSONDecodeError，把好表误报成「解析失败」（2026-11-03 实测踩）。
            data = json.load(io.open(os.path.join(root, rel), encoding="utf-8-sig"))
        except Exception as e:                            # noqa: BLE001
            rows.append((rel, "?", 0, 0, 0, "⚠️ 解析失败 %s" % str(e)[:40]))
            continue
        cname, pairs = entries_of(data)
        n = len(pairs)
        n_checked = 0
        n_over = 0
        n_stale = 0
        for key, ent in pairs:
            age = _age_days(ent.get("checked") if isinstance(ent, dict) else None)
            if age is None and isinstance(ent, dict):
                age = _age_days(checked)          # 条目没写就继承表级 checked
            if age is not None:
                n_checked += 1
                if age > MAX_AGE_DAYS:
                    n_over += 1
                    overdue.append((rel, str(key), age))
            miss = stale_entry(ent, root)
            if miss:
                n_stale += 1
                stale.append((rel, str(key), miss))
        rows.append((rel, cname, n, n_checked, n_over, n_stale))
    parse_fail = [r for r in rows if r[1] == "?"]
    # ⛔ 表本身解析不了也是「需要处理的老化项」——别让它只在表格里显一行而 rc=0（那样等于静默）。
    bad = bool(unregistered or overdue or stale or parse_fail)
    if strict:
        bad = bad or any(r[2] > r[3] for r in rows if r[1] != "?")
    return rows, unregistered, overdue, stale, bad, note


def main(argv):
    root = ROOT
    quiet = "--quiet" in argv
    strict = "--strict" in argv
    if "--root" in argv:
        root = argv[argv.index("--root") + 1]

    if "--stamp-owner" in argv:
        changed, tag = stamp_owner(root)
        print("🪪 会话号盖章：%s ⇒ %d 张表写入 reviewed_by_session" % (tag or "(无 DSH_SESSION_ID)", len(changed)))
        for rel in changed[:12]:
            print("   · %s" % rel)
        return 0

    rows, unregistered, overdue, stale, bad, note = audit(root, strict)
    parse_fail = [r for r in rows if r[1] == "?"]          # 表 JSON 本身读不了（含 BOM 以外的坏格式）
    noowner = missing_owner(root)
    if strict and noowner:
        bad = True
    if not rows:
        print("⚠️ 未找到任何放行表（tools/*allowlist*.json ｜ *_exempt*.json ｜ *allow*.json）")
        return 2

    tot = sum(r[2] for r in rows)
    tot_checked = sum(r[3] for r in rows)
    if not quiet:
        print("放行表老化体检  check_allow_aging.py  ｜ ROOT=%s" % root)
        print("=" * 100)
        print("%-40s %-10s %5s %7s %5s %5s" % ("表", "容器", "条目", "有checked", "超期", "失效"))
        print("-" * 100)
        for rel, cname, n, nc, no, ns in rows:
            # 🔴 解析失败行第 6 位是**字符串**说明（不是失效数）——⛔ 别拿 %d 直接格式化它，
            #    那会让「一张坏表」把整个器打成 traceback（2026-11-03 实测踩，rc 语义全丢）。
            if isinstance(ns, str):
                print("%-40s %-10s %5s %7s %5s %s" % (rel[:40], cname[:10], "-", "-", "-", ns))
            else:
                print("%-40s %-10s %5d %7d %5d %5d" % (rel[:40], cname[:10], n, nc, no, ns))
        print("-" * 100)
        if parse_fail:
            print("\n⚠️ 解析失败（表格式坏了 ⇒ 本器读不出条目，⛔ 别当成「没有条目」）：")
            for rel, _c, _n, _nc, _no, msg in parse_fail:
                print("   · %s ｜ %s" % (rel, msg))
        if note:
            print(note)
        if unregistered:
            print("\n⚠️ 未登记（放行表必须先给判定日期，⛔ 不许裸奔）：")
            for rel in unregistered:
                print("   · %s" % rel)
            print("   ⇒ 下面整块可直接粘进 %s 的 `tables`（⛔ 逐表把 why／owner 补上，别留空）：" % AGING_REL)
            print("\n".join("   " + ln for ln in register_snippet(unregistered).splitlines()))
        if noowner:
            print("\n🪪 缺 owner／会话号（判定日期有了，但没说这一轮谁负责复核 ⇒ 超期了不知道找谁）：")
            for rel in noowner[:12]:
                print("   · %s" % rel)
            print("   ⇒ 补 {\"owner\": \"lead\", \"reviewed_by_session\": \"%s\"}，或跑 --stamp-owner 自动盖会话号"
                  % (session_tag() or "<会话号>"))
        if overdue:
            print("\n🕐 超期条目（>%d 天）：" % MAX_AGE_DAYS)
            for rel, key, age in overdue[:12]:
                print("   · %s ｜ %s ｜ 龄 %d 天" % (rel, key, age))
        if stale:
            print("\n⛔ 失效条目（指向的文件已不存在）：")
            for rel, key, miss in stale[:12]:
                print("   · %s ｜ %s ｜ 缺 %s" % (rel, key, miss))

    print("\n汇总: 放行表 %d 张 ｜ 条目 %d ｜ 有 checked %d ｜ 超期 %d ｜ 失效 %d ｜ 未登记 %d ｜ 缺 owner %d ｜ 解析失败 %d"
          % (len(rows), tot, tot_checked, len(overdue), len(stale), len(unregistered), len(noowner), len(parse_fail)))
    if unregistered and quiet:
        print("💡 未登记 %d 张 ⇒ 跑不带 --quiet 取可粘贴的 sidecar 片段（%s）"
              % (len(unregistered), AGING_REL))
    if bad:
        print("⛔ 有需要处理的老化项（见上）" if not quiet else "⛔ 有事（--quiet：跑不带 --quiet 看明细）")
        return 1
    print("✅ 全部放行表已登记、无超期、无失效")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
