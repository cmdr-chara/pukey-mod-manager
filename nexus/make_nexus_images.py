"""Builds the images for the Nexus Mods page into nexus/images/.

Everything here is original: brush-stroke banners, a row of gothic windows as a
divider, and screenshots of the Mod Manager rendered without any game artwork
(the procedural scene users see without the Digital Artbook).

Run:  python make_nexus_images.py
"""

import ctypes
import math
import os
import random
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
APP = HERE.parent / "app"
GAME_ROOT = HERE.parents[1]
OUT = HERE / "images"
FONTS = APP / "assets" / "fonts"
PINK = (240, 56, 138)
PINK_DEEP = (196, 22, 98)

# Section headers in the Mod Manager's own style: number, title, hairline.
SECTIONS = [
    "Free Cam",
    "Rooms",
    "Mod Manager",
    "For Modders",
    "Screenshots",
    "Install",
    "Controls",
    "Notes",
    "Changelog",
    "Fine Print",
]
VERSION = "v1.0.0"
AUTHOR = os.environ.get("NEXUS_AUTHOR", "cmdrchara")
# The player's own Free Cam screenshots (gameplay screenshots are allowed by the developer's guidelines).
INGAME_SHOTS = {
    "ingame_bar_from_above": "20261211211649_1.jpg",
    "ingame_fam_wide": "20261211211659_1.jpg",
    "ingame_hallway": "20261211213250_1.jpg",
}
STEAM_DIR = Path(os.environ.get("STEAM_DIR", "C:/Program Files (x86)/Steam"))
STEAM_SHOTS = next(iter(sorted((STEAM_DIR / "userdata").glob("*/760/remote/4150720/screenshots"))), Path())


# ------------------------------------------------------------------ banners
def section_header(number: int, text: str, width: int = 1100) -> Image.Image:
    """'01  Free Cam  ────────' like the app's section titles: left aligned, no box."""
    h = 92
    img = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    num = ImageFont.truetype(str(FONTS / "Oswald.ttf"), 26)
    title = ImageFont.truetype(str(FONTS / "Amarante-Regular.ttf"), 58)
    d.text((4, 50), f"{number:02d}", font=num, fill=PINK + (255,), anchor="lm")
    d.text((56, 46), text, font=title, fill=(247, 232, 239, 255), anchor="lm")
    end = 56 + title.getbbox(text)[2] + 26
    d.line((end, 52, width - 4, 52), fill=(247, 232, 239, 46), width=2)
    d.line((end, 52, min(end + 120, width - 4), 52), fill=PINK + (200,), width=2)
    return img


def header_strip(scene: Path) -> Image.Image:
    """The app's page header over its gothic-window scene, full width."""
    w, h = 1600, 560
    bg = Image.open(scene).convert("RGBA").resize((1920, 1080)).crop((320, 180, 320 + w, 180 + h))
    veil = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    vd = ImageDraw.Draw(veil)
    for x in range(w):
        vd.line((x, 0, x, h), fill=(10, 5, 9, int(215 * max(0.0, 1 - x / (w * 0.75)))))
    for y in range(h - 120, h):
        vd.line((0, y, w, y), fill=(10, 5, 9, int(255 * (y - (h - 120)) / 120)))
    bg.alpha_composite(veil)
    d = ImageDraw.Draw(bg)
    eyebrow = ImageFont.truetype(str(FONTS / "Oswald.ttf"), 28)
    title = ImageFont.truetype(str(FONTS / "Amarante-Regular.ttf"), 112)
    lead = ImageFont.truetype(str(FONTS / "Oswald.ttf"), 32)
    d.text((90, 120), "UNOFFICIAL MOD MANAGER", font=eyebrow, fill=PINK)
    d.text((84, 160), "Free Cam & Rooms", font=title, fill=(247, 232, 239))
    d.text((90, 318), "for PUKEY GODDESS SHOT TRICK", font=lead, fill=(214, 186, 200))
    d.text((90, 366), f"{VERSION}  ·  single player  ·  free", font=lead, fill=(160, 130, 146))
    d.line((90, 440, 330, 440), fill=PINK, width=2)
    return bg.convert("RGB")


