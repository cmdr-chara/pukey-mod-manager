#![allow(non_snake_case, non_upper_case_globals)]

use std::arch::global_asm;
use std::ffi::c_void;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::os::windows::ffi::OsStrExt;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};

type HMODULE = *mut c_void;
type HANDLE = *mut c_void;
type FARPROC = *const c_void;
type BOOL = i32;
type DWORD = u32;

const DLL_PROCESS_ATTACH: DWORD = 1;

#[link(name = "kernel32")]
extern "system" {
    fn DisableThreadLibraryCalls(hLibModule: HMODULE) -> BOOL;
    fn GetSystemDirectoryW(lpBuffer: *mut u16, uSize: u32) -> u32;
    fn LoadLibraryW(lpLibFileName: *const u16) -> HMODULE;
    fn GetProcAddress(hModule: HMODULE, lpProcName: *const u8) -> FARPROC;
    fn GetModuleFileNameW(hModule: HMODULE, lpFilename: *mut u16, nSize: DWORD) -> DWORD;
    fn CreateThread(
        lpThreadAttributes: *mut c_void,
        dwStackSize: usize,
        lpStartAddress: unsafe extern "system" fn(*mut c_void) -> DWORD,
        lpParameter: *mut c_void,
        dwCreationFlags: DWORD,
        lpThreadId: *mut DWORD,
    ) -> HANDLE;
    fn CloseHandle(hObject: HANDLE) -> BOOL;
    fn Sleep(dwMilliseconds: DWORD);
}

#[no_mangle] static mut ORIG_GetFileVersionInfoA: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_GetFileVersionInfoByHandle: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_GetFileVersionInfoExA: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_GetFileVersionInfoExW: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_GetFileVersionInfoSizeA: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_GetFileVersionInfoSizeExA: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_GetFileVersionInfoSizeExW: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_GetFileVersionInfoSizeW: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_GetFileVersionInfoW: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_VerFindFileA: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_VerFindFileW: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_VerInstallFileA: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_VerInstallFileW: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_VerLanguageNameA: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_VerLanguageNameW: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_VerQueryValueA: FARPROC = std::ptr::null();
#[no_mangle] static mut ORIG_VerQueryValueW: FARPROC = std::ptr::null();

global_asm!(
    ".globl proxy_GetFileVersionInfoA",
    "proxy_GetFileVersionInfoA:",
    "jmp qword ptr [rip + ORIG_GetFileVersionInfoA]",

    ".globl proxy_GetFileVersionInfoByHandle",
    "proxy_GetFileVersionInfoByHandle:",
    "jmp qword ptr [rip + ORIG_GetFileVersionInfoByHandle]",

    ".globl proxy_GetFileVersionInfoExA",
    "proxy_GetFileVersionInfoExA:",
    "jmp qword ptr [rip + ORIG_GetFileVersionInfoExA]",

    ".globl proxy_GetFileVersionInfoExW",
    "proxy_GetFileVersionInfoExW:",
    "jmp qword ptr [rip + ORIG_GetFileVersionInfoExW]",

    ".globl proxy_GetFileVersionInfoSizeA",
    "proxy_GetFileVersionInfoSizeA:",
    "jmp qword ptr [rip + ORIG_GetFileVersionInfoSizeA]",

    ".globl proxy_GetFileVersionInfoSizeExA",
    "proxy_GetFileVersionInfoSizeExA:",
    "jmp qword ptr [rip + ORIG_GetFileVersionInfoSizeExA]",

    ".globl proxy_GetFileVersionInfoSizeExW",
    "proxy_GetFileVersionInfoSizeExW:",
    "jmp qword ptr [rip + ORIG_GetFileVersionInfoSizeExW]",

    ".globl proxy_GetFileVersionInfoSizeW",
    "proxy_GetFileVersionInfoSizeW:",
    "jmp qword ptr [rip + ORIG_GetFileVersionInfoSizeW]",

    ".globl proxy_GetFileVersionInfoW",
    "proxy_GetFileVersionInfoW:",
    "jmp qword ptr [rip + ORIG_GetFileVersionInfoW]",

    ".globl proxy_VerFindFileA",
    "proxy_VerFindFileA:",
    "jmp qword ptr [rip + ORIG_VerFindFileA]",

    ".globl proxy_VerFindFileW",
    "proxy_VerFindFileW:",
    "jmp qword ptr [rip + ORIG_VerFindFileW]",

    ".globl proxy_VerInstallFileA",
    "proxy_VerInstallFileA:",
    "jmp qword ptr [rip + ORIG_VerInstallFileA]",

    ".globl proxy_VerInstallFileW",
    "proxy_VerInstallFileW:",
    "jmp qword ptr [rip + ORIG_VerInstallFileW]",

    ".globl proxy_VerLanguageNameA",
    "proxy_VerLanguageNameA:",
    "jmp qword ptr [rip + ORIG_VerLanguageNameA]",

    ".globl proxy_VerLanguageNameW",
    "proxy_VerLanguageNameW:",
    "jmp qword ptr [rip + ORIG_VerLanguageNameW]",

    ".globl proxy_VerQueryValueA",
    "proxy_VerQueryValueA:",
    "jmp qword ptr [rip + ORIG_VerQueryValueA]",

    ".globl proxy_VerQueryValueW",
    "proxy_VerQueryValueW:",
    "jmp qword ptr [rip + ORIG_VerQueryValueW]",
);

