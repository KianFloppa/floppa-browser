//! The few Windows calls the updater needs.
use std::os::windows::process::CommandExt;
use std::path::Path;
use std::process::Command;
use std::ptr::{null, null_mut};
use windows_sys::Win32::Foundation::*;
use windows_sys::Win32::System::Diagnostics::ToolHelp::*;
use windows_sys::Win32::System::Registry::*;
use windows_sys::Win32::System::Threading::*;
use windows_sys::Win32::UI::Controls::*;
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
    unsafe {
        RegDeleteTreeW(HKEY_CURRENT_USER, w(KEY).as_ptr());
        RegDeleteTreeW(HKEY_CURRENT_USER, w(r"Software\Classes\floppabrowser-import").as_ptr());
    }
}

/// Process ids of every chrome.exe from the Floppa Browser folder. (Google Chrome has the same file name, so the path
/// counts.) None = the process list can't be read.
fn browser_pids(app: &Path) -> Option<Vec<u32>> {
    let app = app.to_string_lossy().to_lowercase();
    let mut pids = Vec::new();
    unsafe {
        let snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if snap == INVALID_HANDLE_VALUE {
            return None;
        }
        let mut e: PROCESSENTRY32W = std::mem::zeroed();
        e.dwSize = std::mem::size_of::<PROCESSENTRY32W>() as u32;
        let mut ok = Process32FirstW(snap, &mut e);
        while ok != 0 {
            let len = e.szExeFile.iter().position(|&c| c == 0).unwrap_or(0);
            if String::from_utf16_lossy(&e.szExeFile[..len]).eq_ignore_ascii_case("chrome.exe") {
                let p = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, e.th32ProcessID);
                if !p.is_null() {
                    let mut buf = [0u16; 1024];
                    let mut n = buf.len() as u32;
                    if QueryFullProcessImageNameW(p, PROCESS_NAME_WIN32, buf.as_mut_ptr(), &mut n) != 0
                        && String::from_utf16_lossy(&buf[..n as usize]).to_lowercase().starts_with(&app)
                    {
                        pids.push(e.th32ProcessID);
                    }
                    CloseHandle(p);
                }
            }
            ok = Process32NextW(snap, &mut e);
        }
        CloseHandle(snap);
    }
    Some(pids)
}

/// Unknown counts as running: rather wait than replace files in use.
pub fn browser_running(app: &Path) -> bool {
    browser_pids(app).is_none_or(|p| !p.is_empty())
}

unsafe extern "system" fn close_window(h: HWND, pids: LPARAM) -> i32 {
    unsafe {
        let mut pid = 0;
        GetWindowThreadProcessId(h, &mut pid);
        if IsWindowVisible(h) != 0 && (*(pids as *const Vec<u32>)).contains(&pid) {
            PostMessageW(h, WM_CLOSE, 0, 0);
        }
    }
    1
}

/// Closes the browser's windows the normal way (like clicking X) and waits. False if it is still open after 15 s.
pub fn close_browser(app: &Path) -> bool {
    for i in 0..30 {
        let Some(pids) = browser_pids(app) else { return false };
        if pids.is_empty() {
            return true;
        }
        if i % 10 == 0 {
            unsafe { EnumWindows(Some(close_window), &pids as *const Vec<u32> as LPARAM) };
        }
        std::thread::sleep(std::time::Duration::from_millis(500));
    }
    false
}

/// A Windows dialog with big buttons. Returns the index of the clicked one, None when closed.
pub fn choose(title: &str, text: &str, buttons: &[&str], footer: &str) -> Option<usize> {
    let labels: Vec<Vec<u16>> = buttons.iter().map(|b| w(b)).collect();
    let btns: Vec<TASKDIALOG_BUTTON> = labels.iter().enumerate().map(|(i, l)| TASKDIALOG_BUTTON { nButtonID: 100 + i as i32, pszButtonText: l.as_ptr() }).collect();
    let (win, title, text, footer) = (w("Floppa Browser"), w(title), w(text), w(footer));
    let mut hit = 0;
    unsafe {
        let mut c: TASKDIALOGCONFIG = std::mem::zeroed();
        c.cbSize = std::mem::size_of::<TASKDIALOGCONFIG>() as u32;
        c.dwFlags = TDF_USE_COMMAND_LINKS | TDF_ALLOW_DIALOG_CANCELLATION | TDF_SIZE_TO_CONTENT;
        c.pszWindowTitle = win.as_ptr();
        c.pszMainInstruction = title.as_ptr();
        c.pszContent = text.as_ptr();
        c.pszFooter = footer.as_ptr();
        c.cButtons = btns.len() as u32;
        c.pButtons = btns.as_ptr();
        if TaskDialogIndirect(&c, &mut hit, null_mut(), null_mut()) != 0 {
            return None;
        }
    }
    (hit >= 100).then(|| (hit - 100) as usize)
}

pub fn message(text: &str, error: bool) {
    let icon = if error { MB_ICONERROR } else { MB_ICONINFORMATION };
    unsafe { MessageBoxW(null_mut(), w(text).as_ptr(), w("Floppa Browser").as_ptr(), MB_OK | icon | MB_SETFOREGROUND) };
}

pub fn ask(text: &str) -> bool {
    unsafe { MessageBoxW(null_mut(), w(text).as_ptr(), w("Floppa Browser").as_ptr(), MB_YESNO | MB_ICONQUESTION | MB_SETFOREGROUND) == IDYES }
}
