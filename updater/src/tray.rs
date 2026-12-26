//! The tray icon: left click shows the browser, right click opens the menu. Plain Win32, so it needs only a few MB.
#![allow(unsafe_op_in_unsafe_fn)] // a small Win32 window: every call in these functions is a plain Win32 call

use crate::traymenu::{self, Item};
use crate::{application_dir, sys};
use std::process::Command;
use std::ptr::{null, null_mut};
use std::sync::Arc;
use windows_sys::Win32::Foundation::*;
use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
use windows_sys::Win32::UI::Shell::*;
use windows_sys::Win32::UI::WindowsAndMessaging::*;

const CLASS: &str = "FloppaBrowserTray";
const WM_TRAY: u32 = WM_APP + 1;

fn w(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(Some(0)).collect()
}

fn icon_data(hwnd: HWND) -> NOTIFYICONDATAW {
    let mut d: NOTIFYICONDATAW = unsafe { std::mem::zeroed() };
    d.cbSize = std::mem::size_of::<NOTIFYICONDATAW>() as u32;
    d.hWnd = hwnd;
    d.uID = 1;
    d
}

unsafe fn add_icon(hwnd: HWND) {
    let mut d = icon_data(hwnd);
    d.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP;
    d.uCallbackMessage = WM_TRAY;
    d.hIcon = LoadImageW(GetModuleHandleW(null()), 1 as _, IMAGE_ICON, GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), LR_DEFAULTCOLOR) as _;
    for (to, from) in d.szTip.iter_mut().zip(w("Floppa Browser")) {
        *to = from;
    }
    // right after signing in the taskbar may not be there yet
    for _ in 0..20 {
        if Shell_NotifyIconW(NIM_ADD, &d) != 0 {
            break;
        }
        std::thread::sleep(std::time::Duration::from_millis(500));
    }
}

fn browser(arg: Option<&str>) {
    let _ = Command::new(application_dir().join("chrome.exe")).current_dir(application_dir()).args(arg).spawn();
}

/// the same program again, so a dialog never blocks the tray icon
fn own(arg: Option<&str>) {
    if let Ok(exe) = std::env::current_exe() {
        let _ = Command::new(exe).args(arg).spawn();
    }
}

fn open_menu(hwnd: HWND, x: i32, y: i32) {
    let item = |label: &str, line_above| Item { label: label.into(), line_above };
    let items = vec![
        item("New Window", false),
        item("New Incognito Window", false),
        item("Import From Chrome", false),
        item("Check For Updates", true),
        item(crate::auto_label(crate::auto()), false),
        item("Exit", false),
    ];
    let hwnd = hwnd as isize;
    traymenu::show(
        x,
        y,
        items,
        Arc::new(move |i| match i {
            0 => browser(Some("--new-window")),
            1 => browser(Some("--incognito")),
            2 => own(Some("--import")),
            3 => own(None),
            4 => own(Some("--auto")),
            _ => unsafe {
                PostMessageW(hwnd as HWND, WM_CLOSE, 0, 0);
            },
        }),
    );
}

unsafe extern "system" fn proc_(hwnd: HWND, msg: u32, wp: WPARAM, lp: LPARAM) -> LRESULT {
    static mut TASKBAR_CREATED: u32 = 0;
    match msg {
        WM_CREATE => {
            TASKBAR_CREATED = RegisterWindowMessageW(w("TaskbarCreated").as_ptr());
            add_icon(hwnd);
            0
        }
        WM_TRAY => {
            match lp as u32 {
                WM_LBUTTONUP => {
                    if !sys::show_browser(&application_dir()) {
                        browser(None);
                    }
                }
                WM_RBUTTONUP => {
                    let mut p = POINT { x: 0, y: 0 };
                    GetCursorPos(&mut p);
                    // Windows lets the menu come to the front only if this program is in front
                    SetForegroundWindow(hwnd);
                    open_menu(hwnd, p.x, p.y);
                }
                _ => {}
            }
            0
        }
        WM_DESTROY => {
            Shell_NotifyIconW(NIM_DELETE, &icon_data(hwnd));
            PostQuitMessage(0);
            0
        }
        // Explorer was restarted: its tray is empty
        m if m != 0 && m == TASKBAR_CREATED => {
            add_icon(hwnd);
            0
        }
        _ => DefWindowProcW(hwnd, msg, wp, lp),
    }
}

/// `test`: opens the menu at the bottom right and ends after a few seconds, for the cloud test's screenshot
pub fn run(test: bool) {
    if test {
        open_menu(null_mut(), 980, 720);
        std::thread::sleep(std::time::Duration::from_secs(6));
        return;
    }
    if !sys::single_instance(CLASS) {
        return;
    }
    unsafe {
        let class = w(CLASS);
        let mut wc: WNDCLASSW = std::mem::zeroed();
        wc.lpfnWndProc = Some(proc_);
        wc.hInstance = GetModuleHandleW(null());
        wc.lpszClassName = class.as_ptr();
        RegisterClassW(&wc);
        // a normal hidden window, not a message-only one: those don't get TaskbarCreated
        let hwnd = CreateWindowExW(0, class.as_ptr(), class.as_ptr(), 0, 0, 0, 0, 0, null_mut(), null_mut(), wc.hInstance, null());
        if hwnd.is_null() {
            return;
        }
        let mut msg: MSG = std::mem::zeroed();
        while GetMessageW(&mut msg, null_mut(), 0, 0) > 0 {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
}

/// Ends a running tray icon (for updates and the uninstall) and waits until it is gone.
pub fn exit() {
    let class = w(CLASS);
    for _ in 0..20 {
        let hwnd = unsafe { FindWindowW(class.as_ptr(), null()) };
        if hwnd.is_null() {
            return;
        }
        unsafe { PostMessageW(hwnd, WM_CLOSE, 0, 0) };
        std::thread::sleep(std::time::Duration::from_millis(250));
    }
}
