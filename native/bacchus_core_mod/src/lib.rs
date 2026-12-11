#![allow(non_snake_case)]

mod ipc;
mod state;
mod ue5;
mod winapi;

use state::{ModCommand, ModState};
use std::ffi::c_void;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, OnceLock};
use ue5::{
    enumerate_sublevels, find_update_camera_addr, get_actor_location, get_character_movement,
    get_object_class_name, get_object_name, get_pawn_from_pc, get_pc_from_camera_manager,
    get_world_from_camera_manager, install_update_camera_hook, interact_with, open_level_by_name,
    read_pov, scan_world_landmarks, set_actor_collision, set_movement_mode, set_pc_ignore_input,
    set_sublevel_state, teleport_actor, write_pov, FRotator, FVector, LandmarkInfo, UpdateCameraFn,
    MOVE_FALLING, MOVE_FLYING, OFF_PCM_CAMERA_CACHE_POV, OFF_PCM_LAST_CAMERA_CACHE_POV,
    OFF_PCM_VIEW_TARGET_POV,
};
use winapi::{
    get_game_window_center, get_module_path, is_game_focused, is_key_down, CloseHandle,
    CreateThread, DisableThreadLibraryCalls, GetCursorPos, GetModuleHandleW, SetCursorPos, Sleep,
    BOOL, DLL_PROCESS_ATTACH, DWORD, HMODULE, POINT, VK_ADD, VK_CONTROL, VK_DOWN, VK_F5, VK_F6,
    VK_F7, VK_F8, VK_LEFT, VK_MENU, VK_OEM_MINUS, VK_OEM_PLUS, VK_RBUTTON, VK_RIGHT, VK_SHIFT,
    VK_SPACE, VK_SUBTRACT, VK_UP,
};

static INITIALIZED: AtomicBool = AtomicBool::new(false);
static MODULE_BASE: AtomicUsize = AtomicUsize::new(0);
static mut SELF_MODULE: HMODULE = std::ptr::null_mut();
static mut ORIG_UPDATE_CAMERA: Option<UpdateCameraFn> = None;

static GLOBAL_STATE: OnceLock<Arc<Mutex<ModState>>> = OnceLock::new();
static LOG_PATH: OnceLock<PathBuf> = OnceLock::new();

#[derive(Default)]
struct InputTracker {
    prev_f5: bool,
    prev_f6: bool,
    prev_f7: bool,
    prev_f8: bool,
    prev_r: bool,
    prev_t: bool,
    prev_c: bool,
    prev_rmb: bool,
    last_cursor: POINT,
}

static INPUT_TRACKER: OnceLock<Mutex<InputTracker>> = OnceLock::new();

fn log_line(msg: &str) {
    if let Some(p) = LOG_PATH.get() {
        if let Some(parent) = p.parent() {
            let _ = fs::create_dir_all(parent);
        }
        if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(p) {
            let _ = writeln!(f, "{}", msg);
        }
    }
}

/// Light and fog sublevels, by exact name (the *_Backup copies must never be touched).
const ATMOSPHERE_LEVELS: [&str; 7] = [
    "LV_Sandbox_MainGame_Light_MainGame",
    "LV_Sandbox_MainGame_Light_Search",
    "LV_Sandbox_MainGame_Light_Event000",
    "LV_Sandbox_MainGame_Fog_MainGame",
    "LV_Sandbox_MainGame_Fog_Seach_Win",
    "LV_Sandbox_MainGame_Fog_Seach_Lose",
    "LV_Sandbox_MainGame_Fog_Event000",
];

unsafe fn set_sublevels_exact(module_base: usize, world: *mut u8, st: &ModState, names: &[&str], load: bool, visible: bool) -> usize {
    let mut changed = 0usize;
    for sl in &st.sublevels {
        if names.iter().any(|n| sl.name.eq_ignore_ascii_case(n))
            && set_sublevel_state(module_base, world, sl.ptr as *mut u8, load, visible)
        {
            changed += 1;
        }
    }
    changed
}

/// Turns on exactly the given light/fog sublevels and turns off the other atmosphere ones.
unsafe fn set_atmosphere(module_base: usize, world: *mut u8, st: &mut ModState, on: &[&str]) {
    st.sublevels = enumerate_sublevels(module_base, world);
    let off: Vec<&str> = ATMOSPHERE_LEVELS.iter().copied().filter(|n| !on.iter().any(|o| o.eq_ignore_ascii_case(n))).collect();
    set_sublevels_exact(module_base, world, st, &off, false, false);
    set_sublevels_exact(module_base, world, st, on, true, true);
    st.sublevels = enumerate_sublevels(module_base, world);
}

