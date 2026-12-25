//! The .docx package: a zip of parts. Parts the app never touches are written
//! back byte for byte; XML parts are parsed when first needed.

use crate::xml::{XmlDoc, XmlError};
use std::collections::{BTreeMap, HashMap};
use std::io::{Cursor, Read, Write};

#[derive(Debug)]
pub enum PkgError {
    Io(std::io::Error),
    Zip(String),
    Xml(XmlError),
    Missing(String),
    /// a part (named) that unpacks to more than the package limits allow
    TooLarge(String),
}

/// Write `data` as the file at `path`, safely (SR-60d): into a temporary file beside the real
/// file (a symbolic link is followed, so the link stays a link and its target is what changes),
/// with the old file's permissions, flushed to disk, then renamed over it and the folder flushed
/// too. A failed save never leaves a half-written document, and a crash right after it never
/// leaves an empty one.
pub fn replace_file(path: &str, data: &[u8]) -> std::io::Result<()> {
    use std::io::Write;
    let target = real_target(std::path::Path::new(path));
    let old_perm = std::fs::metadata(&target).ok().map(|m| m.permissions());
    let dir = match target.parent() {
        Some(d) if !d.as_os_str().is_empty() => d.to_path_buf(),
        _ => std::path::PathBuf::from("."),
    };
    let name = target.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
    let tmp = dir.join(format!("{name}.bpss-tmp"));
    let _ = std::fs::remove_file(&tmp);
    let result = (|| {
        let mut f = std::fs::OpenOptions::new().write(true).create_new(true).open(&tmp)?;
        f.write_all(data)?;
        if let Some(p) = &old_perm {
            f.set_permissions(p.clone())?;
        }
        f.sync_all()?;
        drop(f);
        std::fs::rename(&tmp, &target)?;
        if let Ok(d) = std::fs::File::open(&dir) {
            let _ = d.sync_all();
        }
        Ok(())
    })();
    if result.is_err() {
        let _ = std::fs::remove_file(&tmp);
    }
    result
}

/// The file a path names, through any symbolic links (also one whose target doesn't exist yet).
fn real_target(path: &std::path::Path) -> std::path::PathBuf {
    if let Ok(p) = std::fs::canonicalize(path) {
        return p;
    }
    let mut p = path.to_path_buf();
    for _ in 0..40 {
        match std::fs::read_link(&p) {
            Ok(t) => {
                p = if t.is_absolute() { t } else { p.parent().map(|d| d.join(&t)).unwrap_or(t) };
            }
            Err(_) => break,
        }
    }
    p
}

/// The most one part of a package may unpack to (a video or a large picture fits).
pub const MAX_PART: u64 = 512 << 20;
/// The most a whole package may unpack to.
pub const MAX_TOTAL: u64 = 1 << 30;
/// The most parts one package may hold.
pub const MAX_ENTRIES: usize = 100_000;

impl std::fmt::Display for PkgError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            PkgError::Io(e) => write!(f, "{}", e),
            PkgError::Zip(e) => write!(f, "not a valid document package: {}", e),
            PkgError::Xml(e) => write!(f, "{}", e),
            PkgError::Missing(p) => write!(f, "the document has no {}", p),
            PkgError::TooLarge(p) => write!(f, "the document is too large to open: its part {} unpacks to more than {} MB \
                                                (or the whole file to more than {} MB)", p, MAX_PART >> 20, MAX_TOTAL >> 20),
        }
    }
}

impl From<std::io::Error> for PkgError {
    fn from(e: std::io::Error) -> Self {
        PkgError::Io(e)
    }
}
impl From<XmlError> for PkgError {
    fn from(e: XmlError) -> Self {
        PkgError::Xml(e)
    }
}

struct Entry {
    name: String,
    raw: Vec<u8>,
    deflate: bool,
}

#[derive(Clone, Debug)]
pub struct Rel {
    pub id: String,
    pub kind: String,
    pub target: String,
    pub external: bool,
}

pub struct Package {
    entries: Vec<Entry>,
    xml: HashMap<String, XmlDoc>,
    dirty: std::collections::HashSet<String>,
}

pub const REL_OFFICE_DOC: &str =
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument";

