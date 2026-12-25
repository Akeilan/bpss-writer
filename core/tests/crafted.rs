//! Damaged and hostile files (SR-33): each must fail with an error, or open within limits, and
//! never take the process down (a stack overflow or a failed allocation aborts it).
use bpss_core::document::Document;
use bpss_core::editor::Editor;
use bpss_core::fonts::FontCache;
use bpss_core::package::{Package, PkgError, MAX_PART};
use bpss_core::xml::{XmlDoc, MAX_DEPTH};
use std::io::Write;

fn template() -> Vec<u8> {
    std::fs::read(format!("{}/../share/templates/Normal-Letter.docx", env!("CARGO_MANIFEST_DIR"))).unwrap()
}

/// The blank template with its body replaced.
fn with_body(body: &str) -> Vec<u8> {
    let mut pkg = Package::open(&template()).unwrap();
    let main = pkg.main_part().unwrap();
    let doc = String::from_utf8(pkg.raw(&main).unwrap().to_vec()).unwrap();
    let a = doc.find("<w:body>").unwrap() + "<w:body>".len();
    let b = doc.find("<w:sectPr").unwrap();
    let new = format!("{}{}{}", &doc[..a], body, &doc[b..]);
    pkg.put_raw(&main, new.into_bytes());
    pkg.write().unwrap()
}

/// Runs `f` on a thread with the stack the app's main thread has (8 MiB), so a test passing
/// here means the app would not overflow either.
fn on_app_stack<F: FnOnce() + Send + 'static>(f: F) {
    std::thread::Builder::new().stack_size(8 << 20).spawn(f).unwrap().join().unwrap();
}

#[test]
fn elements_nested_too_deep_are_an_error() {
    // the depth the review crashed the app with
    let n = 200_000;
    let xml = format!("{}{}", "<a>".repeat(n), "</a>".repeat(n));
    let e = XmlDoc::parse(xml.as_bytes()).err().expect("refused");
    assert!(e.0.contains("nested"), "{}", e.0);
    let body = format!("{}<w:p/>{}", "<w:sdt><w:sdtContent>".repeat(n / 2), "</w:sdtContent></w:sdt>".repeat(n / 2));
    let err = Document::open(&with_body(&body)).err().expect("a document nested that deep does not open");
    assert!(err.0.contains("nested"), "{}", err.0);
}

#[test]
fn nesting_just_inside_the_limit_opens_lays_out_and_saves() {
    on_app_stack(|| {
        // content controls inside content controls, up to the limit (the body is 2 deep, and
        // the paragraph and its run add 3 more)
        let k = (MAX_DEPTH - 8) / 2;
        let body = format!("{}<w:p><w:r><w:t>deep</w:t></w:r></w:p>{}",
                           "<w:sdt><w:sdtContent>".repeat(k), "</w:sdtContent></w:sdt>".repeat(k));
        let mut e = Editor::new(Document::open(&with_body(&body)).unwrap(), FontCache::new());
        e.relayout();
        assert!(e.page_count() >= 1);
        let out = e.doc.write().unwrap();
        assert!(Document::open(&out).is_ok());
        // tables inside table cells: three levels each
        let t = (MAX_DEPTH - 8) / 3;
        let body = format!("{}<w:p><w:r><w:t>cell</w:t></w:r></w:p>{}",
                           "<w:tbl><w:tr><w:tc>".repeat(t),
                           "<w:p/></w:tc></w:tr></w:tbl>".repeat(t));
        let mut e = Editor::new(Document::open(&with_body(&body)).unwrap(), FontCache::new());
        e.relayout();
        let surf = cairo::ImageSurface::create(cairo::Format::ARgb32, 100, 100).unwrap();
        let cr = cairo::Context::new(&surf).unwrap();
        e.draw_page(&cr, 0, true, false);
        let out = e.doc.write().unwrap();
        assert!(Document::open(&out).is_ok());
    });
}

