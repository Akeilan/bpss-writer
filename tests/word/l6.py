import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
def open_fr(tab=0):
    GLib.idle_add(lambda: (win.dialogs.find_replace(tab), False)[1])
def st():
    """The Find and Replace dialog's widgets."""
    fd = getattr(win, "_native_find", None)
    if fd is None:
        return None
    c = {k: v for k, v in dict(fd.checks).items() if v is not None}
    return {"fd": fd, "dlg": fd.dlg, "checks": c, "nb": fd.nb}
def setfind(t):
    st()["dlg"]; 
    for e in find_widget(st()["dlg"], lambda w: isinstance(w, Gtk.ComboBoxText) and w.get_has_entry()):
        pass
    combos = find_widget(st()["dlg"], lambda w: isinstance(w, Gtk.ComboBoxText) and w.get_has_entry())
    combos[0].get_child().set_text(t)
def click(label):
    b = [w for w in find_widget(st()["dlg"], lambda w: isinstance(w, Gtk.Button) and (w.get_label() or "").replace("_", "") == label)]
    GLib.idle_add(lambda: (b[0].clicked(), False)[1])
def reset():
    for b in st()["checks"].values(): b.set_active(False)
def opts():
    fresh(); yield 0.3
    T("Mr Smyth went to see Smith. They ran fast; he runs daily. Preview the reviewer. e-mail email "); yield 0.5
    K("ctrl+Home"); yield 0.3
    open_fr(0); yield 1.0
    click("More >>"); yield 0.5
    shot("l6_more")
    labs = [w.get_label().replace("_", "") for w in find_widget(st()["dlg"], lambda w: isinstance(w, Gtk.CheckButton))]
    check("More options present", all(x in labs for x in ("Sounds like (English)", "Find all word forms (English)", "Match prefix", "Match suffix", "Ignore punctuation characters", "Ignore white-space characters")), labs)
    st()["checks"]["sounds"].set_active(True); setfind("Smith"); yield 0.2
    click("Find Next"); yield 0.6
    check("Sounds like finds Smyth", sel() == "Smyth", sel())
    reset(); st()["checks"]["forms"].set_active(True); setfind("run"); yield 0.2
    click("Find Next"); yield 0.6
    check("word forms finds ran", sel() == "ran", sel())
    click("Find Next"); yield 0.6
    check("word forms finds runs", sel() == "runs", sel())
    reset(); st()["checks"]["prefix"].set_active(True); setfind("view"); yield 0.2
    K("ctrl+Home"); yield 0.2
    click("Find Next"); yield 0.6
    note("prefix sel", sel())
    reset(); st()["checks"]["suffix"].set_active(True); setfind("view"); yield 0.2
    click("Find Next"); yield 0.6
    check("suffix finds Preview's view", sel() == "view", sel())
    reset(); st()["checks"]["ignore_punct"].set_active(True); setfind("email"); yield 0.2
    K("ctrl+Home"); yield 0.2
    click("Find Next"); yield 0.6
    check("ignore punctuation finds e-mail", (sel() or "").lower() == "e-mail", sel())
    reset()
    # reading highlight
    setfind("the"); yield 0.2
    was = modified()
    hl = [w for w in find_widget(st()["dlg"], lambda w: isinstance(w, Gtk.MenuButton) and "Highlight" in (w.get_label() or "").replace("_", ""))]
    check("Reading Highlight button", bool(hl))
    items = hl[0].get_popup().get_children()
    GLib.idle_add(lambda: (items[0].activate(), False)[1]); yield 0.8
    shot("l6_hl")
    marks = lambda: E.view.highlights
    check("highlight marks", len(marks()) >= 2, len(marks()))
    check("highlight not a change", modified() == was, (was, modified()))
    GLib.idle_add(lambda: (items[1].activate(), False)[1]); yield 0.5
    check("cleared", not marks())
    # find in main document
    fi = [w for w in find_widget(st()["dlg"], lambda w: isinstance(w, Gtk.MenuButton) and "Find In" in (w.get_label() or "").replace("_", ""))]
    GLib.idle_add(lambda: (fi[0].get_popup().get_children()[0].activate(), False)[1]); yield 0.8
    cnt = E.ed.selection_count()
    check("Find In selects all", cnt >= 2, cnt)
def fmt():
    close_dialogs(); yield 0.3
    fresh(); yield 0.3
    T("plain bold plain bold"); yield 0.3
    for r in find_all("bold"):
        r.select(); E.ed.toggle("w:b")
    E.view.after_edit()
    open_fr(0); yield 1.0
    st()["fd"].fmt["find"] = {"bold": True}
    setfind("bold"); K("ctrl+Home"); yield 0.3
    click("Find Next"); yield 0.6
    check("find with format", sel() and sel().strip() == "bold", sel())
    setfind("plain"); yield 0.2
    st()["fd"].fmt["find"] = {}
    st()["fd"].fmt["rep"] = {"italic": True}
    nb = st()["nb"]; nb.set_current_page(1); yield 0.4
    click("Replace All"); yield 1.0
    close_dialogs_msgs = [d for d in dialogs_open() if isinstance(d, Gtk.MessageDialog)]
    for d in close_dialogs_msgs: d.response(Gtk.ResponseType.OK)
    yield 0.3
    p = top_paras()[0]
    it = Rng((p, 0), (p, 3)).run()["italic"]
    check("replace format applied, text kept", it and text().lower().startswith("plain"), (it, text()))
    st()["fd"].fmt["rep"] = {}
    st()["dlg"].hide(); yield 0.4
def goto():
    close_dialogs(); yield 0.3
    fresh(); win.present(); win.focus_document(); yield 0.6
    T("one\ntwo\nthree"); yield 0.3
    note("before break", para_texts()); yield 1.0
    note("before break2", para_texts())
    E.ed.insert_break("nextPage"); E.view.after_edit(); yield 0.5
    T("four"); yield 0.3
    K("ctrl+Home"); yield 0.3
    open_fr(2); yield 1.0
    from bpss_writer.widgets import list_selected
    tv = [w for w in find_widget(st()["dlg"], lambda w: isinstance(w, Gtk.TreeView))][0]
    tv.get_selection().select_path(Gtk.TreePath(1)); yield 0.3
    combos = find_widget(st()["dlg"], lambda w: isinstance(w, Gtk.ComboBoxText) and w.get_has_entry())
    combos[-1].get_child().set_text("2"); yield 0.2
    combos[-1].get_child().activate(); yield 0.6
    check("Go To section 2", caret_page() == 1, caret_page())
    tv.get_selection().select_path(Gtk.TreePath(2)); yield 0.3
    note("paras", para_texts())
    combos[-1].get_child().set_text("3"); combos[-1].get_child().activate(); yield 0.6
    rest = caret_para_text()[caret()[1]:]
    check("Go To line 3", rest == "three", rest)
    st()["dlg"].hide()
run_scenarios(opts, fmt, goto)
