//! Saving and the "modified" flag (SR-13): writing a copy of the document (the AutoRecover copy,
//! an export, a temporary file) must leave it modified; only saving its own file clears it.
use bpss_core::document::Document;
use bpss_core::editor::Editor;
use bpss_core::fonts::FontCache;

fn blank() -> Editor {
    let path = format!("{}/../share/templates/Normal-Letter.docx", env!("CARGO_MANIFEST_DIR"));
    Editor::new(Document::open_path(&path).unwrap(), FontCache::new())
}

fn scratch(name: &str) -> std::path::PathBuf {
    let d = std::env::temp_dir().join(format!("bpss-saving-{}-{name}", std::process::id()));
    std::fs::create_dir_all(&d).unwrap();
    d
}

#[test]
fn writing_a_copy_keeps_modified() {
    let d = scratch("copy");
    let mut e = blank();
    assert!(!e.modified);
    e.type_text("Unsaved work");
    assert!(e.modified);
    let copy = d.join("autorecover.docx");
    e.save(copy.to_str().unwrap()).unwrap();
    assert!(copy.exists());
    assert!(e.modified, "a copy (AutoRecover, export) doesn't save the document");
    e.save(d.join("again.docx").to_str().unwrap()).unwrap();
    assert!(e.modified);
    std::fs::remove_dir_all(&d).ok();
}

#[test]
fn saving_the_document_clears_modified() {
    let d = scratch("own");
    let mut e = blank();
    e.type_text("Saved work");
    let own = d.join("doc.docx");
    e.save_document(own.to_str().unwrap()).unwrap();
    assert!(own.exists());
    assert!(!e.modified);
    e.type_text(" and more");
    assert!(e.modified);
    std::fs::remove_dir_all(&d).ok();
}

/// SR-60d: saving over a symbolic link writes the file it points at (the link stays a link)
/// and keeps that file's permissions.
#[test]
fn save_keeps_symlink_and_permissions() {
    use std::os::unix::fs::PermissionsExt;
    let d = scratch("symlink");
    let real_dir = d.join("real");
    std::fs::create_dir_all(&real_dir).unwrap();
    let real = real_dir.join("report.docx");
    let mut e = blank();
    e.type_text("First version");
    e.save(real.to_str().unwrap()).unwrap();
    std::fs::set_permissions(&real, std::fs::Permissions::from_mode(0o640)).unwrap();
    let link = d.join("link.docx");
    let _ = std::fs::remove_file(&link);
    std::os::unix::fs::symlink(&real, &link).unwrap();
    e.type_text(" and the second");
    e.save(link.to_str().unwrap()).unwrap();
    let lm = std::fs::symlink_metadata(&link).unwrap();
    assert!(lm.file_type().is_symlink(), "the link is still a link");
    let mode = std::fs::metadata(&real).unwrap().permissions().mode() & 0o777;
    assert_eq!(mode, 0o640, "the file keeps its permissions");
    let back = Document::open_path(real.to_str().unwrap()).unwrap();
    let text: String = back.blocks.iter().map(|b| back.para_text(b.node)).collect();
    assert!(text.contains("and the second"), "the link's target holds the new version: {text}");
    assert!(!real_dir.join("report.docx.bpss-tmp").exists() && !d.join("link.docx.bpss-tmp").exists());
    let _ = std::fs::remove_dir_all(&d);
}

/// SR-60c: control characters typed or pasted never reach the XML (it would be unreadable).
#[test]
fn control_characters_never_written() {
    let mut e = blank();
    e.type_text("a\u{1}b\u{1b}[0mc\u{1f}d\u{1e}e\u{7}\u{fffe}f");
    let bytes = e.doc.write().unwrap();
    let mut z = zip::ZipArchive::new(std::io::Cursor::new(bytes.clone())).unwrap();
    let mut xml = String::new();
    std::io::Read::read_to_string(&mut z.by_name("word/document.xml").unwrap(), &mut xml).unwrap();
    let bad: Vec<char> = xml.chars().filter(|&c| (c < ' ' && !matches!(c, '\t' | '\n' | '\r')) || c == '\u{fffe}').collect();
    assert!(bad.is_empty(), "control characters in document.xml: {bad:?}");
    let back = Document::open(&bytes).unwrap();
    let text: String = back.blocks.iter().map(|b| back.para_text(b.node)).collect();
    assert!(text.contains("ab[0mc\u{ad}d\u{2011}ef"), "{text:?}");
}