/// Puts light and fog back as they were when the map was first scanned.
unsafe fn reset_atmosphere(module_base: usize, world: *mut u8, st: &mut ModState) {
    st.sublevels = enumerate_sublevels(module_base, world);
    let snapshot = st.atmo_snapshot.clone();
    for (name, loaded, visible) in snapshot {
        if let Some(sl) = st.sublevels.iter().find(|s| s.name.eq_ignore_ascii_case(&name)) {
            set_sublevel_state(module_base, world, sl.ptr as *mut u8, loaded, visible);
        }
    }
    st.sublevels = enumerate_sublevels(module_base, world);
}

fn snapshot_atmosphere(st: &mut ModState) {
    st.atmo_snapshot = st
        .sublevels
        .iter()
        .filter(|s| ATMOSPHERE_LEVELS.iter().any(|n| s.name.eq_ignore_ascii_case(n)))
        .map(|s| (s.name.clone(), s.is_loaded, s.should_be_visible || s.is_visible))
        .collect();
}

unsafe fn is_search_pawn(module_base: usize, pawn: Option<*mut u8>) -> bool {
    match pawn {
        Some(p) => get_object_class_name(module_base, p)
            .map(|c| c.to_ascii_lowercase().contains("search"))
            .unwrap_or(false),
        None => false,
    }
}

struct RoomSpot {
    player_loc: FVector,
    player_rot: FRotator,
    cam_loc: FVector,
    cam_rot: FRotator,
    point: String,
}

/// The game's warp points sit 22 units below where the pawn stands (spawn: warp z 74, pawn z 96).
const WARP_TO_PAWN_Z: f64 = 22.0;
const EYE_ABOVE_PAWN: f64 = 70.0;

fn spot_at(loc: FVector, yaw: f64, point: &str) -> RoomSpot {
    let r = yaw.to_radians();
    let (dx, dy) = (r.cos(), r.sin());
    RoomSpot {
        player_loc: loc,
        player_rot: FRotator { pitch: 0.0, yaw, roll: 0.0 },
        // camera a step behind the player, at eye height, looking the same way
        cam_loc: FVector { x: loc.x - dx * 90.0, y: loc.y - dy * 90.0, z: loc.z + EYE_ABOVE_PAWN },
        cam_rot: FRotator { pitch: -8.0, yaw, roll: 0.0 },
        point: point.to_string(),
    }
}

fn warp_spot(landmarks: &[LandmarkInfo], name_prefix: &str) -> Option<RoomSpot> {
    let lm = landmarks.iter().find(|l| l.category == "Warp Point" && l.name.starts_with(name_prefix))?;
    let loc = FVector { z: lm.loc.z + WARP_TO_PAWN_Z, ..lm.loc };
    Some(spot_at(loc, lm.rot.yaw, name_prefix))
}

/// Where each room puts you. Measured on the game's own warp points where it has them;
/// the fallbacks are the same spots for the current game build.
fn compute_room_spot(landmarks: &[LandmarkInfo], preset: &str) -> Option<RoomSpot> {
    let find = |n: &str| landmarks.iter().find(|l| l.point_id > 0 && l.name == n);
    Some(match preset {
        // the search-mode start: middle of the bar, facing the counter
        "bar" => warp_spot(landmarks, "BP_WarpPoint_C_1")
            .unwrap_or_else(|| spot_at(FVector { x: 0.0, y: 0.0, z: 96.0 }, -90.0, "BarCenter")),
        // just inside the front door
        "entrance" => warp_spot(landmarks, "BP_WarpPoint_C_4")
            .unwrap_or_else(|| spot_at(FVector { x: 540.0, y: 18.0, z: 26.0 }, -160.0, "Entrance")),
        // behind the counter, beside Fam, looking out over the bar
        "counter" => spot_at(FVector { x: -170.0, y: -315.0, z: 96.0 }, 70.0, "CounterShelf"),
        // the warp point inside the restroom (used once the restroom is open)
        "toilet" => warp_spot(landmarks, "Actor_")
            .unwrap_or_else(|| spot_at(FVector { x: -1411.0, y: -633.0, z: -478.0 }, -30.0, "ToiletWarp")),
        // a few steps in from Fam's door, facing the painting at the back
        "fam_room" => {
            let (door, back) = (find("FamRoomDoorInside"), find("FamRoomPainting"));
            match (door, back) {
                (Some(d), Some(b)) => {
                    let (vx, vy) = (b.loc.x - d.loc.x, b.loc.y - d.loc.y);
                    let len = (vx * vx + vy * vy).sqrt().max(1.0);
                    let loc = FVector { x: d.loc.x + vx / len * 160.0, y: d.loc.y + vy / len * 160.0, z: 96.0 };
                    spot_at(loc, vy.atan2(vx).to_degrees(), "FamRoomDoorInside")
                }
                _ => spot_at(FVector { x: -436.0, y: -362.0, z: 96.0 }, -169.0, "FamRoom"),
            }
        }
        _ => return None,
    })
}

