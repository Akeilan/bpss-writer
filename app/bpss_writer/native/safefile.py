"""Writing a document's file safely (SR-60d), as the engine does it (package::replace_file):
the new content goes to a temporary file beside the real file (a symbolic link is followed, so
the link stays a link), takes the old file's permissions, is flushed to disk, and is renamed over
the old file; the folder is flushed too."""
import os


def real(path):
    """The file `path` names, through any symbolic links."""
    return os.path.realpath(path)


def temp_for(path):
    """A temporary name beside the real file, for writing a new version of it."""
    return real(path) + ".bpss-tmp"


def replace(tmp, path):
    """Put the finished file `tmp` in place of `path` (its real file), keeping that file's
    permissions, with the data and the rename on disk before this returns."""
    target = real(path)
    try:
        mode = os.stat(target).st_mode & 0o7777
    except OSError:
        mode = None
    if mode is not None:
        try:
            os.chmod(tmp, mode)
        except OSError:
            pass
    fd = os.open(tmp, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, target)
    try:
        dfd = os.open(os.path.dirname(target) or ".", os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass


def write(path, data):
    """Write bytes (or text, as UTF-8) as the file at `path`, safely."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    tmp = temp_for(path)
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
        replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
