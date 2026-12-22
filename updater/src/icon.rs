//! Windows remembers the picture of a shortcut by the icon's file name and keeps showing it after the browser got a new
//! icon, most stubbornly for programs pinned to the taskbar. So the setup installs the icon under a name that changes
//! with it (floppa-<hash>.ico), and this points our shortcuts to it. Everything else in the shortcuts stays as it is.

use crate::{application_dir, own_dir};
use std::os::windows::ffi::OsStrExt;
use std::path::{Path, PathBuf};
use windows::core::{Interface, Result, PCWSTR};
use windows::Win32::System::Com::*;
use windows::Win32::UI::Shell::*;

fn w(p: &Path) -> Vec<u16> {
    p.as_os_str().encode_wide().chain(Some(0)).collect()
}

/// the newest floppa-*.ico; older ones are removed once nothing points to them
fn icons() -> (Option<PathBuf>, Vec<PathBuf>) {
    let mut all: Vec<_> = std::fs::read_dir(own_dir())
        .into_iter()
        .flatten()
        .flatten()
        .filter(|e| e.file_name().to_str().is_some_and(|n| n.starts_with("floppa-") && n.ends_with(".ico")))
        .filter_map(|e| Some((e.metadata().ok()?.created().ok()?, e.path())))
        .collect();
    all.sort();
    let newest = all.pop().map(|(_, p)| p);
    (newest, all.into_iter().map(|(_, p)| p).collect())
}

fn shortcuts() -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    if let Some(a) = std::env::var_os("APPDATA").map(PathBuf::from) {
        let pinned = a.join(r"Microsoft\Internet Explorer\Quick Launch\User Pinned");
        dirs.extend([pinned.join("TaskBar"), pinned.join("StartMenu"), a.join(r"Microsoft\Windows\Start Menu\Programs")]);
    }
    if let Ok(p) = unsafe { SHGetKnownFolderPath(&FOLDERID_Desktop, KF_FLAG_DEFAULT, None) } {
        if let Ok(s) = unsafe { p.to_string() } {
            dirs.push(PathBuf::from(s));
        }
        unsafe { CoTaskMemFree(Some(p.0 as _)) };
    }
    dirs.iter()
        .filter_map(|d| std::fs::read_dir(d).ok())
        .flatten()
        .flatten()
        .map(|e| e.path())
        .filter(|p| p.extension().is_some_and(|x| x.eq_ignore_ascii_case("lnk")))
        .collect()
}

/// Only shortcuts that start our own chrome.exe.
fn update(lnk: &Path, icon: &Path) -> Result<()> {
    unsafe {
        let link: IShellLinkW = CoCreateInstance(&ShellLink, None, CLSCTX_INPROC_SERVER)?;
        let file: IPersistFile = link.cast()?;
        let path = w(lnk);
        file.Load(PCWSTR(path.as_ptr()), STGM_READWRITE)?;
        let mut target = [0u16; 1024];
        link.GetPath(&mut target, std::ptr::null_mut(), 0)?;
        let len = target.iter().position(|&c| c == 0).unwrap_or(0);
        let ours = application_dir().join("chrome.exe");
        if !String::from_utf16_lossy(&target[..len]).eq_ignore_ascii_case(&ours.to_string_lossy()) {
            return Ok(());
        }
        let icon = w(icon);
        link.SetIconLocation(PCWSTR(icon.as_ptr()), 0)?;
        file.Save(PCWSTR(path.as_ptr()), true)?;
        SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_PATHW, Some(path.as_ptr() as _), None);
    }
    Ok(())
}

pub fn refresh() {
    let (Some(icon), old) = icons() else { return };
    unsafe {
        let _ = CoInitializeEx(None, COINIT_APARTMENTTHREADED);
        for lnk in shortcuts() {
            let _ = update(&lnk, &icon);
        }
        // Explorer reads the icons again
        SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None);
    }
    for p in old {
        let _ = std::fs::remove_file(p);
    }
}
