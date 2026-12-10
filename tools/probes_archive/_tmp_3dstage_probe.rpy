# -*- coding: utf-8 -*-
# ============================================================================
# 探针结论（2026-11-15 · 已验毕，正文见 vfx.rpy / 参考资料 §二十六）
# ----------------------------------------------------------------------------
# 3D Stage 在 Ren'Py 8.5.3 可用性：**源码级确认全部存在**，无需真机探针。
#   取证（C:/RenPy/renpy-8.5.3-sdk，version = '8.5.3.26051504'）：
#     renpy/display/transform.py:1370  add_property("perspective", any_object, None)
#     renpy/display/transform.py:1365  add_property("matrixtransform", matrix, None)
#     renpy/display/transform.py:1373  add_property("point_to", any_object, None)
#     renpy/display/transform.py:1404  add_property("zpos", float, 0.0)
#     renpy/display/transform.py:1405  add_property("zzoom", bool, False)
#     renpy/display/transform.py:1411  add_gl_property("gl_depth")
#     renpy/display/transform.py:35    class Camera(...)
#     renpy/common/00matrixtransform.rpy:68/73/78  OffsetMatrix/RotateMatrix/ScaleMatrix
#     renpy/config.py:1178             perspective = (100.0, 1000.0, 100000.0)
#     renpy/common/00definitions.rpy:377  perspective True   ← 官方自己在用
#     renpy/common/00gui.rpy:56        config.perspective = (100.0, z, 100000.0)
# ----------------------------------------------------------------------------
# ⚠️ 本机 `renpy.exe . quit` 对 stdout 与 errors.txt 均无输出；
#    且 lint 恒报「0 menus, 0 images」（连正常仓也如此）⇒ 二者都不能当探针判据。
#    ⇒ 判据改为「读 SDK 源码」，这是不依赖运行时的确定性证据。
# ============================================================================
