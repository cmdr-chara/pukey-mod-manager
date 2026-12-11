import os
import random
import sys
from pathlib import Path
from typing import Any, Callable, Optional

from PySide6.QtCore import QEasingCurve, QObject, QProcess, QPropertyAnimation, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QDoubleValidator, QIcon, QMovie, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import theme as T
from ipc_client import GameIPCClient
from mod_service import CORE_DLL_NAME, PAK_EXTS, ModEntry, ModService
import i18n
from i18n import LANG, localized, status_text, t
from theme import make_label
from widgets import ArtCard, Backdrop, ElidedLabel, NavButton, ParamSlider, ToggleSwitch

INSTALLABLE_EXTS = (".dll", ".zip") + PAK_EXTS

ROOM_PRESETS = [
    ("bar", t("Bar principale"), t("Bancone, sgabelli e la sala dove si gioca"), "F7"),
    ("toilet", t("Bagno"), t("Specchio, quadri e porta del bagno"), ""),
    ("fam_room", t("Stanza di Fam"), t("Il retro: documenti, memo e divano"), ""),
    ("entrance", t("Ingresso"), t("La porta del locale, con la sala davanti"), ""),
    ("counter", t("Dietro il bancone"), t("Mensole e grammofono, dal lato di Fam"), ""),
    ("toggle_collision", t("NoClip giocatore"), t("Attraversa muri e porte; E e Q per salire e scendere"), "F8"),
]
ROOM_CYCLE = ["bar", "toilet", "fam_room", "entrance"]

FAM_LINES_IDLE = [
    t("Il bancone è pronto, Darling. Manchi solo tu."),
    t("Avvia il gioco e ti mostro ogni angolo del locale."),
    t("Un altro giro? Prima però apri il gioco."),
]
FAM_LINES_LIVE = [
    t("Dove vuoi andare stasera? Scegli una stanza."),
    t("Prendi la camera e guardati intorno. Io aspetto qui."),
    t("Ogni porta si apre, se sai dove cercare."),
]
FAM_LINES_CLICK = [
    t("Ehi! Le mani sul bancone, Darling."),
    t("Un brindisi a te. Solo uno, però."),
    t("Mi stai fissando? Scegli una stanza, piuttosto."),
    t("Ancora? Va bene, l'ultimo giro lo offro io."),
]
FAM_LINE_PLAY = t("Vado ad aprire il locale.")
FAM_LINE_MOD = t("Una mod nuova? Vediamo cosa sa fare.")

PAGE_BACKGROUNDS = ["bg_home.jpg", "bg_mods.jpg", "bg_freecam.jpg", "bg_rooms.jpg", "bg_logs.jpg"]


class IPCWorker(QObject):
    """Runs Named Pipe requests off the GUI thread."""

    state_received = Signal(object)

    def __init__(self, ipc: GameIPCClient) -> None:
        super().__init__()
        self.ipc = ipc

    def poll_state(self) -> None:
        self.state_received.emit(self.ipc.send_command({"cmd": "get_state"}))

    def send(self, payload: dict[str, Any]) -> None:
        self.state_received.emit(self.ipc.send_command(payload))


def hline() -> QFrame:
    f = QFrame()
    f.setObjectName("Divider")
    return f


def vline() -> QFrame:
    f = QFrame()
    f.setObjectName("VDivider")
    return f


def add_section(layout: QVBoxLayout, title: str, caption: str = "", trailing: Optional[QWidget] = None) -> None:
    """Section break: space, hairline, small caps title. No box around the content."""
    layout.addSpacing(26)
    layout.addWidget(hline())
    layout.addSpacing(12)
    row = QHBoxLayout()
    row.setSpacing(10)
    row.addWidget(make_label(title.upper(), "SectionTitle"))
    row.addStretch(1)
    if caption:
        row.addWidget(make_label(caption, "Caption"))
    if trailing is not None:
        row.addWidget(trailing)
    layout.addLayout(row)
    layout.addSpacing(12)


