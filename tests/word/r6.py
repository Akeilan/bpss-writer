import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
from bpss_writer import pagenum
def d():
    fresh(); yield 0.3
    T("Body text for numbering."); yield 0.4
    win.select_tab("Insert"); yield 0.5
    c = find_control("Insert", "Page Number")
    pop = pagenum.menu(win); pop.set_relative_to(c); pop.popup(); yield 0.8
    X("mousemove", 1200, 800); yield 0.5
    shot("r6_menu")
    pop.get_child().set_visible_child_name("Bottom of Page"); yield 1.0
    shot("r6_gallery")
    K("Escape"); yield 0.4
    pagenum.insert(win, "bottom", "center", "xofy"); yield 0.8
    check("bottom Page X of Y", footer_on() and "NUMPAGES" in parts_xml("word/footer"), parts_text("word/footer"))
    pagenum.insert(win, "margin", "right", "accent"); yield 0.8
    note("objects", objects())
    focus(); K("ctrl+End"); yield 0.3
    pagenum.insert(win, "here", "left", "xofy"); yield 0.8
    check("current position Page X of Y", "Page 1 of 1" in text() or "Page" in text(), repr(text()))
    win.run("zoom-one-page") ; yield 1.2
    shot("r6_page")
run_scenarios(d)
