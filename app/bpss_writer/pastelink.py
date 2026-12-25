"""Paste Special > Paste link: text copied from a saved document is pasted as
a LINK field pointing at a bookmark of the copied text in the source, and
updates from it (F9, or right-click Update Link), as in the original."""

SOURCE = {}


def remember_copy(win, text):
    """Called on Copy: keep where the copied text is, so it can be linked to."""
    SOURCE.clear()
    ed = win.engine.ed
    if ed is None or not text or ed.story() != "body":
        return
    SOURCE.update(win=win, text=text, range=tuple(ed.selection_range()))


def available(win, clip_text):
    """Can the clipboard be pasted as a link?"""
    src = SOURCE.get("win")
    return bool(src is not None and src is not win and SOURCE.get("text") and
                (clip_text or "").strip() == SOURCE["text"].strip())


def paste(win):
    src = SOURCE.get("win")
    if src is None:
        return False
    if not src.engine.path:
        win.dialogs.message("Save the document you copied from first, then paste the "
                            "link again.")
        return False
    sed = src.engine.ed
    names = set(sed.all_bookmark_names())
    n = 1
    while "OLE_LINK%d" % n in names:
        n += 1
    name = "OLE_LINK%d" % n
    keep = tuple(sed.selection_range())
    pa, a, pb, b = SOURCE["range"]
    if not sed.select_nodes(pa, a, pb, b) or not sed.add_bookmark(name):
        win.dialogs.message("The text you copied has changed in its document. Copy it again, "
                            "then paste the link.")
        sed.select_nodes(*keep)
        return False
    sed.select_nodes(*keep)
    src.engine.view.document_changed()
    if not src.engine.save():
        return False
    path = src.engine.path.replace("\\", "\\\\").replace('"', "")
    ed = win.engine.ed
    ed.begin_group("Paste Link")
    try:
        ed.insert_field('LINK Word.Document.12 "%s" "%s" \\a \\t' % (path, name), SOURCE["text"])
    finally:
        ed.end_group()
    win.engine.view.after_edit()
    return True


def at_caret(win):
    """Is the caret in a pasted link?"""
    ed = win.engine.ed
    return ed is not None and ed.field_at_caret("LINK") is not None


def confirm_sources(win, all_fields):
    """Before an update the user asked for: the files the LINK and INCLUDETEXT fields it
    touches would read, named for the user to allow (SR-60b). Only the allowed ones are read;
    no update ever opens another file without this question. Returns the allowed files."""
    ed = win.engine.ed
    try:
        files = list(ed.linked_sources(all_fields))
    except AttributeError:
        return []
    if not files:
        ed.allow_linked([])
        return []
    shown = "\n".join("  " + f for f in files[:10]) + ("\n  \u2026" if len(files) > 10 else "")
    if len(files) == 1:
        text = "This update reads text from another file:\n\n%s\n\nRead it?" % shown
    else:
        text = "This update reads text from %d other files:\n\n%s\n\nRead them?" % (len(files), shown)
    ok = win.dialogs.confirm(text, yes="Read", no="Don\u2019t Read", title="Update Linked Text")
    ed.allow_linked(files if ok else [])
    return files if ok else []


def update_fields(win, all_fields):
    """Update fields as the user asked, linked files read only once confirmed."""
    ed = win.engine.ed
    confirm_sources(win, all_fields)
    try:
        return ed.update_fields(all_fields)
    finally:
        ed.allow_linked([])


def update(win):
    """Update Link: the links in the selection (all of them if there is none)."""
    ed = win.engine.ed
    update_fields(win, not ed.has_selection() and not at_caret(win))
    win.engine.view.after_edit()
