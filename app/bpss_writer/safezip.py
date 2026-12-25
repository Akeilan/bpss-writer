"""Zip packages read with the same limits as the engine (SR-80, after SR-33 in core/src/package.rs):
no part may unpack to more than 512 MB, the parts read from one package to more than 1 GB in all,
and a package may not have more than 100,000 entries. A crafted file (a "zip bomb") is refused
with an error instead of filling the memory.

Each part is checked against the size it declares before it is opened, and zipfile never
returns more than that declared size (it stops at it and checks the CRC), so the read itself
is limited too."""
import zipfile

MAX_PART = 512 << 20
MAX_TOTAL = 1 << 30
MAX_ENTRIES = 100_000


class TooLarge(zipfile.BadZipFile):
    """The package unpacks to more than the limits allow (a BadZipFile, so every reader's
    existing handling of a damaged file applies)."""


class SafeZip(zipfile.ZipFile):
    """zipfile.ZipFile for reading, with the limits above."""

    def __init__(self, file, mode="r", *args, **kwargs):
        super().__init__(file, mode, *args, **kwargs)
        self._unpacked = 0
        self._counted = set()      # a part read twice counts once
        if mode == "r" and len(self.infolist()) > MAX_ENTRIES:
            self.close()
            raise TooLarge("the package has more than %d entries" % MAX_ENTRIES)

    def open(self, name, mode="r", pwd=None, **kwargs):
        if mode == "r":
            info = name if isinstance(name, zipfile.ZipInfo) else self.getinfo(name)
            size = info.file_size
            if size > MAX_PART:
                raise TooLarge("%s unpacks to more than %d MB" % (info.filename, MAX_PART >> 20))
            if info.filename not in self._counted:
                if self._unpacked + size > MAX_TOTAL:
                    raise TooLarge("the package unpacks to more than %d MB" % (MAX_TOTAL >> 20))
                self._unpacked += size
                self._counted.add(info.filename)
        return super().open(name, mode, pwd, **kwargs)


def open_zip(file):
    """A package to read, with the limits."""
    return SafeZip(file)
