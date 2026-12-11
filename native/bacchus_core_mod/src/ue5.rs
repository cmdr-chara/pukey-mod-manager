#![allow(dead_code)]

use crate::winapi::{
    is_canonical_ptr, is_readable_ptr, FlushInstructionCache, GetCurrentProcess, VirtualAlloc,
    VirtualProtect, MEM_COMMIT, MEM_RESERVE, PAGE_EXECUTE_READWRITE,
};
use std::ffi::c_void;
use std::ptr;

pub const RVA_UPDATE_CAMERA: usize = 0x02C95CC0;
pub const RVA_FNAME_POOL: usize = 0x0884FB00;
pub const RVA_GUOBJECT_OBJECTS: usize = 0x0891DB00;
pub const RVA_OPEN_LEVEL: usize = 0x02892E10;
pub const RVA_UPDATE_STREAMING_CONSIDERED: usize = 0x02FC7870;
pub const RVA_SET_ACTOR_ENABLE_COLLISION: usize = 0x0240A2B0;

pub const UPDATE_CAMERA_PROLOGUE: [u8; 18] = [
    0x48, 0x89, 0x7C, 0x24, 0x18, // mov [rsp+0x18], rdi
    0x55,                         // push rbp
    0x48, 0x8D, 0x6C, 0x24, 0xC0, // lea rbp, [rsp-0x40]
    0x48, 0x81, 0xEC, 0x40, 0x01, 0x00, 0x00, // sub rsp, 0x140
];

// UObject offsets
pub const OFF_UOBJECT_FLAGS: usize = 0x08;
pub const OFF_UOBJECT_CLASS: usize = 0x10;
pub const OFF_UOBJECT_NAME: usize = 0x18;
pub const OFF_UOBJECT_OUTER: usize = 0x20;
pub const RF_CLASS_DEFAULT_OBJECT: u32 = 0x0000_0010;

// UStruct::SuperStruct (walk a class up to its parents)
pub const OFF_STRUCT_SUPER: usize = 0x0040;

// APlayerCameraManager offsets
pub const OFF_PCM_PC_OWNER: usize = 0x02A8;
pub const OFF_PCM_VIEW_TARGET_POV: usize = 0x0350;
pub const OFF_PCM_CAMERA_CACHE_POV: usize = 0x15E0;
pub const OFF_PCM_LAST_CAMERA_CACHE_POV: usize = 0x1F00;

// APlayerController offsets & vtable slots
pub const OFF_PC_CONTROL_ROTATION: usize = 0x0320;
pub const OFF_PC_ACK_PAWN: usize = 0x0350;
pub const VTABLE_PC_SET_IGNORE_MOVE: usize = 0x0830;
pub const VTABLE_PC_SET_IGNORE_LOOK: usize = 0x0848;

// AActor & USceneComponent offsets
pub const OFF_ACTOR_ROOT_COMPONENT: usize = 0x01B8;
pub const VTABLE_ACTOR_TELEPORT_TO: usize = 0x05D0;
pub const OFF_SCENE_REL_LOC: usize = 0x0148;
pub const OFF_SCENE_REL_ROT: usize = 0x0160;
pub const OFF_SCENE_WORLD_LOC: usize = 0x0210;

// ACharacter / UCharacterMovementComponent
pub const OFF_CHARACTER_MOVEMENT: usize = 0x0330;
pub const VTABLE_CMC_SET_MOVEMENT_MODE: usize = 0x0640;
pub const MOVE_FALLING: u8 = 3;
pub const MOVE_FLYING: u8 = 5;

// UWorld & ULevelStreaming offsets
pub const OFF_WORLD_PERSISTENT_LEVEL: usize = 0x0030;
pub const OFF_WORLD_STREAMING_LEVELS: usize = 0x0090;
pub const OFF_WORLD_LEVELS: usize = 0x01C8;
pub const OFF_LEVEL_ACTORS: usize = 0x00A0;
pub const OFF_LEVEL_OWNING_WORLD: usize = 0x00C8;
pub const OFF_LS_WORLD_ASSET_PKG: usize = 0x0030;
pub const OFF_LS_WORLD_ASSET_NAME: usize = 0x0038;
pub const OFF_LS_PKG_NAME_TO_LOAD: usize = 0x005C;
pub const OFF_LS_FLAGS: usize = 0x00F8;
pub const OFF_LS_LOADED_LEVEL: usize = 0x0190;
pub const VTABLE_LS_SET_SHOULD_BE_LOADED: usize = 0x02C0;
pub const OFF_LEVEL_VIS_FLAGS: usize = 0x0248;