fn zip_of(entries: &[(&str, &[u8])]) -> Vec<u8> {
    let mut buf = Vec::new();
    {
        let mut w = zip::ZipWriter::new(std::io::Cursor::new(&mut buf));
        let o = zip::write::SimpleFileOptions::default()
            .compression_method(zip::CompressionMethod::Deflated);
        for (n, b) in entries {
            w.start_file(*n, o).unwrap();
            w.write_all(b).unwrap();
        }
        w.finish().unwrap();
    }
    buf
}

#[test]
fn a_part_that_unpacks_past_the_limit_is_an_error() {
    // compresses to about half a megabyte
    let big = vec![b'x'; (MAX_PART + 1) as usize];
    let z = zip_of(&[("[Content_Types].xml", b"<Types/>"), ("word/media/big.bin", &big)]);
    drop(big);
    assert!(z.len() < 4 << 20);
    match Package::open(&z) {
        Err(PkgError::TooLarge(p)) => assert_eq!(p, "word/media/big.bin"),
        Err(e) => panic!("wrong error: {e}"),
        Ok(_) => panic!("opened"),
    }
}

/// Rewrite the uncompressed sizes in the local header and the central directory of the
/// entry named `name`.
fn lie_about_size(z: &mut [u8], name: &str, size: u32) {
    let nb = name.as_bytes();
    let mut i = 0;
    while i + 46 < z.len() {
        if z[i..i + 4] == [0x50, 0x4b, 0x03, 0x04] && z.get(i + 30..i + 30 + nb.len()) == Some(nb) {
            z[i + 22..i + 26].copy_from_slice(&size.to_le_bytes());
        }
        if z[i..i + 4] == [0x50, 0x4b, 0x01, 0x02] && z.get(i + 46..i + 46 + nb.len()) == Some(nb) {
            z[i + 24..i + 28].copy_from_slice(&size.to_le_bytes());
        }
        i += 1;
    }
}

#[test]
fn a_part_that_unpacks_past_what_it_declares_is_still_stopped() {
    let big = vec![b'y'; (MAX_PART + 4096) as usize];
    let z = zip_of(&[("[Content_Types].xml", b"<Types/>"), ("word/media/liar.bin", &big)]);
    drop(big);
    let mut z = z;
    lie_about_size(&mut z, "word/media/liar.bin", 100);
    match Package::open(&z) {
        // the zip reader may notice the size mismatch itself; either way it is an error, and
        // no more than the limit is ever unpacked
        Err(_) => {}
        Ok(_) => panic!("opened"),
    }
}

#[test]
fn a_declared_size_far_past_the_limit_is_refused_before_reading() {
    let z = zip_of(&[("[Content_Types].xml", b"<Types/>"), ("word/media/small.bin", b"tiny")]);
    let mut z = z;
    lie_about_size(&mut z, "word/media/small.bin", u32::MAX);
    assert!(matches!(Package::open(&z), Err(PkgError::TooLarge(_))));
}

