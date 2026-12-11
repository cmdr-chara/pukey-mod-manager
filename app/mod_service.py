import json
import os
import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from i18n import localized, t

CORE_DLL_NAME = "BacchusFreeCamRooms.dll"
MANIFEST_SUFFIX = ".manager.json"
CONTROL_TYPES = {"toggle", "slider", "button", "value", "keys", "text"}
_SAFE_NAME = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")


def load_manifest(path: Path) -> Optional[dict[str, Any]]:
    """Reads a mod's page description. It is data only: nothing from the mod runs in the
    Mod Manager. Anything malformed is ignored so a broken file can't break the app."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("schema") != 1:
        return None
    pipe, page = data.get("pipe"), data.get("page")
    if not isinstance(pipe, str) or not _SAFE_NAME.match(pipe) or not isinstance(page, dict):
        return None
    sections = []
    for sec in page.get("sections", [])[:12]:
        if not isinstance(sec, dict):
            continue
        controls = [c for c in sec.get("controls", [])[:24] if isinstance(c, dict) and c.get("type") in CONTROL_TYPES]
        sections.append({"title": sec.get("title", ""), "controls": controls})
    data["page"] = {**page, "sections": sections}
    return data
PAK_EXTS = (".pak", ".ucas", ".utoc")


@dataclass
class ModEntry:
    name: str
    kind: str  # "DLL" or "PAK"
    enabled: bool
    size_bytes: int
    description: str
    files: list[Path]
    # Optional page this mod adds to the Mod Manager sidebar (see load_manifest).
    manifest: Optional[dict[str, Any]] = None
    icon: Optional[Path] = None


class ModService:
    def __init__(self, game_root: Path) -> None:
        self.game_root = game_root
        self.mm_dir = game_root / "ModManager"
        self.config_path = self.mm_dir / "config.json"
        self.bookmarks_path = self.mm_dir / "bookmarks.json"
        self.logs_dir = self.mm_dir / "logs"
        self.bin_dir = self.mm_dir / "bin"
        self.mods_dll_dir = game_root / "Mods" / "dll"
        self.mods_paks_dir = game_root / "Mods" / "paks"
        self.win64_dir = game_root / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64"
        self.game_paks_mods_dir = (
            game_root / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks" / "~mods"
        )
        self.game_exe = self.win64_dir / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
        self.proxy_dst = self.win64_dir / "version.dll"
        self.proxy_src = self.bin_dir / "version.dll"
        # Free Cam & Rooms is built in: the loader always starts it from ModManager/bin.
        self.core_dll = self.bin_dir / CORE_DLL_NAME

        for d in (
            self.mm_dir,
            self.logs_dir,
            self.mods_dll_dir,
            self.mods_paks_dir,
            self.game_paks_mods_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

        self.config: dict[str, Any] = self._load_config()
        self.bookmarks: list[dict[str, Any]] = self._load_bookmarks()

    def _load_config(self) -> dict[str, Any]:
        default = {
            "loader_enabled": True,
            "enabled_dll_mods": [],
            "enabled_pak_mods": [],
            "launch_via_steam": True,
            "steam_app_id": "4150720",
            "online_screenshots": True,
        }
        if self.config_path.is_file():
            try:
                data = json.loads(self.config_path.read_text(encoding="utf-8"))
                default.update(data)
            except Exception:
                pass
        return default

    def save_config(self) -> None:
        self.config_path.write_text(
            json.dumps(self.config, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    def _load_bookmarks(self) -> list[dict[str, Any]]:
        if self.bookmarks_path.is_file():
            try:
                data = json.loads(self.bookmarks_path.read_text(encoding="utf-8"))
                return list(data.get("bookmarks", []))
            except Exception:
                pass
        return []

    def save_bookmarks(self) -> None:
        self.bookmarks_path.write_text(
            json.dumps({"bookmarks": self.bookmarks}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def add_bookmark(
        self,
        name: str,
        x: float,
        y: float,
        z: float,
        pitch: float,
        yaw: float,
        roll: float,
    ) -> None:
        self.bookmarks.append(
            {
                "name": name,
                "x": round(x, 2),
                "y": round(y, 2),
                "z": round(z, 2),
                "pitch": round(pitch, 2),
                "yaw": round(yaw, 2),
                "roll": round(roll, 2),
            }
        )
        self.save_bookmarks()

    def delete_bookmark(self, index: int) -> None:
        if 0 <= index < len(self.bookmarks):
            self.bookmarks.pop(index)
            self.save_bookmarks()

    def is_core_ready(self) -> bool:
        """Free Cam & Rooms will start with the game: loader installed and enabled, built-in DLL present."""
        return self.core_dll.is_file() and self.is_proxy_installed() and bool(self.config.get("loader_enabled", True))

    def is_proxy_installed(self) -> bool:
        return self.proxy_dst.is_file()

    def set_proxy_installed(self, installed: bool) -> tuple[bool, str]:
        if installed:
            if not self.proxy_src.is_file():
                return False, t("File sorgente non trovato: {path}", path=self.proxy_src)
            try:
                shutil.copy2(self.proxy_src, self.proxy_dst)
                self.config["loader_enabled"] = True
                self.save_config()
                return True, t("Loader version.dll installato correttamente.")
            except OSError as e:
                return False, t("Errore installazione (chiudi il gioco prima): {err}", err=e)
        else:
            if self.proxy_dst.is_file():
                try:
                    self.proxy_dst.unlink()
                except OSError as e:
                    return False, t("Errore rimozione (chiudi il gioco prima): {err}", err=e)
            self.config["loader_enabled"] = False
            self.save_config()
            return True, t("Loader version.dll rimosso (gioco vanilla).")

    def set_loader_enabled(self, enabled: bool) -> None:
        self.config["loader_enabled"] = enabled
        self.save_config()

    def list_mods(self) -> list[ModEntry]:
        mods: list[ModEntry] = []
        enabled_dlls = set(self.config.get("enabled_dll_mods", []))

        # 1. Native DLL mods in Mods/dll
        for p in sorted(self.mods_dll_dir.glob("*.dll")):
            if p.name.lower() == CORE_DLL_NAME.lower():
                continue  # built in, lives in ModManager/bin
            desc = t("Mod nativa DLL caricata tramite version.dll")
            manifest_path = p.with_name(p.stem + MANIFEST_SUFFIX)
            manifest = load_manifest(manifest_path) if manifest_path.is_file() else None
            icon = None
            files = [p]
            if manifest_path.is_file():
                files.append(manifest_path)
            if manifest and isinstance(manifest.get("icon"), str) and _SAFE_NAME.match(manifest["icon"]):
                cand = self.mods_dll_dir / manifest["icon"]
                if cand.suffix.lower() == ".png" and cand.is_file():
                    icon = cand
                    files.append(cand)
            if manifest:
                desc += t(" · aggiunge la pagina «{name}»", name=localized(manifest.get("name", p.stem)))
            mods.append(
                ModEntry(
                    name=p.name,
                    kind="DLL",
                    enabled=p.name in enabled_dlls,
                    size_bytes=p.stat().st_size,
                    description=desc,
                    files=files,
                    manifest=manifest,
                    icon=icon,
                )
            )

        # 2. PAK/IoStore mods in Mods/paks (grouped by stem)
        pak_groups: dict[str, list[Path]] = {}
        for p in sorted(self.mods_paks_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in PAK_EXTS:
                pak_groups.setdefault(p.stem, []).append(p)

        for stem, files in sorted(pak_groups.items()):
            active = all((self.game_paks_mods_dir / f.name).is_file() for f in files)
            exts = ", ".join(sorted(f.suffix.lower() for f in files))
            mods.append(
                ModEntry(
                    name=stem,
                    kind="PAK",
                    enabled=active,
                    size_bytes=sum(f.stat().st_size for f in files),
                    description=t("Archivio contenuti UE5 ({exts})", exts=exts),
                    files=files,
                )
            )

        return mods

    def set_mod_enabled(self, entry: ModEntry, enabled: bool) -> tuple[bool, str]:
        if entry.kind == "DLL":
            lst: list[str] = list(self.config.get("enabled_dll_mods", []))
            if enabled and entry.name not in lst:
                lst.append(entry.name)
            elif not enabled and entry.name in lst:
                lst.remove(entry.name)
            self.config["enabled_dll_mods"] = lst
            self.save_config()
            return True, t("Mod DLL «{name}» abilitata." if enabled else "Mod DLL «{name}» disabilitata.", name=entry.name)
        else:
            try:
                if enabled:
                    self.game_paks_mods_dir.mkdir(parents=True, exist_ok=True)
                    for f in entry.files:
                        shutil.copy2(f, self.game_paks_mods_dir / f.name)
                else:
                    for f in entry.files:
                        dst = self.game_paks_mods_dir / f.name
                        if dst.is_file():
                            dst.unlink()
                enabled_paks: list[str] = list(self.config.get("enabled_pak_mods", []))
                if enabled and entry.name not in enabled_paks:
                    enabled_paks.append(entry.name)
                elif not enabled and entry.name in enabled_paks:
                    enabled_paks.remove(entry.name)
                self.config["enabled_pak_mods"] = enabled_paks
                self.save_config()
                return True, t("Mod PAK «{name}» abilitata." if enabled else "Mod PAK «{name}» disabilitata.", name=entry.name)
            except OSError as e:
                return False, t("Errore gestione file PAK: {err}", err=e)

    def install_mod_file(self, src_path: Path) -> tuple[bool, str]:
        ext = src_path.suffix.lower()
        try:
            if ext == ".dll":
                dst = self.mods_dll_dir / src_path.name
                shutil.copy2(src_path, dst)
                for extra in (src_path.with_name(src_path.stem + MANIFEST_SUFFIX), src_path.with_suffix(".png")):
                    if extra.is_file():
                        shutil.copy2(extra, self.mods_dll_dir / extra.name)
                lst: list[str] = list(self.config.get("enabled_dll_mods", []))
                if src_path.name not in lst:
                    lst.append(src_path.name)
                    self.config["enabled_dll_mods"] = lst
                    self.save_config()
                return True, t("Mod DLL «{name}» installata e abilitata.", name=src_path.name)
            elif ext in PAK_EXTS:
                # Copy matching .pak/.ucas/.utoc siblings if present
                copied = []
                for sibling_ext in PAK_EXTS:
                    cand = src_path.with_suffix(sibling_ext)
                    if cand.is_file():
                        shutil.copy2(cand, self.mods_paks_dir / cand.name)
                        shutil.copy2(cand, self.game_paks_mods_dir / cand.name)
                        copied.append(cand.name)
                return True, t("Mod PAK installata e abilitata: {files}", files=", ".join(copied))
            elif ext == ".zip":
                installed = []
                with zipfile.ZipFile(src_path, "r") as zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        fname = Path(info.filename).name
                        fext = Path(fname).suffix.lower()
                        if fext == ".dll":
                            dst = self.mods_dll_dir / fname
                            dst.write_bytes(zf.read(info))
                            lst = list(self.config.get("enabled_dll_mods", []))
                            if fname not in lst:
                                lst.append(fname)
                                self.config["enabled_dll_mods"] = lst
                            installed.append(fname)
                        elif (fname.lower().endswith(MANIFEST_SUFFIX) or fext == ".png") and _SAFE_NAME.match(fname):
                            (self.mods_dll_dir / fname).write_bytes(zf.read(info))
                        elif fext in PAK_EXTS:
                            raw = zf.read(info)
                            (self.mods_paks_dir / fname).write_bytes(raw)
                            (self.game_paks_mods_dir / fname).write_bytes(raw)
                            installed.append(fname)
                self.save_config()
                if not installed:
                    return False, t("Nessun file .dll, .pak, .ucas o .utoc trovato nello ZIP.")
                return True, t("Installati da ZIP: {files}", files=", ".join(installed))
            else:
                return False, t("Formato non supportato. Usa .dll, .pak, .ucas, .utoc o .zip.")
        except Exception as e:
            return False, t("Errore installazione mod: {err}", err=e)

    def remove_mod(self, entry: ModEntry) -> tuple[bool, str]:
        ok, msg = self.set_mod_enabled(entry, False)
        if not ok:
            return False, msg
        try:
            for f in entry.files:
                if f.is_file():
                    f.unlink()
            return True, t("Mod «{name}» rimossa.", name=entry.name)
        except OSError as e:
            return False, t("Errore rimozione: {err}", err=e)

    def launch_game(self, via_steam: Optional[bool] = None) -> tuple[bool, str]:
        use_steam = (
            self.config.get("launch_via_steam", True) if via_steam is None else via_steam
        )
        try:
            if use_steam:
                app_id = self.config.get("steam_app_id", "4150720")
                os.startfile(f"steam://rungameid/{app_id}")
                return True, t("Avvio tramite Steam (AppID {app_id})...", app_id=app_id)
            else:
                if not self.game_exe.is_file():
                    return False, t("Eseguibile non trovato: {path}", path=self.game_exe)
                subprocess.Popen([str(self.game_exe)], cwd=str(self.win64_dir))
                return True, t("Gioco avviato direttamente.")
        except Exception as e:
            return False, t("Errore avvio gioco: {err}", err=e)

    def read_logs(self) -> str:
        parts = []
        extra = sorted(p.name for p in self.logs_dir.glob("*.log") if p.name not in ("loader.log", "bacchus_mod.log"))
        for fname in ("loader.log", "bacchus_mod.log", *extra):
            p = self.logs_dir / fname
            parts.append(f"=== {fname} ===")
            if p.is_file():
                try:
                    text = p.read_text(encoding="utf-8", errors="replace").strip()
                    parts.append(text if text else t("(vuoto)"))
                except Exception as e:
                    parts.append(t("(errore lettura: {err})", err=e))
            else:
                parts.append(t("(non ancora generato — avvia il gioco)"))
            parts.append("")
        return "\n".join(parts)
