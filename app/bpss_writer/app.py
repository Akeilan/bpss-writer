"""Word Processor application: windows, recent files, settings."""
import json
import os
import subprocess
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import GLib  # noqa: E402
# before GTK starts: the window class it gives every window (WM_CLASS) comes from this, and the
# desktop entry's StartupWMClass has to match it for the dock to group the windows
GLib.set_prgname("bpss-writer")
from gi.repository import Gdk, Gio, Gtk  # noqa: E402

from . import APP_ID, APP_NAME, SHARE, VERSION  # noqa: E402

DEFAULT_THEME = "Solarpunk Dream"

CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                      "bpss-writer")

def install_autocorrect(user):
    try:
        from .autocorrect import install
        install(user)
    except Exception as e:
        print("autocorrect:", e)


def prepare_engine_profile(profile, settings=None):
    """its own data folder for the editor: the AutoCorrect lists."""
    user = os.path.join(profile, "user")
    os.makedirs(user, exist_ok=True)
    install_autocorrect(user)


def _paper_is_letter():
    try:
        out = subprocess.run(["locale", "-k", "LC_PAPER"], capture_output=True,
                             text=True, timeout=5).stdout
        return "height=279" in out
    except Exception:
        return False


class BpssApp(Gtk.Application):
    def __init__(self):
        # A test script drives its own instance: without this a second one hands the files to
        # whichever Page is already running and exits, so the test never runs (W5-23).
        flags = Gio.ApplicationFlags.HANDLES_OPEN
        if os.environ.get("BPSS_TEST_SCRIPT"):
            flags |= Gio.ApplicationFlags.NON_UNIQUE
        Gtk.Application.__init__(self, application_id=APP_ID, flags=flags)
        GLib.set_application_name(APP_NAME)
        GLib.set_prgname("bpss-writer")
        os.makedirs(CONFIG, exist_ok=True)
        self.engine_profile = os.path.join(CONFIG, "engine")
        self.settings_path = os.path.join(CONFIG, "settings.json")
        self.settings = self._load_settings()
        prepare_engine_profile(self.engine_profile, self.settings)
        from .widgets import set_units
        set_units(self.settings.get("units"))
        self.windows = []
        self._untitled = 0
        self.config_dir = CONFIG
        self.clip_history = []
        self._clip = None
        self.autorecover_dir = os.path.join(CONFIG, "autorecover")
        os.makedirs(self.autorecover_dir, exist_ok=True)

    # -------------------------------------------------------- settings
    def _load_settings(self):
        try:
            with open(self.settings_path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {"recent": [], "author": os.environ.get("USER", "")}

    def save_settings(self):
        tmp = self.settings_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.settings, f, indent=1)
        os.replace(tmp, self.settings_path)

    def add_recent(self, path):
        path = os.path.abspath(path)
        rec = [p for p in self.settings.get("recent", []) if p != path]
        rec.insert(0, path)
        self.settings["recent"] = rec[:30]
        self.save_settings()
        try:
            Gtk.RecentManager.get_default().add_item(GLib.filename_to_uri(os.path.abspath(path), None))
        except Exception:
            pass

    def recent(self):
        n = self.settings.get("recent_count", 50)
        return [p for p in self.settings.get("recent", []) if os.path.exists(p)][:n]

    def pinned(self):
        return [p for p in self.settings.get("pinned", []) if os.path.exists(p)]

    def toggle_pin(self, path):
        pins = self.settings.get("pinned", [])
        if path in pins:
            pins.remove(path)
        else:
            pins.insert(0, path)
        self.settings["pinned"] = pins
        self.save_settings()

    def remove_recent(self, path):
        self.settings["recent"] = [p for p in self.settings.get("recent", []) if p != path]
        self.save_settings()

    def user_name(self):
        name = self.settings.get("user_name")
        if name:
            return name
        from . import bpss_os
        return bpss_os.user_name()

    def apply_settings(self):
        from .widgets import set_units
        set_units(self.settings.get("units"))
        prepare_engine_profile(self.engine_profile, self.settings)
        for w in self.windows:
            w.schedule_autorecover()
            w.apply_view_settings()
            try:
                w.build_qat()
                w.qat.show_all()
                w.status.apply_items()
            except Exception as e:
                print("apply settings:", e)
        self.apply_theme()

    def apply_theme(self):
        theme = self.settings.get("theme", DEFAULT_THEME)
        from . import icons
        icons.set_theme(theme)
        screen = Gdk.Screen.get_default()
        for w in self.windows:
            ctx = w.get_style_context()
            for t in ("theme-solarpunkdream", "theme-darkgray", "theme-black", "theme-white"):
                ctx.remove_class(t)
            if theme != "Colorful":
                ctx.add_class("theme-" + theme.lower().replace(" ", ""))
            try:
                w.rebuild_icons()
            except Exception as e:      # noqa: BLE001
                print("theme icons:", e)

    # -------------------------------------------------------- templates
    def user_template_path(self):
        name = "Normal-Letter.ott" if _paper_is_letter() else "Normal-A4.ott"
        return os.path.join(CONFIG, "templates", name)

    def normal_template(self):
        name = "Normal-Letter.ott" if _paper_is_letter() else "Normal-A4.ott"
        user = self.user_template_path()
        if os.path.exists(user):
            return user
        for base in (os.path.join(SHARE, "templates"),
                     os.path.join(os.path.dirname(__file__), "..", "..", "share", "templates")):
            p = os.path.join(base, name)
            if os.path.exists(p):
                return os.path.abspath(p)
        raise FileNotFoundError(name)

    def set_default_font(self, name, size, ed=None):
        """Set As Default: the Normal style of this document (ed) and of the
        Normal template."""
        from .native import edit_normal_template

        def fn(t):
            edits = []
            if name:
                edits.append(("w:rFonts", [("w:ascii", name), ("w:hAnsi", name), ("w:cs", name)]))
            if size:
                hp = str(int(round(float(size) * 2)))
                edits += [("w:sz", [("w:val", hp)]), ("w:szCs", [("w:val", hp)])]
            sid = {n: i for i, n in t.paragraph_styles()}.get("Normal", "Normal")
            t.style_apply_run(sid, edits)
        if ed is not None:
            ed.begin_group("Set As Default")
            try:
                fn(ed)
            finally:
                ed.end_group()
        try:
            edit_normal_template(self, fn)
        except Exception as e:
            print("default font:", e)

    def save_styles_as_default(self, engine):
        """New documents based on this template: the document's styles go into Normal."""
        import shutil
        import tempfile
        import zipfile
        from . import safezip as _sz
        from .native import normal_docx
        tmp = tempfile.mkdtemp(prefix="bpss-styles-")
        try:
            cur = os.path.join(tmp, "doc.docx")
            engine.ed.save(cur)
            src, dst = normal_docx(self)
            with _sz.SafeZip(cur) as z:
                styles = z.read("word/styles.xml")
                numbering = z.read("word/numbering.xml") if "word/numbering.xml" in z.namelist() else None
            with _sz.SafeZip(src) as z:
                parts = {n: z.read(n) for n in z.namelist()}
            parts["word/styles.xml"] = styles
            if numbering is not None and "word/numbering.xml" in parts:
                parts["word/numbering.xml"] = numbering
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            out = dst + ".bpss-tmp"
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("[Content_Types].xml", parts.pop("[Content_Types].xml"))
                for n, v in parts.items():
                    z.writestr(n, v)
            os.replace(out, dst)
        except Exception as e:
            print("save styles:", e)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def remember_style(self, name, family, props):
        # New documents based on the template: copy the whole style set over
        for w in self.windows:
            if getattr(w.engine, "ed", None) is not None:
                self.save_styles_as_default(w.engine)
                break

    # -------------------------------------------------------- autorecover
    # The recovery copy is a .docx, the format the engine writes whole (W5-01). It used to be an
    # .odt, which goes out through a converter and leaves shapes, tracked changes, content controls
    # and highlighting behind — so a crash cost the user those. Copies left by an older version
    # are still offered.
    RECOVER_EXT = ".docx"

    def _recover_path(self, win, ext=RECOVER_EXT):
        return os.path.join(self.autorecover_dir, "%s-%d%s" % (
            "".join(c for c in win.doc_name() if c.isalnum() or c in " -_") or "Document",
            id(win) % 100000, ext))

    def write_autorecover(self, win):
        p = self._recover_path(win)
        if win.engine.save_as(p, "docx", keep=False):
            with open(p + ".info", "w", encoding="utf-8") as f:
                json.dump({"name": win.doc_name(), "path": win.engine.path or ""}, f)

    def clear_autorecover(self, win):
        for p in (self._recover_path(win), self._recover_path(win, ".odt")):
            for f in (p, p + ".info"):
                try:
                    os.remove(f)
                except OSError:
                    pass

    def recovered_files(self):
        out = []
        for f in sorted(os.listdir(self.autorecover_dir)):
            if f.endswith((".docx", ".odt")):
                p = os.path.join(self.autorecover_dir, f)
                info = {}
                try:
                    with open(p + ".info", encoding="utf-8") as fh:
                        info = json.load(fh)
                except (OSError, ValueError):
                    pass
                out.append((p, info))
        return out

    def next_untitled(self):
        self._untitled += 1
        return "Document%d" % self._untitled

    # -------------------------------------------------------- windows
    def do_startup(self):
        Gtk.Application.do_startup(self)
        css = Gtk.CssProvider()
        css.load_from_path(os.path.join(os.path.dirname(__file__), "theme.css"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        from . import fontfix
        fontfix.install()

    def do_activate(self):
        if self.windows:
            self.windows[-1].present()
            return
        rec = self.recovered_files()
        win = self.new_window()
        script = os.environ.get("BPSS_TEST_SCRIPT")
        if script:
            def run_script():
                ns = {"app": self, "win": win, "GLib": GLib, "Gtk": Gtk}
                with open(script) as f:
                    exec(compile(f.read(), script, "exec"), ns)
                return False
            GLib.timeout_add(6000, run_script)
        if rec:
            GLib.timeout_add(1500, self._offer_recovery, win, rec)

    def _offer_recovery(self, win, rec):
        names = ", ".join(info.get("name") or os.path.basename(p) for p, info in rec)
        if win.dialogs.confirm("%s recovered the following documents that weren't saved: %s.\n\n"
                               "Do you want to open them?" % (APP_NAME, names),
                               yes="Open", no="Discard", title="Document Recovery"):
            for p, info in rec:
                w = self.new_window(p)
                w.untitled = (info.get("name") or "Document") + " (Recovered)"
                w.engine.is_new = True
                GLib.timeout_add(1500, w.update_title)
        else:
            for p, _info in rec:
                for f in (p, p + ".info"):
                    try:
                        os.remove(f)
                    except OSError:
                        pass
        return False

    def do_open(self, files, n_files, hint):
        for f in files:
            path = f.get_path()
            if path:
                self.open_path(path)

    def new_window(self, path=None, template=None):
        from .window import DocWindow
        win = DocWindow(self, path, template)
        self.windows.append(win)
        self.apply_theme()
        win.present()
        return win

    def open_path(self, path, from_window=None):
        for w in self.windows:
            if w.engine.path == os.path.abspath(path):
                w.present()
                return w
        # reuse an untouched new document, as the reference app does
        if from_window is not None and from_window.engine.is_new and \
                not from_window.engine.modified:
            from_window.open_file(path)
            return from_window
        return self.new_window(path)

    def clipboard(self):
        if self._clip is None:
            from .clipboard import Clipboard
            self._clip = Clipboard()
        return self._clip

    def window_closed(self, win):
        try:
            self.save_settings()
        except OSError:
            pass
        if win in self.windows:
            self.windows.remove(win)
        if not self.windows:
            try:
                if self._clip is not None:
                    self._clip.keep_after_exit()
            except Exception:
                pass
            GLib.idle_add(self.quit)


MIME_DEFAULTS = [
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.template",
    "application/msword", "application/rtf", "text/rtf",
]


def make_default(only_unclaimed=False, run=subprocess.run):
    """Make Writer the default for its file types. only_unclaimed (the first start, SR-60f):
    only for the types no program is the default for yet, so an existing choice (the user's,
    or the system's) is never taken over without asking; --make-default sets them all.
    Returns the types set."""
    done = []
    for t in MIME_DEFAULTS:
        if only_unclaimed:
            try:
                cur = run(["xdg-mime", "query", "default", t], stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True, timeout=10).stdout or ""
            except (OSError, subprocess.SubprocessError):
                continue                   # can't tell: leave it alone
            if cur.strip():
                continue
        try:
            run(["xdg-mime", "default", DESKTOP_ID, t], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=10)
            done.append(t)
        except (OSError, subprocess.SubprocessError):
            pass
    return done


# this app's settings folders and desktop ids before the BPSS rename (2.41) and before 2.33
OLD_FOLDERS = ("folio-page", "folio-writer")
OLD_DESKTOP_IDS = ("folio-page.desktop", "folio-writer.desktop")
DESKTOP_ID = "bpss-writer.desktop"


def migrate_settings():
    """The first start under this name copies the settings, recent files, templates, Quick Parts,
    sources and dictionaries from the old folder. The old folder stays as it was, so going back to
    an older version loses nothing. File-type defaults made for the old name move to this one."""
    import shutil
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    if not os.path.exists(CONFIG):
        for name in OLD_FOLDERS:
            old = os.path.join(base, name)
            if os.path.isdir(old):
                try:
                    shutil.copytree(old, CONFIG, symlinks=True,
                                    ignore=shutil.ignore_patterns("engine", "*.lock", "lock"))
                except Exception:
                    pass
                break
    data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    for f in (os.path.join(base, "mimeapps.list"), os.path.join(data, "applications", "mimeapps.list")):
        move_defaults(f, OLD_DESKTOP_IDS, DESKTOP_ID)


def move_defaults(path, old_ids, new_id):
    """Point file-type defaults in a mimeapps.list at new_id instead of the old desktop ids."""
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return False
    if not any(o in text for o in old_ids):
        return False
    out = []
    for line in text.splitlines(True):
        key, eq, value = line.partition("=")
        if eq and not line.lstrip().startswith(("#", "[")):
            ids, seen = [], set()
            for i in value.strip().split(";"):
                i = new_id if i in old_ids else i
                if i and i not in seen:
                    seen.add(i)
                    ids.append(i)
            line = "%s=%s;\n" % (key, ";".join(ids)) if ids else ""
        out.append(line)
    try:
        with open(path + ".bpss-new", "w", encoding="utf-8") as fh:
            fh.write("".join(out))
        os.replace(path + ".bpss-new", path)
    except OSError:
        return False
    return True


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv)
    migrate_settings()
    if "--version" in argv:
        print("%s %s" % (APP_NAME, VERSION))
        return 0
    if "--make-default" in argv:
        make_default()
        print("%s is now the default for .docx, .doc, .dotx and .rtf files." % APP_NAME)
        return 0
    if "--reset-settings" in argv:
        import shutil
        for name in ("settings.json", "templates", "engine"):
            p = os.path.join(CONFIG, name)
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
            elif os.path.exists(p):
                os.remove(p)
        print("Settings reset.")
        return 0
    app = BpssApp()
    if not app.settings.get("mime_registered_page") and os.path.exists(
            "/usr/share/applications/bpss-writer.desktop"):
        make_default(only_unclaimed=True)    # never over another program's claim (SR-60f)
        app.settings["mime_registered_page"] = True
        app.save_settings()
    code = app.run(argv)
    sys.stdout.flush()
    sys.stderr.flush()
    # Everything is saved by now; skip the engine's own (slow, noisy) teardown.
    os._exit(code or 0)
