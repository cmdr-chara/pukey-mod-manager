//! ExampleMod: the smallest useful DLL mod for the PUKEY GODDESS SHOT TRICK Mod Manager.
//!
//! The loader (version.dll) loads every enabled DLL in `Mods\dll` when the game starts.
//! This mod:
//! - writes `ModManager\logs\example_mod.log`;
//! - plays a sound when F10 is pressed in game (on/off and repeat count are settings);
//! - adds its own page to the Mod Manager sidebar. The page is described by
//!   `ExampleMod.manager.json` next to the DLL; the Mod Manager draws it and talks to
//!   this mod through the named pipe `\\.\pipe\PukeyMod_ExampleMod`, one JSON object per line:
//!     {"cmd":"get_state"}                      -> {"ok":true,"values":{...}}
//!     {"cmd":"set","id":"<control>","value":v} -> {"ok":true,"values":{...}}
//!     {"cmd":"press","id":"<button>"}          -> {"ok":true,"values":{...}}
//! Use it as a template.

#![allow(non_snake_case)]

use std::ffi::c_void;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

type HMODULE = *mut c_void;
type HWND = *mut c_void;
type HANDLE = *mut c_void;

const DLL_PROCESS_ATTACH: u32 = 1;
const VK_F10: i32 = 0x79;
const MB_OK: u32 = 0x0000_0000;
const PIPE_ACCESS_DUPLEX: u32 = 0x3;
const PIPE_WAIT: u32 = 0;
const ERROR_PIPE_CONNECTED: u32 = 535;
const INVALID_HANDLE_VALUE: HANDLE = -1isize as HANDLE;
const PIPE_NAME: &str = r"\\.\pipe\PukeyMod_ExampleMod";

#[link(name = "kernel32")]
extern "system" {
    fn DisableThreadLibraryCalls(module: HMODULE) -> i32;
    fn GetModuleFileNameW(module: HMODULE, buf: *mut u16, size: u32) -> u32;
    fn GetCurrentProcessId() -> u32;
    fn Sleep(ms: u32);
    fn CreateNamedPipeW(name: *const u16, open: u32, mode: u32, max: u32, out_sz: u32, in_sz: u32, timeout: u32, sa: *mut c_void) -> HANDLE;
    fn ConnectNamedPipe(pipe: HANDLE, ov: *mut c_void) -> i32;
    fn DisconnectNamedPipe(pipe: HANDLE) -> i32;
    fn ReadFile(h: HANDLE, buf: *mut c_void, len: u32, read: *mut u32, ov: *mut c_void) -> i32;
    fn WriteFile(h: HANDLE, buf: *const c_void, len: u32, written: *mut u32, ov: *mut c_void) -> i32;
    fn FlushFileBuffers(h: HANDLE) -> i32;
    fn CloseHandle(h: HANDLE) -> i32;
    fn GetLastError() -> u32;
}

#[link(name = "user32")]
extern "system" {
    fn GetAsyncKeyState(vkey: i32) -> i16;
    fn GetForegroundWindow() -> HWND;
    fn GetWindowThreadProcessId(hwnd: HWND, pid: *mut u32) -> u32;
    fn MessageBeep(kind: u32) -> i32;
}

static STARTED: AtomicBool = AtomicBool::new(false);
static mut SELF_MODULE: usize = 0;

// Settings and counters shared between the key thread and the pipe thread.
static BEEP_ENABLED: AtomicBool = AtomicBool::new(true);
static BEEP_REPEAT: AtomicU32 = AtomicU32::new(1);
static PRESSES: AtomicU32 = AtomicU32::new(0);

fn module_path(module: HMODULE) -> Option<PathBuf> {
    let mut buf = [0u16; 1024];
    let len = unsafe { GetModuleFileNameW(module, buf.as_mut_ptr(), buf.len() as u32) } as usize;
    (len > 0).then(|| PathBuf::from(String::from_utf16_lossy(&buf[..len])))
}

fn log_path() -> Option<PathBuf> {
    // <game>\Mods\dll\ExampleMod.dll -> <game>\ModManager\logs\example_mod.log
    let dll = module_path(unsafe { SELF_MODULE } as HMODULE)?;
    let root = dll.parent()?.parent()?.parent()?;
    Some(root.join("ModManager").join("logs").join("example_mod.log"))
}

fn log(line: &str) {
    let Some(path) = log_path() else { return };
    if let Some(dir) = path.parent() {
        let _ = fs::create_dir_all(dir);
    }
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(&path) {
        let secs = SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
        let _ = writeln!(f, "[{secs}] {line}");
    }
}

fn game_has_focus() -> bool {
    unsafe {
        let hwnd = GetForegroundWindow();
        if hwnd.is_null() {
            return false;
        }
        let mut pid = 0u32;
        GetWindowThreadProcessId(hwnd, &mut pid);
        pid == GetCurrentProcessId()
    }
}

fn beep() {
    for i in 0..BEEP_REPEAT.load(Ordering::Relaxed) {
        if i > 0 {
            unsafe { Sleep(180) };
        }
        unsafe { MessageBeep(MB_OK) };
    }
}