impl Package {
    pub fn open(bytes: &[u8]) -> Result<Package, PkgError> {
        let mut zip = zip::ZipArchive::new(Cursor::new(bytes)).map_err(|e| PkgError::Zip(e.to_string()))?;
        if zip.len() > MAX_ENTRIES {
            return Err(PkgError::Zip(format!("{} parts in one package", zip.len())));
        }
        // Every part is read from its central directory entry, so a package whose local
        // headers say something else (another name, size, method or CRC), whose entries
        // overlap, that names a part twice, or that hides a local header the directory does
        // not list ("zip cloaking", GHSA-m665-v7pm-7grj) is refused rather than read one way
        // here and another way by some other tool.
        zip.validate_header_consistency().map_err(|e| PkgError::Zip(e.to_string()))?;
        let mut entries = Vec::with_capacity(zip.len());
        let mut total: u64 = 0;
        for i in 0..zip.len() {
            let mut f = zip.by_index(i).map_err(|e| PkgError::Zip(e.to_string()))?;
            if f.is_dir() {
                continue;
            }
            let name = f.name().map_err(|e| PkgError::Zip(e.to_string()))?.into_owned();
            // no path tricks inside the package
            if name.contains("..") {
                continue;
            }
            let deflate = f.compression() != zip::CompressionMethod::Stored;
            // a part may not unpack to more than MAX_PART, nor the whole package to more than
            // MAX_TOTAL: checked against the size the entry declares and again against what
            // it actually unpacks to, since the declared size can be anything
            let declared = f.size();
            if declared > MAX_PART || total.saturating_add(declared) > MAX_TOTAL {
                return Err(PkgError::TooLarge(name));
            }
            let mut raw = Vec::with_capacity(declared as usize);
            let room = MAX_PART.min(MAX_TOTAL - total);
            (&mut f).take(room + 1).read_to_end(&mut raw)?;
            if raw.len() as u64 > room {
                return Err(PkgError::TooLarge(name));
            }
            total += raw.len() as u64;
            entries.push(Entry { name, raw, deflate });
        }
        Ok(Package { entries, xml: HashMap::new(), dirty: Default::default() })
    }

    pub fn from_parts(parts: Vec<(String, Vec<u8>)>) -> Package {
        let entries = parts.into_iter().map(|(name, raw)| Entry { name, raw, deflate: true }).collect();
        Package { entries, xml: HashMap::new(), dirty: Default::default() }
    }

    pub fn has(&self, name: &str) -> bool {
        self.entries.iter().any(|e| e.name == name)
    }

    pub fn part_names(&self) -> Vec<String> {
        self.entries.iter().map(|e| e.name.clone()).collect()
    }

    pub fn raw(&self, name: &str) -> Option<&[u8]> {
        self.entries.iter().find(|e| e.name == name).map(|e| e.raw.as_slice())
    }

    /// Parsed XML of a part (parsed on first use).
    pub fn xml(&mut self, name: &str) -> Result<&XmlDoc, PkgError> {
        self.load(name)?;
        Ok(&self.xml[name])
    }

    /// Mutable XML of a part: the part will be re-serialized on save.
    pub fn xml_mut(&mut self, name: &str) -> Result<&mut XmlDoc, PkgError> {
        self.load(name)?;
        self.dirty.insert(name.to_string());
        Ok(self.xml.get_mut(name).unwrap())
    }

    pub fn take_xml(&mut self, name: &str) -> Result<XmlDoc, PkgError> {
        self.load(name)?;
        self.dirty.insert(name.to_string());
        Ok(self.xml.remove(name).unwrap())
    }

    pub fn put_xml(&mut self, name: &str, doc: XmlDoc) {
        if !self.has(name) {
            self.entries.push(Entry { name: name.to_string(), raw: Vec::new(), deflate: true });
        }
        self.dirty.insert(name.to_string());
        self.xml.insert(name.to_string(), doc);
    }

    pub fn put_raw(&mut self, name: &str, raw: Vec<u8>) {
        self.xml.remove(name);
        self.dirty.remove(name);
        if let Some(e) = self.entries.iter_mut().find(|e| e.name == name) {
            e.raw = raw;
        } else {
            self.entries.push(Entry { name: name.to_string(), raw, deflate: true });
        }
    }

    /// Take a part out of the package.
    pub fn remove(&mut self, name: &str) {
        self.entries.retain(|e| e.name != name);
        self.xml.remove(name);
        self.dirty.remove(name);
    }

    /// A part's bytes as they would be saved now.
    pub fn bytes(&self, name: &str) -> Option<Vec<u8>> {
        let e = self.entries.iter().find(|e| e.name == name)?;
        if self.dirty.contains(name) {
            if let Some(d) = self.xml.get(name) {
                return Some(d.serialize().into_bytes());
            }
        }
        Some(e.raw.clone())
    }

