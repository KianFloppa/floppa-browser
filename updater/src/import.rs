//! Import from Google Chrome. Chromium itself can't do this (it only knows Firefox, Edge and bookmark files).
//!
//! Only ever reads Chrome's folder. Bookmarks and history are copied from Chrome's files, which have the same format
//! as ours; extensions are installed by the user from their Web Store pages. Passwords are NOT read: Chrome encrypts
//! them for itself, so the dialog explains Chrome's own export instead.

use crate::{application_dir, local_app_data, sys};
use serde_json::{json, Value};
use std::path::{Path, PathBuf};
use std::process::Command;

const FOLDER: &str = "From Google Chrome";
/// not offered: ours already, or parts of Chrome
const SKIP: &[&str] = &["ddkjiahejlhfcafbddmgiahcphecmpfh", "ocaahdebbfolfmndjeplogmgcagdmblk", "nmmhkkegccagdldgiimedpiccmgmieda", "ghbmnnjooekpmoecnnnilnnbdlolhkhi"];
const PASSWORDS: &str = "Passwords: Chrome only hands them out itself. In Chrome open chrome://password-manager/settings and click \"Download file\", then import that file at the same address in Floppa Browser.";

fn json_file(p: &Path) -> Option<Value> {
    serde_json::from_slice(&std::fs::read(p).ok()?).ok()
}

fn chrome_dir() -> PathBuf {
    local_app_data().join(r"Google\Chrome\User Data")
}

fn floppa_dir() -> PathBuf {
    local_app_data().join(r"Floppa Browser\User Data")
}

/// the profile that was used last
fn profile(root: &Path) -> PathBuf {
    let name = json_file(&root.join("Local State"))
        .and_then(|s| s["profile"]["last_used"].as_str().map(String::from))
        .filter(|n| !n.is_empty() && !n.contains(['/', '\\']) && n != ".." && root.join(n).is_dir())
        .unwrap_or_else(|| "Default".into());
    root.join(name)
}

const ROOTS: [&str; 3] = ["bookmark_bar", "other", "synced"];

fn children<'a>(b: &'a Value, root: &str) -> &'a [Value] {
    b["roots"][root]["children"].as_array().map_or(&[], |v| v.as_slice())
}

fn count(nodes: &[Value]) -> usize {
    nodes.iter().map(|n| if n["type"] == "url" { 1 } else { n["children"].as_array().map_or(0, |c| count(c)) }).sum()
}

fn total(b: &Value) -> usize {
    ROOTS.iter().map(|r| count(children(b, r))).sum()
}

