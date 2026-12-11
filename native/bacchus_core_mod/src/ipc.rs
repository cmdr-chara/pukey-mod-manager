use crate::state::{json_get_bool, json_get_f64, json_get_str, ModCommand, ModState};
use crate::winapi::{
    to_wide_null, CloseHandle, ConnectNamedPipe, CreateNamedPipeW, DisconnectNamedPipe,
    FlushFileBuffers, GetLastError, ReadFile, Sleep, WriteFile, ERROR_PIPE_CONNECTED,
    INVALID_HANDLE_VALUE, PIPE_ACCESS_DUPLEX, PIPE_READMODE_BYTE, PIPE_TYPE_BYTE,
    PIPE_UNLIMITED_INSTANCES, PIPE_WAIT,
};
use std::ffi::c_void;
use std::sync::{Arc, Mutex};

pub const PIPE_NAME: &str = r"\\.\pipe\BacchusModManagerIPC";

fn handle_request(line: &str, state: &Arc<Mutex<ModState>>) -> String {
    let cmd = json_get_str(line, "cmd").unwrap_or_default();
    let mut guard = match state.lock() {
        Ok(g) => g,
        Err(_) => return "{\"ok\":false,\"error\":\"lock\"}\n".to_string(),
    };

    match cmd.as_str() {
        "get_state" => return guard.to_state_json(),
        "scan_world" => {
            guard.commands.push_back(ModCommand::RequestWorldScan);
        }
        "set_freecam" => {
            if let Some(en) = json_get_bool(line, "enabled") {
                guard.commands.push_back(ModCommand::SetFreeCamEnabled(en));
            }
            guard.commands.push_back(ModCommand::UpdateFreeCamParams {
                move_speed: json_get_f64(line, "move_speed"),
                boost_mult: json_get_f64(line, "boost_mult"),
                mouse_sensitivity: json_get_f64(line, "mouse_sensitivity"),
                fov: json_get_f64(line, "fov").map(|v| v as f32),
                roll: json_get_f64(line, "roll"),
                lock_player_input: json_get_bool(line, "lock_player_input"),
                mouse_look_locked: json_get_bool(line, "mouse_look_locked"),
            });
        }
        "toggle_noclip" => {
            guard.commands.push_back(ModCommand::ToggleNoClip);
        }
        "reset_atmosphere" => {
            guard.commands.push_back(ModCommand::ResetAtmosphere);
        }
        "toggle_freecam" => {
            guard.commands.push_back(ModCommand::ToggleFreeCam);
        }
        "reset_freecam" => {
            guard.commands.push_back(ModCommand::ResetFreeCam);
        }
        "teleport" => {
            if let (Some(x), Some(y), Some(z)) = (
                json_get_f64(line, "x"),
                json_get_f64(line, "y"),
                json_get_f64(line, "z"),
            ) {
                guard.commands.push_back(ModCommand::Teleport {
                    x,
                    y,
                    z,
                    pitch: json_get_f64(line, "pitch"),
                    yaw: json_get_f64(line, "yaw"),
                    roll: json_get_f64(line, "roll"),
                    target: json_get_str(line, "target").unwrap_or_else(|| "both".to_string()),
                });
            }
        }
        "teleport_player_to_cam" => {
            guard.commands.push_back(ModCommand::TeleportPlayerToFreeCam);
        }
        "set_sublevel" => {
            if let Some(name) = json_get_str(line, "name") {
                let load = json_get_bool(line, "load").unwrap_or(true);
                let visible = json_get_bool(line, "visible").unwrap_or(load);
                guard.commands.push_back(ModCommand::SetSublevel {
                    name,
                    load,
                    visible,
                });
            }
        }
        "select_room" => {
            if let Some(preset) = json_get_str(line, "preset") {
                let target = json_get_str(line, "target").unwrap_or_else(|| "both".to_string());
                guard.commands.push_back(ModCommand::SelectRoomPreset { preset, target });
            }
        }
        "open_map" => {
            if let Some(map_name) = json_get_str(line, "map_name") {
                guard.commands.push_back(ModCommand::OpenMap { map_name });
            }
        }
        _ => return "{\"ok\":false,\"error\":\"unknown_cmd\"}\n".to_string(),
    }

    guard.to_state_json()
}

pub fn run_ipc_server(state: Arc<Mutex<ModState>>) {
    let pipe_wide = to_wide_null(PIPE_NAME);
    loop {
        let pipe = unsafe {
            CreateNamedPipeW(
                pipe_wide.as_ptr(),
                PIPE_ACCESS_DUPLEX,
                PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT,
                PIPE_UNLIMITED_INSTANCES,
                65536,
                16384,
                0,
                std::ptr::null_mut(),
            )
        };
        if pipe == INVALID_HANDLE_VALUE {
            unsafe { Sleep(500) };
            continue;
        }

        let connected = unsafe {
            ConnectNamedPipe(pipe, std::ptr::null_mut()) != 0
                || GetLastError() == ERROR_PIPE_CONNECTED
        };
        if connected {
            let mut buf = [0u8; 8192];
            let mut acc = String::new();
            loop {
                let mut read_bytes = 0u32;
                let ok = unsafe {
                    ReadFile(
                        pipe,
                        buf.as_mut_ptr() as *mut c_void,
                        buf.len() as u32,
                        &mut read_bytes,
                        std::ptr::null_mut(),
                    )
                };
                if ok == 0 || read_bytes == 0 {
                    break;
                }
                acc.push_str(&String::from_utf8_lossy(&buf[..read_bytes as usize]));
                while let Some(nl) = acc.find('\n') {
                    let line = acc[..nl].trim().to_string();
                    acc = acc[nl + 1..].to_string();
                    if line.is_empty() {
                        continue;
                    }
                    let resp = handle_request(&line, &state);
                    let mut written = 0u32;
                    unsafe {
                        WriteFile(
                            pipe,
                            resp.as_ptr() as *const c_void,
                            resp.len() as u32,
                            &mut written,
                            std::ptr::null_mut(),
                        );
                        FlushFileBuffers(pipe);
                    }
                }
            }
            unsafe { DisconnectNamedPipe(pipe) };
        }
        unsafe { CloseHandle(pipe) };
    }
}
