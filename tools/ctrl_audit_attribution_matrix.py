#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_audit_attribution_matrix.py —— audit_attribution_matrix.py 的阳性对照（2026-12-23 QA217）

三段：
  ① 基线：真仓库 ⇒ 期望 rc=0（PASS 项 27／WARN 0／FAIL 0）。
  ② 注入：把矩阵/卡库/文档复制到 %TEMP%，用 YYZA_CHECK_ROOT 指过去：
      A. P1 支点 R16 改回旧号 R08 ⇒ 必须 FAIL 且点名 R08 未落卡；
      B. P2 支点 H31＋R19＋R20 改回旧号 H30＋H20＋R20 ⇒ 必须 FAIL 且点名 H30/H20 未落卡。
  ③ 还原：临时树删除；真仓库四个关键文件 md5 不变。

⛔ 只读真仓库；注入只写 %TEMP%。退出码 0=全过｜1=对照失败。
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit_attribution_matrix.py")
REL_FILES = [
    os.path.join("脚本", "真相圣经", "有翼之暗_嫁祸对矩阵_文件25_20260929.md"),
    os.path.join("脚本", "真相圣经", "有翼之暗_真相圣经_开发版.md"),
    os.path.join("脚本", "真相圣经", "有翼之暗_伪解答库_P系列.md"),
    os.path.join("YYZA", "game", "data", "solution_cards.rpy"),
]
KEY_FILES = [os.path.join(ROOT, rel) for rel in REL_FILES]


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run(root=None):
    env = dict(os.environ)
    env.pop("YYZA_CHECK_ROOT", None)
    if root:
        env["YYZA_CHECK_ROOT"] = root
    p = subprocess.run([sys.executable, "-X", "utf8", CHECKER],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def copy_tree(dst):
    for rel in REL_FILES:
        src = os.path.join(ROOT, rel)
        out = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        shutil.copyfile(src, out)


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def main():
    before = {p: md5(p) for p in KEY_FILES}

    rc0, out0 = run()
    ok0 = (rc0 == 0 and "ATTRIBUTION AUDIT: PASS" in out0
           and "FAIL: 0" in out0 and "PASS 项: 27" in out0)
    print("① 基线    rc=%d  PASS项27=%s  %s" % (
        rc0, "PASS 项: 27" in out0, "PASS" if ok0 else "FAIL"))

    tmp = tempfile.mkdtemp(prefix="yyza_attr_")
    copy_tree(tmp)
    matrix_path = os.path.join(tmp, REL_FILES[0])
    base_matrix = open(matrix_path, encoding="utf-8").read()

    # 注入 A：P1 支点回退旧号 R08（R08 实际是「译名破绽」，不属于 P1）
    old_a = "R16 孪生＋R14 咖啡馆 alibi＋U06"
    new_a = "R08 孪生＋R14 咖啡馆 alibi＋U06"
    if base_matrix.count(old_a) != 1:
        print("⛔ 注入 A 缺失：矩阵中找不到 P1 现行支点文本")
        shutil.rmtree(tmp, ignore_errors=True)
        return 1
    write_text(matrix_path, base_matrix.replace(old_a, new_a, 1))
    rc_a, out_a = run(tmp)
    hit_a = (rc_a == 1 and "FAIL: 1" in out_a
             and "支点 token 未落卡: R08" in out_a)
    print("② 注入A   rc=%d  FAIL1=%s  点名R08=%s  %s" % (
        rc_a, "FAIL: 1" in out_a, "支点 token 未落卡: R08" in out_a,
        "PASS" if hit_a else "FAIL"))

    # 注入 B：P2 支点回退旧号 H30＋H20（现分别属于日纱额发与有马钥匙）
    old_b = "H31＋R19＋R20 香月为夕颜造 alibi"
    new_b = "H30＋H20＋R20 香月为夕颜造 alibi"
    write_text(matrix_path, base_matrix.replace(old_b, new_b, 1))
    rc_b, out_b = run(tmp)
    hit_b = (rc_b == 1 and "支点 token 未落卡: H30, H20" in out_b)
    print("② 注入B   rc=%d  点名H30/H20=%s  %s" % (
        rc_b, "支点 token 未落卡: H30, H20" in out_b,
        "PASS" if hit_b else "FAIL"))

    shutil.rmtree(tmp, ignore_errors=True)

    after = {p: md5(p) for p in KEY_FILES}
    ok2 = before == after
    print("③ 还原    真仓库 md5 %s  %s" % ("不变" if ok2 else "变了！", "PASS" if ok2 else "FAIL"))
    return 0 if (ok0 and hit_a and hit_b and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())