//! Floppa Browser Updates.
//!
//! Started every 30 minutes by a scheduled task (`--background`), does its check and exits. It downloads a new setup in the background, checks it against the SHA-256 in version.json and installs
//! it silently as soon as Floppa Browser is closed. It never closes the browser on its own.
//! Started without arguments (start menu "Floppa Browser Updates") it checks now and shows the result.
//!
//! `--is-running`  exit code 1 while Floppa Browser is open (used by the setup)
//! `--background`  the silent check
//! `--icons`       shortcuts and taskbar pins show the current icon (icon.rs)
//! `--tray`        the tray icon with its menu (tray.rs), started with Windows; `--tray-exit` ends it
//! `--import`      brings bookmarks, history and extensions over from Google Chrome (import.rs)
//! `--first-start` the setup's last step: asks whether to update by itself (new installs only), offers the import on a new install, then opens the browser
//! `--auto`      turns automatic updates off or on (tray menu)
//! `--new-look`    moves a profile that still has the green look of 1.0.0 to the current default look

#![windows_subsystem = "windows"]

mod icon;
mod bookmarks;
mod import;
mod sys;
mod tray;
mod traymenu;

use serde::Deserialize;
use sha2::{Digest, Sha256};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;

const VERSION_URL: &str = "https://floppabrowser.pages.dev/version.json";
/// setups are only ever loaded from our own GitHub releases
const DOWNLOAD_PREFIX: &str = "https://github.com/KianFloppa/floppa-browser/releases/download/";
const MAX_SETUP: u64 = 1 << 30;
const MAX_TRIES: u32 = 3;
const TASK: &str = "Floppa Browser Updates";

#[derive(Deserialize, Clone)]
struct Info {
    version: String,
    sha256: String,
    url: String,
    #[serde(default)]
    notes: String,
}

fn parse(v: &str) -> Vec<u32> {
    v.trim().split('.').map(|x| x.parse().unwrap_or(0)).collect()
}

fn newer(remote: &str, local: &str) -> bool {
    parse(remote) > parse(local)
}

fn valid(info: &Info) -> bool {
    let v = &info.version;
    !v.is_empty()
        && v.chars().all(|c| c.is_ascii_digit() || c == '.')
        && info.sha256.len() == 64
        && info.sha256.chars().all(|c| c.is_ascii_hexdigit())
        && info.url.starts_with(DOWNLOAD_PREFIX)
        && !info.url.contains("..")
}

fn local_app_data() -> PathBuf {
    PathBuf::from(std::env::var_os("LOCALAPPDATA").unwrap_or_default())
}

fn application_dir() -> PathBuf {
    local_app_data().join("Floppa Browser").join("Application")
}

fn own_dir() -> PathBuf {
    std::env::current_exe().ok().and_then(|p| p.parent().map(Path::to_path_buf)).unwrap_or_default()
}

fn agent() -> ureq::Agent {
    ureq::AgentBuilder::new()
        .timeout_connect(std::time::Duration::from_secs(20))
        .timeout_read(std::time::Duration::from_secs(60))
        .user_agent("FloppaBrowserUpdates")
        .build()
}

/// The address can be overridden with FLOPPA_UPDATE_TEST_JSON (a local file) for the cloud test.
/// The download address and the SHA-256 rules stay the same.
fn fetch_info() -> Result<Info, String> {
    let text = match std::env::var("FLOPPA_UPDATE_TEST_JSON") {
        Ok(p) => std::fs::read_to_string(p).map_err(|e| e.to_string())?,
        Err(_) => {
            let t = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
            agent().get(&format!("{VERSION_URL}?t={t}")).call().map_err(|e| e.to_string())?.into_string().map_err(|e| e.to_string())?
        }
    };
    let info: Info = serde_json::from_str(&text).map_err(|e| e.to_string())?;
    if valid(&info) { Ok(info) } else { Err("version.json is not valid".into()) }
}

fn sha256_file(p: &Path) -> Option<String> {
    let mut f = std::fs::File::open(p).ok()?;
    let mut h = Sha256::new();
    std::io::copy(&mut f, &mut h).ok()?;
    Some(h.finalize().iter().map(|b| format!("{b:02x}")).collect())
}