    fn load(&mut self, name: &str) -> Result<(), PkgError> {
        if self.xml.contains_key(name) {
            return Ok(());
        }
        let raw = self.raw(name).ok_or_else(|| PkgError::Missing(name.to_string()))?;
        let doc = XmlDoc::parse(raw)?;
        self.xml.insert(name.to_string(), doc);
        Ok(())
    }

    // ------------------------------------------------------------ relations
    pub fn rels_name(part: &str) -> String {
        match part.rfind('/') {
            Some(i) => format!("{}/_rels/{}.rels", &part[..i], &part[i + 1..]),
            None => format!("_rels/{}.rels", part),
        }
    }

    pub fn rels(&mut self, part: &str) -> Vec<Rel> {
        let name = Self::rels_name(part);
        let Ok(doc) = self.xml(&name) else { return Vec::new() };
        doc.elements(doc.root)
            .map(|r| Rel {
                id: doc.attr(r, "Id").unwrap_or("").to_string(),
                kind: doc.attr(r, "Type").unwrap_or("").to_string(),
                target: doc.attr(r, "Target").unwrap_or("").to_string(),
                external: doc.attr(r, "TargetMode") == Some("External"),
            })
            .collect()
    }

    /// The target to write in `part`'s relationships for `target_part`.
    pub fn relative_target(part: &str, target_part: &str) -> String {
        let base = match part.rfind('/') {
            Some(i) => &part[..i + 1],
            None => "",
        };
        match target_part.strip_prefix(base) {
            Some(rest) => rest.to_string(),
            None => format!("/{}", target_part),
        }
    }

    /// Where relationship `rid` of `part` points (as written).
    pub fn rel_target(&self, part: &str, rid: &str) -> Option<String> {
        let name = Self::rels_name(part);
        let find = |x: &XmlDoc| x.elements(x.root).find(|&r| x.attr(r, "Id") == Some(rid))
            .and_then(|r| x.attr(r, "Target").map(|s| s.to_string()));
        if let Some(x) = self.xml.get(&name) {
            return find(x);
        }
        let x = XmlDoc::parse(self.raw(&name)?).ok()?;
        find(&x)
    }

    /// The package path a relationship of `part` points to.
    pub fn resolve(part: &str, target: &str) -> String {
        if let Some(t) = target.strip_prefix('/') {
            return t.to_string();
        }
        let base = match part.rfind('/') {
            Some(i) => &part[..i],
            None => "",
        };
        let mut segs: Vec<&str> = if base.is_empty() { Vec::new() } else { base.split('/').collect() };
        for s in target.split('/') {
            match s {
                ".." => {
                    segs.pop();
                }
                "." | "" => {}
                s => segs.push(s),
            }
        }
        segs.join("/")
    }

    /// The main document part (word/document.xml normally).
    pub fn main_part(&mut self) -> Result<String, PkgError> {
        for r in self.rels("") {
            if r.kind == REL_OFFICE_DOC
                || r.kind.ends_with("/officeDocument")
            {
                return Ok(Self::resolve("", &r.target));
            }
        }
        if self.has("word/document.xml") {
            return Ok("word/document.xml".into());
        }
        Err(PkgError::Missing("main document part".into()))
    }

    /// Find the part related to `part` by relationship type suffix
    /// (e.g. "/styles").
    pub fn related(&mut self, part: &str, kind_suffix: &str) -> Option<String> {
        self.rels(part)
            .into_iter()
            .find(|r| r.kind.ends_with(kind_suffix) && !r.external)
            .map(|r| Self::resolve(part, &r.target))
    }

    pub fn add_rel(&mut self, part: &str, kind: &str, target: &str) -> String {
        let name = Self::rels_name(part);
        if !self.has(&name) {
            let doc = XmlDoc::with_root(
                "Relationships",
                &[("xmlns", "http://schemas.openxmlformats.org/package/2006/relationships")],
            );
            self.put_xml(&name, doc);
        }
        let doc = self.xml_mut(&name).unwrap();
        let mut n = 1;
        let ids: Vec<String> =
            doc.elements(doc.root).filter_map(|r| doc.attr(r, "Id").map(|s| s.to_string())).collect();
        while ids.contains(&format!("rId{}", n)) {
            n += 1;
        }
        let id = format!("rId{}", n);
        let el = doc.new_element("Relationship", &[("Id", &id), ("Type", kind), ("Target", target)]);
        let root = doc.root;
        doc.append(root, el);
        id
    }