// The game's interactable objects (C++ base with InteractPointID at 0x2A8)
pub const OFF_INTERACT_POINT_ID: usize = 0x02A8;
pub const OFF_INTERACT_FRONT_YAW: usize = 0x02E4;
/// Interacted(): what the game runs when you press the interact key on the object.
pub const VTABLE_INTERACTED: usize = 0x0748;
/// EBCS_SearchModeInteractPointID, values 0..=33 as compiled into the game.
pub const INTERACT_POINT_NAMES: [&str; 34] = [
    "None", "BarEntrance", "BackRoomDoor", "Gramophone", "GramophoneBox", "BookPile", "WallMirror",
    "PaintingRight", "PaintingLeft", "Armor", "CounterShelf", "FamWallet", "ToiletMirror", "Stool",
    "DoorToToilet", "DoorToBar", "KeyItemSpot00", "KeyItemSpot01", "SpecialPoint00", "ToiletPainting",
    "RabbitBarTable", "RabbitBox", "RabbitFamRoomSide", "RabbitUnderFamTable", "RabbitToilet",
    "RabbitTreasureBox", "FamRoomDoorInside", "FamRoomDocuments", "RabbitFamRoomChair", "FamRoomMemo",
    "RabbitArmorStool", "BarPainting", "FamRoomPainting", "ToiletPaintingDoorSide",
];

#[repr(C)]
#[derive(Copy, Clone, Debug, Default)]
pub struct FVector {
    pub x: f64,
    pub y: f64,
    pub z: f64,
}

#[repr(C)]
#[derive(Copy, Clone, Debug, Default)]
pub struct FRotator {
    pub pitch: f64,
    pub yaw: f64,
    pub roll: f64,
}

#[repr(C)]
#[derive(Copy, Clone, Debug, Default)]
pub struct FName {
    pub comparison_index: u32,
    pub number: u32,
}

impl FName {
    pub fn as_u64(self) -> u64 {
        (self.comparison_index as u64) | ((self.number as u64) << 32)
    }
}

#[repr(C)]
#[derive(Copy, Clone, Debug)]
pub struct FString {
    pub data: *const u16,
    pub num: i32,
    pub max: i32,
}