/// Chrome keeps bookmarks in "Bookmarks" and, when signed in, in "AccountBookmarks"; both together in one tree.
fn chrome_bookmarks(profile: &Path) -> Option<Value> {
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
fn merge(ours: Option<Value>, chrome: Value) -> Value {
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

fn import_bookmarks(from: &Path, to: &Path) -> Result<usize, String> {
    let chrome = chrome_bookmarks(from).ok_or("no bookmarks found in Chrome")?;
    let n = total(&chrome);
    let file = to.join("Bookmarks");
    if file.exists() {
        let _ = std::fs::copy(&file, to.join("Bookmarks.before-import"));
    }
    let merged = merge(json_file(&file), chrome);
    std::fs::create_dir_all(to).map_err(|e| e.to_string())?;
    std::fs::write(&file, serde_json::to_vec_pretty(&merged).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    let _ = std::fs::remove_file(to.join("Bookmarks.bak"));
    Ok(n)
}

fn major(s: &str) -> u32 {
    s.trim().split('.').next().and_then(|m| m.parse().ok()).unwrap_or(0)
}

/// History and the icons of the pages. A newer Chrome may use a newer file format, which our version can't open.
fn import_history(from: &Path, to: &Path) -> Result<(), String> {
    let chrome = std::fs::read_to_string(chrome_dir().join("Last Version")).unwrap_or_default();
    let ours = std::fs::read_dir(application_dir()).into_iter().flatten().flatten().map(|e| major(&e.file_name().to_string_lossy())).max().unwrap_or(0);
    if major(&chrome) > ours {
        return Err("your Chrome is newer than this Floppa Browser. Try again after its next update".into());
    }
    std::fs::create_dir_all(to).map_err(|e| e.to_string())?;
    for f in ["History", "Favicons"] {
        let (src, dst, tmp) = (from.join(f), to.join(f), to.join(format!("{f}.import")));
        let ok = std::fs::copy(&src, &tmp).is_ok() && std::fs::read(&tmp).is_ok_and(|d| d.starts_with(b"SQLite format 3\0"));
        if !ok {
            let _ = std::fs::remove_file(&tmp);
            if f == "History" {
                return Err("Chrome has the history file locked. Close Chrome completely and import again".into());
            }
            continue;
        }
        if dst.exists() {
            let _ = std::fs::remove_file(to.join(format!("{f}.before-import")));
            let _ = std::fs::rename(&dst, to.join(format!("{f}.before-import")));
        }
        let _ = std::fs::remove_file(to.join(format!("{f}-journal")));
        std::fs::rename(&tmp, &dst).map_err(|e| e.to_string())?;
    }
    Ok(())
}

/// "__MSG_name__" -> the text from the extension's language file
fn extension_name(dir: &Path, manifest: &Value) -> String {
    let name = manifest["name"].as_str().unwrap_or("?");
    let Some(key) = name.strip_prefix("__MSG_").and_then(|k| k.strip_suffix("__")) else { return name.into() };
    let lang = manifest["default_locale"].as_str().unwrap_or("en");
    json_file(&dir.join("_locales").join(lang).join("messages.json"))
        .and_then(|m| m.as_object()?.iter().find(|(k, _)| k.eq_ignore_ascii_case(key)).and_then(|(_, v)| v["message"].as_str().map(String::from)))
        .unwrap_or_else(|| name.into())
}

/// Extensions the user installed from the Web Store and has switched on: (id, name)
fn chrome_extensions(profile: &Path) -> Vec<(String, String)> {
    let mut settings = serde_json::Map::new();
    for f in ["Preferences", "Secure Preferences"] {
        if let Some(Value::Object(m)) = json_file(&profile.join(f)).map(|p| p["extensions"]["settings"].clone()) {
            settings.extend(m);
        }
    }
    let mut out = Vec::new();
    for (id, e) in settings {
        let off = match &e["disable_reasons"] {
            Value::Array(a) => !a.is_empty(),
            Value::Number(n) => n.as_i64() != Some(0),
            _ => false,
        };
        let good_id = id.len() == 32 && id.bytes().all(|c| (b'a'..=b'p').contains(&c));
        if !good_id || off || e["from_webstore"] != true || e["location"] != 1 || SKIP.contains(&id.as_str()) {
            continue;
        }
        let Some(path) = e["path"].as_str() else { continue };
        let dir = profile.join("Extensions").join(path);
        let Some(m) = json_file(&dir.join("manifest.json")) else { continue };
        if m["theme"].is_object() || m["app"].is_object() {
            continue;
        }
        out.push((id, extension_name(&dir, &m)));
    }
    out.sort_by_key(|(_, n)| n.to_lowercase());
    out
}

fn open_browser(args: &[String]) {
    let _ = Command::new(application_dir().join("chrome.exe")).current_dir(application_dir()).args(args).spawn();
}

pub fn run(first_start: bool) {
    let (chrome, floppa) = (profile(&chrome_dir()), profile(&floppa_dir()));
    let new_browser = !floppa.join("Preferences").exists();
    if !chrome.join("Preferences").exists() {
        if first_start {
            return open_browser(&[]);
        }
        return sys::message("Google Chrome was not found on this PC.", false);
    }
    if first_start && !new_browser {
        return open_browser(&[]); // set up already, no question on every reinstall
    }
    // for the cloud test: answers instead of dialogs
    let test = std::env::var("FLOPPA_IMPORT_TEST").ok();
    let bookmarks = chrome_bookmarks(&chrome).map_or(0, |b| total(&b));
    let replaces = if new_browser { "" } else { "\n\nImported history replaces the history in Floppa Browser. The browser closes for a moment and opens your tabs again." };
    let choice = if test.is_some() {
        Some(0)
    } else {
        sys::choose(
            "Import from Google Chrome?",
            &format!("Bring your things over from Chrome. Nothing in Chrome is changed.{replaces}"),
            &[&format!("Import bookmarks and history\n{bookmarks} bookmarks and your browsing history"), "Only bookmarks\nStart with an empty history", "Don't import\nYou can do it later from the new tab page"],
            PASSWORDS,
        )
    };
    let Some(what @ (0 | 1)) = choice else {
        if first_start {
            open_browser(&[]);
        }
        return;
    };
    let was_open = sys::browser_running(&application_dir());
    if was_open && !sys::close_browser(&application_dir()) {
        return sys::message("Floppa Browser could not be closed. Close it and start the import again.", true);
    }
    let mut report = Vec::new();
    match import_bookmarks(&chrome, &floppa) {
        Ok(n) => report.push(format!("{n} bookmarks imported.")),
        Err(e) => report.push(format!("Bookmarks were not imported: {e}.")),
    }
    if what == 0 {
        match import_history(&chrome, &floppa) {
            Ok(()) => report.push("History imported.".into()),
            Err(e) => report.push(format!("History was not imported: {e}.")),
        }
    }
    let mut args: Vec<String> = Vec::new();
    if was_open {
        args.push("--restore-last-session".into());
    }
    let ext = chrome_extensions(&chrome);
    if let Some(path) = test {
        let _ = std::fs::write(path, format!("{}\n{}", report.join("\n"), ext.iter().map(|e| format!("{} {}", e.0, e.1)).collect::<Vec<_>>().join("\n")));
        return open_browser(&args);
    }
    if ext.is_empty() {
        sys::message(&report.join("\n"), false);
    } else {
        let names = ext.iter().map(|e| format!("  {}", e.1)).collect::<Vec<_>>().join("\n");
        let add = sys::choose(
            &report.join("\n"),
            &format!("You also have these extensions in Chrome:\n\n{names}"),
            &["Open their Web Store pages\nThen click \"Add to Chrome\" on the ones you want", "No extensions"],
            "uBlock Origin Lite is already included, so you don't need a second adblocker.",
        );
        if add == Some(0) {
            args.extend(ext.iter().map(|e| format!("https://chromewebstore.google.com/detail/{}", e.0)));
        }
    }
    open_browser(&args);
}

/// 1.0.0 gave new profiles a green theme. Profiles that still have exactly that one get the current default look.
pub fn new_look() {
    if sys::browser_running(&application_dir()) {
        return;
    }
    let file = profile(&floppa_dir()).join("Preferences");
    let Some(mut p) = json_file(&file) else { return };
    let restyled = restyle(&mut p);
    if allow_own_links(&mut p) || restyled {
        if let Ok(b) = serde_json::to_vec(&p) {
            let _ = std::fs::write(file, b);
        }
    }
}

/// "Import from Chrome" on the new tab page and "Check for updates" in the settings start this program right away,
/// without the browser asking first. Only for exactly these two pages of our own.
fn allow_own_links(p: &mut Value) -> bool {
    let mut changed = false;
    for (page, link) in [("chrome://new-tab-page-third-party", "floppabrowser-import"), ("chrome://settings", "floppabrowser-update")] {
        let v = &mut p["protocol_handler"]["allowed_origin_protocol_pairs"][page][link];
        changed |= *v != true;
        *v = json!(true);
    }
    changed
}

fn restyle(p: &mut Value) -> bool {
    if p["browser"]["theme"]["user_color2"] != -16721574 || p["extensions"]["theme"]["id"] != "user_color_theme_id" {
        return false;
    }
    p["browser"]["theme"] = json!({"color_scheme2": 2});
    if let Some(e) = p["extensions"].as_object_mut() {
        e.remove("theme");
    }
    p["bookmark_bar"]["show_on_all_tabs"] = json!(true);
    p["bookmark_bar"]["show_apps_shortcut"] = json!(false);
    p["bookmark_bar"]["show_tab_groups"] = json!(false);
    p["toolbar"]["pinned_actions"] = json!(["kActionSidePanelShowHistoryCluster", "kActionShowDownloads", "kActionNewIncognitoWindow", "kActionClearBrowsingData"]);
    true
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

    #[test]
    fn own_links() {
        let mut p = json!({"protocol_handler": {"allowed_origin_protocol_pairs": {"https://a.b": {"x": true}}}});
        assert!(allow_own_links(&mut p));
        assert!(!allow_own_links(&mut p));
        let pairs = &p["protocol_handler"]["allowed_origin_protocol_pairs"];
        assert_eq!(pairs["https://a.b"]["x"], true);
        assert_eq!(pairs["chrome://settings"], json!({"floppabrowser-update": true}));
    }

    #[test]
    fn only_the_old_green_is_restyled() {
        let mut p = json!({"browser": {"theme": {"user_color2": -16721574}}, "extensions": {"theme": {"id": "user_color_theme_id"}, "x": 1}});
        assert!(restyle(&mut p));
        assert_eq!(p["extensions"], json!({"x": 1}));
        assert!(!restyle(&mut p));
        assert!(!restyle(&mut json!({"browser": {"theme": {"user_color2": 5}}, "extensions": {"theme": {"id": "user_color_theme_id"}}})));
    }
}