/// An EMF with one StretchDIBits record whose 8-bit DIB claims 2^32-1 palette colours.
fn emf_with_palette(used: u32) -> Vec<u8> {
    let mut b = vec![0u8; 88];
    b[0..4].copy_from_slice(&1u32.to_le_bytes());
    b[4..8].copy_from_slice(&88u32.to_le_bytes());
    b[32..36].copy_from_slice(&100i32.to_le_bytes());
    b[36..40].copy_from_slice(&100i32.to_le_bytes());
    b[40..44].copy_from_slice(b" EMF");
    // StretchDIBits: 80 bytes of fields, then the BITMAPINFOHEADER, a 4-colour table, the pixels
    let mut r = vec![0u8; 80];
    r[0..4].copy_from_slice(&81u32.to_le_bytes());
    let (off_bmi, off_bits) = (80u32, 80u32 + 40 + 16);
    r[48..52].copy_from_slice(&off_bmi.to_le_bytes());
    r[52..56].copy_from_slice(&56u32.to_le_bytes());
    r[56..60].copy_from_slice(&off_bits.to_le_bytes());
    r[60..64].copy_from_slice(&4u32.to_le_bytes());
    r[40..44].copy_from_slice(&1i32.to_le_bytes());
    r[44..48].copy_from_slice(&1i32.to_le_bytes());
    r[72..76].copy_from_slice(&10i32.to_le_bytes());
    r[76..80].copy_from_slice(&10i32.to_le_bytes());
    let mut h = vec![0u8; 40];
    h[0..4].copy_from_slice(&40u32.to_le_bytes());
    h[4..8].copy_from_slice(&1i32.to_le_bytes());
    h[8..12].copy_from_slice(&1i32.to_le_bytes());
    h[12..14].copy_from_slice(&1u16.to_le_bytes());
    h[14..16].copy_from_slice(&8u16.to_le_bytes());
    h[32..36].copy_from_slice(&used.to_le_bytes());
    r.extend(h);
    r.extend([0u8; 16]);
    r.extend([0u8; 4]);
    let len = r.len() as u32;
    r[4..8].copy_from_slice(&len.to_le_bytes());
    b.extend(r);
    let mut eof = vec![0u8; 20];
    eof[0..4].copy_from_slice(&14u32.to_le_bytes());
    eof[4..8].copy_from_slice(&20u32.to_le_bytes());
    b.extend(eof);
    b
}

#[test]
fn a_metafile_picture_claiming_billions_of_colours_draws_without_them() {
    let surf = cairo::ImageSurface::create(cairo::Format::ARgb32, 50, 50).unwrap();
    let cr = cairo::Context::new(&surf).unwrap();
    // a sane one first: the record is read at all
    assert!(bpss_core::metafile::draw(&emf_with_palette(4), &cr, 50.0, 50.0));
    assert!(bpss_core::metafile::draw(&emf_with_palette(u32::MAX), &cr, 50.0, 50.0));
}

/// An EMF that creates a pen at object index 2^32-1.
#[test]
fn a_metafile_object_index_past_the_table_is_ignored() {
    let mut b = emf_with_palette(4);
    b.truncate(88);
    let mut r = vec![0u8; 28];
    r[0..4].copy_from_slice(&38u32.to_le_bytes()); // CreatePen
    r[4..8].copy_from_slice(&28u32.to_le_bytes());
    r[8..12].copy_from_slice(&u32::MAX.to_le_bytes());
    b.extend(r);
    let mut eof = vec![0u8; 20];
    eof[0..4].copy_from_slice(&14u32.to_le_bytes());
    eof[4..8].copy_from_slice(&20u32.to_le_bytes());
    b.extend(eof);
    let surf = cairo::ImageSurface::create(cairo::Format::ARgb32, 50, 50).unwrap();
    let cr = cairo::Context::new(&surf).unwrap();
    assert!(bpss_core::metafile::draw(&b, &cr, 50.0, 50.0));
}

// --- "zip cloaking" (GHSA-m665-v7pm-7grj): a package whose local headers and central directory
// disagree could be read one way here and another way by another tool (a virus scanner, a
// mail filter, Word). Such packages are refused.

fn stored_zip_of(entries: &[(&str, &[u8])]) -> Vec<u8> {
    let mut buf = Vec::new();
    {
        let mut w = zip::ZipWriter::new(std::io::Cursor::new(&mut buf));
        let o = zip::write::SimpleFileOptions::default()
            .compression_method(zip::CompressionMethod::Stored);
        for (n, b) in entries {
            w.start_file(*n, o).unwrap();
            w.write_all(b).unwrap();
        }
        w.finish().unwrap();
    }
    buf
}

fn find(z: &[u8], sig: [u8; 4], name: &str, name_at: usize) -> usize {
    let nb = name.as_bytes();
    (0..z.len() - name_at)
        .find(|&i| z[i..i + 4] == sig && z.get(i + name_at..i + name_at + nb.len()) == Some(nb))
        .unwrap_or_else(|| panic!("no header for {name}"))
}
const LOCAL: [u8; 4] = [0x50, 0x4b, 0x03, 0x04];
const CENTRAL: [u8; 4] = [0x50, 0x4b, 0x01, 0x02];
const EOCD: [u8; 4] = [0x50, 0x4b, 0x05, 0x06];

