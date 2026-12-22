//! The few Windows calls the updater needs.
use std::os::windows::process::CommandExt;
use std::path::Path;
use std::process::Command;
use std::ptr::{null, null_mut};
use windows_sys::Win32::Foundation::*;
use windows_sys::Win32::System::Diagnostics::ToolHelp::*;
use windows_sys::Win32::System::Registry::*;
use windows_sys::Win32::System::Threading::*;
use windows_sys::Win32::UI::WindowsAndMessaging::*;

const KEY: &str = r"Software\FloppaBrowser";

fn w(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(Some(0)).collect()
}

/// no console window
pub fn quiet(c: &mut Command) -> &mut Command {
    c.creation_flags(CREATE_NO_WINDOW)
}

pub fn single_instance() -> bool {
    unsafe {
        let h = CreateMutexW(null(), 0, w("Local\\FloppaBrowserUpdates").as_ptr());
        !h.is_null() && GetLastError() != ERROR_ALREADY_EXISTS
    }
}

pub fn read_value(name: &str) -> Option<String> {
    let mut buf = [0u16; 128];
    let mut size = std::mem::size_of_val(&buf) as u32;
    let r = unsafe { RegGetValueW(HKEY_CURRENT_USER, w(KEY).as_ptr(), w(name).as_ptr(), RRF_RT_REG_SZ, null_mut(), buf.as_mut_ptr().cast(), &mut size) };
    (r == ERROR_SUCCESS).then(|| String::from_utf16_lossy(&buf).trim_end_matches('\0').to_string())
}

pub fn write_value(name: &str, value: &str) {
    let v = w(value);
    unsafe { RegSetKeyValueW(HKEY_CURRENT_USER, w(KEY).as_ptr(), w(name).as_ptr(), REG_SZ, v.as_ptr().cast(), (v.len() * 2) as u32) };
}

pub fn delete_key() {
    unsafe { RegDeleteTreeW(HKEY_CURRENT_USER, w(KEY).as_ptr()) };
}

/// Is a chrome.exe from the Floppa Browser folder running? (Google Chrome has the same file name, so the path counts.)
pub fn browser_running(app: &Path) -> bool {
    let app = app.to_string_lossy().to_lowercase();
    unsafe {
        let snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if snap == INVALID_HANDLE_VALUE {
            return true; // unknown: rather wait than replace files in use
        }
        let mut e: PROCESSENTRY32W = std::mem::zeroed();
        e.dwSize = std::mem::size_of::<PROCESSENTRY32W>() as u32;
        let mut found = false;
        let mut ok = Process32FirstW(snap, &mut e);
        while ok != 0 && !found {
            let len = e.szExeFile.iter().position(|&c| c == 0).unwrap_or(0);
            if String::from_utf16_lossy(&e.szExeFile[..len]).eq_ignore_ascii_case("chrome.exe") {
                let p = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, e.th32ProcessID);
                if !p.is_null() {
                    let mut buf = [0u16; 1024];
                    let mut n = buf.len() as u32;
                    if QueryFullProcessImageNameW(p, PROCESS_NAME_WIN32, buf.as_mut_ptr(), &mut n) != 0 {
                        found = String::from_utf16_lossy(&buf[..n as usize]).to_lowercase().starts_with(&app);
                    }
                    CloseHandle(p);
                }
            }
            ok = Process32NextW(snap, &mut e);
        }
        CloseHandle(snap);
        found
    }
}

pub fn message(text: &str, error: bool) {
    let icon = if error { MB_ICONERROR } else { MB_ICONINFORMATION };
    unsafe { MessageBoxW(null_mut(), w(text).as_ptr(), w("Floppa Browser Updates").as_ptr(), MB_OK | icon | MB_SETFOREGROUND) };
}

pub fn ask(text: &str) -> bool {
    unsafe { MessageBoxW(null_mut(), w(text).as_ptr(), w("Floppa Browser Updates").as_ptr(), MB_YESNO | MB_ICONQUESTION | MB_SETFOREGROUND) == IDYES }
}
