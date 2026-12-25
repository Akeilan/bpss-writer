import os as _o; TESTS = _o.environ.get("BPSS_WRITER_TESTS") or (lambda f: f(f, _o.path.dirname(_o.path.abspath(_o.environ.get("BPSS_TEST_SCRIPT", "./x")))))(lambda f, d: d if _o.path.exists(_o.path.join(d, "common.py")) or d in ("/", "") else f(f, _o.path.dirname(d))); exec(open(TESTS + "/common.py").read())
exec(open(TESTS + "/word/wc.py").read())
# SR-80: the app's own zip readers (.odt, .docx read in Python, embedded fonts, ...) have the
# engine's limits (SR-33): 512 MB a part, 1 GB a package, 100,000 entries. Crafted packages
# ("zip bombs", a few hundred KB on disk) are refused instead of filling the memory.
import os
import shutil
import tempfile
import time
import zipfile

from bpss_writer import safezip as SZ

ROOT = tempfile.mkdtemp(prefix="bpss-n62-")
MSG = []
win.dialogs.message = lambda text, *a, **k: MSG.append(text)
MB = 1 << 20
ZEROS = b"\0" * MB


def bomb(path, parts, first=None):
    """A package whose parts (name, MB of zeros) unpack far beyond their size on disk."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        if first:
            z.writestr(*first, compress_type=zipfile.ZIP_STORED)
        for name, mb in parts:
            with z.open(name, "w", force_zip64=True) as fh:
                for _i in range(mb):
                    fh.write(ZEROS)
    return path


def raises_too_large(fn):
    try:
        fn()
    except getattr(SZ, "TooLarge", ()) as e:
        return str(e) or True
    except Exception as e:     # noqa: BLE001 - anything else is a failure of the check
        return False if not isinstance(e, MemoryError) else "MemoryError"
    return False


def part_over_512_mb():
    p = bomb(os.path.join(ROOT, "big.docx"), [("word/document.xml", 513)])
    check("the crafted file is small on disk", os.path.getsize(p) < 8 * MB, os.path.getsize(p))
    from bpss_writer.native import docxread
    t = time.time()
    r = raises_too_large(lambda: docxread.read(p))
    check("docxread refuses a part over 512 MB", r, r)
    check("refused at once, not after unpacking it", time.time() - t < 5, time.time() - t)
    p2 = bomb(os.path.join(ROOT, "big.odt"), [("content.xml", 513)],
              first=("mimetype", "application/vnd.oasis.opendocument.text"))
    from bpss_writer.native import odfread
    r = raises_too_large(lambda: odfread.Reader(p2))
    check("odfread refuses a part over 512 MB", r, r)
    yield 0.1
    MSG.clear()
    ok = win.open_file(p2); yield 1.5
    check("opening it fails cleanly, with a message", not ok and MSG, (ok, MSG))
    check("the app is still here", E is not None)


def package_over_1_gb():
    p = bomb(os.path.join(ROOT, "total.docx"), [("word/a.xml", 400), ("word/b.xml", 400), ("word/c.xml", 400)])
    def read_all():
        with SZ.SafeZip(p) as z:
            for n in z.namelist():
                z.read(n)
    r = raises_too_large(read_all)
    check("more than 1 GB from one package is refused", r, r)
    with SZ.SafeZip(p) as z:
        a = len(z.read("word/a.xml"))
        a += len(z.read("word/a.xml"))       # the same part again counts once
        b = len(z.read("word/b.xml"))
    check("parts within the limits read whole", a == 800 * MB and b == 400 * MB, (a, b))
    os.remove(p)
    yield 0.1


def too_many_entries():
    p = os.path.join(ROOT, "many.docx")
    with zipfile.ZipFile(p, "w", zipfile.ZIP_STORED) as z:
        for i in range(100_001):
            z.writestr("e%d" % i, b"")
    r = raises_too_large(lambda: SZ.SafeZip(p))
    check("more than 100,000 entries are refused", r, r)
    from bpss_writer.native import odfread
    r = raises_too_large(lambda: odfread.Reader(p))
    check("odfread refuses it", r, r)
    yield 0.1


def readers_use_the_limits():
    app_dir = os.path.dirname(os.path.dirname(SZ.__file__))
    plain = []
    for d, _s, fs in os.walk(os.path.join(app_dir, "bpss_writer")):
        for f in fs:
            if f.endswith(".py") and f not in ("safezip.py", "icons.py"):
                src = open(os.path.join(d, f), encoding="utf-8").read()
                for line in src.splitlines():
                    if "zipfile.ZipFile(" in line and '"w"' not in line:
                        plain.append("%s: %s" % (f, line.strip()))
    check("no reader opens a zip without the limits (icons.py reads the app's own icons)", not plain, plain)
    yield 0.1


def cleanup():
    shutil.rmtree(ROOT, ignore_errors=True)
    yield 0.1


run_scenarios(part_over_512_mb, package_over_1_gb, too_many_entries, readers_use_the_limits, cleanup,
              outfile="/dev/null")