/// Downloads the setup (or reuses a finished download) and returns its path once the SHA-256 matches.
fn download(info: &Info) -> Result<PathBuf, String> {
    let dir = own_dir().join("download");
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let file = dir.join(format!("FloppaBrowserSetup-{}.exe", info.version));
    let good = |p: &Path| sha256_file(p).is_some_and(|h| h.eq_ignore_ascii_case(&info.sha256));
    if file.exists() {
        if good(&file) {
            return Ok(file);
        }
        let _ = std::fs::remove_file(&file);
    }
    let part = file.with_extension("part");
    let resp = agent().get(&info.url).call().map_err(|e| e.to_string())?;
    let mut out = std::fs::File::create(&part).map_err(|e| e.to_string())?;
    std::io::copy(&mut resp.into_reader().take(MAX_SETUP), &mut out).map_err(|e| e.to_string())?;
    out.flush().map_err(|e| e.to_string())?;
    drop(out);
    if !good(&part) {
        let _ = std::fs::remove_file(&part);
        return Err("The download was damaged. Nothing was changed.".into());
    }
    std::fs::rename(&part, &file).map_err(|e| e.to_string())?;
    Ok(file)
}

/// The browser was uninstalled: remove the task, the registry key, the start menu entry and this folder.
fn remove_self() {
    tray::exit();
    sys::remove_autostart();
    let _ = sys::quiet(Command::new("schtasks").args(["/Delete", "/F", "/TN", TASK])).status();
    sys::delete_key();
    if let Some(roaming) = std::env::var_os("APPDATA") {
        let menu = PathBuf::from(roaming).join(r"Microsoft\Windows\Start Menu\Programs");
        for name in [TASK, "Floppa Browser Import"] {
            let _ = std::fs::remove_file(menu.join(format!("{name}.lnk")));
        }
    }
    let dir = own_dir();
    // only ever our own folder; a running exe can't delete itself, so a short cmd does it after this one ended
    if dir.file_name().is_some_and(|n| n == "FloppaBrowserUpdater") {
        let _ = sys::quiet(Command::new("cmd").current_dir(std::env::temp_dir()).arg("/c").arg("ping -n 4 127.0.0.1 >nul & rmdir /s /q").arg(&dir)).spawn();
    }
}

/// An update that ran while the browser was being opened leaves new_chrome.exe behind; finish it.
fn finish_rename() {
    let app = application_dir();
    if !app.join("new_chrome.exe").exists() {
        return;
    }
    let newest = std::fs::read_dir(&app)
        .into_iter()
        .flatten()
        .flatten()
        .filter(|e| e.path().join("Installer").join("setup.exe").exists())
        .max_by_key(|e| parse(&e.file_name().to_string_lossy()));
    if let Some(e) = newest {
        let _ = sys::quiet(Command::new(e.path().join("Installer").join("setup.exe")).arg("--rename-chrome-exe")).status();
    }
}

/// "AutoUpdate" in the registry: "1" yes, "0" no, "ask" a new install that has not answered yet. Installs from before 1.0.5
/// don't have it: there it has always been on, and nobody is asked again.
fn auto_from(value: Option<&str>) -> bool {
    !matches!(value, Some("0" | "ask"))
}

fn auto() -> bool {
    auto_from(sys::read_value("AutoUpdate").as_deref())
}

pub(crate) fn auto_label(on: bool) -> &'static str {
    if on { "Turn Off Automatic Updates" } else { "Turn On Automatic Updates" }
}

/// The question at the first start of a new install. Until it is answered nothing is looked for and nothing installed.
fn ask_auto() {
    if sys::read_value("AutoUpdate").as_deref() != Some("ask") || std::env::var_os("FLOPPA_IMPORT_TEST").is_some() {
        return;
    }
    let pick = sys::choose(
        "Allow automatic updates?",
        "A browser needs security fixes about once a week. Every update is checked against its SHA-256 before it is installed.",
        &["Yes, update by itself\nLooks every 30 minutes and installs only while the browser is closed", "No, I update myself\nIt never looks by itself. Use Check For Updates in the tray menu"],
        "You can change this any time in the tray menu.",
    );
    sys::write_value("AutoUpdate", if pick == Some(0) { "1" } else { "0" });
}

fn background() {
    if !application_dir().join("chrome.exe").exists() && !application_dir().join("new_chrome.exe").exists() {
        remove_self();
        return;
    }
    let running = sys::browser_running(&application_dir());
    if !running {
        finish_rename();
    }
    if !auto() {
        return;
    }
    // not in the middle of a match: a setup has about 140 MB. The next look is in 30 minutes
    if sys::full_screen() {
        return;
    }
    let Ok(info) = fetch_info() else { return };
    let local = sys::read_value("Version").unwrap_or_default();
    if !newer(&info.version, &local) {
        let _ = std::fs::remove_dir_all(own_dir().join("download"));
        return;
    }
    // "1.0.1 2" = version 1.0.1 was tried twice; a setup that keeps failing is not retried forever
    let tries = sys::read_value("Tried")
        .and_then(|t| t.split_once(' ').and_then(|(v, n)| (v == info.version).then(|| n.parse().unwrap_or(0))))
        .unwrap_or(0);
    if tries >= MAX_TRIES {
        return;
    }
    let Ok(setup) = download(&info) else { return };
    if sys::browser_running(&application_dir()) {
        return; // installed by a later check, once the browser is closed
    }
    sys::write_value("Tried", &format!("{} {}", info.version, tries + 1));
    let _ = Command::new(setup).arg("/S").spawn();
}

