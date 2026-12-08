"""its own document engine (bpss_core, written in Rust): the .docx is
the document model, laid out with the original's rules and drawn here."""
import importlib.machinery
import importlib.util
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_CANDIDATES = [
    os.environ.get("BPSS_CORE_LIB", ""),
    # next to the code (installed), else a development checkout
    os.path.join(_HERE, "..", "..", "bpss_core.so"),
    os.path.normpath(os.path.join(_HERE, "..", "..", "..", "core", "target", "release",
                                  "libbpss_core.so")),
    "/usr/lib/bpss-writer/bpss_core.so",
    # Windows: the engine is a .pyd beside the code
    os.path.join(_HERE, "..", "..", "bpss_core.pyd"),
]

_core = None


def core():
    """The bpss_core module, or None if it isn't installed."""
    global _core
    if _core is not None:
        return _core
    if "bpss_core" in sys.modules:
        _core = sys.modules["bpss_core"]
        return _core
    for path in _CANDIDATES:
        if path and os.path.exists(path):
            loader = importlib.machinery.ExtensionFileLoader("bpss_core", path)
            spec = importlib.util.spec_from_file_location("bpss_core", path, loader=loader)
            mod = importlib.util.module_from_spec(spec)
            try:
                loader.exec_module(mod)
            except ImportError as e:
                print("bpss_core:", e)
                continue
            sys.modules["bpss_core"] = mod
            _core = mod
            return mod
    return None


def available():
    return core() is not None




def normal_docx(app):
    """(the Normal template to start from, where the user's own copy goes)."""
    from ..app import CONFIG, SHARE
    tpl = os.path.basename(app.user_template_path())
    name = os.path.splitext(tpl)[0] + ".docx"
    user = os.path.join(CONFIG, "templates", name)
    if os.path.exists(user):
        return user, user
    for base in (os.path.join(SHARE, "templates"),
                 os.path.join(_HERE, "..", "..", "..", "share", "templates")):
        p = os.path.join(base, name)
        if os.path.exists(p):
            return os.path.abspath(p), user
    raise FileNotFoundError(name)


def edit_normal_template(app, fn):
    """Let fn(editor) change the Normal template; it's stored as the user's own."""
    src, dst = normal_docx(app)
    ed = core().Editor.open(src)
    fn(ed)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    ed.save(dst)
    return True
