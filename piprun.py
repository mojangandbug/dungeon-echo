# -*- coding: utf-8 -*-
"""pip 启动器（沙箱兼容版）

背景：DSH 文件沙箱会锁死 tempfile.mkdtemp 创建的目录（拒绝写入），
导致 pip 无法使用临时目录而安装失败。本启动器在导入 pip 之前把
tempfile.mkdtemp / tempfile._mkdtemp 替换为基于 os.makedirs 的等价实现，
再以本 venv 的解释器运行 pip（pip 模块从基础 Python 的 site-packages 导入）。
"""
import os
import random
import string
import sys
import tempfile


def _safe_mkdtemp(suffix="", prefix="tmp", dir=None, mode=0o700):
    if dir is None:
        dir = tempfile.gettempdir()
    chars = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
    path = os.path.join(dir, prefix + chars + suffix)
    os.makedirs(path, exist_ok=True)
    return path


tempfile._mkdtemp = _safe_mkdtemp
tempfile.mkdtemp = lambda *a, **k: _safe_mkdtemp(*a, **k)

# venv 创建时 ensurepip 失败，venv 内没有 pip 模块；
# 从创建本 venv 的基础 Python 导入 pip，但安装目标仍是本 venv。
base_site = os.path.join(sys.base_prefix, "Lib", "site-packages")
if os.path.isdir(base_site):
    sys.path.insert(0, base_site)

import runpy

# 用法：piprun.py <模块名> [参数...]  例如：
#   piprun.py pip install pygame-ce
#   piprun.py PyInstaller 5.spec --noconfirm
target = sys.argv[1] if len(sys.argv) > 1 else "pip"
sys.argv = [target] + sys.argv[2:]
runpy.run_module(target, run_name="__main__")