# ------------------------------------------------------------------ divider
def windows_divider(count: int = 9) -> Image.Image:
    win_w, win_h, gap = 30, 64, 26
    w = count * win_w + (count - 1) * gap + 40
    h = win_h + 40
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    d = ImageDraw.Draw(img)
    for i in range(count):
        x = 20 + i * (win_w + gap)
        y = 20
        gd.rounded_rectangle((x - 8, y - 8, x + win_w + 8, y + win_h + 8), radius=18, fill=(255, 62, 142, 70))
        d.pieslice((x, y, x + win_w, y + win_w), 180, 360, fill=(255, 110, 175, 255))
        d.rectangle((x, y + win_w / 2, x + win_w, y + win_h), fill=(225, 45, 120, 255))
        bar = (24, 8, 18, 255)
        for k in (1, 2):
            bx = x + win_w * k / 3
            d.line((bx, y + 4, bx, y + win_h), fill=bar, width=2)
        for k in range(1, 4):
            by = y + win_w / 2 + (win_h - win_w / 2) * k / 4
            d.line((x, by, x + win_w, by), fill=bar, width=2)
        d.arc((x, y, x + win_w, y + win_w), 180, 360, fill=bar, width=3)
        d.line((x, y + win_w / 2, x, y + win_h), fill=bar, width=3)
        d.line((x + win_w, y + win_w / 2, x + win_w, y + win_h), fill=bar, width=3)
        d.line((x, y + win_h, x + win_w, y + win_h), fill=bar, width=3)
    out = glow.filter(ImageFilter.GaussianBlur(8))
    out.alpha_composite(img)
    return out


# ------------------------------------------------------------- screenshots
def render_screenshots() -> dict[str, Path]:
    """Renders Mod Manager pages without game artwork, in English, with a simulated game."""
    sys.path.insert(0, str(APP))
    import i18n

    i18n.LANG = "en"
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    import theme as T

    T.ART_DIR = Path(tempfile.mkdtemp())  # no artwork: the original procedural scene
    import main as M
    from widgets import Backdrop

    example = GAME_ROOT / "Mods" / "dll" / "ExampleMod.dll"
    if example.is_file():
        ctypes.WinDLL(str(example))  # answers on its pipe, as it would inside the game

    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    T.load_fonts()
    app.setFont(T.font(T.FONT_BODY, 10))
    app.setStyleSheet(T.build_qss())
    win = M.ModManagerWindow(GAME_ROOT)
    win._poll_timer.stop()
    win.resize(1600, 900)
    win.show()

    points = [
        ("Stool", "Bar", 120, -150, 60), ("CounterShelf", "Bar", 0, -260, 140), ("BarEntrance", "Bar", 690, -115, 110),
        ("Gramophone", "Bar", -420, -310, 120), ("WallMirror", "Bar", -560, 40, 150), ("ToiletMirror", "Bagno", -1390, -470, -420),
        ("ToiletPainting", "Bagno", -1520, -380, -410), ("RabbitToilet", "Bagno", -1455, -507, -535),
        ("FamRoomDocuments", "Stanza di Fam", -720, -440, 103), ("FamRoomMemo", "Stanza di Fam", -690, -520, 110),
        ("RabbitFamRoomChair", "Stanza di Fam", -726, -445, 103),
    ]
    sublevels = [
        ("LV_Sandbox_MainGame_Env", True, True), ("LV_Sandbox_MainGame_Prop", True, True),
        ("LV_Sandbox_MainGame_InteractObject", True, True), ("LV_Sandbox_MainGame_Light_Search", True, True),
        ("LV_Sandbox_MainGame_Fog_Seach_Win", True, True), ("LV_Sandbox_MainGame_Light_MainGame", True, False),
        ("LV_Sandbox_SearchMode_Fam", True, True), ("LV_Sandbox_MainGame_Collision", True, True),
    ]
    state = {
        "ok": True, "world": "LV_Sandbox_MainGame", "status": "room.toilet", "has_player_pawn": True, "noclip": False,
        "player": {"x": -1270.0, "y": -470.0, "z": -425.0, "pitch": 0.0, "yaw": 180.0, "roll": 0.0},
        "game_cam": {"x": -1180.0, "y": -470.0, "z": -360.0, "pitch": -10.0, "yaw": 180.0, "roll": 0.0, "fov": 90.0},
        "freecam": {"enabled": True, "x": -1150.0, "y": -470.0, "z": -360.0, "pitch": -10.0, "yaw": 180.0, "roll": 0.0, "fov": 82.0,
                    "move_speed": 320.0, "boost_mult": 3.0, "mouse_sensitivity": 0.18, "lock_player_input": True, "mouse_look_locked": False},
        "sublevels": [{"name": n, "loaded": l, "visible": v, "should_be_visible": v} for n, l, v in sublevels],
        "landmarks": [{"point": 1, "name": n, "class": "BCS_InteractObject", "category": c, "x": x, "y": y, "z": z,
                       "pitch": 0.0, "yaw": 0.0, "roll": 0.0} for n, c, x, y, z in points],
    }

    shots: dict[str, Path] = {}
    raw = Path(tempfile.mkdtemp())

    def grab(name: str) -> None:
        path = raw / f"{name}.png"
        win.grab().save(str(path))
        shots[name] = path

    def page(index: int) -> None:
        if index < 5:
            win.nav_buttons[index].setChecked(True)
        win._go_to_page(index)

    steps = [
        (lambda: (win._on_game_state(state), page(0)), "home"),
        (lambda: page(3), "rooms"),
        (lambda: (win.stack.currentWidget().verticalScrollBar().setValue(10_000), win.data_tab_group.button(1).click()), "rooms_data"),
        (lambda: page(2), "free_cam"),
        (lambda: page(1), "mods"),
    ]
    if win.mod_pages:
        steps.append((lambda: win.mod_pages[0][1].click(), "mod_page"))

    def run(i: int = 0) -> None:
        if i >= len(steps):
            backdrop = Backdrop()
            backdrop.resize(1920, 1080)
            backdrop.show()
            QTimer.singleShot(400, lambda: (backdrop.grab().save(str(raw / "scene.png")), shots.__setitem__("scene", raw / "scene.png"), app.quit()))
            return
        action, name = steps[i]
        action()
        QTimer.singleShot(1300, lambda: (grab(name), run(i + 1)))

    QTimer.singleShot(600, run)
    app.exec()
    return shots


