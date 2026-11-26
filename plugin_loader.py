import importlib.util
import os


def load_plugins(packages_dir, app_api):
    loaded = []
    if not os.path.isdir(packages_dir):
        return loaded
    for fname in sorted(os.listdir(packages_dir)):
        if not fname.endswith(".py") or fname.startswith("_"):
            continue
        fpath = os.path.join(packages_dir, fname)
        try:
            spec = importlib.util.spec_from_file_location(fname[:-3], fpath)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if hasattr(mod, "register"):
                mod.register(app_api)
                loaded.append(fname)
        except Exception as e:
            print(f"[Plugin Error] {fname}: {e}")
    return loaded
