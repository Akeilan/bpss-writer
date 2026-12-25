import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
# SR-86: an .odt's tracked paragraph marks open as tracked paragraph marks (an insertion running
# into the next paragraph inserted the mark; a deletion spanning paragraphs deleted the marks),
# and tracked formatting changes, which ODF records without the formatting from before, are
# named in a message on opening instead of vanishing unsaid. Written in a fresh temporary folder.
import os
import shutil
import tempfile
import zipfile

ROOT = tempfile.mkdtemp(prefix="bpss-n63-")
MSG = []
win.dialogs.message = lambda text, *a, **k: MSG.append(text)

HEAD = '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:dc="http://purl.org/dc/elements/1.1/"
 office:version="1.2"><office:body><office:text>
<text:tracked-changes text:track-changes="true">'''
TAIL = '</office:text></office:body></office:document-content>'


def region(cid, kind, who, body=""):
    return ('<text:changed-region text:id="%s"><text:%s><office:change-info><dc:creator>%s</dc:creator>'
            '<dc:date>2026-12-0%dT10:00:00</dc:date></office:change-info>%s</text:%s></text:changed-region>'
            % (cid, kind, who, len(cid), body, kind))


def make_odt(name, regions, body):
    path = os.path.join(ROOT, name)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.text", compress_type=zipfile.ZIP_STORED)
        z.writestr("content.xml", HEAD + "".join(regions) + "</text:tracked-changes>" + body + TAIL)
    return path


def paras():
    return [E.ed.para_text_of(n) for k, n, _t in E.ed.body_blocks() if k == "p"]


def inserted_paragraph_mark():
    p = make_odt("ins.odt", [region("c1", "insertion", "Ann Inserter")],
                 '<text:p>Start <text:change-start text:change-id="c1"/>new words</text:p>'
                 '<text:p>more new<text:change-end text:change-id="c1"/> old end.</text:p>')
    MSG.clear()
    win.open_file(p); yield 1.5
    ch = E.ed.changes()
    check("the paragraph mark is a tracked insertion", any(c[0] == "Insert" and c[6] == "\u00b6" and
                                                           c[1] == "Ann Inserter" for c in ch), ch)
    check("the inserted text is tracked in both paragraphs", any("new words" in c[6] for c in ch)
          and any("more new" in c[6] for c in ch), ch)
    E.ed.accept_reject_all(False)
    E.view.after_edit(); yield 0.2
    check("rejecting it all gives back the one paragraph", paras() == ["Start  old end."], paras())
    check("no message: nothing was left out", not MSG, MSG)
    E.ed.mark_saved()


def deleted_paragraph_marks():
    p = make_odt("del.odt", [region("c22", "deletion", "Del Person",
                                    "<text:p>end of one</text:p><text:p>start of two</text:p>")],
                 '<text:p>Before <text:change text:change-id="c22"/>after.</text:p>')
    win.open_file(p); yield 1.5
    ch = E.ed.changes()
    check("the deleted paragraph mark is tracked", any(c[0] == "Delete" and c[6] == "\u00b6" for c in ch), ch)
    check("both pieces of deleted text are tracked", any("end of one" in c[6] for c in ch)
          and any("start of two" in c[6] for c in ch), ch)
    check("the deletion's author is kept", all(c[1] == "Del Person" for c in ch), ch)
    E.ed.accept_reject_all(False)
    E.view.after_edit(); yield 0.2
    check("rejecting it gives back both paragraphs", paras() == ["Before end of one", "start of twoafter."], paras())
    win.open_file(p); yield 1.5
    E.ed.accept_reject_all(True)
    E.view.after_edit(); yield 0.2
    check("accepting it leaves one paragraph", paras() == ["Before after."], paras())
    E.ed.mark_saved()


def whole_paragraphs_deleted():
    p = make_odt("delp.odt", [region("c333", "deletion", "Del Person",
                                     "<text:p>gone one</text:p><text:p>gone two</text:p>")],
                 '<text:p>Kept first.</text:p><text:change text:change-id="c333"/><text:p>Kept last.</text:p>')
    win.open_file(p); yield 1.5
    check("the deleted paragraphs are there, tracked", any("gone one" in c[6] for c in E.ed.changes())
          and any("gone two" in c[6] for c in E.ed.changes()), E.ed.changes())
    E.ed.accept_reject_all(True)
    E.view.after_edit(); yield 0.2
    check("accepting takes them out with their marks", paras() == ["Kept first.", "Kept last."], paras())
    E.ed.mark_saved()


def format_changes_named_on_open():
    p = make_odt("fmt.odt", [region("c1", "format-change", "Fmt Person"), region("c22", "insertion", "Ann")],
                 '<text:p><text:change-start text:change-id="c1"/>bolded<text:change-end text:change-id="c1"/> '
                 '<text:change-start text:change-id="c22"/>added<text:change-end text:change-id="c22"/></text:p>')
    MSG.clear()
    win.open_file(p); yield 1.5
    check("opening says the formatting changes were not kept", any("formatting change" in m for m in MSG), MSG)
    check("the insertion is still kept", any(c[0] == "Insert" and "added" in c[6] for c in E.ed.changes()),
          E.ed.changes())
    check("the text is all there", paras() == ["bolded added"], paras())
    E.ed.mark_saved()


def cleanup():
    shutil.rmtree(ROOT, ignore_errors=True)
    yield 0.1


run_scenarios(inserted_paragraph_mark, deleted_paragraph_marks, whole_paragraphs_deleted,
              format_changes_named_on_open, cleanup, outfile="/dev/null")