fn interactive() {
    let auto = auto();
    let local = sys::read_value("Version").unwrap_or_default();
    let info = match fetch_info() {
        Ok(i) => i,
        Err(e) => return sys::message(&format!("Could not check for updates.\n\n{e}"), false),
    };
    if !newer(&info.version, &local) {
        let more = if auto { "It also checks by itself every 30 minutes and updates while the browser is closed." } else { "Automatic updates are off. You can turn them on in the tray menu." };
        return sys::message(&format!("Floppa Browser {local} is up to date.\n\n{more}"), false);
    }
    let pick = sys::choose(
        &format!("Floppa Browser {} is available", info.version),
        &format!("You have {local}.\n\n{}", info.notes),
        &["Update now\nThe browser closes for a moment and opens your tabs again", if auto { "Later\nIt installs by itself while the browser is closed" } else { "Later\nNothing is installed until you check again" }],
        "",
    );
    if pick != Some(0) {
        return;
    }
    let busy = sys::busy("Downloading the update...", "You can keep browsing. This takes about a minute.");
    let setup = download(&info);
    drop(busy);
    let setup = match setup {
        Ok(s) => s,
        Err(e) => return sys::message(&format!("The update could not be downloaded.\n\n{e}"), true),
    };
    let was_open = sys::browser_running(&application_dir());
    if was_open && !sys::close_browser(&application_dir()) {
        return sys::message(if auto { "Floppa Browser could not be closed. The update installs by itself once it is closed." } else { "Floppa Browser could not be closed. Close it and check for updates again." }, true);
    }
    let busy = sys::busy("Installing the update...", "Floppa Browser opens again in a moment.");
    let ok = Command::new(setup).arg("/S").status().is_ok_and(|s| s.success());
    drop(busy);
    let _ = Command::new(application_dir().join("chrome.exe")).args(was_open.then_some("--restore-last-session")).spawn();
    if !ok {
        sys::message(if auto { "The update could not be installed. It is tried again by itself." } else { "The update could not be installed. Check for updates again later." }, true);
    }
}

fn main() {
    let arg = std::env::args().nth(1).unwrap_or_default();
    if arg == "--is-running" {
        std::process::exit(sys::browser_running(&application_dir()) as i32);
    }
    match arg.as_str() {
        "--import" => return import::run(false),
        "--first-start" => {
            ask_auto();
            return import::run(true);
        }
        "--auto" => return sys::write_value("AutoUpdate", if auto() { "0" } else { "1" }),
        "--new-look" => return import::new_look(),
        "--icons" => return icon::refresh(),
        "--tray" => return tray::run(false),
        "--tray-menu-test" => return tray::run(true),
        "--tray-exit" => return tray::exit(),
        _ => {}
    }
    if !sys::single_instance("FloppaBrowserUpdates") {
        if arg != "--background" {
            sys::message("An update check is already running. If there is an update, it installs once Floppa Browser is closed.", false);
        }
        return;
    }
    if arg == "--background" { background() } else { interactive() }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn info(url: &str) -> Info {
        Info { version: "1.0.1".into(), sha256: "a".repeat(64), url: url.into(), notes: String::new() }
    }

    #[test]
    fn versions() {
        assert!(newer("1.0.1", "1.0.0"));
        assert!(newer("1.0.10", "1.0.9"));
        assert!(!newer("1.0.0", "1.0.0"));
        assert!(!newer("0.9", "1.0"));
        assert!(newer("1.0.0", ""));
    }

    #[test]
    fn asks_only_new_installs() {
        assert!(auto_from(None)); // from before the question
        assert!(auto_from(Some("1")));
        assert!(!auto_from(Some("0")));
        assert!(!auto_from(Some("ask")));
        assert_ne!(auto_label(true), auto_label(false));
    }

    #[test]
    fn only_our_releases() {
        assert!(valid(&info(&format!("{DOWNLOAD_PREFIX}v1.0.1/FloppaBrowserSetup.exe"))));
        assert!(!valid(&info("https://example.com/FloppaBrowserSetup.exe")));
        assert!(!valid(&info(&format!("{DOWNLOAD_PREFIX}../../../other/x.exe"))));
        let mut i = info(&format!("{DOWNLOAD_PREFIX}v1/x.exe"));
        i.version = "1.0\\..\\x".into();
        assert!(!valid(&i));
    }
}