static INITIALIZED: AtomicBool = AtomicBool::new(false);
static mut SELF_MODULE: HMODULE = std::ptr::null_mut();

unsafe fn init_real_version() -> bool {
    let mut sys_buf = [0u16; 512];
    let len = GetSystemDirectoryW(sys_buf.as_mut_ptr(), sys_buf.len() as u32) as usize;
    if len == 0 || len + 16 >= sys_buf.len() {
        return false;
    }
    let suffix: Vec<u16> = "\\version.dll\0".encode_utf16().collect();
    sys_buf[len..len + suffix.len()].copy_from_slice(&suffix);

    let real = LoadLibraryW(sys_buf.as_ptr());
    if real.is_null() {
        return false;
    }

    ORIG_GetFileVersionInfoA = GetProcAddress(real, b"GetFileVersionInfoA\0".as_ptr());
    ORIG_GetFileVersionInfoByHandle = GetProcAddress(real, b"GetFileVersionInfoByHandle\0".as_ptr());
    ORIG_GetFileVersionInfoExA = GetProcAddress(real, b"GetFileVersionInfoExA\0".as_ptr());
    ORIG_GetFileVersionInfoExW = GetProcAddress(real, b"GetFileVersionInfoExW\0".as_ptr());
    ORIG_GetFileVersionInfoSizeA = GetProcAddress(real, b"GetFileVersionInfoSizeA\0".as_ptr());
    ORIG_GetFileVersionInfoSizeExA = GetProcAddress(real, b"GetFileVersionInfoSizeExA\0".as_ptr());
    ORIG_GetFileVersionInfoSizeExW = GetProcAddress(real, b"GetFileVersionInfoSizeExW\0".as_ptr());
    ORIG_GetFileVersionInfoSizeW = GetProcAddress(real, b"GetFileVersionInfoSizeW\0".as_ptr());
    ORIG_GetFileVersionInfoW = GetProcAddress(real, b"GetFileVersionInfoW\0".as_ptr());
    ORIG_VerFindFileA = GetProcAddress(real, b"VerFindFileA\0".as_ptr());
    ORIG_VerFindFileW = GetProcAddress(real, b"VerFindFileW\0".as_ptr());
    ORIG_VerInstallFileA = GetProcAddress(real, b"VerInstallFileA\0".as_ptr());
    ORIG_VerInstallFileW = GetProcAddress(real, b"VerInstallFileW\0".as_ptr());
    ORIG_VerLanguageNameA = GetProcAddress(real, b"VerLanguageNameA\0".as_ptr());
    ORIG_VerLanguageNameW = GetProcAddress(real, b"VerLanguageNameW\0".as_ptr());
    ORIG_VerQueryValueA = GetProcAddress(real, b"VerQueryValueA\0".as_ptr());
    ORIG_VerQueryValueW = GetProcAddress(real, b"VerQueryValueW\0".as_ptr());
    true
}

fn get_module_path(module: HMODULE) -> Option<PathBuf> {
    let mut buf = [0u16; 1024];
    let len = unsafe { GetModuleFileNameW(module, buf.as_mut_ptr(), buf.len() as DWORD) } as usize;
    if len == 0 {
        return None;
    }
    let s = String::from_utf16_lossy(&buf[..len]);
    Some(PathBuf::from(s))
}

fn append_log(log_path: &Path, msg: &str) {
    if let Some(parent) = log_path.parent() {
        let _ = fs::create_dir_all(parent);
    }
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(log_path) {
        let _ = writeln!(f, "{}", msg);
    }
}

fn parse_config(content: &str) -> (bool, Option<Vec<String>>) {
    let loader_enabled = if let Some(idx) = content.find("\"loader_enabled\"") {
        let rest = &content[idx..];
        let end = rest.find(',').or_else(|| rest.find('}')).unwrap_or(rest.len());
        !rest[..end].contains("false")
    } else {
        true
    };

    let enabled_mods = if let Some(idx) = content.find("\"enabled_dll_mods\"") {
        let rest = &content[idx..];
        if let (Some(open), Some(close)) = (rest.find('['), rest.find(']')) {
            if close > open {
                let inner = &rest[open + 1..close];
                let mut list = Vec::new();
                let mut in_str = false;
                let mut cur = String::new();
                let mut escaped = false;
                for ch in inner.chars() {
                    if escaped {
                        cur.push(ch);
                        escaped = false;
                    } else if ch == '\\' && in_str {
                        escaped = true;
                    } else if ch == '"' {
                        if in_str {
                            if !cur.is_empty() {
                                list.push(cur.clone());
                            }
                            cur.clear();
                            in_str = false;
                        } else {
                            in_str = true;
                        }
                    } else if in_str {
                        cur.push(ch);
                    }
                }
                Some(list)
            } else {
                None
            }
        } else {
            None
        }
    } else {
        None
    };

    (loader_enabled, enabled_mods)
}

