//! Page counts against what the original recorded (docProps/app.xml) for
//! the corpus. Guards against regressions: the number of exact matches
//! may only go up.
use bpss_core::document::Document;
use bpss_core::fonts::FontCache;
use bpss_core::paginate::layout_document;

/// exact matches with the whole corpus (Apache POI's test documents plus the Word
/// corpus), and with POI's alone when the Word corpus isn't on this machine
const BASELINE: usize = 1231;
const BASELINE_POI: usize = 100;

#[test]
fn page_counts_match_word() {
    // the corpus is not in the repository: BPSS_CORPUS names its folders (POI's test documents,
    // then the Word corpus, ':'-separated)
    let Ok(dirs) = std::env::var("BPSS_CORPUS") else {
        eprintln!("page_counts_match_word skipped: set BPSS_CORPUS to the corpus folders");
        return;
    };
    let mut paths: Vec<std::path::PathBuf> = Vec::new();
    for dir in dirs.split(':') {
        if let Ok(rd) = std::fs::read_dir(dir) {
            paths.extend(rd.flatten().map(|e| e.path()).filter(|p| p.extension().map(|x| x == "docx").unwrap_or(false)));
        }
    }
    if paths.is_empty() {
        return;
    }
    let mut fonts = FontCache::new();
    let (mut exact, mut total) = (0, 0);
    let mut misses = Vec::new();
    paths.sort();
    for p in paths {
        let Ok(bytes) = std::fs::read(&p) else { continue };
        let Ok(doc) = Document::open(&bytes) else { continue };
        let app = doc.pkg.raw("docProps/app.xml").map(|b| String::from_utf8_lossy(b).to_string()).unwrap_or_default();
        let Some(want) = app.split("<Pages>").nth(1).and_then(|s| s.split('<').next()).and_then(|s| s.trim().parse::<usize>().ok()) else { continue };
        let got = layout_document(&doc, &mut fonts).pages.len();
        total += 1;
        if got == want { exact += 1 } else { misses.push(format!("{}: {got} vs {want}", p.file_name().unwrap().to_string_lossy())) }
    }
    eprintln!("exact {exact}/{total}");
    if let Ok(out) = std::env::var("BPSS_MISSES") {
        std::fs::write(out, misses.join("\n")).ok();
    }
    let word = dirs.split(':').any(|d| d.trim_end_matches('/').ends_with("/word") && std::path::Path::new(d).exists());
    let base = if word { BASELINE } else { BASELINE_POI };
    assert!(exact >= base, "page counts regressed: {exact} < {base}");
}