def item_icon(name: str, size: int = 36) -> QLabel:
    lbl = QLabel()
    lbl.setFixedSize(size + 4, size + 4)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pm = QPixmap(T.asset(name))
    if not pm.isNull():
        lbl.setPixmap(pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
    return lbl


def button(text: str, glyph: str = "", role: str = "", on_click: Optional[Callable[[], None]] = None, tooltip: str = "") -> QPushButton:
    btn = QPushButton(text)
    if role:
        btn.setObjectName(role)
    if glyph:
        color = "#FFFFFF" if role == "Primary" else (T.DANGER if role in ("Danger", "TextDanger") else T.TEXT)
        btn.setIcon(T.glyph_icon(glyph, color))
        btn.setIconSize(QSize(15, 15))
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if tooltip:
        btn.setToolTip(tooltip)
    if on_click:
        btn.clicked.connect(lambda _checked=False: on_click())
    return btn


def keycap(text: str) -> QLabel:
    lbl = make_label(text, "KeyCap")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setMinimumWidth(30)
    lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return lbl


def page_header(eyebrow: str, title: str, lead: str) -> QHBoxLayout:
    col = QVBoxLayout()
    col.setSpacing(4)
    col.addWidget(make_label(eyebrow.upper(), "Eyebrow"))
    title_lbl = make_label(title, "Title")
    # Amarante's descenders (p, g, q) sit below the line box: leave room so they aren't cut.
    title_lbl.setContentsMargins(0, 0, 0, title_lbl.fontMetrics().descent() // 2)
    col.addWidget(title_lbl)
    lead_lbl = make_label(lead, "Lead", wrap=True)
    lead_lbl.setMaximumWidth(620)
    col.addWidget(lead_lbl)
    # The lead's max width would otherwise make the layout centre the whole block.
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.addLayout(col, 1)
    row.addStretch(0)
    return row


def styled_table(headers: list[str]) -> QTableWidget:
    tbl = QTableWidget(0, len(headers))
    tbl.setHorizontalHeaderLabels([h.upper() for h in headers])
    tbl.setAlternatingRowColors(True)
    tbl.setShowGrid(False)
    tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tbl.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tbl.verticalHeader().setVisible(False)
    tbl.verticalHeader().setDefaultSectionSize(40)
    tbl.horizontalHeader().setHighlightSections(False)
    tbl.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    tbl.setMinimumHeight(260)
    tbl.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return tbl


def table_item(text: str, color: Optional[str] = None) -> QTableWidgetItem:
    it = QTableWidgetItem(text)
    if color:
        it.setForeground(QColor(color))
    return it


def scroll_page(content: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    area.viewport().setAutoFillBackground(False)
    content.setAutoFillBackground(False)
    area.setWidget(content)
    return area


class TitleBar(QWidget):
    def __init__(self, window: "ModManagerWindow") -> None:
        super().__init__()
        self._win = window
        self.setObjectName("TitleBar")
        self.setFixedHeight(34)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 0, 0)
        lay.setSpacing(10)

        icon = QLabel()
        pm = QPixmap(T.asset("app.png"))
        if not pm.isNull():
            icon.setPixmap(pm.scaled(18, 18, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        lay.addWidget(icon)
        title = QLabel("PUKEY GODDESS SHOT TRICK  ·  MOD MANAGER")
        title.setObjectName("TitleBarText")
        title.setFont(T.font(T.FONT_LABEL, 8.5, spacing=2.0))
        lay.addWidget(title)
        lay.addWidget(make_label(t("·  NON UFFICIALE"), "Disclaimer"))
        lay.addStretch(1)

        self.btn_pin = QPushButton(T.ICON_PIN)
        self.btn_pin.setObjectName("TitleBtn")
        self.btn_pin.setCheckable(True)
        self.btn_pin.setToolTip(t("Sempre in primo piano"))
        self.btn_pin.toggled.connect(window.set_always_on_top)
        btn_min = QPushButton(T.ICON_MIN)
        btn_min.setObjectName("TitleBtn")
        btn_min.clicked.connect(window.showMinimized)
        self.btn_max = QPushButton(T.ICON_MAX)
        self.btn_max.setObjectName("TitleBtn")
        self.btn_max.clicked.connect(self.toggle_max)
        btn_close = QPushButton(T.ICON_CLOSE)
        btn_close.setObjectName("TitleBtnClose")
        btn_close.clicked.connect(window.close)
        for b in (self.btn_pin, btn_min, self.btn_max, btn_close):
            lay.addWidget(b)

    def toggle_max(self) -> None:
        if self._win.isMaximized():
            self._win.showNormal()
            self.btn_max.setText(T.ICON_MAX)
        else:
            self._win.showMaximized()
            self.btn_max.setText(T.ICON_RESTORE)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._win.windowHandle():
            self._win.windowHandle().startSystemMove()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_max()


class ModIPCWorker(QObject):
    """Talks to the named pipes of added mods, off the GUI thread."""

    reply = Signal(str, object)

    def __init__(self) -> None:
        super().__init__()
        self._clients: dict[str, GameIPCClient] = {}

    def send(self, pipe: str, payload: dict[str, Any]) -> None:
        client = self._clients.setdefault(pipe, GameIPCClient("\\\\.\\pipe\\" + pipe))
        self.reply.emit(pipe, client.send_command(payload))

    def close_all(self) -> None:
        for client in self._clients.values():
            client.close()


class ModPage(QWidget):
    """A sidebar page described by a mod's .manager.json, drawn with the app's own controls.

    Supported controls: toggle, slider, button, value (live read-only number/text),
    keys (key caps with a label) and text. Values are bound by control id to the
    "values" object the mod returns.
    """

    def __init__(self, window: "ModManagerWindow", entry: ModEntry) -> None:
        super().__init__()
        self.window_ = window
        self.manifest = entry.manifest or {}
        self.pipe = self.manifest["pipe"]
        self.connected = False
        self._toggles: dict[str, ToggleSwitch] = {}
        self._sliders: dict[str, ParamSlider] = {}
        self._values: dict[str, QLabel] = {}
        self._interactive: list[QWidget] = []

        page = self.manifest.get("page", {})
        name = localized(self.manifest.get("name"), entry.name)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 32, 40, 28)
        lay.setSpacing(18)
        header = QHBoxLayout()
        header.addLayout(page_header(
            localized(page.get("eyebrow"), t("Mod aggiunte da te")),
            localized(page.get("title"), name),
            localized(page.get("description")),
        ), 1)
        lay.addLayout(header)
        self.lbl_status = make_label("", "Caption", wrap=True)
        lay.addWidget(self.lbl_status)

        for section in page.get("sections", []):
            add_section(lay, localized(section.get("title"), name))
            buttons: Optional[QHBoxLayout] = None
            for control in section.get("controls", []):
                kind = control.get("type")
                cid = str(control.get("id", ""))
                label = localized(control.get("label"), cid)
                if kind == "button":
                    if buttons is None:
                        buttons = QHBoxLayout()
                        buttons.setSpacing(8)
                        lay.addLayout(buttons)
                    b = button(label, on_click=lambda c=cid: self.send({"cmd": "press", "id": c}))
                    buttons.addWidget(b)
                    self._interactive.append(b)
                    continue
                if buttons is not None:
                    buttons.addStretch(1)
                    buttons = None
                if kind == "toggle":
                    row = QHBoxLayout()
                    text = QVBoxLayout()
                    text.setSpacing(1)
                    text.addWidget(make_label(label, "Body"))
                    caption = localized(control.get("caption"))
                    if caption:
                        text.addWidget(make_label(caption, "Caption", wrap=True))
                    row.addLayout(text, 1)
                    sw = ToggleSwitch()
                    sw.toggled.connect(lambda checked, c=cid: self.send({"cmd": "set", "id": c, "value": checked}))
                    row.addWidget(sw)
                    lay.addLayout(row)
                    self._toggles[cid] = sw
                    self._interactive.append(sw)
                elif kind == "slider":
                    lo = float(control.get("min", 0))
                    hi = float(control.get("max", 100))
                    ps = ParamSlider(cid, label, lo, hi, lo, int(control.get("decimals", 0)), str(control.get("suffix", "")))
                    ps.value_changed.connect(lambda k, v: self.send({"cmd": "set", "id": k, "value": v}))
                    lay.addWidget(ps)
                    self._sliders[cid] = ps
                    self._interactive.append(ps)
                elif kind == "value":
                    col = QVBoxLayout()
                    col.setSpacing(2)
                    col.addWidget(make_label(label.upper(), "StatLabel"))
                    value = make_label("—", "StatValue")
                    col.addWidget(value)
                    lay.addLayout(col)
                    self._values[cid] = value
                elif kind == "keys":
                    row = QHBoxLayout()
                    row.setSpacing(6)
                    for key in control.get("keys", [])[:6]:
                        row.addWidget(keycap(str(key)))
                    row.addSpacing(6)
                    row.addWidget(make_label(label, "Body"))
                    row.addStretch(1)
                    lay.addLayout(row)
                elif kind == "text":
                    lay.addWidget(make_label(localized(control.get("text"), label), "Body", wrap=True))
            if buttons is not None:
                buttons.addStretch(1)
        lay.addStretch(1)
        self.set_connected(False)

    def send(self, payload: dict[str, Any]) -> None:
        if self.connected:
            self.window_.req_mod.emit(self.pipe, payload)

    def poll(self) -> None:
        self.window_.req_mod.emit(self.pipe, {"cmd": "get_state"})

    def set_connected(self, connected: bool) -> None:
        self.connected = connected
        for w in self._interactive:
            w.setEnabled(connected)
        if connected:
            self.lbl_status.setText("")
        elif self.window_.last_state is None:
            self.lbl_status.setText(t("Avvia il gioco per usare questa pagina: comunica con la mod mentre il gioco è aperto."))
        else:
            self.lbl_status.setText(t("La mod non risponde. È attiva e il gioco è stato riavviato dopo l'installazione?"))

    def apply(self, reply: Optional[dict[str, Any]]) -> None:
        ok = bool(reply and reply.get("ok"))
        if ok != self.connected:
            self.set_connected(ok)
        if not ok:
            for value in self._values.values():
                value.setText("—")
            return
        values = reply.get("values", {}) if isinstance(reply.get("values"), dict) else {}
        for cid, sw in self._toggles.items():
            if cid in values:
                sw.set_checked_silent(bool(values[cid]))
        for cid, ps in self._sliders.items():
            if isinstance(values.get(cid), (int, float)):
                ps.set_value_silent(float(values[cid]))
        for cid, lbl in self._values.items():
            if cid in values:
                lbl.setText(str(values[cid]))


class FamPlayer(QLabel):
    """Fam on the Home page: an idle loop, a new expression or small gesture every few
    seconds, and reactions to what happens in the app. Clips come from the user's
    Digital Artbook (built into the local cache); missing ones are simply skipped."""

    clicked = Signal()

    EXPRESSIONS = [f"standby_a{i:02d}" for i in range(2, 16)] + ["standby_a_blink"]
    GESTURES = ["cheers_a", "shuffle_a", "shuffle_b", "standby_b01", "drink_a1"]
    CLICK_REACTIONS = ["cheers_a", "standby_b02", "victory_b", "shuffle_b", "bow"]
    SIZE = QSize(528, 453)

    def __init__(self) -> None:
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(self.SIZE)
        self._movies: dict[str, QMovie] = {}
        self._current = ""
        self._busy = False
        self._watched: Optional[QMovie] = None  # clip whose last frame we wait for
        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.timeout.connect(self._idle_variation)
        self.play_loop("idle")

    def _movie(self, name: str) -> Optional[QMovie]:
        if name in self._movies:
            return self._movies[name]
        path = Path(T.asset(f"fam_{name}.webp"))
        if not path.is_file():
            return None
        movie = QMovie(str(path))
        movie.setCacheMode(QMovie.CacheMode.CacheAll)
        movie.setScaledSize(self.SIZE)
        self._movies[name] = movie
        return movie

    def _show(self, name: str) -> Optional[QMovie]:
        movie = self._movie(name)
        if movie is None:
            return None
        old = self._movies.get(self._current)
        if old is not None and old is not movie:
            old.stop()
        self._unwatch()
        self._current = name
        self.setMovie(movie)
        movie.jumpToFrame(0)
        movie.start()
        return movie

    def play_loop(self, name: str) -> None:
        self._busy = False
        self._show(name)
        self._schedule_idle()

    def play_once(self, name: str) -> bool:
        """Plays a clip once, then returns to the idle loop. False if the clip isn't ready."""
        movie = self._show(name)
        if movie is None:
            return False
        self._busy = True
        self._idle_timer.stop()
        movie.frameChanged.connect(self._on_frame)
        self._watched = movie
        return True

    def _unwatch(self) -> None:
        if self._watched is not None:
            self._watched.frameChanged.disconnect(self._on_frame)
            self._watched = None

    def react(self, choices: list[str]) -> None:
        ready = [c for c in choices if Path(T.asset(f"fam_{c}.webp")).is_file()]
        if ready:
            self.play_once(random.choice(ready))

    def _on_frame(self, frame: int) -> None:
        movie = self._movies.get(self._current)
        if movie is None or frame < movie.frameCount() - 1:
            return
        self._unwatch()
        QTimer.singleShot(max(movie.nextFrameDelay(), 40), lambda: self.play_loop("idle"))

    def _schedule_idle(self) -> None:
        self._idle_timer.start(random.randint(6000, 12000))

    def _idle_variation(self) -> None:
        if self._busy or not self.isVisible():
            self._schedule_idle()
            return
        pool = self.EXPRESSIONS if random.random() < 0.7 else self.GESTURES
        self.react(pool)
        if not self._busy:
            self._schedule_idle()

    def set_active(self, active: bool) -> None:
        """Pauses the animation while the Home page isn't shown."""
        movie = self._movies.get(self._current)
        if movie is not None:
            movie.setPaused(not active)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class ModManagerWindow(QWidget):
    req_poll = Signal()
    req_send = Signal(dict)
    req_mod = Signal(str, dict)

    def __init__(self, game_root: Path) -> None:
        super().__init__()
        self.game_root = game_root
        self.service = ModService(game_root)
        self.ipc = GameIPCClient()
        self.last_state: Optional[dict[str, Any]] = None
        self._cached_mods: list[ModEntry] = []
        self._cached_landmarks: list[dict[str, Any]] = []
        self._sublevels_sig = ""
        self._landmarks_sig = ""
        self._room_cycle = 0
        self._page_anim: Optional[QPropertyAnimation] = None
        self.art_ready = T.has_art()

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setWindowTitle("PUKEY GODDESS SHOT TRICK — Mod Manager")
        self.setWindowIcon(QIcon(T.asset("app.ico")))
        self.setObjectName("WindowRoot")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAcceptDrops(True)
        self.resize(1320, 820)
        self.setMinimumSize(980, 640)

        self._ipc_thread = QThread(self)
        self._ipc_worker = IPCWorker(self.ipc)
        self._ipc_worker.moveToThread(self._ipc_thread)
        self.req_poll.connect(self._ipc_worker.poll_state)
        self.req_send.connect(self._ipc_worker.send)
        self._ipc_worker.state_received.connect(self._on_game_state)
        self._ipc_thread.start()

        # Pages added by mods (see ModPage): one thread for all their pipes.
        self.mod_pages: list[tuple[ModPage, NavButton, QScrollArea]] = []
        self._mod_thread = QThread(self)
        self._mod_worker = ModIPCWorker()
        self._mod_worker.moveToThread(self._mod_thread)
        self.req_mod.connect(self._mod_worker.send)
        self._mod_worker.reply.connect(self._on_mod_reply)
        self._mod_thread.start()

        self._build_ui()
        self._refresh_mods()
        self._refresh_bookmarks_table()
        self._refresh_logs()
        self._set_disconnected_ui()

        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self.req_poll.emit)
        self._poll_timer.start(250)

        self._mod_poll_timer = QTimer(self)
        self._mod_poll_timer.timeout.connect(self._poll_visible_mod_page)
        self._mod_poll_timer.start(500)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(lambda: self.lbl_toast.setText(""))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_controls_grid"):
            self._layout_controls(3 if self.width() >= 1280 else 2)
        if hasattr(self, "_fam_widgets"):
            show = self.art_ready and self.width() >= 1180
            for wdg in self._fam_widgets:
                wdg.setVisible(show)

    def closeEvent(self, event) -> None:
        self._poll_timer.stop()
        self._mod_poll_timer.stop()
        self.ipc.close()
        self._ipc_thread.quit()
        self._ipc_thread.wait(1000)
        self._mod_thread.quit()
        self._mod_thread.wait(1000)
        super().closeEvent(event)

    # ------------------------------------------------------------------ layout
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)
        self.title_bar = TitleBar(self)
        root.addWidget(self.title_bar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())

        self.backdrop = Backdrop()
        content = QVBoxLayout(self.backdrop)
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        self.stack = QStackedWidget()
        for builder in (self._build_home, self._build_mods, self._build_freecam, self._build_rooms, self._build_logs):
            self.stack.addWidget(scroll_page(builder()))
        content.addWidget(self.stack, 1)
        content.addWidget(self._build_footer())
        body.addWidget(self.backdrop, 1)
        root.addLayout(body, 1)

        self.nav_buttons[0].setChecked(True)
        self.backdrop.set_image(PAGE_BACKGROUNDS[0])

    def _build_sidebar(self) -> QWidget:
        side = QWidget()
        side.setObjectName("Sidebar")
        side.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        side.setFixedWidth(232)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(0, 26, 0, 18)
        lay.setSpacing(2)

        logo = QVBoxLayout()
        logo.setContentsMargins(24, 0, 20, 0)
        logo.setSpacing(0)
        top = QLabel("Pukey Goddess")
        top.setObjectName("LogoTop")
        top.setFont(T.font(T.FONT_HEADING, 21))
        bottom = QLabel("SHOT TRICK")
        bottom.setObjectName("LogoBottom")
        bottom.setFont(T.font(T.FONT_LABEL, 12, spacing=7.0))
        sub = make_label("MOD MANAGER", "StatLabel")
        logo.addWidget(top)
        logo.addWidget(bottom)
        logo.addSpacing(6)
        logo.addWidget(sub)
        lay.addLayout(logo)
        lay.addSpacing(28)

        self.nav_buttons: list[NavButton] = []
        entries = [
            (t("Home"), "nav_home"),
            (t("Mod"), "nav_mods"),
            ("Free Cam", "nav_freecam"),
            (t("Stanze"), "nav_rooms"),
            (t("Diagnostica"), "nav_logs"),
        ]
        for idx, (label, icon) in enumerate(entries):
            nb = NavButton(label, icon)
            nb.clicked.connect(lambda _c=False, i=idx: self._go_to_page(i))
            self.nav_buttons.append(nb)
            lay.addWidget(nb)

        self.mod_nav_label = make_label(t("MOD"), "StatLabel")
        self.mod_nav_label.setContentsMargins(24, 22, 20, 8)
        self.mod_nav_label.hide()
        lay.addWidget(self.mod_nav_label)
        self.mod_nav_layout = QVBoxLayout()
        self.mod_nav_layout.setSpacing(2)
        lay.addLayout(self.mod_nav_layout)

        lay.addStretch(1)
        lang_row = QHBoxLayout()
        lang_row.setContentsMargins(24, 0, 20, 12)
        lang_row.setSpacing(10)
        lang_row.addWidget(make_label(t("Lingua").upper(), "StatLabel"))
        lang_seg, self.lang_group = self._segmented([("IT", "it"), ("EN", "en")])
        self.lang_group.button(0 if LANG == "it" else 1).setChecked(True)
        self.lang_group.idClicked.connect(self._on_language_changed)
        lang_row.addWidget(lang_seg)
        lang_row.addStretch(1)
        lay.addLayout(lang_row)
        info = QVBoxLayout()
        info.setContentsMargins(24, 0, 20, 0)
        info.setSpacing(4)
        info.addWidget(make_label(t("Mod fan-made, non affiliata\na Alliance Arts."), "Caption", wrap=True))
        info.addWidget(make_label(t("Gioco 1.0.1 · Unreal Engine 5.8"), "Caption"))
        lay.addLayout(info)
        return side

    def _build_footer(self) -> QWidget:
        foot = QFrame()
        foot.setObjectName("Footer")
        foot.setFixedHeight(78)
        lay = QHBoxLayout(foot)
        lay.setContentsMargins(28, 0, 6, 0)
        lay.setSpacing(14)

        # One quiet line: which map is loaded and the last thing the mod did.
        # The play button already says whether the game is running.
        self.lbl_conn = make_label(t("Gioco non avviato"), "Body")
        self.lbl_world = make_label("", "Caption")
        lay.addWidget(self.lbl_conn)
        lay.addWidget(self.lbl_world)
        lay.addSpacing(18)
        self.lbl_toast = make_label("", "Lead")
        self.lbl_toast.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        lay.addWidget(self.lbl_toast, 1)

        steam_col = QHBoxLayout()
        steam_col.setSpacing(8)
        steam_col.addWidget(make_label(t("Avvia con Steam"), "Caption"))
        self.sw_steam = ToggleSwitch()
        self.sw_steam.set_checked_silent(bool(self.service.config.get("launch_via_steam", True)))
        self.sw_steam.toggled.connect(self._on_steam_launch_toggled)
        self.sw_steam.setToolTip(t("Consigliato: mantiene Steam Input e gli achievement"))
        steam_col.addWidget(self.sw_steam)
        lay.addLayout(steam_col)
        lay.addSpacing(6)

        self.btn_play = QPushButton(t("GIOCA"))
        self.btn_play.setObjectName("PlayButton")
        self.btn_play.setIcon(T.glyph_icon(T.ICON_PLAY, "#FFFFFF", 18))
        self.btn_play.setIconSize(QSize(18, 18))
        self.btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_play.setMinimumWidth(190)
        self.btn_play.clicked.connect(self._on_launch_game)
        lay.addWidget(self.btn_play)

        grip_col = QVBoxLayout()
        grip_col.addStretch(1)
        grip_col.addWidget(QSizeGrip(foot), 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        lay.addLayout(grip_col)
        return foot

    def _page_container(self) -> tuple[QWidget, QVBoxLayout]:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(40, 32, 40, 28)
        lay.setSpacing(18)
        return w, lay

    # -------------------------------------------------------------- home page
    def _build_home(self) -> QWidget:
        w, lay = self._page_container()
        row = QHBoxLayout()
        row.setSpacing(32)

        left = QVBoxLayout()
        left.setSpacing(0)
        left.addLayout(page_header(
            t("Benvenuto al bancone"),
            t("Free Cam & Stanze"),
            t("Stacca la camera, salta da una stanza all'altra del locale e gestisci le mod senza uscire dal gioco."),
        ))
        left.addSpacing(24)

        stats = QHBoxLayout()
        stats.setSpacing(22)
        self.stat_game = self._stat(stats, t("GIOCO"))
        stats.addWidget(vline())
        self.stat_core = self._stat(stats, t("FREE CAM & STANZE"))
        stats.addWidget(vline())
        self.stat_mods = self._stat(stats, t("MOD AGGIUNTE"))
        stats.addStretch(1)
        left.addLayout(stats)

        add_section(left, t("Comandi rapidi"), t("Con il gioco aperto"))
        fc_row = QHBoxLayout()
        fc_text = QVBoxLayout()
        fc_text.setSpacing(2)
        fc_text.addWidget(make_label("Free Cam", "ModName"))
        fc_text.addWidget(make_label(t("Muovi la camera dove vuoi con WASD e mouse."), "Caption"))
        fc_row.addLayout(fc_text, 1)
        fc_row.addWidget(keycap("F5"))
        fc_row.addSpacing(10)
        self.home_fc_switch = ToggleSwitch(large=True)
        self.home_fc_switch.toggled.connect(self._on_freecam_switch)
        fc_row.addWidget(self.home_fc_switch)
        left.addLayout(fc_row)
        left.addSpacing(14)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addWidget(button(t("Prossima stanza"), T.ICON_CYCLE, on_click=self._cycle_room, tooltip=t("Bar → Bagno → Stanza di Fam → Opening (F7)")))
        actions.addWidget(button(t("NoClip giocatore"), T.ICON_GHOST, on_click=lambda: self._select_room("toggle_collision"), tooltip="F8"))
        actions.addWidget(button(t("Scansiona mondo"), T.ICON_SCAN, on_click=lambda: self._send_ipc({"cmd": "scan_world"})))
        actions.addStretch(1)
        left.addLayout(actions)

        add_section(left, t("Tasti in gioco"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(12)
        for i, (k, desc) in enumerate([
            ("F5", t("Free Cam on/off")),
            ("F6", t("Mouse-look continuo")),
            ("F7", t("Prossima stanza")),
            ("F8", t("NoClip giocatore")),
            ("T", t("Porta il giocatore alla camera")),
            ("R", t("Riallinea la camera")),
        ]):
            cell = QHBoxLayout()
            cell.setSpacing(10)
            cell.addWidget(keycap(k))
            cell.addWidget(make_label(desc, "Body"))
            cell.addStretch(1)
            grid.addLayout(cell, i // 2, i % 2)
        left.addLayout(grid)
        left.addStretch(1)
        row.addLayout(left, 11)

        right = QVBoxLayout()
        right.setSpacing(6)
        right.addStretch(1)
        self.fam_movie_lbl = FamPlayer()
        self.fam_movie_lbl.clicked.connect(self._on_fam_clicked)
        right.addWidget(self.fam_movie_lbl, 0, Qt.AlignmentFlag.AlignHCenter)
        speaker = make_label("FEMME SOULE", "Speaker")
        speaker.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.lbl_fam_line = make_label(random.choice(FAM_LINES_IDLE), "Dialogue", wrap=True)
        # No alignment flag on the layout item: a wrapped label needs the full column
        # width to compute its height, otherwise the line gets cut.
        self.lbl_fam_line.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.lbl_fam_line.setMinimumHeight(self.lbl_fam_line.fontMetrics().lineSpacing() * 2 + 4)
        self.lbl_fam_line.setContentsMargins(24, 0, 24, 0)
        right.addWidget(speaker)
        right.addWidget(self.lbl_fam_line)
        self._fam_widgets = (self.fam_movie_lbl, speaker, self.lbl_fam_line)
        for wdg in self._fam_widgets:
            wdg.setVisible(self.art_ready)
        row.addLayout(right, 9)

        lay.addLayout(row, 1)
        return w

    def _stat(self, parent: QHBoxLayout, label: str) -> QLabel:
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(make_label(label, "StatLabel"))
        value = make_label("—", "StatValue")
        col.addWidget(value)
        parent.addLayout(col)
        return value

    # --------------------------------------------------------------- mods page
    def _build_mods(self) -> QWidget:
        w, lay = self._page_container()
        top = QHBoxLayout()
        top.addLayout(page_header(
            t("Gestione"),
            t("Mod"),
            t("Le DLL partono con il loader all'avvio del gioco. Gli archivi .pak, .utoc e .ucas vanno in Content/Paks/~mods."),
        ), 1)
        top_actions = QHBoxLayout()
        top_actions.setSpacing(8)
        top_actions.addWidget(button(t("Apri cartella"), T.ICON_FOLDER, on_click=lambda: os.startfile(str(self.game_root / "Mods"))))
        top_actions.addWidget(button(t("Installa mod"), T.ICON_ADD, "Primary", self._on_install_mod))
        top.addLayout(top_actions)
        top.setAlignment(top_actions, Qt.AlignmentFlag.AlignBottom)
        lay.addLayout(top)

        add_section(lay, t("Loader"))
        lrow = QHBoxLayout()
        lrow.setSpacing(14)
        lrow.addWidget(item_icon("loader.png"))
        ltext = QVBoxLayout()
        ltext.setSpacing(2)
        ltext.addWidget(make_label(t("Loader"), "ModName"))
        ltext.addWidget(make_label(t("version.dll · avvia Free Cam & Stanze e le mod che aggiungi"), "Caption"))
        self.lbl_loader_status = make_label("", "Caption")
        ltext.addWidget(self.lbl_loader_status)
        lrow.addLayout(ltext, 1)
        lrow.addWidget(make_label(t("Attivo all'avvio del gioco"), "Body"))
        self.sw_loader = ToggleSwitch()
        self.sw_loader.toggled.connect(self._on_loader_enabled_toggled)
        lrow.addWidget(self.sw_loader)
        lrow.addSpacing(12)
        self.btn_toggle_proxy = button("", on_click=self._on_toggle_proxy_install)
        lrow.addWidget(self.btn_toggle_proxy)
        lay.addLayout(lrow)

        self.lbl_mods_count = make_label("", "Caption")
        add_section(lay, t("Mod aggiunte da te"), trailing=self.lbl_mods_count)
        self.mod_list = QVBoxLayout()
        self.mod_list.setSpacing(0)
        lay.addLayout(self.mod_list)

        lay.addSpacing(6)
        self.lbl_drop = make_label(t("Trascina file .dll, .pak, .utoc, .ucas o .zip sulla finestra per installarli."), "Caption")
        lay.addWidget(self.lbl_drop)
        lay.addStretch(1)
        self._update_loader_ui()
        return w

    def _mod_row(self, entry: ModEntry, last: bool) -> QWidget:
        holder = QWidget()
        outer = QVBoxLayout(holder)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        row = QHBoxLayout()
        row.setContentsMargins(0, 12, 0, 12)
        row.setSpacing(14)
        row.addWidget(item_icon("mod_dll.png" if entry.kind == "DLL" else "mod_pak.png"))

        kb = entry.size_bytes / 1024.0
        size = f"{kb / 1024.0:.1f} MB" if kb >= 1024 else f"{kb:.0f} KB"
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(make_label(entry.name, "ModName"))
        text.addWidget(make_label(f"{entry.kind} · {size}  —  {entry.description}", "Caption", wrap=True))
        row.addLayout(text, 1)

        row.addWidget(make_label(t("Attiva") if entry.enabled else t("Disattivata"), "Caption"))
        sw = ToggleSwitch()
        sw.set_checked_silent(entry.enabled)
        sw.toggled.connect(lambda checked, e=entry: self._on_mod_toggle(e, checked))
        row.addWidget(sw)
        rm = button(t("Rimuovi"), role="TextDanger", on_click=lambda e=entry: self._on_remove_mod(e))
        rm.setToolTip(t("Elimina i file della mod"))
        row.addWidget(rm)
        outer.addLayout(row)
        if not last:
            outer.addWidget(hline())
        return holder

    # ------------------------------------------------------------ freecam page
    def _build_freecam(self) -> QWidget:
        w, lay = self._page_container()
        top = QHBoxLayout()
        top.addLayout(page_header(
            t("Camera libera"),
            "Free Cam",
            t("I valori cambiano subito in gioco: puoi tenere questa finestra accanto al gioco e regolarli mentre ti muovi."),
        ), 1)
        state = QHBoxLayout()
        state.setSpacing(14)
        stext = QVBoxLayout()
        stext.setSpacing(2)
        stext.addWidget(make_label(t("STATO"), "StatLabel"))
        self.lbl_fc_state = make_label(t("Disattivata"), "StatValue")
        stext.addWidget(self.lbl_fc_state)
        state.addLayout(stext)
        self.fc_switch = ToggleSwitch(large=True)
        self.fc_switch.toggled.connect(self._on_freecam_switch)
        state.addWidget(self.fc_switch)
        top.addLayout(state)
        top.setAlignment(state, Qt.AlignmentFlag.AlignBottom)
        lay.addLayout(top)

        cols = QHBoxLayout()
        cols.setSpacing(48)
        left = QVBoxLayout()
        left.setSpacing(16)
        add_section(left, t("Parametri"))
        self.param_sliders: dict[str, ParamSlider] = {}
        for key, label, lo, hi, val, dec, suf in [
            ("move_speed", t("Velocità"), 20, 2000, 320, 0, ""),
            ("boost_mult", t("Turbo (Shift)"), 1.0, 10.0, 3.0, 1, "×"),
            ("mouse_sensitivity", t("Sensibilità mouse"), 0.02, 1.0, 0.18, 2, ""),
            ("fov", t("Campo visivo"), 15, 140, 90, 0, "°"),
            ("roll", t("Inclinazione (roll)"), -180, 180, 0, 0, "°"),
        ]:
            ps = ParamSlider(key, label, lo, hi, val, dec, suf)
            ps.value_changed.connect(lambda k, v: self._send_ipc({"cmd": "set_freecam", k: v}, quiet=True))
            self.param_sliders[key] = ps
            left.addWidget(ps)
        left.addSpacing(4)
        self.sw_lock_input = self._switch_row(left, t("Blocca il giocatore"), t("Il personaggio resta fermo mentre muovi la camera"))
        self.sw_lock_input.set_checked_silent(True)
        self.sw_mouse_lock = self._switch_row(left, t("Mouse-look continuo (F6)"), t("Ruota la visuale senza tenere premuto il tasto destro"))
        self.sw_lock_input.toggled.connect(self._on_freecam_flags_changed)
        self.sw_mouse_lock.toggled.connect(self._on_freecam_flags_changed)
        cols.addLayout(left, 3)

        right = QVBoxLayout()
        right.setSpacing(12)
        add_section(right, t("Telemetria"), t("In tempo reale"))
        self.lbl_cam_xyz = self._tele_row(right, t("CAMERA"))
        self.lbl_cam_rot = self._tele_row(right, t("ROTAZIONE"))
        self.lbl_cam_fov = self._tele_row(right, t("CAMPO VISIVO"))
        self.lbl_player_xyz = self._tele_row(right, t("GIOCATORE"))
        add_section(right, t("Azioni"))
        for text_, glyph, cb, tip in [
            (t("Riallinea alla camera di gioco"), T.ICON_RESET, lambda: self._send_ipc({"cmd": "reset_freecam"}), "R"),
            (t("Porta il giocatore qui"), T.ICON_PERSON, lambda: self._send_ipc({"cmd": "teleport_player_to_cam"}), "T"),
            (t("Salva posizione come segnalibro"), T.ICON_SAVE, self._on_save_bookmark, ""),
        ]:
            b = button(text_, glyph, on_click=cb, tooltip=tip)
            b.setStyleSheet("text-align: left; padding-left: 12px;")
            right.addWidget(b)
        right.addStretch(1)
        cols.addLayout(right, 2)
        lay.addLayout(cols)

        add_section(lay, t("Controlli"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(28)
        grid.setVerticalSpacing(12)
        self._controls_grid = grid
        self._controls_cells: list[QHBoxLayout] = []
        for keys, desc in [
            (["W", "A", "S", "D"], t("Muovi")),
            (["E", "Q"], t("Sali / scendi")),
            ([t("Tasto destro")], t("Ruota la visuale")),
            (["←", "↑", "↓", "→"], t("Ruota con le frecce")),
            (["Shift", "Alt"], t("Turbo / precisione")),
            (["Z", "X", "C"], t("Roll sx / dx / azzera")),
            (["+", "−"], t("Zoom")),
            (["R"], t("Riallinea")),
            (["T"], t("Porta il giocatore qui")),
        ]:
            cell = QHBoxLayout()
            cell.setSpacing(5)
            for k in keys:
                cell.addWidget(keycap(k))
            cell.addSpacing(6)
            cell.addWidget(make_label(desc, "Body"))
            cell.addStretch(1)
            self._controls_cells.append(cell)
        self._controls_cols = 0
        self._layout_controls(3)
        lay.addLayout(grid)
        lay.addStretch(1)
        return w

    def _layout_controls(self, cols: int) -> None:
        if cols == self._controls_cols:
            return
        for cell in self._controls_cells:
            self._controls_grid.removeItem(cell)
        for i, cell in enumerate(self._controls_cells):
            self._controls_grid.addLayout(cell, i // cols, i % cols)
        self._controls_cols = cols

    def _switch_row(self, parent: QVBoxLayout, title: str, caption: str) -> ToggleSwitch:
        row = QHBoxLayout()
        text = QVBoxLayout()
        text.setSpacing(1)
        text.addWidget(make_label(title, "Body"))
        text.addWidget(make_label(caption, "Caption"))
        row.addLayout(text, 1)
        sw = ToggleSwitch()
        row.addWidget(sw)
        parent.addLayout(row)
        return sw

    def _tele_row(self, parent: QVBoxLayout, label: str) -> QLabel:
        row = QHBoxLayout()
        lbl = make_label(label, "StatLabel")
        lbl.setFixedWidth(110)
        row.addWidget(lbl)
        value = make_label("—", "Telemetry")
        row.addWidget(value, 1)
        parent.addLayout(row)
        return value

    # -------------------------------------------------------------- rooms page
    def _build_rooms(self) -> QWidget:
        w, lay = self._page_container()
        top = QHBoxLayout()
        top.addLayout(page_header(
            t("Selezione stanza"),
            t("Stanze"),
            t("Seduto al bancone si attiva la Free Cam nella stanza scelta; in modalità ricerca si sposta il personaggio."),
        ), 1)
        lay.addLayout(top)
        controls = QHBoxLayout()
        controls.setSpacing(10)
        controls.addWidget(make_label(t("CHI SI SPOSTA"), "StatLabel"))
        seg, self.target_group = self._segmented([(t("Giocatore + camera"), "both"), (t("Solo camera"), "freecam"), (t("Solo giocatore"), "player")])
        controls.addWidget(seg)
        controls.addStretch(1)
        controls.addWidget(button(t("Scansiona mondo"), T.ICON_SCAN, "Primary", lambda: self._send_ipc({"cmd": "scan_world"})))
        lay.addLayout(controls)

        grid = QGridLayout()
        grid.setSpacing(14)
        for i, (pid, title, sub, badge) in enumerate(ROOM_PRESETS):
            card = ArtCard(title, sub, f"room_{pid}.jpg", badge)
            card.setMinimumHeight(150)
            card.clicked.connect(lambda _c=False, p=pid: self._select_room(p))
            grid.addWidget(card, i // 3, i % 3)
        lay.addLayout(grid)

        add_section(lay, t("Atmosfera e mappa"))
        arow = QHBoxLayout()
        arow.setSpacing(8)
        for label, pid, icon in [
            (t("Luci partita"), "light_maingame", "atmo_maingame"),
            (t("Ricerca vinta"), "light_search_win", "atmo_win"),
            (t("Ricerca persa"), "light_search_lose", "atmo_lose"),
            (t("Evento 000"), "light_event000", "atmo_event"),
            (t("Originale"), "atmo_reset", "atmo_maingame"),
        ]:
            arow.addWidget(self._icon_button(label, icon, lambda p=pid: self._select_room(p)))
        arow.addStretch(1)
        lay.addLayout(arow)
        lay.addSpacing(8)
        mrow = QHBoxLayout()
        mrow.setSpacing(8)
        for label, mname, icon in [(t("Carica partita"), "LV_Sandbox_MainGame", "map_main"), (t("Torna al titolo"), "Boot", "map_boot")]:
            mrow.addWidget(self._icon_button(label, icon, lambda m=mname: self._send_ipc({"cmd": "open_map", "map_name": m})))
        mrow.addStretch(1)
        lay.addLayout(mrow)

        tabs, self.data_tab_group = self._segmented([(t("Sublevel"), 0), (t("Punti scoperti"), 1), (t("Segnalibri"), 2)])
        add_section(lay, t("Dati dal gioco"), trailing=tabs)
        self.lbl_data_caption = make_label(t("Avvia il gioco per vedere i dati live"), "Caption")
        lay.addWidget(self.lbl_data_caption)
        lay.addSpacing(6)
        self.data_stack = QStackedWidget()
        self.data_stack.addWidget(self._build_sublevels_view())
        self.data_stack.addWidget(self._build_landmarks_view())
        self.data_stack.addWidget(self._build_bookmarks_view())
        self.data_tab_group.idClicked.connect(self.data_stack.setCurrentIndex)
        lay.addWidget(self.data_stack)
        return w

    def _segmented(self, items: list[tuple[str, Any]]) -> tuple[QFrame, QButtonGroup]:
        frame = QFrame()
        frame.setObjectName("SegmentGroup")
        row = QHBoxLayout(frame)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(2)
        group = QButtonGroup(frame)
        group.setExclusive(True)
        for i, (label, data) in enumerate(items):
            b = QPushButton(label)
            b.setObjectName("Segment")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setProperty("value", data)
            group.addButton(b, i)
            row.addWidget(b)
            if i == 0:
                b.setChecked(True)
        return frame, group

    def _icon_button(self, label: str, icon_name: str, on_click: Callable[[], None]) -> QPushButton:
        b = button(label, on_click=on_click)
        pm = QPixmap(T.asset(f"{icon_name}.png"))
        if not pm.isNull():
            b.setIcon(QIcon(pm))
            b.setIconSize(QSize(20, 20))
        return b

    def _build_sublevels_view(self) -> QWidget:
        self.tbl_sublevels = styled_table([t("Sublevel"), t("Caricato"), t("Visibile"), ""])
        hdr = self.tbl_sublevels.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in (1, 2):
            hdr.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.tbl_sublevels.setColumnWidth(3, 210)
        return self.tbl_sublevels

    def _build_landmarks_view(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.txt_landmark_filter = QLineEdit()
        self.txt_landmark_filter.setPlaceholderText(t("Filtra per stanza, oggetto o categoria (es. Toilet, FamRoom, Warp)"))
        self.txt_landmark_filter.textChanged.connect(self._render_landmarks_table)
        lay.addWidget(self.txt_landmark_filter)
        self.tbl_landmarks = styled_table([t("Categoria"), t("Oggetto / punto"), "X", "Y", "Z", ""])
        hdr = self.tbl_landmarks.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for c in (2, 3, 4):
            hdr.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.tbl_landmarks.setColumnWidth(5, 110)
        lay.addWidget(self.tbl_landmarks)
        return w

    def _build_bookmarks_view(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        man = QHBoxLayout()
        man.setSpacing(8)
        self.sp_tp: list[QLineEdit] = []
        validator = QDoubleValidator(-1_000_000.0, 1_000_000.0, 1, self)
        validator.setNotation(QDoubleValidator.Notation.StandardNotation)
        for axis in ("X", "Y", "Z"):
            field = QLineEdit()
            field.setPlaceholderText(axis)
            field.setValidator(validator)
            field.setMinimumWidth(80)
            man.addWidget(field, 1)
            self.sp_tp.append(field)
        man.addWidget(button(t("Vai alle coordinate"), T.ICON_GO, "Primary", self._on_manual_teleport))
        man.addWidget(button(t("Salva posizione attuale"), T.ICON_SAVE, on_click=self._on_save_bookmark))
        lay.addLayout(man)
        self.tbl_bookmarks = styled_table([t("Segnalibro"), "X", "Y", "Z", ""])
        hdr = self.tbl_bookmarks.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in (1, 2, 3):
            hdr.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl_bookmarks.setColumnWidth(4, 170)
        lay.addWidget(self.tbl_bookmarks)
        return w

    # --------------------------------------------------------------- logs page
    def _build_logs(self) -> QWidget:
        w, lay = self._page_container()
        top = QHBoxLayout()
        top.addLayout(page_header(
            t("Diagnostica"),
            t("Log"),
            t("Cosa hanno scritto il loader e la mod core all'ultimo avvio del gioco."),
        ), 1)
        acts = QHBoxLayout()
        acts.setSpacing(8)
        acts.addWidget(button(t("Apri cartella log"), T.ICON_FOLDER, on_click=lambda: os.startfile(str(self.service.logs_dir))))
        acts.addWidget(button(t("Aggiorna"), T.ICON_REFRESH, "Primary", self._refresh_logs))
        top.addLayout(acts)
        top.setAlignment(acts, Qt.AlignmentFlag.AlignBottom)
        lay.addLayout(top)

        add_section(lay, t("Percorsi"))
        art_state = {
            "artbook": t("Digital Artbook (DLC) trovato · cache in {path}", path=T.ART_DIR),
            "steam": t("Screenshot dalla pagina Steam del gioco · cache in {path}", path=T.ART_DIR),
        }.get(T.art_source(), t("Nessuna grafica: installa il Digital Artbook o attiva gli screenshot Steam"))
        for label, value in [
            (t("GIOCO"), str(self.game_root)),
            (t("LOADER"), str(self.service.proxy_dst)),
            (t("MOD DLL"), str(self.service.mods_dll_dir)),
            (t("CONFIG"), str(self.service.config_path)),
            (t("GRAFICA"), art_state),
        ]:
            row = QHBoxLayout()
            l = make_label(label, "StatLabel")
            l.setFixedWidth(90)
            row.addWidget(l)
            p = ElidedLabel(value)
            p.setObjectName("Caption")
            p.setFont(T.ROLE_FONTS["Caption"]())
            row.addWidget(p, 1)
            lay.addLayout(row)

        lay.addSpacing(10)
        online_row = QHBoxLayout()
        online_text = QVBoxLayout()
        online_text.setSpacing(1)
        online_text.addWidget(make_label(t("Screenshot dalla pagina Steam"), "Body"))
        online_text.addWidget(make_label(t("Senza Digital Artbook usa gli screenshot pubblici del gioco, scaricati da Steam e tenuti solo sul tuo PC."), "Caption", wrap=True))
        online_row.addLayout(online_text, 1)
        self.sw_online = ToggleSwitch()
        self.sw_online.set_checked_silent(bool(self.service.config.get("online_screenshots", True)))
        self.sw_online.toggled.connect(self._on_online_screenshots_toggled)
        online_row.addWidget(self.sw_online)
        lay.addLayout(online_row)

        add_section(lay, t("Ultimo avvio"))
        self.txt_logs = QPlainTextEdit()
        self.txt_logs.setReadOnly(True)
        self.txt_logs.setMinimumHeight(320)
        lay.addWidget(self.txt_logs, 1)
        return w

    # ------------------------------------------------------------- navigation
    def _go_to_page(self, index: int) -> None:
        if index == self.stack.currentIndex():
            return
        self.stack.setCurrentIndex(index)
        self.backdrop.set_image(PAGE_BACKGROUNDS[index] if index < len(PAGE_BACKGROUNDS) else "bg_mods.jpg")
        page = self.stack.currentWidget()
        effect = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(240)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda p=page: p.setGraphicsEffect(None))
        anim.start()
        self._page_anim = anim
        if index == 4:
            self._refresh_logs()
        self.fam_movie_lbl.set_active(index == 0)

    def set_always_on_top(self, enabled: bool) -> None:
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        self.show()

    def toast(self, message: str, kind: str = "info") -> None:
        color = {"info": T.TEXT_DIM, "ok": T.SUCCESS, "warn": T.WARNING, "error": T.DANGER}.get(kind, T.TEXT_DIM)
        self.lbl_toast.setStyleSheet(f"color: {color};")
        self.lbl_toast.setText(message)
        self._toast_timer.start(6000)

    # ---------------------------------------------------------- drag and drop
    def _drop_paths(self, event) -> list[Path]:
        if not event.mimeData().hasUrls():
            return []
        return [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.toLocalFile().lower().endswith(INSTALLABLE_EXTS)]

    def _set_drop_active(self, active: bool) -> None:
        self.lbl_drop.setObjectName("Emphasis" if active else "Caption")
        self.lbl_drop.setText(
            t("Rilascia per installare.") if active
            else t("Trascina file .dll, .pak, .utoc, .ucas o .zip sulla finestra per installarli.")
        )
        self.lbl_drop.style().unpolish(self.lbl_drop)
        self.lbl_drop.style().polish(self.lbl_drop)

    def dragEnterEvent(self, event) -> None:
        if self._drop_paths(event):
            event.acceptProposedAction()
            self._go_to_page(1)
            self.nav_buttons[1].setChecked(True)
            self._set_drop_active(True)

    def dragLeaveEvent(self, event) -> None:
        self._set_drop_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        self._set_drop_active(False)
        results = [self.service.install_mod_file(p) for p in self._drop_paths(event)]
        self._refresh_mods()
        failures = [m for ok, m in results if not ok]
        if failures:
            self.toast(failures[0], "error")
        elif results:
            self.toast(results[-1][1], "ok")
            self._celebrate_mod()

    # ---------------------------------------------------------------- actions
    def _send_ipc(self, payload: dict[str, Any], quiet: bool = False) -> bool:
        if not self.last_state:
            if not quiet:
                self.toast(t("Il gioco non è avviato: apri il gioco per usare i comandi live."), "warn")
            return False
        self.req_send.emit(payload)
        return True

    def _on_launch_game(self) -> None:
        ok, msg = self.service.launch_game()
        self.toast(msg, "ok" if ok else "error")
        if ok and self.art_ready:
            self.fam_movie_lbl.react(["bow"])
            self.lbl_fam_line.setText(FAM_LINE_PLAY)

    def _on_fam_clicked(self) -> None:
        self.fam_movie_lbl.react(FamPlayer.CLICK_REACTIONS)
        lines = [line for line in FAM_LINES_CLICK if line != self.lbl_fam_line.text()]
        self.lbl_fam_line.setText(random.choice(lines))

    def _celebrate_mod(self) -> None:
        if self.art_ready:
            self.fam_movie_lbl.react(["victory_b"])
            self.lbl_fam_line.setText(FAM_LINE_MOD)

    def _on_language_changed(self, idx: int) -> None:
        lang = "it" if idx == 0 else "en"
        if lang == i18n.LANG:
            return
        self.service.config["language"] = lang
        self.service.save_config()
        QProcess.startDetached(sys.executable, [str(Path(__file__).resolve())])
        QApplication.quit()

    def _on_online_screenshots_toggled(self, checked: bool) -> None:
        self.service.config["online_screenshots"] = checked
        self.service.save_config()
        self.toast(t("Riavvia il Mod Manager per aggiornare la grafica."))

    def _on_steam_launch_toggled(self, checked: bool) -> None:
        self.service.config["launch_via_steam"] = checked
        self.service.save_config()

    def _on_loader_enabled_toggled(self, checked: bool) -> None:
        self.service.set_loader_enabled(checked)
        self._update_loader_ui()
        self.toast(t("Al prossimo avvio del gioco partono Free Cam & Stanze e le mod aggiunte.") if checked else t("Al prossimo avvio il gioco parte senza Free Cam & Stanze né mod aggiunte."))

    def _on_toggle_proxy_install(self) -> None:
        ok, msg = self.service.set_proxy_installed(not self.service.is_proxy_installed())
        self._update_loader_ui()
        self.toast(msg, "ok" if ok else "error")

    def _update_loader_ui(self) -> None:
        installed = self.service.is_proxy_installed()
        enabled = bool(self.service.config.get("loader_enabled", True))
        self.sw_loader.set_checked_silent(enabled)
        self.sw_loader.setEnabled(installed)
        if installed and enabled:
            text, color = t("Installato e attivo in Binaries/Win64"), T.SUCCESS
        elif installed:
            text, color = t("Installato, ma il caricamento delle mod è spento"), T.WARNING
        else:
            text, color = t("Non installato: il gioco parte senza mod"), T.DANGER
        self.lbl_loader_status.setText(text)
        self.lbl_loader_status.setStyleSheet(f"color: {color};")
        self.btn_toggle_proxy.setText(t("Disinstalla") if installed else t("Installa loader"))
        self.btn_toggle_proxy.setObjectName("TextDanger" if installed else "Primary")
        self.btn_toggle_proxy.style().unpolish(self.btn_toggle_proxy)
        self.btn_toggle_proxy.style().polish(self.btn_toggle_proxy)
        self._update_core_stat()

    def _update_core_stat(self) -> None:
        if not hasattr(self, "stat_core"):
            return
        if not self.service.core_dll.is_file():
            text, color = t("Mancante"), T.DANGER
        elif not self.service.is_core_ready():
            text, color = t("Loader spento"), T.WARNING
        else:
            text, color = t("Attiva"), T.SUCCESS
        self.stat_core.setText(text)
        self.stat_core.setStyleSheet(f"color: {color};")

    def _refresh_mods(self) -> None:
        self._cached_mods = self.service.list_mods()
        while self.mod_list.count():
            item = self.mod_list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for i, entry in enumerate(self._cached_mods):
            self.mod_list.addWidget(self._mod_row(entry, last=i == len(self._cached_mods) - 1))
        if not self._cached_mods:
            self.mod_list.addWidget(make_label(t("Nessuna mod aggiunta. Puoi installarne altre, per esempio da Nexus Mods."), "Caption"))
        active = sum(1 for m in self._cached_mods if m.enabled)
        total = len(self._cached_mods)
        self.stat_mods.setText(str(active) if active == total else f"{active} / {total}")
        self.lbl_mods_count.setText(t("{active} attive su {total}", active=active, total=total) if total else "")
        self._update_core_stat()
        self._rebuild_mod_pages()

    def _rebuild_mod_pages(self) -> None:
        """One sidebar entry per enabled mod that ships a .manager.json page."""
        wanted = [m for m in self._cached_mods if m.enabled and m.manifest]
        current_keys = [(p.pipe, str(p.manifest)) for p, _, _ in self.mod_pages]
        if current_keys == [(m.manifest["pipe"], str(m.manifest)) for m in wanted]:
            return
        if self.stack.currentIndex() >= len(PAGE_BACKGROUNDS):
            self.nav_buttons[1].setChecked(True)
            self._go_to_page(1)
        for page, nav, area in self.mod_pages:
            self.stack.removeWidget(area)
            area.deleteLater()
            self.mod_nav_layout.removeWidget(nav)
            nav.deleteLater()
        self.mod_pages = []
        for entry in wanted:
            page = ModPage(self, entry)
            area = scroll_page(page)
            index = self.stack.addWidget(area)
            nav = NavButton(localized(entry.manifest.get("name"), entry.name), icon_path=str(entry.icon) if entry.icon else "")
            nav.clicked.connect(lambda _c=False, i=index: self._go_to_page(i))
            self.mod_nav_layout.addWidget(nav)
            self.mod_pages.append((page, nav, area))
        self.mod_nav_label.setVisible(bool(self.mod_pages))

    def _poll_visible_mod_page(self) -> None:
        current = self.stack.currentWidget()
        for page, _, area in self.mod_pages:
            if area is current:
                if self.last_state is None:
                    page.set_connected(False)
                else:
                    page.poll()

    def _on_mod_reply(self, pipe: str, reply: Optional[dict[str, Any]]) -> None:
        for page, _, _ in self.mod_pages:
            if page.pipe == pipe:
                page.apply(reply)

    def _on_install_mod(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self, t("Installa mod"), str(self.game_root),
            t("Mod supportate (*.dll *.pak *.ucas *.utoc *.zip);;Tutti i file (*.*)"),
        )
        if not path_str:
            return
        ok, msg = self.service.install_mod_file(Path(path_str))
        self._refresh_mods()
        self.toast(msg, "ok" if ok else "error")
        if ok:
            self._celebrate_mod()

    def _on_mod_toggle(self, entry: ModEntry, enabled: bool) -> None:
        ok, msg = self.service.set_mod_enabled(entry, enabled)
        self.toast(msg + (t(" Riavvia il gioco per applicare.") if ok and entry.kind == "DLL" else ""), "ok" if ok else "error")
        QTimer.singleShot(0, self._refresh_mods)

    def _on_remove_mod(self, entry: ModEntry) -> None:
        ans = QMessageBox.question(self, t("Rimuovi mod"), t("Eliminare definitivamente «{name}»?", name=entry.name))
        if ans != QMessageBox.StandardButton.Yes:
            return
        ok, msg = self.service.remove_mod(entry)
        self._refresh_mods()
        self.toast(msg, "ok" if ok else "error")

    def _on_freecam_switch(self, checked: bool) -> None:
        if not self._send_ipc({"cmd": "set_freecam", "enabled": checked}):
            self.fc_switch.set_checked_silent(False)
            self.home_fc_switch.set_checked_silent(False)
            return
        for sw in (self.fc_switch, self.home_fc_switch):
            sw.set_checked_silent(checked)

    def _on_freecam_flags_changed(self) -> None:
        self._send_ipc({
            "cmd": "set_freecam",
            "lock_player_input": self.sw_lock_input.isChecked(),
            "mouse_look_locked": self.sw_mouse_lock.isChecked(),
        })

    def _current_target(self) -> str:
        btn = self.target_group.checkedButton()
        return str(btn.property("value")) if btn else "both"

    def _select_room(self, preset: str) -> None:
        if self._send_ipc({"cmd": "select_room", "preset": preset, "target": self._current_target()}):
            names = {p[0]: p[1] for p in ROOM_PRESETS}
            if preset in names and preset != "toggle_collision":
                self.toast(t("Vado in: {room}", room=names[preset]), "ok")

    def _cycle_room(self) -> None:
        preset = ROOM_CYCLE[self._room_cycle % len(ROOM_CYCLE)]
        self._room_cycle += 1
        self._select_room(preset)

    def _teleport(self, x: float, y: float, z: float, pitch: float = 0.0, yaw: float = 0.0) -> None:
        self._send_ipc({"cmd": "teleport", "x": x, "y": y, "z": z, "pitch": pitch, "yaw": yaw, "roll": 0.0, "target": self._current_target()})

    def _on_manual_teleport(self) -> None:
        def value(field: QLineEdit) -> float:
            try:
                return float(field.text().replace(",", ".") or 0)
            except ValueError:
                return 0.0

        x, y, z = (value(f) for f in self.sp_tp)
        self._teleport(x, y, z)

    def _on_save_bookmark(self) -> None:
        if not self.last_state:
            self.toast(t("Avvia il gioco per salvare la posizione attuale."), "warn")
            return
        fc = self.last_state.get("freecam", {})
        src = fc if fc.get("enabled") else self.last_state.get("game_cam", {})
        name, ok = QInputDialog.getText(self, t("Nuovo segnalibro"), t("Nome del segnalibro:"))
        if not ok or not name.strip():
            return
        self.service.add_bookmark(
            name.strip(),
            float(src.get("x", 0.0)), float(src.get("y", 0.0)), float(src.get("z", 0.0)),
            float(src.get("pitch", 0.0)), float(src.get("yaw", 0.0)), float(src.get("roll", 0.0)),
        )
        self._refresh_bookmarks_table()
        self.toast(t("Segnalibro «{name}» salvato.", name=name.strip()), "ok")

    def _row_buttons(self, specs: list[tuple[str, str, str, Callable[[], None]]]) -> QWidget:
        cell = QWidget()
        hl = QHBoxLayout(cell)
        hl.setContentsMargins(4, 4, 4, 4)
        hl.setSpacing(6)
        for text, glyph, role, cb in specs:
            b = button(text, glyph, role, cb)
            b.setStyleSheet("padding: 3px 10px;")
            hl.addWidget(b)
        hl.addStretch(1)
        return cell

    def _refresh_bookmarks_table(self) -> None:
        bms = self.service.bookmarks
        self.tbl_bookmarks.setRowCount(len(bms))
        for idx, bm in enumerate(bms):
            self.tbl_bookmarks.setItem(idx, 0, QTableWidgetItem(str(bm.get("name", ""))))
            for c, k in ((1, "x"), (2, "y"), (3, "z")):
                self.tbl_bookmarks.setItem(idx, c, QTableWidgetItem(f"{bm.get(k, 0):.1f}"))
            self.tbl_bookmarks.setCellWidget(idx, 4, self._row_buttons([
                (t("Vai"), T.ICON_GO, "Primary", lambda b=bm: self._teleport(b["x"], b["y"], b["z"], b.get("pitch", 0.0), b.get("yaw", 0.0))),
                ("", T.ICON_DELETE, "Danger", lambda i=idx: self._delete_bookmark(i)),
            ]))

    def _delete_bookmark(self, idx: int) -> None:
        self.service.delete_bookmark(idx)
        self._refresh_bookmarks_table()

    def _refresh_logs(self) -> None:
        self.txt_logs.setPlainText(self.service.read_logs())

    # -------------------------------------------------------------- live state
    def _set_disconnected_ui(self) -> None:
        self.lbl_conn.setText(t("Gioco non avviato"))
        self.lbl_conn.setStyleSheet(f"color: {T.TEXT_MUTED};")
        self.lbl_world.setText("")
        self.btn_play.setEnabled(True)
        self.btn_play.setText(t("GIOCA"))
        self.stat_game.setText(t("Non avviato"))
        self.stat_game.setStyleSheet(f"color: {T.TEXT_DIM};")
        self.lbl_fam_line.setText(random.choice(FAM_LINES_IDLE))
        self.lbl_data_caption.setText(t("Avvia il gioco per vedere i dati live"))
        for lbl in (self.lbl_cam_xyz, self.lbl_cam_rot, self.lbl_cam_fov, self.lbl_player_xyz):
            lbl.setText("—")
        for sw in (self.fc_switch, self.home_fc_switch):
            sw.set_checked_silent(False)
        self.lbl_fc_state.setText(t("Gioco chiuso"))

    def _on_game_state(self, data: Optional[dict[str, Any]]) -> None:
        if not data or not data.get("ok"):
            if self.last_state is not None:
                self.last_state = None
                self._set_disconnected_ui()
            return

        if self.last_state is None:
            self.lbl_conn.setStyleSheet(f"color: {T.TEXT};")
            self.btn_play.setEnabled(False)
            self.btn_play.setText(t("IN GIOCO"))
            self.stat_game.setText(t("Connesso"))
            self.stat_game.setStyleSheet(f"color: {T.SUCCESS};")
            self.lbl_fam_line.setText(random.choice(FAM_LINES_LIVE))
            if self.art_ready:
                self.fam_movie_lbl.react(["cheers_b", "cheers_a"])
            self._refresh_logs()
        self.last_state = data

        world = data.get("world") or "—"
        status = status_text(data.get("status", ""))
        self.lbl_conn.setText(world)
        self.lbl_world.setText(f"·  {status}" if status else "")

        fc = data.get("freecam", {})
        gc = data.get("game_cam", {})
        pl = data.get("player", {})
        fc_on = bool(fc.get("enabled", False))
        for sw in (self.fc_switch, self.home_fc_switch):
            sw.set_checked_silent(fc_on)
        self.lbl_fc_state.setText(t("Attiva") if fc_on else t("Disattivata"))
        self.lbl_fc_state.setStyleSheet(f"color: {T.SUCCESS if fc_on else T.TEXT};")

        cam = fc if fc_on else gc
        self.lbl_cam_xyz.setText(f"{cam.get('x', 0):9.1f}   {cam.get('y', 0):9.1f}   {cam.get('z', 0):9.1f}")
        self.lbl_cam_rot.setText(f"P {cam.get('pitch', 0):6.1f}°   Y {cam.get('yaw', 0):6.1f}°   R {cam.get('roll', 0):6.1f}°")
        self.lbl_cam_fov.setText(f"{cam.get('fov', 90):.1f}°")
        if data.get("has_player_pawn"):
            self.lbl_player_xyz.setText(f"{pl.get('x', 0):9.1f}   {pl.get('y', 0):9.1f}   {pl.get('z', 0):9.1f}")
        else:
            self.lbl_player_xyz.setText(t("Nessun personaggio attivo"))

        for key in ("move_speed", "boost_mult", "mouse_sensitivity", "fov"):
            if key in fc:
                self.param_sliders[key].set_value_silent(float(fc[key]))
        if "roll" in fc:
            self.param_sliders["roll"].set_value_silent(float(fc["roll"]))
        self.sw_lock_input.set_checked_silent(bool(fc.get("lock_player_input", True)))
        self.sw_mouse_lock.set_checked_silent(bool(fc.get("mouse_look_locked", False)))

        sublevels = data.get("sublevels", [])
        landmarks = data.get("landmarks", [])
        self.lbl_data_caption.setText(t("{sublevels} sublevel  ·  {points} punti scoperti", sublevels=len(sublevels), points=len(landmarks)))

        sig = "|".join(f"{s['name']}:{int(s['loaded'])}:{int(s['visible'])}" for s in sublevels)
        if sig != self._sublevels_sig:
            self._sublevels_sig = sig
            self._render_sublevels_table(sublevels)
        lsig = "|".join(f"{l['name']}:{l['x']:.0f}" for l in landmarks)
        if lsig != self._landmarks_sig:
            self._landmarks_sig = lsig
            self._cached_landmarks = landmarks
            self._render_landmarks_table()

    def _render_sublevels_table(self, sublevels: list[dict[str, Any]]) -> None:
        self.tbl_sublevels.setRowCount(len(sublevels))
        for row, sl in enumerate(sublevels):
            name = sl["name"]
            loaded = bool(sl["loaded"])
            visible = bool(sl["visible"])
            self.tbl_sublevels.setItem(row, 0, QTableWidgetItem(name))
            self.tbl_sublevels.setItem(row, 1, table_item(t("Sì") if loaded else t("No"), T.SUCCESS if loaded else T.TEXT_MUTED))
            self.tbl_sublevels.setItem(row, 2, table_item(t("Visibile") if visible else t("Nascosto"), T.GOLD if visible else T.TEXT_MUTED))
            self.tbl_sublevels.setCellWidget(row, 3, self._row_buttons([
                (t("Nascondi") if visible else t("Mostra"), "", "", lambda n=name, v=visible: self._send_ipc({"cmd": "set_sublevel", "name": n, "load": True, "visible": not v})),
                (t("Scarica") if loaded else t("Carica"), "", "", lambda n=name, l=loaded: self._send_ipc({"cmd": "set_sublevel", "name": n, "load": not l, "visible": not l})),
            ]))

    def _render_landmarks_table(self) -> None:
        query = self.txt_landmark_filter.text().strip().lower()
        rows = [
            lm for lm in self._cached_landmarks
            if not query or query in lm["name"].lower() or query in lm["category"].lower() or query in lm.get("class", "").lower()
        ]
        self.tbl_landmarks.setRowCount(len(rows))
        for row, lm in enumerate(rows):
            self.tbl_landmarks.setItem(row, 0, table_item(lm["category"], T.ACCENT_HOVER))
            self.tbl_landmarks.setItem(row, 1, QTableWidgetItem(lm["name"]))
            for c, k in ((2, "x"), (3, "y"), (4, "z")):
                self.tbl_landmarks.setItem(row, c, QTableWidgetItem(f"{lm[k]:.0f}"))
            self.tbl_landmarks.setCellWidget(row, 5, self._row_buttons([
                (t("Vai"), T.ICON_GO, "Primary", lambda item=lm: self._teleport(item["x"], item["y"], item["z"] + 90.0, item.get("pitch", 0.0), item.get("yaw", 0.0))),
            ]))


def ensure_art(game_root: Path) -> None:
    """Artwork comes from the user's Artbook DLC or the public Steam page; nothing official ships."""
    try:
        import json

        import build_assets

        config_path = game_root / "ModManager" / "config.json"
        allow_online = True
        if config_path.is_file():
            allow_online = bool(json.loads(config_path.read_text(encoding="utf-8")).get("online_screenshots", True))
        build_assets.build_all(allow_online=allow_online)
    except Exception as exc:
        print(f"Grafica non disponibile: {exc}", file=sys.stderr)


def main() -> None:
    game_root = Path(__file__).resolve().parents[2]
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    ensure_art(game_root)
    T.load_fonts()
    app.setFont(T.font(T.FONT_BODY, 10))
    app.setStyleSheet(T.build_qss())
    win = ModManagerWindow(game_root)
    win.show()
    if T.has_art():
        import threading

        import build_assets

        # Expressions and gestures take a while the first time; Fam picks them up as they appear.
        threading.Thread(target=build_assets.build_fam_extras, daemon=True).start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