impl Default for FString {
    fn default() -> Self {
        Self {
            data: ptr::null(),
            num: 0,
            max: 0,
        }
    }
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct TArrayRaw<T> {
    pub data: *const T,
    pub num: i32,
    pub max: i32,
}

#[derive(Clone, Debug)]
pub struct SublevelInfo {
    pub ptr: usize,
    pub name: String,
    pub is_loaded: bool,
    pub is_visible: bool,
    pub should_be_visible: bool,
}

#[derive(Clone, Debug)]
pub struct LandmarkInfo {
    pub name: String,
    pub class_name: String,
    pub category: String,
    pub loc: FVector,
    pub rot: FRotator,
    /// InteractPointID of the game's interactable objects (0 for anything else).
    pub point_id: u8,
    /// Yaw the object expects to be interacted from (actor yaw + InteractFrontYawOffset).
    pub front_yaw: f64,
    /// The actor itself; only valid until the next level change, so rescan before use.
    pub ptr: usize,
}

pub type UpdateCameraFn = unsafe extern "C" fn(*mut u8, f32);

pub unsafe fn read_ptr(addr: *const u8) -> Option<*mut u8> {
    if !is_readable_ptr(addr, 8) {
        return None;
    }
    let val = *(addr as *const usize);
    if !is_canonical_ptr(val) {
        return None;
    }
    Some(val as *mut u8)
}

pub unsafe fn read_fname_string(module_base: usize, fname: FName) -> Option<String> {
    let idx = fname.comparison_index;
    if idx == 0 {
        return Some("None".to_string());
    }
    let block_idx = (idx >> 16) as usize;
    let offset = (idx & 0xFFFF) as usize;
    if block_idx >= 8192 {
        return None;
    }

    let pool_blocks_ptr = (module_base + RVA_FNAME_POOL + 0x10 + block_idx * 8) as *const u8;
    let block_base = read_ptr(pool_blocks_ptr)?;
    let entry_ptr = block_base.add(offset * 2);
    if !is_readable_ptr(entry_ptr, 2) {
        return None;
    }

    let header = *(entry_ptr as *const u16);
    let is_wide = (header & 1) != 0;
    let len = (header >> 6) as usize;
    if len == 0 || len > 512 {
        return None;
    }

    let data_ptr = entry_ptr.add(2);
    let mut base = if is_wide {
        if !is_readable_ptr(data_ptr, len * 2) {
            return None;
        }
        let slice = std::slice::from_raw_parts(data_ptr as *const u16, len);
        String::from_utf16_lossy(slice)
    } else {
        if !is_readable_ptr(data_ptr, len) {
            return None;
        }
        let slice = std::slice::from_raw_parts(data_ptr, len);
        String::from_utf8_lossy(slice).into_owned()
    };

    if fname.number > 0 {
        base.push('_');
        base.push_str(&(fname.number - 1).to_string());
    }
    Some(base)
}

pub unsafe fn find_fname_by_str(module_base: usize, target: &str) -> Option<FName> {
    // Scan FNamePool blocks to locate an existing FName (case-insensitive exact match).
    let pool_blocks_base = (module_base + RVA_FNAME_POOL + 0x10) as *const usize;
    let current_block_ptr = (module_base + RVA_FNAME_POOL + 0x08) as *const u32;
    if !is_readable_ptr(current_block_ptr as *const u8, 8) {
        return None;
    }
    let max_block = (*current_block_ptr as usize).min(2048);

    for block_idx in 0..=max_block {
        let bptr_addr = pool_blocks_base.add(block_idx) as *const u8;
        let block = match read_ptr(bptr_addr) {
            Some(p) => p,
            None => continue,
        };
        let mut cursor = 0usize;
        let block_limit = 65536usize * 2;
        while cursor + 2 < block_limit {
            let entry = block.add(cursor);
            if !is_readable_ptr(entry, 2) {
                break;
            }
            let header = *(entry as *const u16);
            let len = (header >> 6) as usize;
            if len == 0 {
                break;
            }
            let is_wide = (header & 1) != 0;
            let byte_len = if is_wide { len * 2 } else { len };
            if cursor + 2 + byte_len > block_limit {
                break;
            }
            if len == target.len() && is_readable_ptr(entry.add(2), byte_len) {
                let matched = if is_wide {
                    let s = String::from_utf16_lossy(std::slice::from_raw_parts(
                        entry.add(2) as *const u16,
                        len,
                    ));
                    s.eq_ignore_ascii_case(target)
                } else {
                    let slice = std::slice::from_raw_parts(entry.add(2), len);
                    std::str::from_utf8(slice)
                        .map(|s| s.eq_ignore_ascii_case(target))
                        .unwrap_or(false)
                };
                if matched {
                    let comp_idx = ((block_idx as u32) << 16) | ((cursor / 2) as u32);
                    return Some(FName {
                        comparison_index: comp_idx,
                        number: 0,
                    });
                }
            }
            let stride = (2 + byte_len + 1) & !1;
            cursor += stride;
        }
    }
    None
}

pub unsafe fn get_object_name(module_base: usize, obj: *const u8) -> Option<String> {
    if !is_readable_ptr(obj.add(OFF_UOBJECT_NAME), 8) {
        return None;
    }
    let fname = *(obj.add(OFF_UOBJECT_NAME) as *const FName);
    read_fname_string(module_base, fname)
}

pub unsafe fn get_object_class_name(module_base: usize, obj: *const u8) -> Option<String> {
    let cls = read_ptr(obj.add(OFF_UOBJECT_CLASS))?;
    get_object_name(module_base, cls)
}

/// True if the object's class, or one of its parents, has `needle` in its name.
pub unsafe fn class_chain_contains(module_base: usize, obj: *const u8, needle: &str) -> bool {
    let needle = needle.to_ascii_lowercase();
    let mut cls = match read_ptr(obj.add(OFF_UOBJECT_CLASS)) {
        Some(c) => c,
        None => return false,
    };
    for _ in 0..12 {
        if let Some(name) = get_object_name(module_base, cls) {
            if name.to_ascii_lowercase().contains(&needle) {
                return true;
            }
        }
        cls = match read_ptr(cls.add(OFF_STRUCT_SUPER)) {
            Some(c) => c,
            None => return false,
        };
    }
    false
}

pub unsafe fn get_world_from_camera_manager(pcm: *const u8) -> Option<*mut u8> {
    // APlayerCameraManager -> Outer (ULevel) -> Outer (UWorld)
    let level = read_ptr(pcm.add(OFF_UOBJECT_OUTER))?;
    let world = read_ptr(level.add(OFF_UOBJECT_OUTER))?;
    // Verify UWorld has a valid PersistentLevel pointer
    let _pl = read_ptr(world.add(OFF_WORLD_PERSISTENT_LEVEL))?;
    Some(world)
}

pub unsafe fn get_pc_from_camera_manager(pcm: *const u8) -> Option<*mut u8> {
    read_ptr(pcm.add(OFF_PCM_PC_OWNER))
}

pub unsafe fn get_pawn_from_pc(pc: *const u8) -> Option<*mut u8> {
    read_ptr(pc.add(OFF_PC_ACK_PAWN))
}

pub unsafe fn read_pov(pov_ptr: *const u8) -> Option<(FVector, FRotator, f32)> {
    if !is_readable_ptr(pov_ptr, 0x38) {
        return None;
    }
    let loc = *(pov_ptr as *const FVector);
    let rot = *(pov_ptr.add(0x18) as *const FRotator);
    let fov = *(pov_ptr.add(0x30) as *const f32);
    if !loc.x.is_finite() || !loc.y.is_finite() || !loc.z.is_finite() || !fov.is_finite() {
        return None;
    }
    Some((loc, rot, fov))
}

pub unsafe fn write_pov(pov_ptr: *mut u8, loc: FVector, rot: FRotator, fov: f32) {
    if !is_readable_ptr(pov_ptr, 0x38) {
        return;
    }
    *(pov_ptr as *mut FVector) = loc;
    *(pov_ptr.add(0x18) as *mut FRotator) = rot;
    *(pov_ptr.add(0x30) as *mut f32) = fov;
    *(pov_ptr.add(0x34) as *mut f32) = fov;
}

pub unsafe fn get_actor_location(actor: *const u8) -> Option<(FVector, FRotator)> {
    let root = read_ptr(actor.add(OFF_ACTOR_ROOT_COMPONENT))?;
    if !is_readable_ptr(root.add(OFF_SCENE_WORLD_LOC), 24) {
        return None;
    }
    let mut loc = *(root.add(OFF_SCENE_WORLD_LOC) as *const FVector);
    if !loc.x.is_finite() || !loc.y.is_finite() || !loc.z.is_finite() {
        return None;
    }
    if loc.x == 0.0 && loc.y == 0.0 && loc.z == 0.0 && is_readable_ptr(root.add(OFF_SCENE_REL_LOC), 24) {
        let rel = *(root.add(OFF_SCENE_REL_LOC) as *const FVector);
        if rel.x.is_finite() && rel.y.is_finite() && rel.z.is_finite() {
            loc = rel;
        }
    }
    let rot = if is_readable_ptr(root.add(OFF_SCENE_REL_ROT), 24) {
        let r = *(root.add(OFF_SCENE_REL_ROT) as *const FRotator);
        if r.pitch.is_finite() && r.yaw.is_finite() && r.roll.is_finite() {
            r
        } else {
            FRotator::default()
        }
    } else {
        FRotator::default()
    };
    Some((loc, rot))
}

pub unsafe fn teleport_actor(actor: *mut u8, loc: FVector, rot: FRotator) -> bool {
    let vtable = match read_ptr(actor) {
        Some(v) => v,
        None => return false,
    };
    let fn_ptr = match read_ptr(vtable.add(VTABLE_ACTOR_TELEPORT_TO)) {
        Some(p) => p,
        None => return false,
    };
    type TeleportToFn = unsafe extern "C" fn(*mut u8, *const FVector, *const FRotator, u8, u8) -> u8;
    let func: TeleportToFn = std::mem::transmute(fn_ptr);
    let ok = func(actor, &loc, &rot, 0, 1) != 0;
    if !ok {
        // Fallback: direct RootComponent write if TeleportTo was blocked by movement mode
        if let Some(root) = read_ptr(actor.add(OFF_ACTOR_ROOT_COMPONENT)) {
            if is_readable_ptr(root.add(OFF_SCENE_WORLD_LOC), 24) {
                *(root.add(OFF_SCENE_REL_LOC) as *mut FVector) = loc;
                *(root.add(OFF_SCENE_WORLD_LOC) as *mut FVector) = loc;
                return true;
            }
        }
    }
    ok
}

pub unsafe fn set_pc_ignore_input(pc: *mut u8, ignore_move: bool, ignore_look: bool) {
    let vtable = match read_ptr(pc) {
        Some(v) => v,
        None => return,
    };
    type SetIgnoreFn = unsafe extern "C" fn(*mut u8, u8);
    if let Some(fn_move) = read_ptr(vtable.add(VTABLE_PC_SET_IGNORE_MOVE)) {
        let f: SetIgnoreFn = std::mem::transmute(fn_move);
        f(pc, if ignore_move { 1 } else { 0 });
    }
    if let Some(fn_look) = read_ptr(vtable.add(VTABLE_PC_SET_IGNORE_LOOK)) {
        let f: SetIgnoreFn = std::mem::transmute(fn_look);
        f(pc, if ignore_look { 1 } else { 0 });
    }
}

/// AActor::SetActorEnableCollision(bool)
pub unsafe fn set_actor_collision(module_base: usize, actor: *mut u8, enabled: bool) {
    type Fn = unsafe extern "C" fn(*mut u8, u8);
    let f: Fn = std::mem::transmute(module_base + RVA_SET_ACTOR_ENABLE_COLLISION);
    f(actor, enabled as u8);
}

/// Runs the object's Interacted(), exactly as if the player pressed the interact key on it.
pub unsafe fn interact_with(actor: *mut u8) -> bool {
    let Some(vtable) = read_ptr(actor) else { return false };
    let Some(fn_ptr) = read_ptr(vtable.add(VTABLE_INTERACTED)) else { return false };
    type Fn = unsafe extern "C" fn(*mut u8);
    let f: Fn = std::mem::transmute(fn_ptr);
    f(actor);
    true
}

/// UCharacterMovementComponent of a character pawn, if the pawn is one.
pub unsafe fn get_character_movement(module_base: usize, pawn: *const u8) -> Option<*mut u8> {
    let cmc = read_ptr(pawn.add(OFF_CHARACTER_MOVEMENT))?;
    class_chain_contains(module_base, cmc, "CharacterMovementComponent").then_some(cmc)
}

/// UCharacterMovementComponent::SetMovementMode(mode, custom = 0), virtual.
pub unsafe fn set_movement_mode(cmc: *mut u8, mode: u8) -> bool {
    let Some(vtable) = read_ptr(cmc) else { return false };
    let Some(fn_ptr) = read_ptr(vtable.add(VTABLE_CMC_SET_MOVEMENT_MODE)) else { return false };
    type Fn = unsafe extern "C" fn(*mut u8, u8, u8);
    let f: Fn = std::mem::transmute(fn_ptr);
    f(cmc, mode, 0);
    true
}

pub unsafe fn enumerate_sublevels(module_base: usize, world: *const u8) -> Vec<SublevelInfo> {
    let mut out = Vec::new();
    if !is_readable_ptr(world.add(OFF_WORLD_STREAMING_LEVELS), 16) {
        return out;
    }
    let arr = *(world.add(OFF_WORLD_STREAMING_LEVELS) as *const TArrayRaw<*mut u8>);
    if arr.num <= 0 || arr.num > 256 || !is_readable_ptr(arr.data as *const u8, (arr.num as usize) * 8) {
        return out;
    }

    let slice = std::slice::from_raw_parts(arr.data, arr.num as usize);
    for &ls in slice {
        if !is_canonical_ptr(ls as usize) || !is_readable_ptr(ls, 0x1A0) {
            continue;
        }
        let mut name = String::new();
        // Try PackageNameToLoad (+0x5C), then WorldAsset.AssetName (+0x38), then WorldAsset.PackageName (+0x30), then NamePrivate (+0x18)
        for off in [OFF_LS_PKG_NAME_TO_LOAD, OFF_LS_WORLD_ASSET_NAME, OFF_LS_WORLD_ASSET_PKG, OFF_UOBJECT_NAME] {
            if is_readable_ptr(ls.add(off), 8) {
                let fnm = *(ls.add(off) as *const FName);
                if fnm.comparison_index != 0 {
                    if let Some(s) = read_fname_string(module_base, fnm) {
                        if !s.is_empty() && s != "None" {
                            // Strip path prefix like "/Game/Bacchus/Maps/.../"
                            let short = s.rsplit('/').next().unwrap_or(&s).to_string();
                            name = short;
                            break;
                        }
                    }
                }
            }
        }
        if name.is_empty() {
            continue;
        }

        let loaded_level = read_ptr(ls.add(OFF_LS_LOADED_LEVEL));
        let is_loaded = loaded_level.is_some();
        let is_visible = match loaded_level {
            Some(lvl) if is_readable_ptr(lvl.add(OFF_LEVEL_VIS_FLAGS), 1) => {
                (*(lvl.add(OFF_LEVEL_VIS_FLAGS)) & 0x20) != 0
            }
            _ => false,
        };
        let should_be_visible = (*(ls.add(OFF_LS_FLAGS)) & 0x08) != 0;

        out.push(SublevelInfo {
            ptr: ls as usize,
            name,
            is_loaded,
            is_visible,
            should_be_visible,
        });
    }
    out
}

pub unsafe fn set_sublevel_state(
    module_base: usize,
    world: *mut u8,
    ls: *mut u8,
    should_load: bool,
    should_visible: bool,
) -> bool {
    if !is_readable_ptr(ls, 0x1A0) {
        return false;
    }
    // 1. Call ULevelStreaming::SetShouldBeLoaded(bool) via vtable +0x2C0
    if let Some(vtable) = read_ptr(ls) {
        if let Some(fn_ptr) = read_ptr(vtable.add(VTABLE_LS_SET_SHOULD_BE_LOADED)) {
            type SetLoadedFn = unsafe extern "C" fn(*mut u8, u8);
            let f: SetLoadedFn = std::mem::transmute(fn_ptr);
            f(ls, if should_load { 1 } else { 0 });
        }
    }
    // 2. Set bShouldBeVisible bit (bit 3 of +0xF8) + call UWorld::UpdateStreamingLevelShouldBeConsidered
    let flags_ptr = ls.add(OFF_LS_FLAGS);
    let cur = *flags_ptr;
    let cur_vis = ((cur >> 3) & 1) != 0;
    if cur_vis != should_visible {
        let next = (cur & !0x08) | (if should_visible { 0x08 } else { 0 });
        *flags_ptr = next;
        type UpdateConsiderFn = unsafe extern "C" fn(*mut u8, *mut u8);
        let update_fn: UpdateConsiderFn =
            std::mem::transmute(module_base + RVA_UPDATE_STREAMING_CONSIDERED);
        update_fn(world, ls);
    }
    true
}

pub unsafe fn open_level_by_name(module_base: usize, world: *mut u8, map_name: &str) -> bool {
    let fname = match find_fname_by_str(module_base, map_name) {
        Some(f) => f,
        None => return false,
    };
    type OpenLevelFn = unsafe extern "C" fn(*mut u8, u64, u8, *const FString);
    let func: OpenLevelFn = std::mem::transmute(module_base + RVA_OPEN_LEVEL);
    let empty = FString::default();
    func(world, fname.as_u64(), 1, &empty);
    true
}

/// Room an interact point belongs to, from its id name.
pub fn point_room(name: &str) -> &'static str {
    match name {
        "ToiletMirror" | "ToiletPainting" | "RabbitToilet" | "DoorToBar" | "ToiletPaintingDoorSide" => "toilet",
        "FamRoomDoorInside" | "FamRoomDocuments" | "RabbitFamRoomChair" | "FamRoomMemo" | "FamRoomPainting"
        | "RabbitFamRoomSide" | "RabbitUnderFamTable" | "FamWallet" => "fam_room",
        _ => "bar",
    }
}