fn key_loop() {
    let exe = module_path(std::ptr::null_mut())
        .and_then(|p| p.file_name().map(|n| n.to_string_lossy().into_owned()))
        .unwrap_or_default();
    log(&format!("ExampleMod caricata in {exe} (PID {})", unsafe { GetCurrentProcessId() }));

    let mut was_down = false;
    loop {
        let down = unsafe { GetAsyncKeyState(VK_F10) } as u16 & 0x8000 != 0;
        if down && !was_down && game_has_focus() {
            let n = PRESSES.fetch_add(1, Ordering::Relaxed) + 1;
            if BEEP_ENABLED.load(Ordering::Relaxed) {
                beep();
            }
            log(&format!("F10 premuto ({n})"));
        }
        was_down = down;
        unsafe { Sleep(30) };
    }
}

// --- tiny JSON helpers: enough for {"cmd":..,"id":..,"value":..} -------------------------

fn json_str(line: &str, key: &str) -> Option<String> {
    let rest = &line[line.find(&format!("\"{key}\""))? + key.len() + 2..];
    let rest = rest[rest.find(':')? + 1..].trim_start().strip_prefix('"')?;
    Some(rest[..rest.find('"')?].to_string())
}

fn json_raw(line: &str, key: &str) -> Option<String> {
    let rest = &line[line.find(&format!("\"{key}\""))? + key.len() + 2..];
    let rest = rest[rest.find(':')? + 1..].trim_start();
    let end = rest.find([',', '}']).unwrap_or(rest.len());
    Some(rest[..end].trim().to_string())
}

fn state_json() -> String {
    format!(
        "{{\"ok\":true,\"values\":{{\"beep_enabled\":{},\"beep_repeat\":{},\"presses\":{}}}}}\n",
        BEEP_ENABLED.load(Ordering::Relaxed),
        BEEP_REPEAT.load(Ordering::Relaxed),
        PRESSES.load(Ordering::Relaxed)
    )
}

fn handle(line: &str) -> String {
    match json_str(line, "cmd").as_deref() {
        Some("get_state") => {}
        Some("set") => match (json_str(line, "id").as_deref(), json_raw(line, "value")) {
            (Some("beep_enabled"), Some(v)) => BEEP_ENABLED.store(v == "true", Ordering::Relaxed),
            (Some("beep_repeat"), Some(v)) => {
                let n = v.parse::<f64>().unwrap_or(1.0).round().clamp(1.0, 5.0) as u32;
                BEEP_REPEAT.store(n, Ordering::Relaxed);
            }
            _ => return "{\"ok\":false,\"error\":\"unknown_control\"}\n".into(),
        },
        Some("press") => match json_str(line, "id").as_deref() {
            Some("test_beep") => beep(),
            Some("reset_counter") => PRESSES.store(0, Ordering::Relaxed),
            _ => return "{\"ok\":false,\"error\":\"unknown_control\"}\n".into(),
        },
        _ => return "{\"ok\":false,\"error\":\"unknown_cmd\"}\n".into(),
    }
    state_json()
}

fn pipe_loop() {
    let name: Vec<u16> = PIPE_NAME.encode_utf16().chain(Some(0)).collect();
    loop {
        let pipe = unsafe { CreateNamedPipeW(name.as_ptr(), PIPE_ACCESS_DUPLEX, PIPE_WAIT, 4, 4096, 4096, 0, std::ptr::null_mut()) };
        if pipe == INVALID_HANDLE_VALUE {
            unsafe { Sleep(500) };
            continue;
        }
        let connected = unsafe { ConnectNamedPipe(pipe, std::ptr::null_mut()) != 0 || GetLastError() == ERROR_PIPE_CONNECTED };
        if connected {
            let mut buf = [0u8; 2048];
            let mut pending = String::new();
            loop {
                let mut read = 0u32;
                let ok = unsafe { ReadFile(pipe, buf.as_mut_ptr() as *mut c_void, buf.len() as u32, &mut read, std::ptr::null_mut()) };
                if ok == 0 || read == 0 {
                    break;
                }
                pending.push_str(&String::from_utf8_lossy(&buf[..read as usize]));
                while let Some(nl) = pending.find('\n') {
                    let line: String = pending.drain(..=nl).collect();
                    let reply = handle(line.trim());
                    let mut written = 0u32;
                    unsafe {
                        WriteFile(pipe, reply.as_ptr() as *const c_void, reply.len() as u32, &mut written, std::ptr::null_mut());
                        FlushFileBuffers(pipe);
                    }
                }
            }
            unsafe { DisconnectNamedPipe(pipe) };
        }
        unsafe { CloseHandle(pipe) };
    }
}

#[no_mangle]
pub unsafe extern "system" fn DllMain(module: HMODULE, reason: u32, _reserved: *mut c_void) -> i32 {
    if reason == DLL_PROCESS_ATTACH && !STARTED.swap(true, Ordering::SeqCst) {
        SELF_MODULE = module as usize;
        DisableThreadLibraryCalls(module);
        std::thread::spawn(key_loop);
        std::thread::spawn(pipe_loop);
    }
    1
}
