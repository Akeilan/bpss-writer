# Word Processor

A word processor with a ribbon, for Zorin OS and Linux Mint. Part of the Basic Productivity
Software Suite (BPSS). The package and command are `bpss-writer`.

`.docx` is its own format: it reads and writes it directly with its own engine and does not go
through another office suite. It also reads and writes `.doc` (Word 97-2003 format), `.rtf`,
`.odt`, `.txt` and `.html`, and saves PDF.

## What's new in 2.43

- **A sun-washed ribbon** in Solarpunk Dream: the ribbon and its tabs run from warm gold at the
  left, through pale cream, to a pale wash of the app's green, with the gold line under it.
- **Clearer window buttons**: minimise, maximise and close sit on soft rounded backings, so they
  stand out over the sunny end of the title bar.

## What's new in 2.42

- **Solarpunk Dream**, the new look and the default: the title bar runs from the app's green
  toward sunlight, over a warm cream ribbon with a gold line. The ribbon itself is unchanged.
  Colorful, Dark Gray, Black and White are still in File ▸ Options ▸ General ▸ Theme.
- **Backdrop**: the field round the page is no longer only grey. File ▸ Options ▸ General ▸
  Backdrop: *Grey*; *Picture*, which stays put while the pages scroll over it (a river picture
  comes with the suite; choose any other); or *Glass*, where the window is see-through round the
  page and the desktop blurs what is behind it (with a compositor that blurs, such as Orrery or
  KWin). It is one setting for the whole suite, kept in `~/.config/bpss/look.json`, and every
  open app follows a change at once.

## What's new in 2.41

- New name: **Word Processor** (`bpss-writer`). The first start copies your settings, templates,
  Quick Parts, sources and dictionaries from the old settings folder, which is left as it was.
  File-type defaults made for the old name move to the new one, and the old commands still work.
- Documents saved before the rename keep their master-document and mail-merge links.

## What it does

- **Ribbon**, with KeyTips (press Alt), ScreenTips, a File view and the usual keyboard
  shortcuts. Themes of its own, light and dark, whatever the desktop is set to, and a backdrop
  round the page: grey, a picture or glass.
- **Writing**: styles, lists, tables (nested too), columns, sections, headers and footers,
  footnotes and endnotes, bookmarks, cross-references, captions, an index and a table of
  contents, hyphenation, line numbers, a watermark, drop caps.
- **Pictures and drawings**: pictures with wrapping, crop and background removal, shapes,
  text boxes, decorative text, diagrams, charts, icons, screenshots and screen clippings, ink.
- **3D models**: a glTF model (`.glb`, `.gltf`) read and drawn here, turned from the views
  gallery or to exact angles. It is saved in the `.docx` the standard way, as a model part with
  a picture of the current view, so other word processors that read models open it as one and
  every other reader sees the picture.
- **Equations**: typed in linear format (`a^2+b^2=c^2`) and laid out as built-up equations.
- **Reviewing**: track changes, comments, compare two documents, spelling and grammar as you
  type, a thesaurus, read aloud, a reading view, protection and restricted editing.
- **Version history**: every save keeps how the document stood before it, on this computer.
  File ▸ Info lists them with their dates; open one read-only, compare it with what is there
  now, or restore it. Options ▸ Save says how many to keep, or turns it off.
- **Mail merge**: letters, labels and envelopes from a spreadsheet or a table.
- **Developer**: content controls, macros in Python, document properties.
- **With the rest of the suite**: copy and paste with Spreadsheet, Presentations and Paint.

## Layout

| Folder | What's in it |
| --- | --- |
| `app/bpss_writer` | the interface, in Python with GTK 3 |
| `core` | the document engine, in Rust (about 23,000 lines): the model, layout, and every file format |
| `share` | templates, icons, fonts, autocorrect lists, the manual page |
| `tests` | the test suites (see below) |
| `tools` | build, release and maintenance scripts |

## Building and testing

```sh
cd core && cargo build --release        # the engine
./build-deb.sh out/                     # the package, and the transitional ones for the old names
tools/run_native_tests.sh               # the engine and interface tests
tools/run_word_tests.sh                 # .docx parity: files written here, read back
tools/run_theme_audit.sh                # desktop themes don't show through
XD=97 tools/release.sh                  # everything, on the test machines
cd core && cargo deny --all-features check licenses   # the engine's crate licences
```

Needs python3-gi, GTK 3, Cairo, Poppler, python3-enchant and the Carlito, Caladea and Liberation
fonts (metric-compatible free fonts); see `Depends` in `build-deb.sh` for the full list.

## Licence

MIT; see `LICENSE`. Third-party material and its licences are listed in `NOTICE`.
