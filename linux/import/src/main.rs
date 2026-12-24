//! Import bookmarks and history from Google Chrome (or Chromium). Only reads their folders.
//! The Linux counterpart of updater/src/import.rs. Passwords are not read: Chrome encrypts them for itself.

#[path = "../../../updater/src/bookmarks.rs"]
mod bookmarks;

use bookmarks::{chrome_bookmarks, json_file, merge, profile, total};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::Duration;
use std::{env, fs};

const TITLE: &str = "Import from Google Chrome";
const PASSWORDS: &str = "Passwords: in Chrome open chrome://password-manager/settings, click \"Download file\", then import that file at the same address in Floppa Browser.";

fn config() -> PathBuf {
    match env::var_os("XDG_CONFIG_HOME").filter(|v| !v.is_empty()) {
        Some(dir) => dir.into(),
        None => PathBuf::from(env::var_os("HOME").unwrap_or_default()).join(".config"),
    }
}

/// KDE (CachyOS default) has kdialog, GNOME has zenity. True: the question was answered with yes.
fn dialog(text: &str, question: bool) -> bool {
    if env::var_os("FLOPPA_IMPORT_TEST").is_some() {
        println!("{text}");
        return true;
    }
    let kdialog = Command::new("kdialog").args(["--title", TITLE, if question { "--yesno" } else { "--msgbox" }, text]).status();
    if let Ok(status) = kdialog {
        return status.success();
    }
    let zenity = Command::new("zenity")
        .args(["--title", TITLE, if question { "--question" } else { "--info" }, "--no-markup", "--width=420"])
        .arg(format!("--text={text}"))
        .status();
    if let Ok(status) = zenity {
        return status.success();
    }
    let note = if question { "Install zenity or kdialog to use the import." } else { text };
    let _ = Command::new("notify-send").args([TITLE, note]).status();
    println!("{text}");
    false
}

fn alive(pid: u32) -> bool {
    Path::new(&format!("/proc/{pid}")).exists()
}

/// the browser keeps a SingletonLock link "host-pid" in its folder while it is open
fn running_pid(ours: &Path) -> Option<u32> {
    let link = fs::read_link(ours.join("SingletonLock")).ok()?;
    let pid = link.to_str()?.rsplit_once('-')?.1.parse().ok()?;
    alive(pid).then_some(pid)
}

fn close(pid: u32) -> bool {
    // SIGTERM: Chromium saves the session and quits
    let _ = Command::new("kill").arg(pid.to_string()).status();
    for _ in 0..150 {
        std::thread::sleep(Duration::from_millis(100));
        if !alive(pid) {
            return true;
        }
    }
    false
}

/// History and the icons of the pages: copied next to ours first, swapped in only when it is a database.
fn import_file(from: &Path, to: &Path, name: &str) -> bool {
    let (src, dst, tmp) = (from.join(name), to.join(name), to.join(format!("{name}.import")));
    let ok = fs::copy(&src, &tmp).is_ok() && fs::read(&tmp).is_ok_and(|d| d.starts_with(b"SQLite format 3\0"));
    if !ok {
        let _ = fs::remove_file(&tmp);
        return false;
    }
    if dst.exists() {
        let _ = fs::rename(&dst, to.join(format!("{name}.before-import")));
    }
    let _ = fs::remove_file(to.join(format!("{name}-journal")));
    fs::rename(&tmp, &dst).is_ok()
}

fn main() {
    let config = config();
    let folder = config.join("floppa-browser");
    let Some(chrome) = ["google-chrome", "chromium"].iter().map(|n| profile(&config.join(n))).find(|p| p.join("Preferences").exists()) else {
        dialog("Google Chrome was not found on this PC.", false);
        return;
    };
    let ours = profile(&folder);
    let theirs = chrome_bookmarks(&chrome);
    let n = theirs.as_ref().map_or(0, total);
    let question = format!("Bring {n} bookmarks and your browsing history over from Chrome?\n\nNothing in Chrome is changed. Imported history replaces the history in Floppa Browser. The browser closes for a moment.\n\n{PASSWORDS}");
    if !dialog(&question, true) {
        return;
    }
    let pid = running_pid(&folder);
    if pid.is_some_and(|p| !close(p)) {
        dialog("Floppa Browser could not be closed. Close it and start the import again.", false);
        return;
    }
    let mut report = Vec::new();
    let made = fs::create_dir_all(&ours).is_ok();
    match theirs {
        Some(theirs) if made => {
            let target = ours.join("Bookmarks");
            if target.exists() {
                let _ = fs::copy(&target, ours.join("Bookmarks.before-import"));
            }
            let merged = merge(json_file(&target), theirs);
            if serde_json::to_vec_pretty(&merged).is_ok_and(|b| fs::write(&target, b).is_ok()) {
                let _ = fs::remove_file(ours.join("Bookmarks.bak"));
                report.push(format!("{n} bookmarks imported."));
            } else {
                report.push("Bookmarks were not imported.".into());
            }
        }
        _ => report.push("No bookmarks found in Chrome.".into()),
    }
    report.push(if import_file(&chrome, &ours, "History") { "History imported." } else { "History was not imported." }.into());
    import_file(&chrome, &ours, "Favicons");
    if pid.is_some() {
        let launch = env::var("FLOPPA_LAUNCH").ok().filter(|v| !v.is_empty()).unwrap_or_else(|| "floppa-browser".into());
        use std::os::unix::process::CommandExt;
        let _ = Command::new(launch).arg("--restore-last-session").process_group(0).stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).spawn();
    }
    dialog(&report.join("\n"), false);
}