fn u16_at(z: &[u8], i: usize) -> usize {
    u16::from_le_bytes([z[i], z[i + 1]]) as usize
}

/// The package is refused for its headers disagreeing, not for some other fault.
fn assert_refused(z: &[u8], what: &str) {
    match Package::open(z) {
        Err(PkgError::Zip(m)) => assert!(m.contains("header inconsistency"), "{what}: refused for another reason: {m}"),
        Err(e) => panic!("{what}: wrong error: {e}"),
        Ok(_) => panic!("{what}: opened"),
    }
}

const PARTS: &[(&str, &[u8])] = &[
    ("[Content_Types].xml", b"<Types/>"),
    ("word/hidden.xml", b"<w:document>what the scanner never sees</w:document>"),
    ("word/document.xml", b"<w:document>what the directory lists</w:document>"),
];

#[test]
fn the_untouched_crafting_base_opens() {
    // the control: the same package with nothing changed opens, so the refusals below are
    // down to the change each one makes
    let pkg = Package::open(&stored_zip_of(PARTS)).unwrap();
    assert_eq!(pkg.part_names().len(), 3);
}

#[test]
fn a_local_header_naming_another_part_than_the_directory_is_refused() {
    let mut z = stored_zip_of(PARTS);
    let i = find(&z, LOCAL, "word/document.xml", 30);
    z[i + 30..i + 30 + 17].copy_from_slice(b"word/documenX.xml");
    assert_refused(&z, "a cloaked name");
}

#[test]
fn a_local_header_with_another_size_or_crc_than_the_directory_is_refused() {
    let mut z = stored_zip_of(PARTS);
    let i = find(&z, LOCAL, "word/document.xml", 30);
    z[i + 14] ^= 0xff; // CRC-32 in the local header only
    assert_refused(&z, "a local CRC that differs");
    let mut z = stored_zip_of(PARTS);
    let i = find(&z, LOCAL, "word/document.xml", 30);
    z[i + 22] = z[i + 22].wrapping_sub(5); // uncompressed size in the local header only
    assert_refused(&z, "a local size that differs");
}

#[test]
fn a_local_header_the_directory_does_not_list_is_refused() {
    // take word/hidden.xml out of the central directory only: its local header and data stay
    // in the file, where a reader that walks local headers would still find it
    let mut z = stored_zip_of(PARTS);
    let c = find(&z, CENTRAL, "word/hidden.xml", 46);
    let len = 46 + u16_at(&z, c + 28) + u16_at(&z, c + 30) + u16_at(&z, c + 32);
    z.drain(c..c + len);
    let e = (0..z.len() - 3).rev().find(|&i| z[i..i + 4] == EOCD).unwrap();
    for at in [e + 8, e + 10] {
        let n = (u16_at(&z, at) - 1) as u16;
        z[at..at + 2].copy_from_slice(&n.to_le_bytes());
    }
    let size = u32::from_le_bytes(z[e + 12..e + 16].try_into().unwrap()) - len as u32;
    z[e + 12..e + 16].copy_from_slice(&size.to_le_bytes());
    assert_refused(&z, "a hidden local entry");
}

#[test]
fn a_part_named_twice_in_the_directory_is_refused() {
    // word/b.xml renamed to word/a.xml in both headers: two parts by one name, and which one
    // a reader takes is up to the reader
    let mut z = stored_zip_of(&[
        ("[Content_Types].xml", b"<Types/>"),
        ("word/a.xml", b"<one/>"),
        ("word/b.xml", b"<two/>"),
    ]);
    for (sig, at) in [(LOCAL, 30), (CENTRAL, 46)] {
        let i = find(&z, sig, "word/b.xml", at);
        z[i + at..i + at + 10].copy_from_slice(b"word/a.xml");
    }
    assert_refused(&z, "a part named twice");
}