    /// A content type for every part with extension `ext`.
    pub fn ensure_default(&mut self, ext: &str, ctype: &str) {
        let Ok(doc) = self.xml_mut("[Content_Types].xml") else { return };
        let root = doc.root;
        let has = doc.children_named(root, "Default")
            .any(|d| doc.attr(d, "Extension").map(|e| e.eq_ignore_ascii_case(ext)).unwrap_or(false));
        if !has {
            let el = doc.new_element("Default", &[("Extension", ext), ("ContentType", ctype)]);
            doc.insert(root, 0, el);
        }
    }

    pub fn set_content_type(&mut self, part: &str, ctype: &str) {
        let Ok(doc) = self.xml_mut("[Content_Types].xml") else { return };
        let pname = format!("/{}", part);
        let root = doc.root;
        for o in doc.children_named(root, "Override").collect::<Vec<_>>() {
            if doc.attr(o, "PartName") == Some(&pname) {
                doc.set_attr(o, "ContentType", ctype);
                return;
            }
        }
        let el = doc.new_element("Override", &[("PartName", &pname), ("ContentType", ctype)]);
        doc.append(root, el);
    }

    // ------------------------------------------------------------ saving
    pub fn write(&self) -> Result<Vec<u8>, PkgError> {
        self.write_with(&Default::default(), &Default::default())
    }

    /// The package as written, without the media nothing points at any more (see prune_media),
    /// leaving this package as it is: the dropped parts stay here, so undoing the edit that
    /// orphaned a picture and saving again still has the picture to write.
    pub fn write_pruned(&mut self) -> Result<Vec<u8>, PkgError> {
        let (drop_rels, drop_parts) = self.prune_plan();
        let mut replace: HashMap<String, Vec<u8>> = HashMap::new();
        for (part, id) in &drop_rels {
            let name = Self::rels_name(part);
            if !replace.contains_key(&name) {
                let Ok(doc) = self.xml(&name) else { continue };
                replace.insert(name.clone(), doc.serialize().into_bytes());
            }
            let Ok(mut doc) = XmlDoc::parse(&replace[&name]) else { continue };
            let gone: Vec<_> = doc.elements(doc.root)
                .filter(|&n| doc.attr(n, "Id") == Some(id.as_str())).collect();
            for n in gone {
                doc.detach(n);
            }
            replace.insert(name, doc.serialize().into_bytes());
        }
        self.write_with(&drop_parts, &replace)
    }

    fn write_with(&self, skip: &std::collections::HashSet<String>, replace: &HashMap<String, Vec<u8>>)
                  -> Result<Vec<u8>, PkgError> {
        let mut buf = Cursor::new(Vec::new());
        {
            let mut zip = zip::ZipWriter::new(&mut buf);
            // [Content_Types].xml first, as Word writes it
            let mut order: Vec<&Entry> = self.entries.iter().collect();
            order.sort_by_key(|e| if e.name == "[Content_Types].xml" { 0 } else { 1 });
            for e in order {
                if skip.contains(&e.name) {
                    continue;
                }
                let opts = zip::write::SimpleFileOptions::default().compression_method(if e.deflate {
                    zip::CompressionMethod::Deflated
                } else {
                    zip::CompressionMethod::Stored
                });
                zip.start_file(e.name.as_str(), opts).map_err(|e| PkgError::Zip(e.to_string()))?;
                if let Some(data) = replace.get(&e.name) {
                    zip.write_all(data)?;
                    continue;
                }
                if self.dirty.contains(&e.name) {
                    if let Some(doc) = self.xml.get(&e.name) {
                        zip.write_all(doc.serialize().as_bytes())?;
                        continue;
                    }
                }
                zip.write_all(&e.raw)?;
            }
            zip.finish().map_err(|e| PkgError::Zip(e.to_string()))?;
        }
        Ok(buf.into_inner())
    }

    pub fn save(&self, path: &str) -> Result<(), PkgError> {
        let data = self.write()?;
        replace_file(path, &data)?;
        Ok(())
    }

