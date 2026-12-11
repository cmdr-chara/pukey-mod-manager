![Free Cam & Rooms](nexus/images/header.png)

# Free Cam & Rooms

Unofficial mod manager for **PUKEY GODDESS SHOT TRICK** (Unreal Engine 5.8): a free camera,
one-click room changes, player NoClip and a small mod loader, controlled from a desktop window
that sits next to the game.

> Unofficial fan-made tool. Not made, endorsed or supported by Alliance Arts.
> 本作品は『PUKEY GODDESS SHOT TRICK』の二次創作です。
> No game files or official artwork are included in this repository.

## Features

- **Free Cam** (F5): 6DOF camera with speed, boost, sensitivity, field of view and roll
- **Rooms** (F7): main bar, restroom, Fam's room, entrance and behind the counter, using the game's own warp and interact points
- **Player NoClip** (F8): no collision and free flight while you control the character
- **Lighting presets**: match, search won, search lost, Event 000, and back to the original
- **Mod manager**: install `.dll`, `.pak`/`.utoc`/`.ucas` and `.zip` mods, switch them on and off, read their logs
- **Pages for mods**: a mod can add its own page to the sidebar with a JSON file (see below)
- English and Italian interface

## Layout

```
<game folder>/
├─ PUKEY_GODDESS_SHOT_TRICK/            the game
├─ Mods/dll/                            DLL mods added by the user
└─ ModManager/                          this repository
   ├─ app/                              the desktop window (Python, PySide6)
   ├─ native/
   │  ├─ version_proxy/                 version.dll loader (Rust)
   │  ├─ bacchus_core_mod/              Free Cam & Rooms, loaded first by the loader (Rust)
   │  └─ example_mod/                   template mod with its own page (Rust)
   ├─ bin/                              built DLLs (created by build_native.bat)
   └─ nexus/                            Nexus Mods page text and image generator
```

## Building and running from source

Requirements: Windows 10/11 x64, the game on Steam, [Rust](https://rustup.rs) (MSVC toolchain) and Python 3.12+.

1. Clone this repository into the game folder as `ModManager`, next to `PUKEY_GODDESS_SHOT_TRICK`.
2. `pip install -r requirements.txt`
3. Run `build_native.bat` to build the loader and the core mod into `bin/`.
4. Run `Avvia_Mod_Manager.bat`, open **Mods** and press **Install loader** (it copies `bin/version.dll`
   into the game's `Binaries/Win64`).
5. Start the game from the window. **Uninstall** in the same place restores the vanilla game.

## How it works

- `version_proxy` is a `version.dll` proxy: it forwards all 17 exports to the System32 copy, then loads
  `ModManager/bin/BacchusFreeCamRooms.dll` and the enabled DLLs listed in `config.json`.
- `bacchus_core_mod` hooks `APlayerCameraManager::UpdateCamera` to drive the camera and to run commands on
  the game thread. It reads levels, actors and interact points through the engine's object and name tables,
  and serves a named pipe (`\\.\pipe\BacchusModManagerIPC`) that the window talks to.
- Engine addresses and offsets are for game version 1.0.1 (Steam build 27263398). A game update can move them.
- Artwork: if the user owns the Digital Artbook DLC, `app/build_assets.py` reads its illustrations from the
  local installation into `%LOCALAPPDATA%\PukeyModManager\art_cache`. Without it the window draws its own
  gothic-window scene. Nothing official is stored in the repository.

## Adding a page for your mod

Put `YourMod.manager.json` (and optionally an icon PNG) next to `YourMod.dll` in `Mods/dll`:

```json
{
  "schema": 1,
  "id": "your_mod",
  "pipe": "PukeyMod_YourMod",
  "icon": "YourMod.png",
  "name": { "en": "Your mod", "it": "La tua mod" },
  "page": {
    "title": { "en": "Your mod" },
    "description": { "en": "What it does." },
    "sections": [
      { "title": { "en": "Settings" }, "controls": [
        { "type": "toggle", "id": "enabled", "label": { "en": "Enabled" } },
        { "type": "slider", "id": "amount", "label": { "en": "Amount" }, "min": 0, "max": 10, "decimals": 0 },
        { "type": "button", "id": "do_it", "label": { "en": "Do it" } },
        { "type": "value",  "id": "count", "label": { "en": "Count" } },
        { "type": "keys",   "keys": ["F10"], "label": { "en": "In game" } }
      ] }
    ]
  }
}
```

Your mod serves `\\.\pipe\<pipe>` and answers one JSON object per line:
`{"cmd":"get_state"}`, `{"cmd":"set","id":...,"value":...}` and `{"cmd":"press","id":...}`, each with
`{"ok":true,"values":{...}}`. The window only reads the file; no mod code runs inside it.
`native/example_mod` is a complete example.

## License

[GNU General Public License v3.0](LICENSE). The bundled fonts (Amarante, Oswald) are under the
SIL Open Font License; see `app/assets/fonts/`.
