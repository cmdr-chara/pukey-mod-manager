"""Prepares the launcher's artwork. Nothing official ships with the mod manager.

Sources, in order:
1. the user's own Digital Artbook DLC (Steam AppID 5614680), read from the game folder;
2. the public screenshots of the game's Steam store page, downloaded at runtime
   (only if allowed in the settings);
3. none: the UI falls back to plain styling.
Processed copies live in a local cache under %LOCALAPPDATA%.
"""

import hashlib
import json
import os
import shutil
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

APP_DIR = Path(__file__).resolve().parent
GAME_ROOT = APP_DIR.parents[1]
ART = GAME_ROOT / "DigitalArtbook"
ILLUST = ART / "Illust"
CACHE_VERSION = "12"


def cache_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    return base / "PukeyModManager" / "art_cache"


ASSETS = cache_dir()


def artbook_available() -> bool:
    return (ILLUST / "Other" / "Still_CounterFam.png").is_file() and (ART / "GIF").is_dir()


def _artbook_signature() -> str:
    probe = ILLUST / "Other" / "Still_CounterFam.png"
    st = probe.stat()
    return f"{CACHE_VERSION}:{st.st_size}:{int(st.st_mtime)}"

BACKGROUNDS = {
    "home": ("Other/Still_CounterFam.png", 0.42),
    "mods": ("Other/Still_FinalToast.png", 0.40),
    "freecam": ("Other/Still_CheersCloseup.png", 0.40),
    "rooms": ("Other/Still_Chains.png", 0.38),
    "logs": ("Other/Still_Soul.png", 0.36),
}

ROOM_CARDS = {
    "bar": "Other/Still_CounterFam.png",
    "toilet": "Other/Still_Encounter_GlassSide.png",
    "fam_room": "Other/Still_PropScene.png",
    "entrance": "Other/Still_Encounter_Expression.png",
    "counter": "Other/Still_Soul.png",
    "toggle_collision": "Other/Still_Chains.png",
}

ICONS = {
    "nav_home": "Item/Item_Card_Pukeykiss.png",
    "nav_mods": "Item/Item_Bottle_Hellmouth.png",
    "nav_freecam": "Item/Item_Spirits_Base.png",
    "nav_rooms": "Item/Item_Key_Gold.png",
    "nav_logs": "Item/Item_Card_Check.png",
    "mod_dll": "Item/Item_Bottle_Lucifabsinthe.png",
    "mod_pak": "Item/Item_Card_Demonblessing.png",
    "loader": "Item/Item_Key_Goddess.png",
    "atmo_maingame": "Item/Item_Spirits_Base.png",
    "atmo_win": "Item/Item_Spirits_GoldKey.png",
    "atmo_lose": "Item/Item_Spirits_SilverKey.png",
    "atmo_event": "Item/Item_Spirits_SpecialTrick100.png",
    "map_main": "Item/Item_Bottle_Satavodka.png",
    "map_boot": "Item/Item_Key_Silver.png",
}


def _content_crop(im: Image.Image) -> Image.Image:
    """Removes the black letterbox some artbook stills ship with."""
    gray = im.convert("L").point(lambda v: 255 if v > 18 else 0)
    box = gray.getbbox()
    return im.crop(box) if box else im


def _cover(im: Image.Image, size: tuple[int, int], focus_x: float = 0.5) -> Image.Image:
    w, h = size
    scale = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    left = int((im.width - w) * focus_x)
    top = (im.height - h) // 2
    return im.crop((left, top, left + w, top + h))


def _gradient_mask(size: tuple[int, int], horizontal: bool, start: int, end: int) -> Image.Image:
    w, h = size
    length = w if horizontal else h
    line = Image.new("L", (length, 1))
    line.putdata([round(start + (end - start) * i / max(1, length - 1)) for i in range(length)])
    line = line.resize((w, 1)) if horizontal else line.rotate(-90, expand=True).resize((1, h))
    return line.resize((w, h))


def build_background(name: str, rel: str, brightness: float) -> None:
    _write_background(_content_crop(Image.open(ILLUST / rel).convert("RGB")), name, brightness)


