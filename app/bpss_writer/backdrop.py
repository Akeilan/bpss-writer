"""The field round the page, slide or sheet (Solarpunk Dream): grey, a picture, or glass.

One setting for the whole suite, kept in ~/.config/bpss/look.json:
  {"backdrop": "grey" | "picture" | "glass", "picture": "/path/to/a/picture"}
Every app that is running follows a change at once, whichever app made it.

  load() / save(look)           the setting
  on_change(fn)                 fn(look) after any change, from any app
  prepare_window(win)           call before the window is shown: it can then turn to glass
  paint(widget, cr)             fill the field; widget sits in a Gtk.ScrolledWindow
  glass_available(widget)       whether the screen can show glass (a compositor is running)

Picture: the picture covers the visible field and stays put while the page scrolls over it.
Glass: the field is left see-through and the window asks the window manager to blur what is
behind it (_KDE_NET_WM_BLUR_BEHIND_REGION, which Orrery and KWin honour). Without a compositor
the field shows the picture instead.
"""

import ctypes
import ctypes.util
import glob
import json
import os

import cairo
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

MODES = ("grey", "picture", "glass")
LABELS = ("Grey", "Picture", "Glass (see-through, blurred)")
GREY = (0.902, 0.902, 0.902)
TINT = (0.96, 0.94, 0.86, 0.18)   # glass: a little warm light over the blur
_DEFAULT_NAME = "river.jpg"

_look = None
_listeners = []
_monitor = None
_pic = {}           # (path, w, h) -> scaled pixbuf and its offset
_windows = []


def _file():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "bpss", "look.json")


def default_picture():
    """the suite's own picture: in this app's share, or any BPSS app's."""
    dirs = [os.path.join(v, "backdrops") for k, v in sorted(os.environ.items())
            if k.startswith("BPSS") and k.endswith("SHARE") and v]     # BPSS_SHARE, BPSS_SLIDES_SHARE...
    dirs += sorted(glob.glob("/usr/share/bpss*/backdrops"))
    for d in dirs:
        p = os.path.join(d, _DEFAULT_NAME)
        if os.path.isfile(p):
            return p
    return ""


def load():
    global _look
    if _look is None:
        look = {"backdrop": "picture", "picture": ""}
        try:
            with open(_file(), encoding="utf-8") as f:
                got = json.load(f)
            if isinstance(got, dict):
                look.update({k: got[k] for k in ("backdrop", "picture") if isinstance(got.get(k), str)})
        except (OSError, ValueError):
            pass
        if look["backdrop"] not in MODES:
            look["backdrop"] = "picture"
        _look = look
        _watch()
    return dict(_look)


def picture_path(look=None):
    look = look or load()
    p = look.get("picture") or ""
    return p if os.path.isfile(p) else default_picture()


def save(look):
    global _look
    path = _file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"backdrop": look.get("backdrop", "picture"), "picture": look.get("picture", "")}, f, indent=1)
    os.replace(tmp, path)
    _changed(dict(look))


def on_change(fn):
    load()
    _listeners.append(fn)


def _changed(look):
    global _look
    if look == _look:
        return
    _look = look
    _pic.clear()
    for w in list(_windows):
        _apply_glass(w)
    for fn in list(_listeners):
        try:
            fn(dict(look))
        except Exception as e:      # noqa: BLE001
            print("backdrop:", e)


def _watch():
    global _monitor
    if _monitor is not None:
        return
    try:
        os.makedirs(os.path.dirname(_file()), exist_ok=True)
        _monitor = Gio.File.new_for_path(_file()).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
    except GLib.Error:
        return

    def ev(*_):
        global _look
        old, _look = _look, None
        new = load()
        _look = old
        _changed(new)
    _monitor.connect("changed", ev)


# ---------------------------------------------------------------- glass
def glass_available(widget=None):
    scr = widget.get_screen() if widget is not None else Gdk.Screen.get_default()
    return bool(scr and scr.is_composited() and scr.get_rgba_visual() is not None)


def mode(widget=None):
    m = load()["backdrop"]
    if m == "glass" and not glass_available(widget):
        return "picture"
    return m


def prepare_window(win):
    """An ARGB window, so the field can turn see-through whenever glass is chosen. It stays opaque
    everywhere the app draws, so nothing changes in the other modes."""
    scr = win.get_screen()
    vis = scr.get_rgba_visual() if scr else None
    if vis is None or not scr.is_composited():
        return
    win.set_visual(vis)
    _windows.append(win)
    win.connect("realize", _apply_glass)
    win.connect("destroy", lambda w: _windows.remove(w) if w in _windows else None)
    _apply_glass(win)


_x11 = None


def _xlib():
    global _x11
    if _x11 is None:
        name = ctypes.util.find_library("X11") or "libX11.so.6"
        try:
            lib = ctypes.CDLL(name)
            lib.XOpenDisplay.restype = ctypes.c_void_p
            lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
            lib.XInternAtom.restype = ctypes.c_ulong
            lib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
            lib.XChangeProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
                                            ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
            lib.XDeleteProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong]
            lib.XFlush.argtypes = [ctypes.c_void_p]
            lib.XCloseDisplay.argtypes = [ctypes.c_void_p]
            _x11 = lib
        except OSError:
            _x11 = False
    return _x11


