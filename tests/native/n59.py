import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
# SR-13: what a save does to "modified". Everything is written in a fresh temporary folder.
import os
import tempfile

ROOT = tempfile.mkdtemp(prefix="bpss-n59-")
MSG = []
win.dialogs.message = lambda text, *a, **k: MSG.append(text)


def folder(name):
    d = os.path.join(ROOT, name)
    os.makedirs(d, exist_ok=True)
    return d


def copies_leave_the_document_modified():
    """SR-13: AutoRecover and exports don't count as saving the document."""
    D = folder("modified")
    fresh(); yield 0.2
    E.ed.type_text("Work that matters.")
    own = os.path.join(D, "doc.docx")
    check("saved", win.save_to(own)); yield 0.3
    check("saving its own file clears modified", not E.modified)
    E.ed.type_text(" Unsaved words.")
    E.view.after_edit(); yield 0.2
    check("an edit marks it modified", E.modified)
    win._autorecover(); yield 0.5
    rec = win.app._recover_path(win)
    check("the recovery copy is written", os.path.exists(rec))
    check("still modified after the AutoRecover tick", E.modified)
    check("exported to PDF", win.save_to(os.path.join(D, "doc.pdf"))); yield 0.5
    check("still modified after an export", E.modified)
    check("exported as plain text", E.save_as(os.path.join(D, "doc.txt"), "txt", keep=False))
    check("still modified after a copy", E.modified)
    asked = []
    win.dialogs.ask_save = lambda name: (asked.append(name), "cancel")[1]
    check("closing is refused while the answer is Cancel", not win.confirm_close())
    check("closing asks to save", len(asked) == 1, asked)
    check("the recovery copy is kept", os.path.exists(rec))
    check("saved", win.save()); yield 0.3
    check("modified cleared by the real save", not E.modified)
    check("the recovery copy goes after a real save", not os.path.exists(rec))
    asked.clear()
    check("closing now needs no question", win.confirm_close() and not asked)


run_scenarios(copies_leave_the_document_modified, outfile=os.path.join(ROOT, "results.txt"))