fn classify_landmark(name_lower: &str, class_lower: &str, level_lower: &str) -> Option<&'static str> {
    if class_lower.contains("warppoint") || name_lower.contains("warppoint") {
        return Some("Warp Point");
    }
    if class_lower.contains("playerstart") || name_lower.contains("playerstart") {
        return Some("Spawn");
    }
    if name_lower.contains("opening") || class_lower.contains("opening") || level_lower.contains("opening") {
        if class_lower.contains("camera") || name_lower.contains("door") || name_lower.contains("prop") {
            return Some("Opening");
        }
    }
    if class_lower.contains("bp_bt0000")
        || class_lower.contains("bp_player_search")
        || class_lower.contains("bp_drinker_player")
        || class_lower.contains("bp_maingamedirector")
        || class_lower.contains("drinkboard")
        || class_lower.contains("cameraactor")
        || class_lower.contains("cinecamera")
    {
        return Some("Oggetto / Scena");
    }
    None
}

pub unsafe fn scan_world_landmarks(module_base: usize, world: *const u8) -> Vec<LandmarkInfo> {
    let mut results = Vec::new();
    let mut seen_names = std::collections::HashSet::new();

    // Collect all loaded ULevel* pointers from UWorld::Levels (+0x1C8), fallback PersistentLevel (+0x30)
    let mut levels: Vec<*mut u8> = Vec::new();
    if is_readable_ptr(world.add(OFF_WORLD_LEVELS), 16) {
        let lvl_arr = *(world.add(OFF_WORLD_LEVELS) as *const TArrayRaw<*mut u8>);
        if lvl_arr.num > 0
            && lvl_arr.num <= 256
            && is_readable_ptr(lvl_arr.data as *const u8, (lvl_arr.num as usize) * 8)
        {
            let slice = std::slice::from_raw_parts(lvl_arr.data, lvl_arr.num as usize);
            for &lvl in slice {
                if is_canonical_ptr(lvl as usize) && is_readable_ptr(lvl, 0xB8) {
                    levels.push(lvl);
                }
            }
        }
    }
    if levels.is_empty() {
        if let Some(pl) = read_ptr(world.add(OFF_WORLD_PERSISTENT_LEVEL)) {
            levels.push(pl);
        }
    }

    for lvl in levels {
        // Resolve sublevel package name via ULevel->Outer->NamePrivate
        let level_pkg_name = read_ptr(lvl.add(OFF_UOBJECT_OUTER))
            .and_then(|outer| get_object_name(module_base, outer))
            .map(|s| s.rsplit('/').next().unwrap_or(&s).to_string())
            .unwrap_or_else(|| "PersistentLevel".to_string());
        let level_lower = level_pkg_name.to_ascii_lowercase();

        if !is_readable_ptr(lvl.add(OFF_LEVEL_ACTORS), 16) {
            continue;
        }
        let actors_arr = *(lvl.add(OFF_LEVEL_ACTORS) as *const TArrayRaw<*mut u8>);
        if actors_arr.num <= 0
            || actors_arr.num > 50_000
            || !is_readable_ptr(actors_arr.data as *const u8, (actors_arr.num as usize) * 8)
        {
            continue;
        }

        let actors = std::slice::from_raw_parts(actors_arr.data, actors_arr.num as usize);
        for &actor in actors {
            if !is_canonical_ptr(actor as usize) || !is_readable_ptr(actor, 0x1C8) {
                continue;
            }
            let obj_flags = *(actor.add(OFF_UOBJECT_FLAGS) as *const u32);
            if (obj_flags & RF_CLASS_DEFAULT_OBJECT) != 0 {
                continue;
            }

            let (loc, rot) = match get_actor_location(actor) {
                Some(t) => t,
                None => continue,
            };
            let is_origin = loc.x.abs() < 0.01 && loc.y.abs() < 0.01 && loc.z.abs() < 0.01;

            let name = match get_object_name(module_base, actor) {
                Some(n) => n,
                None => continue,
            };
            let class_name = get_object_class_name(module_base, actor).unwrap_or_default();

            // The game's own interact points: name them by their InteractPointID.
            if !is_origin
                && class_chain_contains(module_base, actor, "InteractObject")
                && is_readable_ptr(actor.add(OFF_INTERACT_FRONT_YAW), 4)
            {
                let id = *actor.add(OFF_INTERACT_POINT_ID) as usize;
                if (1..INTERACT_POINT_NAMES.len()).contains(&id) {
                    let point = INTERACT_POINT_NAMES[id];
                    let yaw_offset = *(actor.add(OFF_INTERACT_FRONT_YAW) as *const f32) as f64;
                    let category = match point_room(point) {
                        "toilet" => "Bagno",
                        "fam_room" => "Stanza di Fam",
                        _ => "Bar",
                    };
                    if seen_names.insert(point.to_string()) {
                        results.push(LandmarkInfo {
                            name: point.to_string(),
                            class_name: class_name.clone(),
                            category: category.to_string(),
                            loc,
                            rot,
                            point_id: id as u8,
                            front_yaw: rot.yaw + if yaw_offset.is_finite() { yaw_offset } else { 0.0 },
                            ptr: actor as usize,
                        });
                    }
                    continue;
                }
            }

            let name_lower = name.to_ascii_lowercase();
            let class_lower = class_name.to_ascii_lowercase();
            let category = match classify_landmark(&name_lower, &class_lower, &level_lower) {
                Some(c) => c,
                None => continue,
            };
            if is_origin && category != "Spawn" && category != "Opening" {
                continue;
            }

            let display_name = format!("{} [{}]", name, level_pkg_name);
            if seen_names.insert(display_name.clone()) {
                results.push(LandmarkInfo {
                    name: display_name,
                    class_name,
                    category: category.to_string(),
                    loc,
                    rot,
                    point_id: 0,
                    front_yaw: rot.yaw,
                    ptr: actor as usize,
                });
                if results.len() >= 240 {
                    break;
                }
            }
        }
    }

    results.sort_by(|a, b| a.category.cmp(&b.category).then(a.name.cmp(&b.name)));
    results
}

