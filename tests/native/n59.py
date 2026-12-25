import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
# SR-11, SR-13, SR-14: where a master document may write its subdocuments, what a save does to
# "modified", and Encrypt with Password. Everything is written in a fresh temporary folder.
import os
import tempfile
import zipfile

from bpss_writer.native import masterdoc as M
from bpss_writer.native import encryption as ENC
from bpss_writer import masterui as MU

ROOT = tempfile.mkdtemp(prefix="bpss-n59-")
MSG = []
win.dialogs.message = lambda text, *a, **k: MSG.append(text)
OLE = bytes.fromhex("D0CF11E0A1B11AE1")


def body(ed):
    return [ed.para_text_of(n) for k, n, _t in ed.body_blocks() if k == "p"]


def folder(name):
    d = os.path.join(ROOT, name)
    os.makedirs(d, exist_ok=True)
    return d


def write(path, data):
    with open(path, "wb") as fh:
        fh.write(data)


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def make_docx(path, text):
    from bpss_writer.native import docxbuild as B
    d = B.Doc()
    s = B.section()
    s["blocks"] = [B.para(text)]
    d.sections = [s]
    write(path, B.to_docx(d))


def chapters():
    """A new document: a heading and its text, made a subdocument."""
    win.new_document(); yield 1.0
    fresh(); yield 0.2
    A = win.actions
    ed = E.ed
    A.apply_style("Heading 1"); ed.type_text("Chapter One\n")
    A.apply_style("Normal"); ed.type_text("First chapter text.")
    E.view.after_edit(); yield 0.2
    paras = M._paras(ed)
    texts = [p[1] for p in paras]
    i = texts.index("Chapter One")
    ed.select_nodes(paras[i][0], 0, paras[i][0], 0)
    check("subdocument created", M.create(ed, paras[i][0]) == 1, M.subdocs(ed))


def subdoc_paths_stay_in_the_folder():
    """SR-11: a subdocument path from the document's own settings can't reach outside its folder."""
    D = folder("master")
    out = folder("outside")
    victim = os.path.join(out, "victim.docx")
    write(victim, b"keep me")
    plain = os.path.join(D, "notes.txt")
    write(plain, b"keep me too")
    yield from chapters()
    ed = E.ed
    master = os.path.join(D, "Book.docx")
    n = M.subdocs(ed)[0][0]
    for stored in ("../outside/victim.docx", victim, "notes.txt", "Book.docx"):
        M._set_docvar(ed, "BpssSubDoc%d" % n, stored)
        check("saved with the subdocument path %r" % stored, win.save_to(master)); yield 0.5
        check("the file outside is untouched (%r)" % stored, read(victim) == b"keep me")
        check("the non-document is untouched (%r)" % stored, read(plain) == b"keep me too")
        doc = zipfile.ZipFile(master).read("word/document.xml").decode()
        check("the master keeps the subdocument's text (%r)" % stored,
              "First chapter text." in doc and "<w:subDoc " not in doc)
    # as saved in the file: reopened, the path comes from settings.xml
    M._set_docvar(ed, "BpssSubDoc%d" % n, "../outside/victim.docx")
    check("saved", win.save_to(master)); yield 0.5
    win.open_file(master); yield 1.5
    check("reopened with the path from its settings",
          M.subdocs(E.ed) and M.subdocs(E.ed)[0][2] == "../outside/victim.docx", M.subdocs(E.ed))
    E.ed.type_text("x")
    check("saved after reopening", win.save()); yield 0.5
    check("the file outside is still untouched", read(victim) == b"keep me")
    check("nothing new outside", sorted(os.listdir(out)) == ["victim.docx"], os.listdir(out))
    E.ed.mark_saved()


def existing_files_are_not_replaced_unasked():
    """SR-11: an existing file in the folder that this session didn't make is replaced only if
    the user says so."""
    D = folder("ask")
    existing = os.path.join(D, "Existing.docx")
    make_docx(existing, "Original words")
    before = read(existing)
    yield from chapters()
    ed = E.ed
    n = M.subdocs(ed)[0][0]
    M._set_docvar(ed, "BpssSubDoc%d" % n, "Existing.docx")
    asked = []
    E.confirm_replace = lambda p: (asked.append(p), False)[1]
    master = os.path.join(D, "Book.docx")
    check("saved", win.save_to(master)); yield 0.5
    check("asked before replacing", asked == [os.path.realpath(existing)], asked)
    check("not replaced when the answer is no", read(existing) == before)
    E.confirm_replace = lambda p: (asked.append(p), True)[1]
    check("saved again", win.save()); yield 0.5
    sub = zipfile.ZipFile(existing).read("word/document.xml").decode()
    check("replaced when the answer is yes", "First chapter text." in sub and "Original words" not in sub)
    asked.clear()
    check("saved a third time", win.save()); yield 0.5
    check("a file this session wrote isn't asked about again", asked == [], asked)
    # a file the user picks (Insert Subdocument) may be outside the folder
    other = os.path.join(folder("picked"), "Appendix.docx")
    make_docx(other, "Appendix text.")
    paras = M._paras(E.ed)
    E.ed.select_nodes(paras[-1][0], len(paras[-1][1]), paras[-1][0], len(paras[-1][1]))
    win.dialogs.pick_file = lambda *a, **k: other
    MU.insert(win); yield 0.5
    check("inserted", any(p.endswith("Appendix.docx") for _n, _e, p in M.subdocs(E.ed)), M.subdocs(E.ed))
    paras = M._paras(E.ed)
    k = [p[1] for p in paras].index("Appendix text.")
    E.ed.select_nodes(paras[k][0], 0, paras[k][0], 0)
    E.ed.type_text("Edited ")
    check("saved with the picked subdocument", win.save()); yield 0.5
    check("the picked file is written", "Edited Appendix text." in zipfile.ZipFile(other).read("word/document.xml").decode())
    E.confirm_replace = MU.confirm_replace(win)
    E.ed.mark_saved()


