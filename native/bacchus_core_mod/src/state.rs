use crate::ue5::{FRotator, FVector, LandmarkInfo, SublevelInfo};
use std::collections::VecDeque;

#[derive(Clone, Debug)]
pub struct FreeCamConfig {
    pub enabled: bool,
    pub initialized: bool,
    pub loc: FVector,
    pub rot: FRotator,
    pub fov: f32,
    pub move_speed: f64,
    pub boost_mult: f64,
    pub slow_mult: f64,
    pub mouse_sensitivity: f64,
    pub lock_player_input: bool,
    pub mouse_look_locked: bool,
}

impl Default for FreeCamConfig {
    fn default() -> Self {
        Self {
            enabled: false,
            initialized: false,
            loc: FVector::default(),
            rot: FRotator::default(),
            fov: 90.0,
            move_speed: 320.0,
            boost_mult: 3.0,
            slow_mult: 0.25,
            mouse_sensitivity: 0.18,
            lock_player_input: true,
            mouse_look_locked: false,
        }
    }
}

#[derive(Clone, Debug)]
pub enum ModCommand {
    SetFreeCamEnabled(bool),
    ToggleFreeCam,
    ResetFreeCam,
    UpdateFreeCamParams {
        move_speed: Option<f64>,
        boost_mult: Option<f64>,
        mouse_sensitivity: Option<f64>,
        fov: Option<f32>,
        roll: Option<f64>,
        lock_player_input: Option<bool>,
        mouse_look_locked: Option<bool>,
    },
    Teleport {
        x: f64,
        y: f64,
        z: f64,
        pitch: Option<f64>,
        yaw: Option<f64>,
        roll: Option<f64>,
        target: String, // "both" | "player" | "freecam"
    },
    TeleportPlayerToFreeCam,
    SetSublevel {
        name: String,
        load: bool,
        visible: bool,
    },
    SelectRoomPreset {
        preset: String,
        target: String, // "both" | "player" | "freecam"
    },
    OpenMap {
        map_name: String,
    },
    RequestWorldScan,
    ToggleNoClip,
    ResetAtmosphere,
}

pub struct ModState {
    pub freecam: FreeCamConfig,
    pub game_cam_loc: FVector,
    pub game_cam_rot: FRotator,
    pub game_cam_fov: f32,
    pub player_loc: FVector,
    pub player_rot: FRotator,
    pub has_player_pawn: bool,
    pub current_world_name: String,
    pub last_status_msg: String,
    pub sublevels: Vec<SublevelInfo>,
    pub landmarks: Vec<LandmarkInfo>,
    pub commands: VecDeque<ModCommand>,
    pub input_currently_locked: bool,
    pub frame_count: u64,
    pub room_cycle_idx: usize,
    pub needs_initial_scan: bool,
    pub noclip: bool,
    pub noclip_pawn: usize,
    /// Light/fog sublevels as found on the first scan: (name, loaded, visible).
    pub atmo_snapshot: Vec<(String, bool, bool)>,
}

impl Default for ModState {
    fn default() -> Self {
        Self {
            freecam: FreeCamConfig::default(),
            game_cam_loc: FVector::default(),
            game_cam_rot: FRotator::default(),
            game_cam_fov: 90.0,
            player_loc: FVector::default(),
            player_rot: FRotator::default(),
            has_player_pawn: false,
            current_world_name: String::new(),
            last_status_msg: "ready".to_string(),
            sublevels: Vec::new(),
            landmarks: Vec::new(),
            commands: VecDeque::new(),
            input_currently_locked: false,
            frame_count: 0,
            room_cycle_idx: 0,
            needs_initial_scan: true,
            noclip: false,
            noclip_pawn: 0,
            atmo_snapshot: Vec::new(),
        }
    }
}

pub fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 4);
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {}
            c => out.push(c),
        }
    }
    out
}

fn fmt_f64(v: f64) -> String {
    if v.is_finite() {
        format!("{:.3}", v)
    } else {
        "0.0".to_string()
    }
}

