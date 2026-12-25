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
