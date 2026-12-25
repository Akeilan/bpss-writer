import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
# SR-34: Ctrl+S over an .odt/.doc/.rtf runs the compatibility check Save As runs, and an .odt's
# tracked changes open as tracked changes. SR-76: a document with a password to open is not
# written to a format without encryption unasked, and the versions kept without the password go
# when it is encrypted. Everything is written in a fresh temporary folder.
import os
import tempfile
import zipfile

from bpss_writer import compat as C
from bpss_writer import docprotect as DP
from bpss_writer.native import encryption as ENC

ROOT = tempfile.mkdtemp(prefix="bpss-n60-")
MSG = []
win.dialogs.message = lambda text, *a, **k: MSG.append(text)
OLE = bytes.fromhex("D0CF11E0A1B11AE1")

CONTENT = '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:dc="http://purl.org/dc/elements/1.1/"
 office:version="1.2"><office:body><office:text>
<text:tracked-changes text:track-changes="true">
<text:changed-region text:id="ct1"><text:insertion><office:change-info><dc:creator>Alice Editor</dc:creator>
<dc:date>2026-12-01T10:00:00</dc:date></office:change-info></text:insertion></text:changed-region>
<text:changed-region text:id="ct2"><text:deletion><office:change-info><dc:creator>Bob Reviewer</dc:creator>
<dc:date>2026-12-02T11:00:00</dc:date></office:change-info><text:p>removed words</text:p></text:deletion></text:changed-region>
<text:changed-region text:id="ct3"><text:insertion><office:change-info><dc:creator>Alice Editor</dc:creator>
<dc:date>2026-12-03T12:00:00</dc:date></office:change-info></text:insertion></text:changed-region>
</text:tracked-changes>
<text:p>Kept start <text:change-start text:change-id="ct1"/>added text<text:change-end text:change-id="ct1"/> kept end.</text:p>
<text:p>Before <text:change text:change-id="ct2"/>after.</text:p>
<text:p>Span <text:change-start text:change-id="ct3"/>across</text:p>
<text:p>two paragraphs<text:change-end text:change-id="ct3"/> done.</text:p>
</office:text></office:body></office:document-content>'''


def make_odt(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.text", compress_type=zipfile.ZIP_STORED)
        z.writestr("content.xml", CONTENT)


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def odt_tracked_changes_open_as_tracked_changes():
    path = os.path.join(ROOT, "tracked.odt")
    make_odt(path)
    win.open_file(path); yield 1.5
    ch = E.ed.changes()
    kinds = [(c[0], c[1], c[6]) for c in ch]
    check("an insertion by its author", any(k[1] == "Alice Editor" and "added text" in k[2] for k in kinds), kinds)
    check("a deletion by its author, with what it took out",
          any(k[1] == "Bob Reviewer" and "removed words" in k[2] for k in kinds), kinds)
    check("an insertion across two paragraphs is tracked in both",
          any("across" in k[2] for k in kinds) and any("two paragraphs" in k[2] for k in kinds), kinds)
    types = {c[0] for c in ch}
    check("both kinds", len(types) >= 2, types)
    check("dates kept", any(c[2].startswith("2026-12-02") for c in ch), [c[2] for c in ch])
    E.ed.mark_saved()


def ctrl_s_over_odt_runs_the_compatibility_check():
    path = os.path.join(ROOT, "check.odt")
    make_odt(path)
    win.open_file(path); yield 1.5
    before = read(path)
    calls = []
    real = C.dialog
    C.dialog = lambda w, fmt=None, saving=False: (calls.append((fmt, saving)), False)[1]
    try:
        E.ed.type_text("x")
        E.view.after_edit(); yield 0.2
        ok = win.save(); yield 0.3
        check("Ctrl+S asked the checker (tracked changes are lost in .odt)", calls == [("odt", True)], calls)
        check("cancelled in the checker: not saved", ok is False and read(path) == before)
        C.dialog = lambda w, fmt=None, saving=False: (calls.append((fmt, saving)), True)[1]
        ok = win.save(); yield 0.5
        check("Continue in the checker: saved", ok and read(path) != before, ok)
    finally:
        C.dialog = real
    E.ed.mark_saved()


def encrypted_document_not_saved_plain_unasked():
    win.new_document(); yield 1.0
    fresh(); yield 0.2
    E.ed.type_text("Secret words in the document.")
    E.view.after_edit()
    path = os.path.join(ROOT, "secret.docx")
    check("saved as .docx", win.save_to(path)); yield 0.3
    # a few saves keep plain versions of it
    for word in ("One. ", "Two. "):
        E.ed.type_text(word)
        E.view.after_edit()
        win.save(); yield 0.3
    had = len(DP.versions(win.app, path))
    check("plain versions were kept before encrypting", had >= 1, had)
    # Keep: the versions stay, and the document is encrypted all the same
    asked = []
    win.dialogs.confirm = lambda text, yes="OK", no="Cancel", title=None: (asked.append((text, yes, no)), False)[1]
    answers = ["pw-60", "pw-60"]
    win.dialogs.ask_password = lambda *a, **k: answers.pop(0) if answers else None
    MSG.clear()
    win.encrypt_dialog(); yield 0.5
    check("asked once before deleting, naming how many", len(asked) == 1 and
          asked[0][0].startswith("%d earlier version" % had), asked)
    check("Delete is the default answer, Keep the other", asked and asked[0][1:] == ("Delete", "Keep"), asked)
    check("Keep: encrypted all the same", read(path)[:8] == OLE and E.password == "pw-60")
    check("Keep: the versions are still there", len(DP.versions(win.app, path)) == had, DP.versions(win.app, path))
    check("Keep: nothing said about deleting", not any("deleted" in m for m in MSG), MSG)
    # take the password off, then encrypt again and answer Delete
    win.dialogs.ask_password = lambda title, label, allow_empty=False: "" if allow_empty else None
    win.encrypt_dialog(); yield 0.5
    check("password off again", read(path)[:2] == b"PK" and not E.password)
    asked.clear()
    win.dialogs.confirm = lambda text, yes="OK", no="Cancel", title=None: (asked.append((text, yes, no)), True)[1]
    answers = ["pw-60", "pw-60"]
    win.dialogs.ask_password = lambda *a, **k: answers.pop(0) if answers else None
    MSG.clear()
    win.encrypt_dialog(); yield 0.5
    check("asked again", len(asked) == 1, asked)
    check("encrypted", read(path)[:8] == OLE)
    check("Delete: the plain versions are gone", DP.versions(win.app, path) == [], DP.versions(win.app, path))
    check("it says they were deleted", any("deleted" in m for m in MSG), MSG)
    # no versions left: encrypting again (a new password) asks nothing
    asked.clear()
    answers = ["pw-60", "pw-60"]
    win.encrypt_dialog(); yield 0.5
    check("no versions, no question", asked == [], asked)
    # a save keeps a version again, and that one is a copy of the encrypted file
    E.ed.type_text("Three. ")
    E.view.after_edit()
    win.save(); yield 0.3
    vs = DP.versions(win.app, path)
    check("versions kept after encrypting are encrypted", vs and all(read(v[1])[:8] == OLE for v in vs),
          [read(v[1])[:8] for v in vs])
    # Save As .odt / .rtf: asked first; No writes nothing
    asked = []
    for fmt in ("odt", "rtf", "txt"):
        out = os.path.join(ROOT, "secret." + fmt)
        win.dialogs.confirm = lambda text, *a, **k: (asked.append(text), False)[1]
        ok = win.save_to(out); yield 0.3
        check("%s: refused without a yes" % fmt, ok is False and not os.path.exists(out), (ok, os.path.exists(out)))
    check("the question names the password", asked and all("password" in t for t in asked), asked)
    check("still encrypted with it after refusing", E.password == "pw-60")
    # Yes: written plain, and the document's own file no longer has a password
    win.dialogs.confirm = lambda text, *a, **k: True
    out = os.path.join(ROOT, "secret.odt")
    ok = win.save_to(out); yield 1.0
    check("yes: saved as .odt", ok and os.path.exists(out), ok)
    check("the document no longer claims a password", not E.password, E.password)
    E.ed.mark_saved()


def ctrl_s_over_rtf_runs_the_check_too():
    win.new_document(); yield 1.0
    fresh(); yield 0.2
    E.ed.type_text("Plain words.")
    E.view.after_edit()
    path = os.path.join(ROOT, "plain.rtf")
    win.dialogs.confirm = lambda text, *a, **k: True
    check("saved as .rtf", win.save_to(path)); yield 0.5
    seen = []
    real = C.check_before_save
    C.check_before_save = lambda w, fmt: (seen.append(fmt), True)[1]
    try:
        E.ed.type_text(" More.")
        E.view.after_edit()
        win.save(); yield 0.5
    finally:
        C.check_before_save = real
    check("Ctrl+S over .rtf goes through the check", seen == ["rtf"], seen)
    E.ed.mark_saved()


run_scenarios(odt_tracked_changes_open_as_tracked_changes, ctrl_s_over_odt_runs_the_compatibility_check,
              encrypted_document_not_saved_plain_unasked, ctrl_s_over_rtf_runs_the_check_too,
              outfile=os.path.join(ROOT, "results.txt"))
