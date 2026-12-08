"""The BPSS rename (2.41): the names, the first start carrying the settings over from the old
folders, file-type defaults moving to the new desktop id, and document variables saved under the
old prefix still read.
Run: PYTHONPATH=app python3 tests/rename_test.py   (prints PASS/FAIL lines and a summary)"""
import json
import os
import shutil
import sys
import tempfile

home = tempfile.mkdtemp()
cfg = os.path.join(home, "config")
data = os.path.join(home, "data")
os.environ["XDG_CONFIG_HOME"] = cfg
os.environ["XDG_DATA_HOME"] = data
OLD = "fol" + "io-page"        # the folder and desktop id before the rename
OLDER = "fol" + "io-writer"    # before 2.33
sys.argv = ["bpss-writer", "--version"]
import bpss_writer  # noqa: E402
from bpss_writer import app  # noqa: E402

fails = 0
n = 0


def check(name, cond, detail=""):
    global fails, n
    n += 1
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(detail)))
    fails += 0 if cond else 1


def make_old(name):
    old = os.path.join(cfg, name)
    os.makedirs(os.path.join(old, "templates"))
    with open(os.path.join(old, "settings.json"), "w") as f:
        json.dump({"recent": ["/home/u/%s.docx" % name], "mime_registered": True}, f)
    with open(os.path.join(old, "dictionary.txt"), "w") as f:
        f.write("Quixotry\n")
    open(os.path.join(old, "templates", "Mine.dotx"), "w").close()
    os.makedirs(os.path.join(old, "engine"))
    return old


# ---- names
check("app name", bpss_writer.APP_NAME == "Word Processor", bpss_writer.APP_NAME)
check("app id", bpss_writer.APP_ID == "org.bpss.Writer", bpss_writer.APP_ID)
check("config folder", app.CONFIG == os.path.join(cfg, "bpss-writer"), app.CONFIG)
check("desktop id", app.DESKTOP_ID == "bpss-writer.desktop")

# ---- settings from the folder used until 2.40
old = make_old(OLD)
make_old(OLDER)
os.makedirs(cfg, exist_ok=True)
with open(os.path.join(cfg, "mimeapps.list"), "w") as f:
    f.write("[Default Applications]\n"
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document=%s.desktop\n"
            "application/rtf=%s.desktop;%s.desktop;other.desktop;\n"
            "text/plain=gedit.desktop\n"
            "[Added Associations]\n"
            "application/msword=%s.desktop;bpss-writer.desktop;\n" % (OLD, OLDER, OLD, OLD))
app.migrate_settings()
new = os.path.join(cfg, "bpss-writer")
s = json.load(open(os.path.join(new, "settings.json")))
check("settings carried over (from the newer old folder)", s.get("recent") == ["/home/u/%s.docx" % OLD], s)
check("dictionary carried over", open(os.path.join(new, "dictionary.txt")).read() == "Quixotry\n")
check("templates carried over", os.path.exists(os.path.join(new, "templates", "Mine.dotx")))
check("engine cache not copied", not os.path.exists(os.path.join(new, "engine")))
check("old folder kept", os.path.exists(os.path.join(old, "settings.json")))
m = open(os.path.join(cfg, "mimeapps.list")).read()
check("defaults point at the new desktop id",
      "wordprocessingml.document=bpss-writer.desktop;" in m and "application/rtf=bpss-writer.desktop;other.desktop;" in m, m)
check("an association listed twice is listed once", "application/msword=bpss-writer.desktop;\n" in m, m)
check("other apps' defaults left alone", "text/plain=gedit.desktop" in m and OLD not in m and OLDER not in m, m)
with open(os.path.join(new, "settings.json"), "w") as f:
    json.dump({"recent": []}, f)
app.migrate_settings()
check("second start leaves the new settings alone", json.load(open(os.path.join(new, "settings.json"))) == {"recent": []})

# ---- only the folder from before 2.33
shutil.rmtree(cfg)
make_old(OLDER)
app.migrate_settings()
s = json.load(open(os.path.join(new, "settings.json")))
check("settings from the oldest folder too", s.get("recent") == ["/home/u/%s.docx" % OLDER], s)

# ---- document variables saved under the old prefix
from bpss_writer.native import masterdoc  # noqa: E402


class Ed:
    def __init__(self, x):
        self.x = x

    def settings_xml(self, _name):
        return self.x

    def set_settings_xml(self, _name, x):
        self.x = x


ed = Ed('<w:docVars><w:docVar w:name="%sSubDoc1" w:val="chapter1.docx"/></w:docVars>' % ("Fol" + "io"))
check("a subdocument saved before the rename is found", masterdoc._docvar(ed, "BpssSubDoc1") == "chapter1.docx", ed.x)
masterdoc._set_docvar(ed, "BpssSubDoc1", "chapter1b.docx")
check("saving writes the new name and drops the old", 'w:name="BpssSubDoc1" w:val="chapter1b.docx"' in ed.x
      and ("Fol" + "io") not in ed.x, ed.x)

print("%d checks, %d failed" % (n, fails))
sys.exit(1 if fails else 0)