def autorecover_writes_no_subdocuments():
    """SR-11: the AutoRecover tick never writes subdocument files."""
    D = folder("tick")
    yield from chapters()
    master = os.path.join(D, "Book.docx")
    check("saved", win.save_to(master)); yield 0.5
    files = sorted(os.listdir(D))
    n = M.subdocs(E.ed)[0][0]
    M._set_docvar(E.ed, "BpssSubDoc%d" % n, "")        # a new subdocument file would be made
    E.ed.type_text("more")
    E.view.after_edit()
    check("modified before the tick", E.modified)
    win._autorecover(); yield 0.5
    check("no subdocument written on the tick", sorted(os.listdir(D)) == files, (files, os.listdir(D)))
    rec = win.app._recover_path(win)
    there = sorted(f for f in os.listdir(win.app.autorecover_dir) if f.endswith((".docx", ".docm")))
    check("no subdocument written in the AutoRecover folder", there == [os.path.basename(rec)], there)
    check("the recovery copy has the subdocument's text", os.path.exists(rec)
          and "First chapter text." in zipfile.ZipFile(rec).read("word/document.xml").decode())
    win.app.clear_autorecover(win)
    E.ed.mark_saved()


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


def encrypt_with_password():
    """SR-14: Encrypt with Password writes an encrypted file; Writer opens it with the password."""
    D = folder("encrypt")
    fresh(); yield 0.2
    E.ed.type_text("Secret words in the document.")
    path = os.path.join(D, "secret.docx")
    check("saved", win.save_to(path)); yield 0.3
    answers = ["pa,ss word", "pa,ss word"]
    win.dialogs.ask_password = lambda *a, **k: answers.pop(0) if answers else None
    MSG.clear()
    win.encrypt_dialog(); yield 0.5
    data = read(path)
    check("the file is a compound file, not a zip", data[:8] == OLE and data[:2] != b"PK", data[:8])
    check("the text isn't in the file", b"Secret" not in data and "Secret".encode("utf-16-le") not in data)
    check("Writer says it's encrypted", any("encrypted" in m for m in MSG), MSG)
    check("not modified after encrypting", not E.modified)
    plain = ENC.decrypt(data, "pa,ss word")
    import io
    doc = zipfile.ZipFile(io.BytesIO(plain)).read("word/document.xml").decode()
    check("it decrypts with the whole password (commas kept)", "Secret words in the document." in doc)
    try:
        ENC.decrypt(data, "wrong")
        check("a wrong password is refused", False)
    except ENC.WrongPassword:
        check("a wrong password is refused", True)
    # open it: a wrong password first, then the right one
    tries = []
    pw_answers = ["wrong", "pa,ss word"]
    win.dialogs.ask_password = lambda title, label, **k: (tries.append(label), pw_answers.pop(0))[1]
    MSG.clear()
    win.open_file(path); yield 1.5
    check("opened with the password", "Secret words in the document." in str(body(E.ed)), body(E.ed))
    check("asked again after the wrong password", len(tries) == 2 and "incorrect" in tries[1], tries)
    check("it keeps its path", E.path == path and not E.is_new, E.path)
    check("no decrypted copy left behind", not any(f.startswith("bpss-open-") for f in os.listdir(tempfile.gettempdir())))
    # its own saves stay encrypted, and so does the AutoRecover copy
    E.ed.type_text("More. ")
    E.view.after_edit()
    check("saved again", win.save()); yield 0.3
    again = read(path)
    check("still encrypted after a save", again[:8] == OLE and b"More" not in again)
    check("the new text is in it", "More." in zipfile.ZipFile(io.BytesIO(ENC.decrypt(again, "pa,ss word"))).read("word/document.xml").decode())
    E.ed.type_text("Unsaved. ")
    E.view.after_edit()
    win._autorecover(); yield 0.5
    rec = win.app._recover_path(win)
    check("the AutoRecover copy is encrypted too", os.path.exists(rec) and read(rec)[:8] == OLE)
    win.app.clear_autorecover(win)
    E.ed.mark_saved()
    # cancelling the password: no document, no error message
    win.dialogs.ask_password = lambda *a, **k: None
    MSG.clear()
    win.open_file(path); yield 1.0
    check("cancelled: not opened, no error", E.path == path and not MSG, (E.path, MSG))
    # an empty password takes the encryption off
    win.dialogs.ask_password = lambda title, label, allow_empty=False: "pa,ss word"
    win.open_file(path); yield 1.5
    win.dialogs.ask_password = lambda title, label, allow_empty=False: "" if allow_empty else None
    MSG.clear()
    win.encrypt_dialog(); yield 0.5
    check("password removed: a plain .docx again", read(path)[:2] == b"PK", read(path)[:8])
    check("it says so", any("removed" in m for m in MSG), MSG)
    E.ed.mark_saved()


run_scenarios(subdoc_paths_stay_in_the_folder, existing_files_are_not_replaced_unasked,
              autorecover_writes_no_subdocuments, copies_leave_the_document_modified,
              encrypt_with_password, outfile=os.path.join(ROOT, "results.txt"))
