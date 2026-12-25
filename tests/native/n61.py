import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
# SR-60: linked fields read a file only once the user allows it (b); pasted control characters
# never make the saved XML unreadable (c); saving through a symbolic link keeps the link and the
# file's permissions (d). Everything is written in a fresh temporary folder.
import os
import stat
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT = tempfile.mkdtemp(prefix="bpss-n61-")
MSG = []
win.dialogs.message = lambda text, *a, **k: MSG.append(text)


def field_result(ed, _kind):
    return "\n".join(ed.para_text_of(n) for k, n, _t in ed.body_blocks() if k == "p")


def linked_fields_ask_before_reading():
    win.new_document(); yield 1.0
    fresh(); yield 0.2
    from bpss_writer.native import docxbuild as B
    src = os.path.join(ROOT, "source.docx")
    d = B.Doc()
    s = B.section()
    s["blocks"] = [B.para("Words from the linked file")]
    d.sections = [s]
    with open(src, "wb") as fh:
        fh.write(B.to_docx(d))
    ed = E.ed
    ed.insert_field('INCLUDETEXT "%s"' % src, "old result")
    E.view.after_edit(); yield 0.2
    text = lambda: field_result(E.ed, "INCLUDETEXT")  # noqa: E731
    check("the field shows its old result", "old result" in text(), text())
    # an update nobody asked for (the engine on its own) reads nothing
    ed.update_fields(True)
    check("an unconfirmed update leaves it alone", "old result" in text() and "linked file" not in text(), text())
    asked = []
    win.dialogs.confirm = lambda t, yes="OK", no="Cancel", title=None: (asked.append(t), False)[1]
    ed.select_all()
    win.actions.do_update_fields(); yield 0.3
    check("F9 names the file before reading it", len(asked) == 1 and src in asked[0], asked)
    check("Don't Read: the file is not read", "old result" in text(), text())
    win.dialogs.confirm = lambda t, yes="OK", no="Cancel", title=None: (asked.append(t), True)[1]
    ed.select_all()
    win.actions.do_update_fields(); yield 0.3
    check("Read: the field shows the file's text", "Words from the linked file" in text(), text())
    check("nothing stays allowed after the update", list(ed.linked_sources(True)) == [src])
    E.ed.mark_saved()


def control_characters_save_as_valid_xml():
    win.new_document(); yield 1.0
    fresh(); yield 0.2
    E.paste_data("text/plain;charset=utf-8", "terminal \x1b[1mbold\x1b[0m bell\x07 nul\x00 end")
    E.view.after_edit(); yield 0.2
    out = os.path.join(ROOT, "controls.docx")
    check("saved", win.save_to(out), MSG); yield 0.3
    with zipfile.ZipFile(out) as z:
        raw = z.read("word/document.xml")
    try:
        ET.fromstring(raw)
        ok = True
    except ET.ParseError as e:
        ok = str(e)
    check("document.xml is well-formed XML", ok is True, ok)
    check("the visible text is kept", b"bold" in raw and b"end" in raw)
    E.ed.mark_saved()


def save_through_symlink_keeps_link_and_mode():
    win.new_document(); yield 1.0
    fresh(); yield 0.2
    E.ed.type_text("Version one.")
    E.view.after_edit()
    real_dir = os.path.join(ROOT, "real")
    os.makedirs(real_dir, exist_ok=True)
    for ext in ("docx", "odt", "rtf", "txt"):
        real = os.path.join(real_dir, "doc." + ext)
        link = os.path.join(ROOT, "link." + ext)
        check("%s: first save" % ext, win.save_to(real)); yield 0.3
        os.chmod(real, 0o640)
        os.symlink(real, link)
        win.dialogs.confirm = lambda *a, **k: True
        E.ed.type_text(" More %s." % ext)
        E.view.after_edit()
        ok = win.save_to(link); yield 0.5
        check("%s: saved through the link" % ext, ok, MSG)
        check("%s: the link is still a link" % ext, os.path.islink(link))
        check("%s: the file keeps its permissions" % ext, stat.S_IMODE(os.stat(real).st_mode) == 0o640,
              oct(stat.S_IMODE(os.stat(real).st_mode)))
        check("%s: the new version is in the file" % ext, os.path.getsize(real) > 0 and
              os.path.getmtime(real) >= os.path.getmtime(link) - 1)
        check("%s: no temporary file left" % ext, not [n for n in os.listdir(real_dir) + os.listdir(ROOT)
                                                   if n.endswith(".bpss-tmp")])
        if ext != "txt":             # Plain Text is written as a copy; the document stays as it was
            check("%s: the document keeps the name it was saved as" % ext, E.path == link, E.path)
    with zipfile.ZipFile(os.path.join(real_dir, "doc.docx")) as z:
        check("the .docx holds the last edit", b"More docx." in z.read("word/document.xml"))
    E.ed.mark_saved()