unsafe fn apply_room_preset(
    module_base: usize,
    world: *mut u8,
    pawn: Option<*mut u8>,
    st: &mut ModState,
    preset: &str,
    target: &str,
) {
    match preset {
        "light_maingame" => {
            set_atmosphere(module_base, world, st, &["LV_Sandbox_MainGame_Light_MainGame", "LV_Sandbox_MainGame_Fog_MainGame"]);
            st.last_status_msg = "atmo.maingame".to_string();
            return;
        }
        "light_search_win" => {
            set_atmosphere(module_base, world, st, &["LV_Sandbox_MainGame_Light_Search", "LV_Sandbox_MainGame_Fog_Seach_Win"]);
            st.last_status_msg = "atmo.search_win".to_string();
            return;
        }
        "light_search_lose" => {
            set_atmosphere(module_base, world, st, &["LV_Sandbox_MainGame_Light_Search", "LV_Sandbox_MainGame_Fog_Seach_Lose"]);
            st.last_status_msg = "atmo.search_lose".to_string();
            return;
        }
        "light_event000" => {
            set_atmosphere(module_base, world, st, &["LV_Sandbox_MainGame_Light_Event000", "LV_Sandbox_MainGame_Fog_Event000"]);
            st.last_status_msg = "atmo.event000".to_string();
            return;
        }
        "atmo_reset" => {
            reset_atmosphere(module_base, world, st);
            st.last_status_msg = "atmo.reset".to_string();
            return;
        }
        _ => {}
    }

    // Rooms only move the player and/or the camera: no sublevel, light or fog changes.
    st.landmarks = scan_world_landmarks(module_base, world);
    let search_mode = is_search_pawn(module_base, pawn);

    // The restroom only exists once its door has been opened: let the game open it.
    if preset == "toilet" && st.player_loc.z > -300.0 {
        if !search_mode {
            st.last_status_msg = "room.search_only|toilet".to_string();
            return;
        }
        if let Some(door) = st.landmarks.iter().find(|l| l.name == "DoorToToilet") {
            st.freecam.enabled = false;
            interact_with(door.ptr as *mut u8);
            st.last_status_msg = "room.toilet_door".to_string();
            log_line("[Room] 'toilet' -> apro la porta del bagno (Interacted)");
            return;
        }
    }

    let Some(spot) = compute_room_spot(&st.landmarks, preset) else {
        st.last_status_msg = format!("room.nospot|{}", preset);
        log_line(&format!("[Room] '{}': nessun punto stanza trovato ({} landmark)", preset, st.landmarks.len()));
        return;
    };

    if target == "player" || target == "both" {
        if let Some(p) = pawn {
            let _ = teleport_actor(p, spot.player_loc, spot.player_rot);
        }
    }
    if target == "freecam" || target == "both" {
        if !st.freecam.initialized {
            st.freecam.fov = if st.game_cam_fov > 10.0 { st.game_cam_fov } else { 90.0 };
            st.freecam.initialized = true;
        }
        st.freecam.loc = spot.cam_loc;
        st.freecam.rot = spot.cam_rot;
        // Seated at the counter the game camera can't move: show the room through Free Cam.
        if target == "freecam" || !search_mode {
            st.freecam.enabled = true;
        }
    }
    st.last_status_msg = format!("room.{}", preset);
    log_line(&format!(
        "[Room] '{}' -> {} | giocatore ({:.0}, {:.0}, {:.0}) | camera ({:.0}, {:.0}, {:.0}) | search_mode={}",
        preset, spot.point, spot.player_loc.x, spot.player_loc.y, spot.player_loc.z,
        spot.cam_loc.x, spot.cam_loc.y, spot.cam_loc.z, search_mode
    ));
}

