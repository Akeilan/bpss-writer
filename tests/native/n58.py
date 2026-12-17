# Solarpunk Dream: the field round the page is grey, a picture or glass (backdrop.py, one
# setting for the suite in ~/.config/bpss/look.json). Measured on the screen: grey is the old
# grey; the picture stays put while the pages scroll over it; glass turns the window see-through
# only where a compositor can show it; a change written by another app is followed at once.
import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d)))
exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
import json
from gi.repository import Gdk
from bpss_writer import backdrop

LOOK = backdrop._file()
try:
    with open(LOOK, encoding="utf-8") as _f:
        BEFORE = _f.read()
except OSError:
    BEFORE = None


def px(x, y):
    """the colour on screen at a point of the page view"""
    tx, ty = E.view.translate_coordinates(win, int(x), int(y))
    pb = Gdk.pixbuf_get_from_window(win.get_window(), tx, ty, 1, 1)
    d = pb.get_pixels()
    return (d[0], d[1], d[2])


def field_point():
    """a point in the visible field, left of the page"""
    sw = E.view.get_ancestor(Gtk.ScrolledWindow)
    at = sw.translate_coordinates(E.view, 0, 0)
    return at[0] + 6, at[1] + sw.get_allocated_height() // 2


def a():
    yield 0.5
    focus()
    for _ in range(3):
        E.command(".uno:InsertPagebreak")
    yield 1.0

    backdrop.save({"backdrop": "grey", "picture": ""})
    yield 0.6
    x, y = field_point()
    c = px(x, y)
    check("grey: the field is the grey it always was", all(abs(v - 230) <= 2 for v in c), c)

    backdrop.save({"backdrop": "picture", "picture": ""})
    yield 0.6
    check("picture: the suite's own picture is found", backdrop.picture_path().endswith("river.jpg"),
          backdrop.picture_path())
    x, y = field_point()
    c1 = px(x, y)
    check("picture: the field shows it, not grey", not all(abs(v - 230) <= 2 for v in c1), c1)
    sw = E.view.get_ancestor(Gtk.ScrolledWindow)
    va = sw.get_vadjustment()
    check("the document is long enough to scroll", va.get_upper() - va.get_page_size() > 300,
          (va.get_upper(), va.get_page_size()))
    va.set_value(va.get_value() + 300)
    yield 0.6
    x2, y2 = field_point()
    c2 = px(x2, y2)
    check("picture: it stays put while the pages scroll", c1 == c2, (c1, c2))
    va.set_value(0)

    backdrop.save({"backdrop": "glass", "picture": ""})
    yield 0.6
    can = backdrop.glass_available(win)
    glassy = "bpss-glass" in win.get_style_context().list_classes()
    if can:
        check("glass: the window turns see-through", glassy and win.get_visual().get_depth() == 32)
    else:
        check("glass without a compositor: the picture instead, the window stays as it was",
              not glassy and backdrop.mode(win) == "picture")
        x, y = field_point()
        c3 = px(x, y)
        check("glass without a compositor: the field shows the picture", c3 == c1, (c3, c1))

    # another app of the suite writes the setting: this one follows
    with open(LOOK, "w", encoding="utf-8") as f:
        json.dump({"backdrop": "grey", "picture": ""}, f)
    yield 2.0
    x, y = field_point()
    c = px(x, y)
    check("a change made by another app is followed", backdrop.load()["backdrop"] == "grey" and
          all(abs(v - 230) <= 2 for v in c), c)

    # an unknown value or a broken file means the default, never a crash
    with open(LOOK, "w", encoding="utf-8") as f:
        f.write("{not json")
    yield 2.0
    check("a broken setting file means the default", backdrop.load()["backdrop"] == "picture",
          backdrop.load())

    if BEFORE is None:
        _o.remove(LOOK)
    else:
        with open(LOOK, "w", encoding="utf-8") as f:
            f.write(BEFORE)
    yield 1.0
run_scenarios(a)