    /// Media parts nothing points at any more, dropped, with the relationships that named them
    /// (W4-04). Returns how many parts went.
    ///
    /// Changing a picture writes a new part and leaves the old one in the file: Remove Background,
    /// Compress Pictures and turning a 3D model all do it, and a document edited for a while grows
    /// a tail of pictures nobody can see. A relationship counts as used when its own part mentions
    /// its Id; the ids come from the relationships themselves rather than from a guess at which
    /// attributes carry them, so this does not depend on knowing every attribute in the format.
    pub fn prune_media(&mut self) -> usize {
        let (drop_rels, drop_parts) = self.prune_plan();
        for (part, id) in &drop_rels {
            let name = Self::rels_name(part);
            if let Ok(doc) = self.xml_mut(&name) {
                let gone: Vec<_> = doc.elements(doc.root)
                    .filter(|&n| doc.attr(n, "Id") == Some(id.as_str())).collect();
                for n in gone {
                    doc.detach(n);
                }
            }
        }
        for part in &drop_parts {
            self.remove(part);
        }
        drop_parts.len()
    }

    /// What prune_media would drop: (relationships as (part, id), parts).
    fn prune_plan(&mut self) -> (Vec<(String, String)>, std::collections::HashSet<String>) {
        let parts = self.part_names();
        let mut keep: std::collections::HashSet<String> = std::collections::HashSet::new();
        let mut drop_rels: Vec<(String, String)> = Vec::new();   // (part, rel id)
        for part in &parts {
            if part.ends_with(".rels") {
                continue;
            }
            let rels = self.rels(part);
            if rels.is_empty() {
                continue;
            }
            // Anything we cannot read keeps whatever it points at. A picture is only dropped on
            // the word of a part we have actually read and searched: losing one would be worse
            // than carrying it.
            let text = if Self::is_xml(part) {
                self.xml(part).ok().map(|d| d.serialize())
            } else {
                None
            };
            for r in rels {
                if r.external || r.id.is_empty() {
                    continue;
                }
                let target = Self::resolve(part, &r.target);
                let media = target.contains("/media/") || target.starts_with("media/")
                    || Self::is_story_part(&target);
                match &text {
                    Some(t) if media && !Self::mentions(t, &r.id) => {
                        drop_rels.push((part.clone(), r.id.clone()))
                    }
                    _ => {
                        keep.insert(target);
                    }
                }
            }
        }
        let mut drop_parts = std::collections::HashSet::new();
        for part in parts {
            let media = part.contains("/media/") || part.starts_with("media/")
                || Self::is_story_part(&part);
            if media && !keep.contains(&part) {
                drop_parts.insert(part);
            }
        }
        (drop_rels, drop_parts)
    }

    /// A header or footer part: its own text, pointed at from the body by relationship id. Undo
    /// takes the reference out of the body and leaves the part, so the words of an undone header
    /// (or watermark, which is drawn in one) were still in the saved file (W5-10).
    fn is_story_part(name: &str) -> bool {
        let base = name.rsplit('/').next().unwrap_or(name);
        (base.starts_with("header") || base.starts_with("footer")) && base.ends_with(".xml")
    }

    /// Whether a part mentions a relationship id as a whole attribute value.
    fn mentions(text: &str, id: &str) -> bool {
        let mut from = 0;
        while let Some(i) = text[from..].find(id) {
            let at = from + i;
            let end = at + id.len();
            let before = text[..at].chars().next_back();
            let after = text[end..].chars().next();
            // "rId7" must not match inside "rId70", and must sit in quotes
            let whole = !after.map(|c| c.is_ascii_alphanumeric()).unwrap_or(false)
                && matches!(before, Some('"') | Some('\''));
            if whole {
                return true;
            }
            from = end;
        }
        false
    }

    fn is_xml(name: &str) -> bool {
        name.ends_with(".xml") || name.ends_with(".rels")
    }