def _write_background(im: Image.Image, name: str, brightness: float) -> None:
    im = _cover(im, (1600, 900), focus_x=0.62)
    im = Image.blend(Image.new("RGB", im.size, (10, 4, 9)), im, brightness)
    shade = Image.new("RGB", im.size, (9, 4, 8))
    im = Image.composite(shade, im, _gradient_mask(im.size, True, 235, 40))
    im = Image.composite(shade, im, _gradient_mask(im.size, False, 0, 150))
    im.save(ASSETS / f"bg_{name}.jpg", quality=88)


def build_card(name: str, rel: str) -> None:
    _write_card(_content_crop(Image.open(ILLUST / rel).convert("RGB")), name)


def _write_card(im: Image.Image, name: str, focus_x: float = 0.55) -> None:
    im = _cover(im, (480, 300), focus_x=focus_x)
    shade = Image.new("RGB", im.size, (8, 3, 7))
    im = Image.composite(shade, im, _gradient_mask(im.size, False, 0, 225))
    im.save(ASSETS / f"room_{name}.jpg", quality=90)


def build_icon(name: str, rel: str, size: int = 96) -> None:
    im = Image.open(ILLUST / rel).convert("RGBA")
    box = im.getbbox()
    if box:
        im = im.crop(box)
    im.thumbnail((size, size), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    canvas.save(ASSETS / f"{name}.png")


def _matte_frame(full: Image.Image) -> Image.Image:
    """Cuts the character out of the GIF's white background, keeping the black lineart."""
    w, h = full.size
    flood = full.copy()
    sentinel = (255, 0, 255)
    for seed in [(0, 0), (w - 1, 0), (0, h // 2), (w - 1, h // 2), (w // 2, 0), (0, h - 1), (w - 1, h - 1)]:
        if flood.getpixel(seed) != sentinel and sum(flood.getpixel(seed)) > 700:
            ImageDraw.floodfill(flood, seed, sentinel, thresh=60)
    # The GIF background is dithered from two near-whites; (252, 252, 252) is never
    # used by the drawing itself, so any pocket still holding it is enclosed background
    # (e.g. between an ear and the hair) that the border flood could not reach.
    bg_tone = ImageChops.difference(full, Image.new("RGB", (w, h), (252, 252, 252))).convert("L")
    seed_px = bg_tone.point(lambda v: 255 if v == 0 else 0).load()
    flood_px = flood.load()
    visited = Image.new("L", (w, h), 0)
    visited_px = visited.load()
    probe_color = (1, 254, 1)
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            if not seed_px[x, y] or visited_px[x, y] or flood_px[x, y] == sentinel:
                continue
            probe = flood.copy()
            ImageDraw.floodfill(probe, (x, y), probe_color, thresh=12)
            region = ImageChops.difference(probe, Image.new("RGB", (w, h), probe_color)).convert("L").point(lambda v: 255 if v == 0 else 0)
            visited.paste(255, mask=region)
            # Small regions are the eyes' crosses and highlights; only large ones are background.
            if region.histogram()[255] >= 400:
                flood.paste(sentinel, mask=region)
                flood_px = flood.load()
    diff = ImageChops.difference(flood, Image.new("RGB", (w, h), sentinel)).convert("L")
    bg = diff.point(lambda v: 255 if v == 0 else 0)
    # Pixels next to the background are lineart blended with white: unmix them to
    # black with alpha from their darkness, so no light halo survives on dark UI.
    band = ImageChops.subtract(bg.filter(ImageFilter.MaxFilter(5)), bg)
    edge_alpha = full.convert("L").point(lambda v: 255 - v)
    alpha = Image.composite(edge_alpha, Image.eval(bg, lambda v: 255 - v), band)
    rgb = Image.composite(Image.new("RGB", (w, h), (0, 0, 0)), full, band)
    rgba = rgb.convert("RGBA")
    rgba.putalpha(alpha)
    return rgba


# One crop for every clip so Fam never jumps between animations (wide enough for raised arms).
FAM_CROP = (220, 0, 1060, 720)
FAM_SIZE = (588, 504)
# Extra clips, all from the Digital Artbook GIFs with the same framing as the idle loop.
FAM_EXPRESSIONS = [f"Standby_A{i:02d}" for i in range(2, 16)] + ["Standby_A_Blink"]
FAM_ACTIONS = ["Cheers_A", "Cheers_B", "Bow", "Drink_A1", "Shuffle_A", "Shuffle_B", "Victory_B", "Standby_B01", "Standby_B02"]


def fam_clip_path(name: str) -> Path:
    return ASSETS / f"fam_{name}.webp"


def build_fam_clip(name: str, gif_stem: str) -> None:
    src = Image.open(ART / "GIF" / f"FemmeSoule_{gif_stem}.gif")
    w, h = FAM_SIZE
    fade = Image.new("L", FAM_SIZE, 255)
    fade.paste(_gradient_mask((w, h // 5), False, 255, 0), (0, h - h // 5))
    processed: dict[bytes, Image.Image] = {}
    frames, durations = [], []
    for idx in range(src.n_frames):
        src.seek(idx)
        raw = src.convert("RGB")
        key = raw.tobytes()
        if key not in processed:
            rgba = _matte_frame(raw.crop(FAM_CROP)).resize(FAM_SIZE, Image.LANCZOS)
            rgba.putalpha(ImageChops.multiply(rgba.getchannel("A"), fade))
            processed[key] = rgba
        frames.append(processed[key])
        durations.append(src.info.get("duration", 40) or 40)
    tmp = fam_clip_path(name).with_suffix(".tmp.webp")
    frames[0].save(tmp, save_all=True, append_images=frames[1:], duration=durations, loop=0, quality=90, method=4)
    tmp.replace(fam_clip_path(name))  # appear atomically: the UI may be looking for it


def build_fam_idle() -> None:
    build_fam_clip("idle", "Standby_A01")


def build_fam_extras() -> None:
    """Builds the expression and action clips that are missing. Safe to run in a thread."""
    if not artbook_available():
        return
    for stem in FAM_EXPRESSIONS + FAM_ACTIONS:
        name = stem.lower()
        if not fam_clip_path(name).is_file() and (ART / "GIF" / f"FemmeSoule_{stem}.gif").is_file():
            try:
                build_fam_clip(name, stem)
            except (OSError, ValueError):
                continue


def build_stand() -> None:
    im = Image.open(ILLUST / "Other" / "FemmeSoule_Stand01.png").convert("RGBA")
    im = im.crop(im.getbbox())
    im.thumbnail((520, 1010), Image.LANCZOS)
    im.save(ASSETS / "fam_stand.png")


def build_app_icon() -> None:
    im = Image.open(ILLUST / "Item" / "Item_Card_Pukeykiss.png").convert("RGBA")
    im = im.crop(im.getbbox())
    side = max(im.size)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.alpha_composite(im, ((side - im.width) // 2, (side - im.height) // 2))
    canvas.save(ASSETS / "app.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    canvas.resize((256, 256), Image.LANCZOS).save(ASSETS / "app.png")


STEAM_APP_ID = "4150720"
STORE_DIR = ASSETS / "store"
# Store screenshots are identified by the id in their URL. Each known one gets a crop
# (on 1920x1080) that leaves out the game's HUD: the score board and hands on the right,
# the bars along the top. Screenshots dominated by HUD are not used.
KNOWN_SHOTS = {
    "4a7e5afc": (0, 120, 1280, 1080),  # Fam at the counter
    "c5f4cd66": (0, 70, 1300, 1080),   # Fam slumped on the counter
    "41a075ad": (0, 60, 1920, 1080),   # hallway with the oval mirror
    "71646f42": (0, 60, 1920, 1080),   # dark back corridor
}
PAGE_SHOTS = {"home": "4a7e5afc", "mods": "c5f4cd66", "freecam": "41a075ad", "rooms": "71646f42", "logs": "c5f4cd66"}
CARD_SHOTS = {
    "bar": ("4a7e5afc", 0.5),
    "toilet": ("41a075ad", 0.45),
    "fam_room": ("71646f42", 0.5),
    "entrance": ("c5f4cd66", 0.25),
    "counter": ("41a075ad", 0.9),
    "toggle_collision": ("71646f42", 0.95),
}


def _store_screenshots() -> list[Path]:
    """Downloads the store page screenshots once; reuses the cache when offline."""
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    index = STORE_DIR / "urls.json"
    try:
        req = urllib.request.Request(
            f"https://store.steampowered.com/api/appdetails?appids={STEAM_APP_ID}",
            headers={"User-Agent": "PukeyModManager/1.0"},
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))[STEAM_APP_ID]["data"]
        urls = [shot["path_full"] for shot in data.get("screenshots", [])][:8]
        cached = json.loads(index.read_text(encoding="utf-8")) if index.is_file() else []
        if urls and urls != cached:
            for old in STORE_DIR.glob("ss*.jpg"):
                old.unlink()
            for i, url in enumerate(urls):
                req = urllib.request.Request(url, headers={"User-Agent": "PukeyModManager/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    (STORE_DIR / f"ss{i}.jpg").write_bytes(resp.read())
            index.write_text(json.dumps(urls), encoding="utf-8")
    except (OSError, ValueError, KeyError):
        pass  # offline or store unavailable: use whatever is cached
    return sorted(STORE_DIR.glob("ss*.jpg"), key=lambda p: int(p.stem[2:]))


def _shot_ids(shots: list[Path]) -> dict[str, Path]:
    """Maps the store id of each downloaded screenshot ("ss_<id>..." in its URL) to its file."""
    index = STORE_DIR / "urls.json"
    urls = json.loads(index.read_text(encoding="utf-8")) if index.is_file() else []
    ids = {}
    for path in shots:
        i = int(path.stem[2:])
        if i < len(urls):
            name = urls[i].split("/")[-1]
            ids[name[3:11] if name.startswith("ss_") else name[:8]] = path
    return ids


def _without_hud(path: Path, shot_id: str = "") -> Image.Image:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    box = KNOWN_SHOTS.get(shot_id)
    if box:
        sx, sy = w / 1920, h / 1080
        return im.crop((int(box[0] * sx), int(box[1] * sy), int(box[2] * sx), int(box[3] * sy)))
    # Unknown screenshot: keep the left-centre area, where the HUD usually isn't.
    return im.crop((int(w * 0.05), int(h * 0.1), int(w * 0.66), int(h * 0.95)))


def _clear_generated(keep_fam_clips: bool = False) -> None:
    for item in ASSETS.iterdir():
        if keep_fam_clips and item.name.startswith("fam_") and item.suffix == ".webp":
            continue  # expensive to rebuild and only depend on the artbook GIFs
        if item.is_file():
            try:
                item.unlink()
            except OSError:
                pass  # still open in a running Mod Manager; it gets overwritten below


def build_all(force: bool = False, allow_online: bool = True) -> str:
    """Prepares artwork and returns its source: "artbook", "steam" or "none"."""
    ASSETS.mkdir(parents=True, exist_ok=True)
    marker = ASSETS / ".built"
    current = marker.read_text(encoding="utf-8") if marker.is_file() else ""

    if artbook_available():
        signature = "artbook:" + _artbook_signature()
        if force or current != signature:
            _clear_generated(keep_fam_clips=current.startswith("artbook:"))
            for name, (rel, brightness) in BACKGROUNDS.items():
                build_background(name, rel, brightness)
            for name, rel in ROOM_CARDS.items():
                build_card(name, rel)
            for name, rel in ICONS.items():
                build_icon(name, rel)
            build_stand()
            build_app_icon()
            build_fam_idle()
            marker.write_text(signature, encoding="utf-8")
        return "artbook"

    shots = _store_screenshots() if allow_online else []
    if not shots:
        if current:
            _clear_generated()
        if not allow_online and STORE_DIR.is_dir():
            shutil.rmtree(STORE_DIR, ignore_errors=True)
        return "none"

    digest = hashlib.sha1("|".join(p.name + str(p.stat().st_size) for p in shots).encode()).hexdigest()[:12]
    signature = f"steam:{CACHE_VERSION}:{digest}"
    if force or current != signature:
        _clear_generated()
        ids = _shot_ids(shots)
        usable = [i for i in KNOWN_SHOTS if i in ids] or list(ids)
        if not usable:
            return "none"

        def pick(shot_id: str, n: int) -> tuple[Path, str]:
            chosen = shot_id if shot_id in ids else usable[n % len(usable)]
            return ids[chosen], chosen

        for n, (name, shot_id) in enumerate(PAGE_SHOTS.items()):
            path, chosen = pick(shot_id, n)
            _write_background(_without_hud(path, chosen), name, 0.55)
        for n, (name, (shot_id, focus)) in enumerate(CARD_SHOTS.items()):
            path, chosen = pick(shot_id, n)
            _write_card(_without_hud(path, chosen), name, focus_x=focus)
        marker.write_text(signature, encoding="utf-8")
    return "steam"


if __name__ == "__main__":
    source = build_all(force=True)
    print(f"Grafica: {source} ({ASSETS})")
