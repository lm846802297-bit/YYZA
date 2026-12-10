#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""创建空的 Ren'Py persistent 文件。"""
import pickle
import zlib


class Persistent:
    """空的 persistent 对象，所有 _seen_* 属性初始化为 dict。"""
    def __init__(self):
        self._version = "0.1.0"
        self._seen_ever = {}
        self._seen_images = {}
        self._seen_audio = {}
        self._seen_translates = {}
        self._changed = {
            "_preferences": 0,
            "_seen_ever": 0,
            "_chosen": 0,
            "_seen_audio": 0,
            "_seen_translates": 0,
        }
        self.max_layer_ever = None
        self.achieved_endings = None
        self.n6_seen = None
        self.week_ever_reached = None
        self.locked_features = None
        self._gui_preference = None
        self._gui_preference_default = None


def create_empty_persistent():
    """创建空的 persistent 文件内容（已压缩）。"""
    p = Persistent()
    data = pickle.dumps(p)
    return zlib.compress(data)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        output = sys.argv[1]
    else:
        output = "empty_persistent"
    data = create_empty_persistent()
    with open(output, "wb") as f:
        f.write(data)
    print(f"Created {output} ({len(data)} bytes)")
