import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
from bpss_writer import insertmore as IM
from bpss_writer.native import smartart as SA
def smart():
    fresh(); yield 0.3
    g = SA.insert(win, "process"); yield 1.0
    check("smartart inserted", g is not None and SA.info(win, g) is not None, objects())
    SA.edit_graphic(win, g, "after"); yield 0.8
    info = SA.info(win, g)
    check("Add Shape After", len(info["lines"]) == 4, info["lines"])
    SA.edit_graphic(win, g, "demote"); yield 0.8
    info = SA.info(win, g)
    check("Demote", info["lines"][-1].startswith("\t"), info["lines"])
    SA.change_layout(win, g, "matrix", style=3); yield 0.8
    info = SA.info(win, g)
    check("layout + style kept", info["layout"] == "matrix" and info.get("style") == 3, info)
    node = [o[0] for o in objects() if o[1] == g]
    check("graphic is one object", len(node) == 1, objects())
    E.ed.select_object_node(node[0]); E.view.after_move(); yield 0.8
    win.update_object_tabs(); yield 0.5
    tab = [t for t in win.ribbon.tabs if t.name == "Diagram Design"][0]
    check("Diagram Design tab shown", tab.button.get_visible())
    win.select_tab("Diagram Design"); yield 0.6
    shot("l12_tab")
    labs = [_clean(getattr(c, "label", "") or "") or (c.tooltip_text or "") for c in win.ribbon.controls if getattr(c, "tab_name", "") == "Diagram Design"]
    note("controls", labs)
    for x in ("Add Shape", "Promote", "Demote", "Move Up", "Move Down", "Reset Graphic", "Convert", "Styles"):
        check("control " + x, any(x == l or l.startswith(x) for l in labs), "")
    SA.convert_to_text(win, g); yield 1.5
    check("convert to text", "Text" in text() and not any(o[1].startswith(("Diagram", "SmartArt")) for o in objects()), (repr(text()), objects()))
    GLib.idle_add(lambda: (IM.smartart_dialog(win), False)[1]); yield 1.0
    d = dlg("Diagram")
    if d:
        labs = [w.get_text() for w in find_widget(d[0], lambda w: isinstance(w, Gtk.Label))]
        check("categories Matrix & Picture", "Matrix" in labs and "Picture" in labs and "All" in labs, labs)
        shot("l12_dlg")
    close_dialogs(); yield 0.4
run_scenarios(smart)