/// Player NoClip: no collision and flying movement, so walls and doors don't stop you.
unsafe fn set_noclip(module_base: usize, pawn: Option<*mut u8>, st: &mut ModState, enable: bool) {
    let Some(p) = pawn else {
        st.last_status_msg = "noclip.unavailable".to_string();
        return;
    };
    let Some(cmc) = get_character_movement(module_base, p) else {
        st.last_status_msg = "noclip.unavailable".to_string();
        return;
    };
    set_actor_collision(module_base, p, !enable);
    set_movement_mode(cmc, if enable { MOVE_FLYING } else { MOVE_FALLING });
    st.noclip = enable;
    st.noclip_pawn = p as usize;
    st.last_status_msg = if enable { "noclip.on" } else { "noclip.off" }.to_string();
    log_line(&format!("[NoClip] {}", if enable { "attivo" } else { "spento" }));
}

fn step_freecam(st: &mut ModState, tracker: &mut InputTracker, dt: f32) {
    let dt = (dt as f64).clamp(0.001, 0.1);
    let focused = is_game_focused();

    if !focused {
        tracker.prev_rmb = false;
        return;
    }

    // Mouse look: active while holding Right Mouse Button OR when mouse_look_locked (F6) is enabled
    let rmb = is_key_down(VK_RBUTTON);
    let look_active = rmb || st.freecam.mouse_look_locked;
    if look_active {
        let mut cur = POINT::default();
        unsafe { GetCursorPos(&mut cur) };
        if st.freecam.mouse_look_locked {
            if let Some(center) = get_game_window_center() {
                if tracker.prev_rmb {
                    let dx = (cur.x - center.x) as f64;
                    let dy = (cur.y - center.y) as f64;
                    st.freecam.rot.yaw += dx * st.freecam.mouse_sensitivity;
                    st.freecam.rot.pitch =
                        (st.freecam.rot.pitch - dy * st.freecam.mouse_sensitivity).clamp(-89.5, 89.5);
                }
                unsafe { SetCursorPos(center.x, center.y) };
                tracker.last_cursor = center;
                tracker.prev_rmb = true;
            }
        } else {
            if tracker.prev_rmb {
                let dx = (cur.x - tracker.last_cursor.x) as f64;
                let dy = (cur.y - tracker.last_cursor.y) as f64;
                st.freecam.rot.yaw += dx * st.freecam.mouse_sensitivity;
                st.freecam.rot.pitch =
                    (st.freecam.rot.pitch - dy * st.freecam.mouse_sensitivity).clamp(-89.5, 89.5);
            }
            tracker.last_cursor = cur;
            tracker.prev_rmb = true;
        }
    } else {
        tracker.prev_rmb = false;
    }

    // Keyboard look with Arrow keys (great when not using mouse)
    let arrow_rot_speed = 90.0 * dt;
    if is_key_down(VK_LEFT) {
        st.freecam.rot.yaw -= arrow_rot_speed;
    }
    if is_key_down(VK_RIGHT) {
        st.freecam.rot.yaw += arrow_rot_speed;
    }
    if is_key_down(VK_UP) {
        st.freecam.rot.pitch = (st.freecam.rot.pitch + arrow_rot_speed).clamp(-89.5, 89.5);
    }
    if is_key_down(VK_DOWN) {
        st.freecam.rot.pitch = (st.freecam.rot.pitch - arrow_rot_speed).clamp(-89.5, 89.5);
    }

    // Roll controls: Z / X, C resets roll
    let roll_speed = 65.0 * dt;
    if is_key_down('Z' as i32) {
        st.freecam.rot.roll -= roll_speed;
    }
    if is_key_down('X' as i32) {
        st.freecam.rot.roll += roll_speed;
    }
    let c_down = is_key_down('C' as i32);
    if c_down && !tracker.prev_c {
        st.freecam.rot.roll = 0.0;
    }
    tracker.prev_c = c_down;

    // FOV controls: + / -
    let fov_speed = 45.0 * dt as f32;
    if is_key_down(VK_ADD) || is_key_down(VK_OEM_PLUS) {
        st.freecam.fov = (st.freecam.fov - fov_speed).clamp(15.0, 140.0);
    }
    if is_key_down(VK_SUBTRACT) || is_key_down(VK_OEM_MINUS) {
        st.freecam.fov = (st.freecam.fov + fov_speed).clamp(15.0, 140.0);
    }

    // Movement: WASD + E/Space (Up) + Q/Ctrl (Down)
    let pitch_rad = st.freecam.rot.pitch.to_radians();
    let yaw_rad = st.freecam.rot.yaw.to_radians();
    let cp = pitch_rad.cos();
    let sp = pitch_rad.sin();
    let cy = yaw_rad.cos();
    let sy = yaw_rad.sin();

    let fwd = FVector {
        x: cp * cy,
        y: cp * sy,
        z: sp,
    };
    let right = FVector {
        x: -sy,
        y: cy,
        z: 0.0,
    };

    let mut speed = st.freecam.move_speed;
    if is_key_down(VK_SHIFT) {
        speed *= st.freecam.boost_mult;
    }
    if is_key_down(VK_MENU) {
        speed *= st.freecam.slow_mult;
    }
    let step = speed * dt;

    let mut dx = 0.0;
    let mut dy = 0.0;
    let mut dz = 0.0;

    if is_key_down('W' as i32) {
        dx += fwd.x;
        dy += fwd.y;
        dz += fwd.z;
    }
    if is_key_down('S' as i32) {
        dx -= fwd.x;
        dy -= fwd.y;
        dz -= fwd.z;
    }
    if is_key_down('D' as i32) {
        dx += right.x;
        dy += right.y;
    }
    if is_key_down('A' as i32) {
        dx -= right.x;
        dy -= right.y;
    }
    if is_key_down('E' as i32) || is_key_down(VK_SPACE) {
        dz += 1.0;
    }
    if is_key_down('Q' as i32) || is_key_down(VK_CONTROL) {
        dz -= 1.0;
    }

    let mag = (dx * dx + dy * dy + dz * dz).sqrt();
    if mag > 0.0001 {
        st.freecam.loc.x += (dx / mag) * step;
        st.freecam.loc.y += (dy / mag) * step;
        st.freecam.loc.z += (dz / mag) * step;
    }
}