pub unsafe fn find_update_camera_addr(module_base: usize) -> Option<*mut u8> {
    let direct = (module_base + RVA_UPDATE_CAMERA) as *const u8;
    if is_readable_ptr(direct, UPDATE_CAMERA_PROLOGUE.len()) {
        let slice = std::slice::from_raw_parts(direct, UPDATE_CAMERA_PROLOGUE.len());
        if slice == UPDATE_CAMERA_PROLOGUE {
            return Some(direct as *mut u8);
        }
    }
    // Fallback: scan .text section via PE header
    if !is_readable_ptr(module_base as *const u8, 0x400) {
        return None;
    }
    let pe_off = *((module_base + 0x3C) as *const u32) as usize;
    let num_sec = *((module_base + pe_off + 6) as *const u16) as usize;
    let opt_size = *((module_base + pe_off + 20) as *const u16) as usize;
    let sec_base = module_base + pe_off + 24 + opt_size;
    for i in 0..num_sec {
        let sec = (sec_base + i * 40) as *const u8;
        let name = std::slice::from_raw_parts(sec, 8);
        if name.starts_with(b".text") {
            let vsize = *(sec.add(8) as *const u32) as usize;
            let vaddr = *(sec.add(12) as *const u32) as usize;
            let text = std::slice::from_raw_parts((module_base + vaddr) as *const u8, vsize);
            for pos in 0..text.len().saturating_sub(UPDATE_CAMERA_PROLOGUE.len()) {
                if text[pos..pos + UPDATE_CAMERA_PROLOGUE.len()] == UPDATE_CAMERA_PROLOGUE {
                    return Some((module_base + vaddr + pos) as *mut u8);
                }
            }
        }
    }
    None
}