def _blur_behind(gdkwin, on):
    """ask the window manager to blur what is behind the whole window, or stop"""
    if gdkwin is None or type(gdkwin).__name__ != "X11Window":
        return
    lib = _xlib()
    if not lib:
        return
    dpy = lib.XOpenDisplay(gdkwin.get_display().get_name().encode())
    if not dpy:
        return
    try:
        atom = lib.XInternAtom(dpy, b"_KDE_NET_WM_BLUR_BEHIND_REGION", 0)
        xid = gdkwin.get_xid()
        if on:
            lib.XChangeProperty(dpy, xid, atom, 6, 32, 0, None, 0)   # CARDINAL, empty: the whole window
        else:
            lib.XDeleteProperty(dpy, xid, atom)
        lib.XFlush(dpy)
    finally:
        lib.XCloseDisplay(dpy)


def _apply_glass(win):
    on = mode(win) == "glass"
    ctx = win.get_style_context()
    (ctx.add_class if on else ctx.remove_class)("bpss-glass")
    if win.get_realized():
        _blur_behind(win.get_window(), on)
    win.queue_draw()


# ---------------------------------------------------------------- painting
def paint(widget, cr, scrolled=None):
    """Fill the field behind the pages. Call first in the draw handler."""
    sw = scrolled or widget.get_ancestor(Gtk.ScrolledWindow)
    m = mode(widget)
    if m == "glass":
        cr.save()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(*TINT)
        cr.paint()
        cr.restore()
        return
    pic = picture_path() if m == "picture" else ""
    if not pic or sw is None:
        cr.set_source_rgb(*GREY)
        cr.paint()
        return
    if not getattr(widget, "_bpss_backdrop_hooked", False):
        # the picture stays put as the pages scroll, so all of it is drawn again
        widget._bpss_backdrop_hooked = True
        for adj in (sw.get_hadjustment(), sw.get_vadjustment()):
            adj.connect("value-changed", lambda *_: widget.queue_draw())
    w, h = sw.get_allocated_width(), sw.get_allocated_height()
    key = (pic, w, h)
    if key not in _pic:
        try:
            src = GdkPixbuf.Pixbuf.new_from_file(pic)
            sc = max(w / src.get_width(), h / src.get_height())
            pw, ph = max(1, round(src.get_width() * sc)), max(1, round(src.get_height() * sc))
            _pic.clear()
            _pic[key] = (src.scale_simple(pw, ph, GdkPixbuf.InterpType.BILINEAR), (w - pw) / 2, (h - ph) / 2)
        except GLib.Error:
            _pic[key] = None
    got = _pic[key]
    if got is None:
        cr.set_source_rgb(*GREY)
        cr.paint()
        return
    pb, dx, dy = got
    # where the visible field starts, in the widget's own coordinates
    at = sw.translate_coordinates(widget, 0, 0) if widget.get_realized() else None
    ox, oy = at if at else (sw.get_hadjustment().get_value(), sw.get_vadjustment().get_value())
    Gdk.cairo_set_source_pixbuf(cr, pb, ox + dx, oy + dy)
    cr.paint()


def watch_widget(widget):
    """redraw this widget whenever the setting changes"""
    on_change(lambda look: widget.queue_draw())


# ---------------------------------------------------------------- Options
def options_row(parent=None):
    """The Backdrop choice for an Options dialog: (row, note, save). Put row in the dialog's grid
    after a "Backdrop:" label and note under it; call save() when the dialog's OK is pressed."""
    look = load()
    bd = Gtk.ComboBoxText()
    for label in LABELS:
        bd.append_text(label)
    bd.set_active(MODES.index(look["backdrop"]))
    pic = Gtk.FileChooserButton(title="Backdrop picture", action=Gtk.FileChooserAction.OPEN)
    flt = Gtk.FileFilter()
    flt.set_name("Pictures")
    flt.add_pixbuf_formats()
    pic.add_filter(flt)
    if picture_path(look):
        pic.set_filename(picture_path(look))
    pic.set_width_chars(22)
    note = Gtk.Label(xalign=0)
    note.get_style_context().add_class("dim-label")
    note.set_no_show_all(True)

    def changed(*_):
        m = MODES[max(0, bd.get_active())]
        pic.set_sensitive(m == "picture")
        note.set_text("" if m != "glass" or glass_available(parent) else
                      "Glass needs a desktop that draws see-through windows; "
                      "the picture is shown until then.")
        note.set_visible(bool(note.get_text()))
    bd.connect("changed", changed)
    changed()
    row = Gtk.Box(spacing=6)
    row.pack_start(bd, False, False, 0)
    row.pack_start(pic, False, False, 0)

    def save_choice():
        chosen = pic.get_filename() or ""
        save({"backdrop": MODES[max(0, bd.get_active())],
              "picture": "" if chosen == default_picture() else chosen})
    return row, note, save_choice
