# -*- coding: utf-8 -*-
"""临时诊断：逐像素对比 ON/OFF 与档位差异"""
import os
from PIL import Image
import numpy as np

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_rt_vis", "YYZA", "shots")

def load(fn):
    return np.array(Image.open(os.path.join(S, fn)).convert("RGB")).astype(int)

pairs = [
    ("choice_cb0_s1.0.png", "choice_cb1_s1.0.png", "choice: OFF vs ON @1.0"),
    ("choice_cb1_s0.5.png", "choice_cb1_s1.5.png", "choice: 0.5 vs 1.5 (ON)"),
    ("gene_cb0_s1.0.png", "gene_cb1_s1.0.png", "gene: OFF vs ON @1.0"),
    ("nb_cb0_s1.0.png", "nb_cb1_s1.0.png", "nb: OFF vs ON @1.0"),
    ("f7_cb0_s1.0.png", "f7_cb1_s1.0.png", "f7: OFF vs ON @1.0"),
    ("end_cb0_s1.0.png", "end_cb1_s1.0.png", "end: OFF vs ON @1.0"),
]
for a, b, label in pairs:
    A, B = load(a), load(b)
    diff = int((np.abs(A - B).sum(axis=-1) > 20).sum())
    total = A.shape[0] * A.shape[1]
    print(f"{label}: 差异像素 = {diff} ({diff / total * 100:.2f}%)")