impl ModState {
    pub fn to_state_json(&self) -> String {
        let mut s = String::with_capacity(4096);
        s.push_str("{\"ok\":true,\"connected\":true");
        s.push_str(&format!(",\"frame\":{}", self.frame_count));
        s.push_str(&format!(
            ",\"world\":\"{}\"",
            json_escape(&self.current_world_name)
        ));
        s.push_str(&format!(
            ",\"status\":\"{}\"",
            json_escape(&self.last_status_msg)
        ));
        s.push_str(&format!(
            ",\"has_player_pawn\":{}",
            if self.has_player_pawn { "true" } else { "false" }
        ));
        s.push_str(&format!(",\"noclip\":{}", if self.noclip { "true" } else { "false" }));
        s.push_str(&format!(
            ",\"player\":{{\"x\":{},\"y\":{},\"z\":{},\"pitch\":{},\"yaw\":{},\"roll\":{}}}",
            fmt_f64(self.player_loc.x),
            fmt_f64(self.player_loc.y),
            fmt_f64(self.player_loc.z),
            fmt_f64(self.player_rot.pitch),
            fmt_f64(self.player_rot.yaw),
            fmt_f64(self.player_rot.roll),
        ));
        s.push_str(&format!(
            ",\"game_cam\":{{\"x\":{},\"y\":{},\"z\":{},\"pitch\":{},\"yaw\":{},\"roll\":{},\"fov\":{:.2}}}",
            fmt_f64(self.game_cam_loc.x),
            fmt_f64(self.game_cam_loc.y),
            fmt_f64(self.game_cam_loc.z),
            fmt_f64(self.game_cam_rot.pitch),
            fmt_f64(self.game_cam_rot.yaw),
            fmt_f64(self.game_cam_rot.roll),
            if self.game_cam_fov.is_finite() { self.game_cam_fov } else { 90.0 },
        ));
        s.push_str(&format!(
            ",\"freecam\":{{\"enabled\":{},\"x\":{},\"y\":{},\"z\":{},\"pitch\":{},\"yaw\":{},\"roll\":{},\"fov\":{:.2},\"move_speed\":{:.2},\"boost_mult\":{:.2},\"mouse_sensitivity\":{:.3},\"lock_player_input\":{},\"mouse_look_locked\":{}}}",
            if self.freecam.enabled { "true" } else { "false" },
            fmt_f64(self.freecam.loc.x),
            fmt_f64(self.freecam.loc.y),
            fmt_f64(self.freecam.loc.z),
            fmt_f64(self.freecam.rot.pitch),
            fmt_f64(self.freecam.rot.yaw),
            fmt_f64(self.freecam.rot.roll),
            self.freecam.fov,
            self.freecam.move_speed,
            self.freecam.boost_mult,
            self.freecam.mouse_sensitivity,
            if self.freecam.lock_player_input { "true" } else { "false" },
            if self.freecam.mouse_look_locked { "true" } else { "false" },
        ));

        s.push_str(",\"sublevels\":[");
        for (i, sl) in self.sublevels.iter().enumerate() {
            if i > 0 {
                s.push(',');
            }
            s.push_str(&format!(
                "{{\"name\":\"{}\",\"loaded\":{},\"visible\":{},\"should_visible\":{}}}",
                json_escape(&sl.name),
                if sl.is_loaded { "true" } else { "false" },
                if sl.is_visible { "true" } else { "false" },
                if sl.should_be_visible { "true" } else { "false" },
            ));
        }
        s.push(']');

        s.push_str(",\"landmarks\":[");
        for (i, lm) in self.landmarks.iter().enumerate() {
            if i > 0 {
                s.push(',');
            }
            s.push_str(&format!(
                "{{\"point\":{},\"name\":\"{}\",\"class\":\"{}\",\"category\":\"{}\",\"x\":{},\"y\":{},\"z\":{},\"pitch\":{},\"yaw\":{},\"roll\":{}}}",
                lm.point_id,
                json_escape(&lm.name),
                json_escape(&lm.class_name),
                json_escape(&lm.category),
                fmt_f64(lm.loc.x),
                fmt_f64(lm.loc.y),
                fmt_f64(lm.loc.z),
                fmt_f64(lm.rot.pitch),
                fmt_f64(lm.rot.yaw),
                fmt_f64(lm.rot.roll),
            ));
        }
        s.push_str("]}\n");
        s
    }
}

// Minimal JSON field extractors for IPC requests
pub fn json_get_str(json: &str, key: &str) -> Option<String> {
    let needle = format!("\"{}\"", key);
    let idx = json.find(&needle)?;
    let rest = &json[idx + needle.len()..];
    let colon = rest.find(':')?;
    let after = rest[colon + 1..].trim_start();
    if !after.starts_with('"') {
        return None;
    }
    let mut out = String::new();
    let mut escaped = false;
    for ch in after[1..].chars() {
        if escaped {
            out.push(ch);
            escaped = false;
        } else if ch == '\\' {
            escaped = true;
        } else if ch == '"' {
            return Some(out);
        } else {
            out.push(ch);
        }
    }
    None
}

pub fn json_get_bool(json: &str, key: &str) -> Option<bool> {
    let needle = format!("\"{}\"", key);
    let idx = json.find(&needle)?;
    let rest = &json[idx + needle.len()..];
    let colon = rest.find(':')?;
    let after = rest[colon + 1..].trim_start();
    if after.starts_with("true") {
        Some(true)
    } else if after.starts_with("false") {
        Some(false)
    } else {
        None
    }
}

pub fn json_get_f64(json: &str, key: &str) -> Option<f64> {
    let needle = format!("\"{}\"", key);
    let idx = json.find(&needle)?;
    let rest = &json[idx + needle.len()..];
    let colon = rest.find(':')?;
    let after = rest[colon + 1..].trim_start();
    let end = after
        .find(|c: char| !matches!(c, '0'..='9' | '-' | '+' | '.' | 'e' | 'E'))
        .unwrap_or(after.len());
    if end == 0 {
        return None;
    }
    after[..end].parse::<f64>().ok()
}