fn to_wide_null(path: &Path) -> Vec<u16> {
    path.as_os_str().encode_wide().chain(std::iter::once(0)).collect()
}

unsafe extern "system" fn loader_thread(_param: *mut c_void) -> DWORD {
    Sleep(300);

    let exe_path = match get_module_path(std::ptr::null_mut()) {
        Some(p) => p,
        None => return 0,
    };
    let exe_name = exe_path
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();

    if !exe_name.contains("pukey_goddess_shot_trick") {
        return 0;
    }

    let dll_path = match get_module_path(SELF_MODULE) {
        Some(p) => p,
        None => return 0,
    };

    // PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\version.dll -> go up 4 components to game root
    let game_root = dll_path
        .parent()
        .and_then(|p| p.parent())
        .and_then(|p| p.parent())
        .and_then(|p| p.parent())
        .map(|p| p.to_path_buf())
        .unwrap_or_else(|| PathBuf::from("."));

    let log_path = game_root.join("ModManager").join("logs").join("loader.log");
    let _ = fs::write(&log_path, "");
    append_log(
        &log_path,
        &format!("[Loader] Avviato su {} | Root: {}", exe_name, game_root.display()),
    );

    let config_path = game_root.join("ModManager").join("config.json");
    let (loader_enabled, configured_mods) = match fs::read_to_string(&config_path) {
        Ok(text) => parse_config(&text),
        Err(_) => (true, None),
    };

    if !loader_enabled {
        append_log(&log_path, "[Loader] Disabilitato da config.json.");
        return 0;
    }

    // Free Cam & Rooms is part of the Mod Manager: always loaded first, from ModManagerin.
    const CORE_DLL: &str = "BacchusFreeCamRooms.dll";
    let core_path = game_root.join("ModManager").join("bin").join(CORE_DLL);
    let mut to_load: Vec<PathBuf> = Vec::new();
    if core_path.is_file() {
        to_load.push(core_path);
    } else {
        append_log(&log_path, &format!("[Loader] ATTENZIONE: {} non trovato in ModManager/bin", CORE_DLL));
    }

    // Then the mods the user added in Mods\dll.
    let mods_dll_dir = game_root.join("Mods").join("dll");
    let _ = fs::create_dir_all(&mods_dll_dir);
    let is_core = |p: &PathBuf| {
        p.file_name()
            .and_then(|n| n.to_str())
            .map(|n| n.eq_ignore_ascii_case(CORE_DLL))
            .unwrap_or(false)
    };
    let user_mods: Vec<PathBuf> = match configured_mods {
        Some(list) => list
            .into_iter()
            .map(|name| mods_dll_dir.join(name))
            .filter(|p| p.is_file() && !is_core(p))
            .collect(),
        None => {
            let mut found = Vec::new();
            if let Ok(entries) = fs::read_dir(&mods_dll_dir) {
                for entry in entries.flatten() {
                    let p = entry.path();
                    if p.extension().and_then(|e| e.to_str()).map(|e| e.eq_ignore_ascii_case("dll")).unwrap_or(false) && !is_core(&p) {
                        found.push(p);
                    }
                }
            }
            found.sort();
            found
        }
    };
    to_load.extend(user_mods);

    append_log(&log_path, &format!("[Loader] DLL da caricare (Free Cam & Stanze + mod aggiunte): {}", to_load.len()));

    for mod_path in to_load {
        let wide = to_wide_null(&mod_path);
        let h = LoadLibraryW(wide.as_ptr());
        if h.is_null() {
            append_log(&log_path, &format!("[Loader] ERRORE caricamento: {}", mod_path.display()));
        } else {
            append_log(&log_path, &format!("[Loader] Caricato OK: {} ({:?})", mod_path.display(), h));
        }
    }

    0
}

#[no_mangle]
pub unsafe extern "system" fn DllMain(
    hinst_dll: HMODULE,
    fdw_reason: DWORD,
    _lpv_reserved: *mut c_void,
) -> BOOL {
    if fdw_reason == DLL_PROCESS_ATTACH {
        if !INITIALIZED.swap(true, Ordering::SeqCst) {
            SELF_MODULE = hinst_dll;
            DisableThreadLibraryCalls(hinst_dll);
            if !init_real_version() {
                return 0;
            }
            let h = CreateThread(
                std::ptr::null_mut(),
                0,
                loader_thread,
                std::ptr::null_mut(),
                0,
                std::ptr::null_mut(),
            );
            if !h.is_null() {
                CloseHandle(h);
            }
        }
    }
    1
}
