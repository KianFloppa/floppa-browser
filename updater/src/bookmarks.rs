//! Reading Chrome's bookmarks and adding them to ours. Shared by the Windows updater and the Linux importer
//! (linux/import), so both behave the same.

use serde_json::{json, Value};
use std::path::{Path, PathBuf};

pub const FOLDER: &str = "From Google Chrome";

pub fn json_file(p: &Path) -> Option<Value> {
    serde_json::from_slice(&std::fs::read(p).ok()?).ok()
}

/// the profile that was used last
pub fn profile(root: &Path) -> PathBuf {
    let name = json_file(&root.join("Local State"))
        .and_then(|s| s["profile"]["last_used"].as_str().map(String::from))
        .filter(|n| !n.is_empty() && !n.contains(['/', '\\']) && n != ".." && root.join(n).is_dir())
        .unwrap_or_else(|| "Default".into());
    root.join(name)
}

pub const ROOTS: [&str; 3] = ["bookmark_bar", "other", "synced"];

pub fn children<'a>(b: &'a Value, root: &str) -> &'a [Value] {
    b["roots"][root]["children"].as_array().map_or(&[], |v| v.as_slice())
}

pub fn count(nodes: &[Value]) -> usize {
    nodes.iter().map(|n| if n["type"] == "url" { 1 } else { n["children"].as_array().map_or(0, |c| count(c)) }).sum()
}

pub fn total(b: &Value) -> usize {
    ROOTS.iter().map(|r| count(children(b, r))).sum()
}

/// Chrome keeps bookmarks in "Bookmarks" and, when signed in, in "AccountBookmarks"; both together in one tree.
pub fn chrome_bookmarks(profile: &Path) -> Option<Value> {
    let files: Vec<Value> = ["Bookmarks", "AccountBookmarks"].iter().filter_map(|f| json_file(&profile.join(f))).filter(|b| b["roots"].is_object()).collect();
    let mut out = files.first()?.clone();
    for more in &files[1..] {
        for r in ROOTS {
            let add = children(more, r).to_vec();
            if let Some(list) = out["roots"][r]["children"].as_array_mut() {
                list.extend(add);
            }
        }
    }
    Some(clean(out))
}

/// without checksum the browser gives out fresh ids itself, so ids from two files can't clash
fn clean(mut b: Value) -> Value {
    if let Some(o) = b.as_object_mut() {
        o.retain(|k, _| k == "roots" || k == "version");
    }
    b
}

/// Our bookmarks plus Chrome's: into an empty browser 1:1, otherwise into one folder on the bookmarks bar,
/// which a second import replaces.
pub fn merge(ours: Option<Value>, chrome: Value) -> Value {
    let Some(mut ours) = ours.filter(|o| total(o) > 0) else { return chrome };
    let mut inside = children(&chrome, "bookmark_bar").to_vec();
    inside.extend(children(&chrome, "other").to_vec());
    inside.extend(children(&chrome, "synced").to_vec());
    if let Some(bar) = ours["roots"]["bookmark_bar"]["children"].as_array_mut() {
        bar.retain(|n| !(n["type"] == "folder" && n["name"] == FOLDER));
        bar.push(json!({"type": "folder", "name": FOLDER, "id": "0", "date_added": "0", "date_modified": "0", "children": inside}));
    }
    clean(ours)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tree(bar: Value, other: Value) -> Value {
        json!({"checksum": "x", "version": 1, "roots": {"bookmark_bar": {"children": bar}, "other": {"children": other}, "synced": {"children": []}}})
    }
    fn url(n: &str) -> Value {
        json!({"type": "url", "name": n, "url": "https://example.com/", "id": "5"})
    }

    #[test]
    fn empty_browser_gets_chromes_tree() {
        let c = clean(tree(json!([url("a"), {"type": "folder", "name": "f", "children": [url("b")]}]), json!([url("c")])));
        assert_eq!(total(&c), 3);
        assert_eq!(merge(None, c.clone()), c);
        assert_eq!(merge(Some(tree(json!([]), json!([]))), c.clone()), c);
        assert!(c.get("checksum").is_none());
    }

    #[test]
    fn own_bookmarks_stay_and_second_import_replaces() {
        let ours = tree(json!([url("mine")]), json!([]));
        let c = tree(json!([url("a")]), json!([url("c")]));
        let once = merge(Some(ours), c.clone());
        assert_eq!(total(&once), 3);
        let twice = merge(Some(once), c);
        assert_eq!(total(&twice), 3);
        assert_eq!(children(&twice, "bookmark_bar")[0]["name"], "mine");
    }
}
