import importlib.util
import os
import sys


def _load(path):
    name = os.path.splitext(os.path.basename(path))[0]
    modname = f"attackmod_{name}_{abs(hash(path))}"
    spec = importlib.util.spec_from_file_location(modname, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod


def load_module(folder, name):
    """按文件名加载一个攻击模块（不含 .py）。"""
    path = os.path.join(folder, name + ".py")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"找不到攻击模块: {path}")
    return _load(path)


def list_modules(folder):
    if not os.path.isdir(folder):
        return []
    return sorted(
        os.path.splitext(f)[0]
        for f in os.listdir(folder)
        if f.endswith(".py") and not f.startswith("_")
    )