unsafe extern "C" fn hooked_update_camera(pcm: *mut u8, delta_time: f32) {
    // 1. Run original UE5.8 UpdateCamera first
    if let Some(orig) = ORIG_UPDATE_CAMERA {
        orig(pcm, delta_time);
    }

    let state_arc = match GLOBAL_STATE.get() {
        Some(s) => s,
        None => return,
    };
    let tracker_mtx = INPUT_TRACKER.get_or_init(|| Mutex::new(InputTracker::default()));

    let mut st = match state_arc.try_lock() {
        Ok(g) => g,
        Err(_) => return,
    };
    let mut tracker = match tracker_mtx.try_lock() {
        Ok(g) => g,
        Err(_) => return,
    };

    let module_base = MODULE_BASE.load(Ordering::Relaxed);
    st.frame_count = st.frame_count.wrapping_add(1);

    // 2. Capture live game camera POV
    if let Some((loc, rot, fov)) = read_pov(pcm.add(OFF_PCM_CAMERA_CACHE_POV)) {
        st.game_cam_loc = loc;
        st.game_cam_rot = rot;
        st.game_cam_fov = fov;
    }

    // 3. Resolve live PC, Pawn, World
    let pc = get_pc_from_camera_manager(pcm);
    let pawn = pc.and_then(|p| get_pawn_from_pc(p));
    let world = get_world_from_camera_manager(pcm);

    if let Some(p) = pawn {
        st.has_player_pawn = true;
        if let Some((ploc, prot)) = get_actor_location(p) {
            st.player_loc = ploc;
            st.player_rot = prot;
        }
    } else {
        st.has_player_pawn = false;
    }

    if let Some(w) = world {
        if st.frame_count % 60 == 1 || st.needs_initial_scan {
            if let Some(wname) = get_object_name(module_base, w) {
                if wname != st.current_world_name {
                    st.current_world_name = wname;
                    st.needs_initial_scan = true;
                }
            }
        }
        if st.needs_initial_scan && st.frame_count > 10 {
            st.sublevels = enumerate_sublevels(module_base, w);
            st.landmarks = scan_world_landmarks(module_base, w);
            st.needs_initial_scan = false;
            snapshot_atmosphere(&mut st);
            log_line(&format!(
                "[World] Scansionato '{}' | Sublevels: {} | Landmarks: {}",
                st.current_world_name,
                st.sublevels.len(),
                st.landmarks.len()
            ));
            for lm in st.landmarks.iter() {
                log_line(&format!(
                    "  [Landmark] [{}] {} @ ({:.1}, {:.1}, {:.1}) yaw {:.0} front {:.0}",
                    lm.category, lm.name, lm.loc.x, lm.loc.y, lm.loc.z, lm.rot.yaw, lm.front_yaw
                ));
            }
        }

    }

    // 4. Poll in-game hotkeys (only when game window has focus)
    if is_game_focused() {
        let f5 = is_key_down(VK_F5);
        if f5 && !tracker.prev_f5 {
            st.commands.push_back(ModCommand::ToggleFreeCam);
        }
        tracker.prev_f5 = f5;

        let f6 = is_key_down(VK_F6);
        if f6 && !tracker.prev_f6 && st.freecam.enabled {
            st.freecam.mouse_look_locked = !st.freecam.mouse_look_locked;
            tracker.prev_rmb = false;
            st.last_status_msg = if st.freecam.mouse_look_locked {
                "mouselook.on".to_string()
            } else {
                "mouselook.off".to_string()
            };
        }
        tracker.prev_f6 = f6;

        let f7 = is_key_down(VK_F7);
        if f7 && !tracker.prev_f7 {
            let cycle = ["bar", "toilet", "fam_room", "entrance"];
            let preset = cycle[st.room_cycle_idx % cycle.len()].to_string();
            st.room_cycle_idx = (st.room_cycle_idx + 1) % cycle.len();
            st.commands.push_back(ModCommand::SelectRoomPreset {
                preset,
                target: "both".to_string(),
            });
        }
        tracker.prev_f7 = f7;

        let f8 = is_key_down(VK_F8);
        if f8 && !tracker.prev_f8 {
            st.commands.push_back(ModCommand::ToggleNoClip);
        }
        tracker.prev_f8 = f8;

        if st.freecam.enabled {
            let r_down = is_key_down('R' as i32);
            if r_down && !tracker.prev_r {
                st.commands.push_back(ModCommand::ResetFreeCam);
            }
            tracker.prev_r = r_down;

            let t_down = is_key_down('T' as i32);
            if t_down && !tracker.prev_t {
                st.commands.push_back(ModCommand::TeleportPlayerToFreeCam);
            }
            tracker.prev_t = t_down;
        }
    }

    // 5. Execute queued commands safely on the Game Thread
    while let Some(cmd) = st.commands.pop_front() {
        match cmd {
            ModCommand::ToggleFreeCam => {
                let next = !st.freecam.enabled;
                st.freecam.enabled = next;
                if next {
                    st.freecam.loc = st.game_cam_loc;
                    st.freecam.rot = st.game_cam_rot;
                    st.freecam.fov = if st.game_cam_fov > 10.0 { st.game_cam_fov } else { 90.0 };
                    st.freecam.initialized = true;
                    tracker.prev_rmb = false;
                    st.last_status_msg = "freecam.on".to_string();
                } else {
                    st.freecam.mouse_look_locked = false;
                    st.last_status_msg = "freecam.off".to_string();
                }
            }
            ModCommand::SetFreeCamEnabled(en) => {
                if en && !st.freecam.enabled {
                    st.freecam.loc = st.game_cam_loc;
                    st.freecam.rot = st.game_cam_rot;
                    st.freecam.fov = if st.game_cam_fov > 10.0 { st.game_cam_fov } else { 90.0 };
                    st.freecam.initialized = true;
                    tracker.prev_rmb = false;
                }
                if !en {
                    st.freecam.mouse_look_locked = false;
                }
                st.freecam.enabled = en;
                st.last_status_msg = if en {
                    "freecam.on".to_string()
                } else {
                    "freecam.off".to_string()
                };
            }
            ModCommand::ResetFreeCam => {
                st.freecam.loc = st.game_cam_loc;
                st.freecam.rot = st.game_cam_rot;
                st.freecam.fov = if st.game_cam_fov > 10.0 { st.game_cam_fov } else { 90.0 };
                st.freecam.initialized = true;
                st.last_status_msg = "freecam.reset".to_string();
            }
            ModCommand::UpdateFreeCamParams {
                move_speed,
                boost_mult,
                mouse_sensitivity,
                fov,
                roll,
                lock_player_input,
                mouse_look_locked,
            } => {
                if let Some(v) = move_speed {
                    st.freecam.move_speed = v.clamp(10.0, 5000.0);
                }
                if let Some(v) = boost_mult {
                    st.freecam.boost_mult = v.clamp(1.0, 15.0);
                }
                if let Some(v) = mouse_sensitivity {
                    st.freecam.mouse_sensitivity = v.clamp(0.02, 2.0);
                }
                if let Some(v) = fov {
                    st.freecam.fov = v.clamp(15.0, 140.0);
                }
                if let Some(v) = roll {
                    st.freecam.rot.roll = v.clamp(-180.0, 180.0);
                }
                if let Some(v) = lock_player_input {
                    st.freecam.lock_player_input = v;
                }
                if let Some(v) = mouse_look_locked {
                    st.freecam.mouse_look_locked = v;
                    tracker.prev_rmb = false;
                }
            }
            ModCommand::Teleport {
                x,
                y,
                z,
                pitch,
                yaw,
                roll,
                target,
            } => {
                let loc = FVector { x, y, z };
                let rot = FRotator {
                    pitch: pitch.unwrap_or(st.freecam.rot.pitch),
                    yaw: yaw.unwrap_or(st.freecam.rot.yaw),
                    roll: roll.unwrap_or(0.0),
                };
                let search_mode = is_search_pawn(module_base, pawn);
                if target == "player" || target == "both" {
                    if let Some(p) = pawn {
                        let _ = teleport_actor(p, loc, rot);
                    }
                }
                if target == "freecam" || target == "both" {
                    st.freecam.loc = loc;
                    st.freecam.rot = rot;
                    if !st.freecam.initialized {
                        st.freecam.fov = if st.game_cam_fov > 10.0 { st.game_cam_fov } else { 90.0 };
                        st.freecam.initialized = true;
                    }
                    if target == "freecam" || !search_mode {
                        st.freecam.enabled = true;
                    }
                }
                st.last_status_msg = format!("teleport|{:.0}|{:.0}|{:.0}", x, y, z);
            }
            ModCommand::TeleportPlayerToFreeCam => {
                if let Some(p) = pawn {
                    let ok = teleport_actor(p, st.freecam.loc, st.freecam.rot);
                    st.last_status_msg = if ok {
                        "player.teleported".to_string()
                    } else {
                        "player.teleport_failed".to_string()
                    };
                } else {
                    st.last_status_msg = "player.none".to_string();
                }
            }
            ModCommand::SetSublevel {
                name,
                load,
                visible,
            } => {
                if let Some(w) = world {
                    st.sublevels = enumerate_sublevels(module_base, w);
                    let n = set_sublevels_exact(module_base, w, &st, &[name.as_str()], load, visible);
                    st.sublevels = enumerate_sublevels(module_base, w);
                    st.last_status_msg = format!("sublevel|{}|{}|{}|{}", name, load, visible, n);
                }
            }
            ModCommand::SelectRoomPreset { preset, target } => {
                if preset == "toggle_collision" {
                    let enable = !st.noclip;
                    set_noclip(module_base, pawn, &mut st, enable);
                } else if let Some(w) = world {
                    apply_room_preset(module_base, w, pawn, &mut st, &preset, &target);
                }
            }
            ModCommand::ToggleNoClip => {
                let enable = !st.noclip;
                set_noclip(module_base, pawn, &mut st, enable);
            }
            ModCommand::ResetAtmosphere => {
                if let Some(w) = world {
                    reset_atmosphere(module_base, w, &mut st);
                    st.last_status_msg = "atmo.reset".to_string();
                }
            }
            ModCommand::OpenMap { map_name } => {
                if let Some(w) = world {
                    if open_level_by_name(module_base, w, &map_name) {
                        st.last_status_msg = format!("map.loading|{}", map_name);
                        st.needs_initial_scan = true;
                    } else {
                        st.last_status_msg = format!("map.notfound|{}", map_name);
                    }
                }
            }
            ModCommand::RequestWorldScan => {
                if let Some(w) = world {
                    st.sublevels = enumerate_sublevels(module_base, w);
                    st.landmarks = scan_world_landmarks(module_base, w);
                    st.last_status_msg = format!("scan.done|{}|{}", st.sublevels.len(), st.landmarks.len());
                }
            }
        }
    }

    // 5b. NoClip follows the pawn it was turned on for; E/Space and Q/Ctrl fly up and down.
    if st.noclip {
        match pawn {
            Some(p) if p as usize == st.noclip_pawn => {
                if !st.freecam.enabled && is_game_focused() {
                    let up = is_key_down('E' as i32) || is_key_down(VK_SPACE);
                    let down = is_key_down('Q' as i32) || is_key_down(VK_CONTROL);
                    if up != down {
                        let step = 420.0 * (delta_time as f64).clamp(0.001, 0.1) * if up { 1.0 } else { -1.0 };
                        let loc = FVector { z: st.player_loc.z + step, ..st.player_loc };
                        let _ = teleport_actor(p, loc, st.player_rot);
                    }
                }
            }
            _ => {
                st.noclip = false;
                st.last_status_msg = "noclip.off".to_string();
            }
        }
    }

    // 6. Manage PlayerController input lock state
    let want_lock = st.freecam.enabled && st.freecam.lock_player_input;
    if want_lock != st.input_currently_locked {
        if let Some(p) = pc {
            set_pc_ignore_input(p, want_lock, want_lock);
            st.input_currently_locked = want_lock;
        }
    }

    // 7. Apply Free Cam override to CameraCachePrivate.POV, LastFrameCameraCachePrivate.POV, ViewTarget.POV
    if st.freecam.enabled {
        step_freecam(&mut st, &mut tracker, delta_time);
        let loc = st.freecam.loc;
        let rot = st.freecam.rot;
        let fov = st.freecam.fov;
        write_pov(pcm.add(OFF_PCM_CAMERA_CACHE_POV), loc, rot, fov);
        write_pov(pcm.add(OFF_PCM_LAST_CAMERA_CACHE_POV), loc, rot, fov);
        write_pov(pcm.add(OFF_PCM_VIEW_TARGET_POV), loc, rot, fov);
    }
}

