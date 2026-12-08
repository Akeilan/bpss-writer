import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
from bpss_writer import lists
from bpss_writer.native import lists as NL
def labels():
    return [list_label(i) for i in range(len(top_paras()))]
def ctx_items():
    GLib.idle_add(lambda: (win.dialogs.context_menu(), False)[1])
def restart():
    fresh(); yield 0.3
    T("one\ntwo\nthree"); yield 0.3
    K("ctrl+a"); yield 0.2
    win.actions.do_numbering(); yield 0.8
    K("ctrl+End"); yield 0.3
    note("labels", labels())
    ctx_items(); yield 0.8
    ml = [l.get_text() for w in popups() for l in find_widget(w, lambda x: isinstance(x, Gtk.Label))]
    note("ctx", ml)
    check("context menu has list items", all(any(x in l for l in ml) for x in ("Restart at 1", "Continue Numbering", "Set Numbering Value", "Adjust List Indents")), ml)
    K("Escape"); yield 0.3
    NL.restart_at(win, 1); yield 0.6
    check("Restart at 1", labels() == ["1.", "2.", "1."], labels())
    NL.continue_numbering(win); yield 0.6
    note("after continue", labels())
    # two separate lists then continue
    fresh(); yield 0.3
    T("a\nb\n\nmid\nc\nd"); yield 0.3
    K("ctrl+Home"); K("shift+Down"); yield 0.2
    win.actions.do_numbering(); yield 0.8
    K("ctrl+End"); K("shift+Up"); K("shift+Home"); yield 0.2
    win.actions.do_numbering(); yield 0.8
    note("two lists", labels())
    NL.continue_numbering(win); yield 0.8
    check("Continue Numbering joins previous list", labels()[-2:] == ["3.", "4."], labels())
def multilevel():
    fresh(); yield 0.3
    T("alpha\nbeta\ngamma"); yield 0.3
    K("ctrl+a"); yield 0.2
    c = find_control("Home", "Multilevel List")
    check("Multilevel List is a gallery", c is not None and callable(getattr(c, "menu", None)), c)
    box = {}
    GLib.idle_add(lambda: (box.setdefault("p", c.open_menu()), False)[1]); yield 1.0
    shot("l4_gallery")
    tips = [b.get_tooltip_text() for b in find_widget(box["p"], lambda x: isinstance(x, Gtk.Button) and x.get_tooltip_text())]
    note("tiles", tips)
    check("gallery tiles", len(tips) >= 6, tips)
    box["p"].popdown(); yield 0.3
    NL.apply_multilevel(win, lists.MULTI[2][1]); yield 0.8
    K("ctrl+Home"); K("Down"); K("Home"); yield 0.3
    K("Tab"); yield 0.6
    check("1. 1.1. scheme with Tab demotes", labels()[:3] == ["1.", "1.1.", "2."], labels())
    shot("l4_ml")
    check("first word capitalized on Enter", para_texts()[:2] == ["Alpha", "Beta"], para_texts())
    fresh(); yield 0.3
    T("Intro\nDetail"); yield 0.5
    K("ctrl+Home"); yield 0.4; win.actions.cmd(".uno:StyleApply?Style:string=Heading 1&FamilyName:string=ParagraphStyles"); yield 0.5
    K("Down"); yield 0.4; win.actions.cmd(".uno:StyleApply?Style:string=Heading 2&FamilyName:string=ParagraphStyles"); yield 0.5
    NL.heading_numbering(win); yield 0.8
    check("heading numbering", labels()[:2] == ["1", "1.1"], labels())
def dialogs():
    fresh(); yield 0.3
    T("x\ny"); K("ctrl+a"); win.actions.do_numbering(); yield 0.8
    GLib.idle_add(lambda: (lists.adjust_indents(win), False)[1]); yield 1.0
    check("Adjust List Indents dialog", bool(dlg("Adjust List Indents")))
    shot("l4_adjust")
    respond("Adjust List Indents"); yield 0.6
    GLib.idle_add(lambda: (lists.set_numbering_value(win), False)[1]); yield 1.0
    d = dlg("Set Numbering Value")
    check("Set Numbering Value dialog", bool(d))
    if d:
        sp = find_widget(d[0], lambda w: isinstance(w, Gtk.SpinButton))[0]
        sp.set_value(5)
        respond("Set Numbering Value"); yield 0.6
    check("Set value to 5", labels() == ["5.", "6."], labels())
    GLib.idle_add(lambda: (lists.define_dialog(win), False)[1]); yield 1.0
    check("Define New Multilevel List dialog", bool(dlg("Define New Multilevel")))
    shot("l4_define")
    respond("Define New Multilevel"); yield 0.6
    note("after define", labels())
run_scenarios(restart, multilevel, dialogs)