def rounded(img: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=radius, fill=255)
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out


def cover(scene: Path, rooms: Path) -> Image.Image:
    bg = Image.open(scene).convert("RGBA").resize((1920, 1080))
    veil = Image.new("RGBA", bg.size, (10, 5, 9, 0))
    vd = ImageDraw.Draw(veil)
    for x in range(1920):
        vd.line((x, 0, x, 1080), fill=(10, 5, 9, int(200 * max(0.0, 1 - x / 1100))))
    bg.alpha_composite(veil)

    shot = rounded(Image.open(rooms).convert("RGB").resize((1040, 585), Image.LANCZOS), 14)
    shadow = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 170), (800, 330), shot.getchannel("A"))
    bg.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(24)))
    bg.alpha_composite(shot, (790, 300))

    d = ImageDraw.Draw(bg)
    eyebrow = ImageFont.truetype(str(FONTS / "Oswald.ttf"), 30)
    title = ImageFont.truetype(str(FONTS / "Amarante-Regular.ttf"), 110)
    lead = ImageFont.truetype(str(FONTS / "Oswald.ttf"), 34)
    d.text((110, 300), "UNOFFICIAL MOD MANAGER", font=eyebrow, fill=PINK)
    d.text((104, 345), "Free Cam", font=title, fill=(247, 232, 239))
    d.text((104, 470), "& Rooms", font=title, fill=(247, 232, 239))
    d.text((110, 625), "for PUKEY GODDESS SHOT TRICK", font=lead, fill=(214, 186, 200))
    d.text((110, 680), "Free camera · room teleports · NoClip · mod loader", font=lead, fill=(160, 130, 146))
    return bg.convert("RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in list(OUT.glob("banner_*.png")) + list(OUT.glob("card_*.png")):
        old.unlink()  # earlier brush banners and framed cards
    for i, text in enumerate(SECTIONS, start=1):
        slug = text.lower().replace(" ", "_")
        section_header(i, text).save(OUT / f"section_{i:02d}_{slug}.png")
    windows_divider().save(OUT / "divider_windows.png")
    for name, fname in INGAME_SHOTS.items():
        src = STEAM_SHOTS / fname
        if src.is_file():
            Image.open(src).convert("RGB").save(OUT / f"{name}.jpg", quality=92)

    shots = render_screenshots()
    for name, path in shots.items():
        if name != "scene":
            Image.open(path).convert("RGB").save(OUT / f"screenshot_{name}.png")
    header_strip(shots["scene"]).save(OUT / "header.png")
    cover(shots["scene"], shots["rooms"]).save(OUT / "cover_1920x1080.png")
    print(f"Images ready in {OUT}")


if __name__ == "__main__":
    main()