unsafe extern "system" fn init_thread(_param: *mut c_void) -> DWORD {
    // Wait briefly for game exe initialization
    Sleep(800);

    let self_path = get_module_path(SELF_MODULE).unwrap_or_else(|| PathBuf::from("."));
    // Mods\dll\BacchusFreeCamRooms.dll -> up 3 components = game root
    let game_root = self_path
        .parent()
        .and_then(|p| p.parent())
        .and_then(|p| p.parent())
        .map(|p| p.to_path_buf())
        .unwrap_or_else(|| PathBuf::from("."));

    let log_file = game_root.join("ModManager").join("logs").join("bacchus_mod.log");
    let _ = fs::write(&log_file, "");
    let _ = LOG_PATH.set(log_file);

    let base = GetModuleHandleW(std::ptr::null()) as usize;
    MODULE_BASE.store(base, Ordering::SeqCst);
    log_line(&format!(
        "[BacchusCoreMod] Inizializzato | ImageBase=0x{:016X}",
        base
    ));

    let state = Arc::new(Mutex::new(ModState::default()));
    let _ = GLOBAL_STATE.set(state.clone());

    // Start Named Pipe IPC server in a dedicated background thread
    let ipc_state = state.clone();
    std::thread::spawn(move || {
        log_line("[IPC] Server Named Pipe avviato su \\\\.\\pipe\\BacchusModManagerIPC");
        ipc::run_ipc_server(ipc_state);
    });

    // Locate and hook APlayerCameraManager::UpdateCamera
    match find_update_camera_addr(base) {
        Some(target) => {
            log_line(&format!(
                "[Hook] Trovato APlayerCameraManager::UpdateCamera @ 0x{:016X} (RVA 0x{:08X})",
                target as usize,
                target as usize - base
            ));
            match install_update_camera_hook(target, hooked_update_camera) {
                Some(tramp) => {
                    ORIG_UPDATE_CAMERA = Some(tramp);
                    log_line("[Hook] Hook UpdateCamera installato con successo! Free Cam (F5) e Selezione Stanza (F7/F8) pronti.");
                }
                None => {
                    log_line("[Hook] ERRORE: install_update_camera_hook fallito.");
                }
            }
        }
        None => {
            log_line("[Hook] ERRORE: firma APlayerCameraManager::UpdateCamera non trovata.");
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
            let h = CreateThread(
                std::ptr::null_mut(),
                0,
                init_thread,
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