def save_as_asks_about_the_file_really_written():
    """SR-60e: "report" typed with Word Document chosen: the question is about report.docx."""
    from bpss_writer import dialogs as DL
    folder = os.path.join(ROOT, "saveas")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "report.docx"), "wb") as fh:
        fh.write(b"old")
    answers = []

    class Btn:
        def get_style_context(self):
            return self

        def add_class(self, *_a):
            pass

    class FakeChooser:
        typed = [os.path.join(folder, "report"), os.path.join(folder, "report")]

        def __init__(self, *a, **k):
            self.filter = None
            self.overwrite = None

        def add_button(self, *a):
            return Btn()

        def set_do_overwrite_confirmation(self, v):
            self.overwrite = v
            answers.append(("gtk-overwrite", v))

        def add_filter(self, f):
            pass

        def set_filter(self, f):
            self.filter = f

        def get_filter(self):
            return self.filter

        def run(self):
            return DL.Gtk.ResponseType.ACCEPT if FakeChooser.typed else DL.Gtk.ResponseType.CANCEL

        def get_filename(self):
            return FakeChooser.typed.pop(0)

        def __getattr__(self, name):
            return lambda *a, **k: None

    real_chooser = DL.Gtk.FileChooserDialog
    asked = []
    replies = [False, True]
    win.dialogs.replace_ok = lambda path, parent=None: (asked.append(path), replies.pop(0))[1]
    DL.Gtk.FileChooserDialog = FakeChooser
    try:
        got = win.dialogs.save_file("report", "docx")
    finally:
        DL.Gtk.FileChooserDialog = real_chooser
        del win.dialogs.replace_ok
    yield 0.1
    check("GTK's question about the typed name is off", ("gtk-overwrite", True) not in answers, answers)
    want = os.path.join(folder, "report.docx")
    check("asked about report.docx (and asked again after Cancel)", asked == [want, want], asked)
    check("the extension is on the path returned", got == want, got)
    check("a new name needs no question", DL.Dialogs.save_target(os.path.join(folder, "new"), "odt")
          == os.path.join(folder, "new.odt"))


def first_start_leaves_existing_defaults_alone():
    """SR-60f: the first start sets Writer as the default only where no program is."""
    from bpss_writer import app as A
    calls = []

    class R:
        def __init__(self, out):
            self.stdout = out

    def fake(cmd, **k):
        calls.append(cmd)
        if cmd[1] == "query":
            return R("libreoffice-writer.desktop\n" if cmd[3] == "application/msword" else "")
        return R("")
    done = A.make_default(only_unclaimed=True, run=fake)
    yield 0.1
    check("another program's type is not taken over", "application/msword" not in done, done)
    check("unclaimed types are set", "application/rtf" in done and len(done) == len(A.MIME_DEFAULTS) - 1, done)
    check("nothing set for the claimed type", not any(c[1] == "default" and c[3] == "application/msword"
                                                       for c in calls), calls)
    src = open(A.__file__).read()
    check("the first start asks for unclaimed types only", "make_default(only_unclaimed=True)" in src)


run_scenarios(linked_fields_ask_before_reading, control_characters_save_as_valid_xml,
              save_through_symlink_keeps_link_and_mode, save_as_asks_about_the_file_really_written,
              first_start_leaves_existing_defaults_alone, outfile=os.path.join(ROOT, "results.txt"))