pub unsafe fn install_update_camera_hook(
    target: *mut u8,
    detour: UpdateCameraFn,
) -> Option<UpdateCameraFn> {
    // Allocate executable trampoline: 18 original bytes + 14-byte absolute jump back to target + 18
    let tramp = VirtualAlloc(
        ptr::null_mut(),
        64,
        MEM_COMMIT | MEM_RESERVE,
        PAGE_EXECUTE_READWRITE,
    ) as *mut u8;
    if tramp.is_null() {
        return None;
    }

    ptr::copy_nonoverlapping(target, tramp, 18);

    // FF 25 00 00 00 00 <u64 resume_addr>
    let resume_addr = (target as usize + 18) as u64;
    let jmp_back = tramp.add(18);
    *jmp_back.add(0) = 0xFF;
    *jmp_back.add(1) = 0x25;
    *(jmp_back.add(2) as *mut u32) = 0;
    *(jmp_back.add(6) as *mut u64) = resume_addr;

    let mut old_prot = 0u32;
    if VirtualProtect(
        target as *mut c_void,
        18,
        PAGE_EXECUTE_READWRITE,
        &mut old_prot,
    ) == 0
    {
        return None;
    }

    let detour_addr = detour as usize as u64;
    *target.add(0) = 0xFF;
    *target.add(1) = 0x25;
    *(target.add(2) as *mut u32) = 0;
    *(target.add(6) as *mut u64) = detour_addr;
    // Pad remaining 4 bytes with NOP
    for i in 14..18 {
        *target.add(i) = 0x90;
    }

    let mut tmp = 0u32;
    VirtualProtect(target as *mut c_void, 18, old_prot, &mut tmp);
    FlushInstructionCache(GetCurrentProcess(), target as *const c_void, 18);
    FlushInstructionCache(GetCurrentProcess(), tramp as *const c_void, 64);

    Some(std::mem::transmute(tramp))
}