    /// Parts as (name, bytes), with modified XML serialized.
    pub fn parts(&self) -> BTreeMap<String, Vec<u8>> {
        let mut out = BTreeMap::new();
        for e in &self.entries {
            let data = match (self.dirty.contains(&e.name), self.xml.get(&e.name)) {
                (true, Some(d)) => d.serialize().into_bytes(),
                _ => e.raw.clone(),
            };
            out.insert(e.name.clone(), data);
        }
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn prune_media_drops_what_nothing_points_at() {
        // a document with two pictures in the file but only one in the text (W4-04)
        let mut zip = Vec::new();
        {
            let mut w = zip::ZipWriter::new(std::io::Cursor::new(&mut zip));
            let o = zip::write::FileOptions::<()>::default();
            let add = |w: &mut zip::ZipWriter<std::io::Cursor<&mut Vec<u8>>>, n: &str, b: &[u8]| {
                use std::io::Write;
                w.start_file(n, o).unwrap();
                w.write_all(b).unwrap();
            };
            add(&mut w, "[Content_Types].xml",
                br#"<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="png" ContentType="image/png"/><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/></Types>"#);
            add(&mut w, "_rels/.rels",
                br#"<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>"#);
            add(&mut w, "word/document.xml",
                br#"<?xml version="1.0"?><w:document xmlns:w="w" xmlns:r="r"><w:body><w:p><w:drawing><a:blip r:embed="rId5"/></w:drawing></w:p></w:body></w:document>"#);
            add(&mut w, "word/_rels/document.xml.rels",
                br#"<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/><Relationship Id="rId6" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image2.png"/><Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://example.com" TargetMode="External"/></Relationships>"#);
            add(&mut w, "word/media/image1.png", b"one");
            add(&mut w, "word/media/image2.png", b"two");
            w.finish().unwrap();
        }
        let mut pkg = Package::open(&zip).unwrap();
        assert!(pkg.has("word/media/image2.png"));
        let went = pkg.prune_media();
        assert_eq!(went, 1, "only the picture nothing points at goes");
        assert!(pkg.has("word/media/image1.png"), "the one in the text stays");
        assert!(!pkg.has("word/media/image2.png"), "the one nothing points at goes");
        let rels = pkg.rels("word/document.xml");
        assert!(rels.iter().any(|r| r.id == "rId5"), "its relationship stays");
        assert!(!rels.iter().any(|r| r.id == "rId6"), "the orphan relationship goes");
        assert!(rels.iter().any(|r| r.id == "rId9"), "a link to the web is not a picture");
        assert_eq!(pkg.prune_media(), 0, "nothing left to drop the second time");
    }

    #[test]
    fn prune_drops_an_undone_header() {
        // the words of a header stay in the file after Undo unless its part goes too (W5-10)
        let mut zip = Vec::new();
        {
            let mut w = zip::ZipWriter::new(std::io::Cursor::new(&mut zip));
            let o = zip::write::FileOptions::<()>::default();
            let add = |w: &mut zip::ZipWriter<std::io::Cursor<&mut Vec<u8>>>, n: &str, b: &[u8]| {
                use std::io::Write;
                w.start_file(n, o).unwrap();
                w.write_all(b).unwrap();
            };
            add(&mut w, "[Content_Types].xml",
                br#"<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>"#);
            add(&mut w, "_rels/.rels",
                br#"<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>"#);
            // the body points at header1 only: header2 is what Undo left behind
            add(&mut w, "word/document.xml",
                br#"<?xml version="1.0"?><w:document xmlns:w="w" xmlns:r="r"><w:body><w:sectPr><w:headerReference r:id="rId4"/></w:sectPr></w:body></w:document>"#);
            add(&mut w, "word/_rels/document.xml.rels",
                br#"<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/><Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header2.xml"/><Relationship Id="rId6" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" Target="comments.xml"/></Relationships>"#);
            add(&mut w, "word/header1.xml", b"<hdr>shown</hdr>");
            add(&mut w, "word/header2.xml", b"<hdr>undone secret</hdr>");
            add(&mut w, "word/comments.xml", b"<comments/>");
            w.finish().unwrap();
        }
        let mut pkg = Package::open(&zip).unwrap();
        assert_eq!(pkg.prune_media(), 1, "only the header nothing points at goes");
        assert!(pkg.has("word/header1.xml"), "the header in use stays");
        assert!(!pkg.has("word/header2.xml"), "the undone header goes, words and all");
        assert!(pkg.has("word/comments.xml"), "a part referred to by type alone is left alone");
        assert_eq!(pkg.prune_media(), 0, "nothing left to drop the second time");
    }

    #[test]
    fn a_relationship_id_is_matched_whole() {
        assert!(Package::mentions(r#"<a r:embed="rId7"/>"#, "rId7"));
        assert!(!Package::mentions(r#"<a r:embed="rId70"/>"#, "rId7"));
        assert!(!Package::mentions(r#"<a r:embed="xrId7"/>"#, "rId7"));
    }

    #[test]
    fn resolve_paths() {
        assert_eq!(Package::resolve("word/document.xml", "styles.xml"), "word/styles.xml");
        assert_eq!(Package::resolve("word/document.xml", "../customXml/item1.xml"), "customXml/item1.xml");
        assert_eq!(Package::resolve("", "word/document.xml"), "word/document.xml");
        assert_eq!(Package::rels_name("word/document.xml"), "word/_rels/document.xml.rels");
        assert_eq!(Package::rels_name(""), "_rels/.rels");
    }
}
