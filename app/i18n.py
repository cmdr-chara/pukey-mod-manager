"""Italian / English UI text.

Italian strings in the code are the keys; English lives in EN. The language is
read from ModManager/config.json at import time and changing it restarts the app,
so module-level text is always in the chosen language.
"""

import json
import locale
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.json"
LANGUAGES = ("it", "en")


def _initial_language() -> str:
    try:
        lang = json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get("language")
        if lang in LANGUAGES:
            return lang
    except (OSError, ValueError):
        pass
    system = (locale.getlocale()[0] or "").lower()
    return "it" if system.startswith(("it", "italian")) else "en"


LANG = _initial_language()

EN: dict[str, str] = {
    # Fam's lines
    "Il bancone è pronto, Darling. Manchi solo tu.": "The counter is ready, Darling. Only you are missing.",
    "Avvia il gioco e ti mostro ogni angolo del locale.": "Start the game and I'll show you every corner of the bar.",
    "Un altro giro? Prima però apri il gioco.": "Another round? Open the game first.",
    "Dove vuoi andare stasera? Scegli una stanza.": "Where to tonight? Pick a room.",
    "Prendi la camera e guardati intorno. Io aspetto qui.": "Take the camera and look around. I'll wait here.",
    "Ogni porta si apre, se sai dove cercare.": "Every door opens if you know where to look.",
    "Ehi! Le mani sul bancone, Darling.": "Hey! Hands on the counter, Darling.",
    "Un brindisi a te. Solo uno, però.": "A toast to you. Just one, though.",
    "Mi stai fissando? Scegli una stanza, piuttosto.": "Staring at me? Pick a room instead.",
    "Ancora? Va bene, l'ultimo giro lo offro io.": "Again? Fine, the last round's on me.",
    "Vado ad aprire il locale.": "I'll go open the bar.",
    "Una mod nuova? Vediamo cosa sa fare.": "A new mod? Let's see what it can do.",
    # Rooms
    "Bar principale": "Main bar",
    "Bancone, sgabelli e la sala dove si gioca": "Counter, stools and the room where you play",
    "Bagno": "Restroom",
    "Specchio, quadri e porta del bagno": "Mirror, paintings and the restroom door",
    "Stanza di Fam": "Fam's room",
    "Il retro: documenti, memo e divano": "The back room: documents, memo and sofa",
    "Ingresso · Opening": "Entrance · Opening",
    "Carica i sublevel Opening (ambiente, luci, oggetti)": "Loads the Opening sublevels (scene, lights, props)",
    "Modalità ricerca": "Search mode",
    "Sublevel SearchMode_Fam con la luce della ricerca": "SearchMode_Fam sublevel with search lighting",
    "NoClip porte": "Door NoClip",
    "NoClip giocatore": "Player NoClip",
    "Attraversa muri e porte; E e Q per salire e scendere": "Walk through walls and doors; E and Q to go up and down",
    "Ingresso": "Entrance",
    "La porta del locale, con la sala davanti": "The bar's front door, facing the room",
    "Dietro il bancone": "Behind the counter",
    "Mensole e grammofono, dal lato di Fam": "Shelves and gramophone, on Fam's side",
    "Originale": "Original",
    "Attiva o disattiva le collisioni di porte e muri": "Turns door and wall collisions on or off",
    # Chrome
    "Sempre in primo piano": "Always on top",
    "·  NON UFFICIALE": "·  UNOFFICIAL",
    "Mod fan-made, non affiliata\na Alliance Arts.": "Fan-made mod, not affiliated\nwith Alliance Arts.",
    "Gioco 1.0.1 · Unreal Engine 5.8": "Game 1.0.1 · Unreal Engine 5.8",
    "Home": "Home",
    "Mod": "Mods",
    "Stanze": "Rooms",
    "Diagnostica": "Diagnostics",
    "In attesa del gioco": "Waiting for the game",
    "Avvia il gioco per collegarti": "Start the game to connect",
    "Gioco connesso": "Game connected",
    "Gioco non avviato": "Game not running",
    "Avvia con Steam": "Launch with Steam",
    "Consigliato: mantiene Steam Input e gli achievement": "Recommended: keeps Steam Input and achievements",
    "GIOCA": "PLAY",
    "IN GIOCO": "IN GAME",
    "Mappa: {world}": "Map: {world}",
    "Lingua": "Language",
    # Home
    "Benvenuto al bancone": "Welcome to the bar",
    "Free Cam & Stanze": "Free Cam & Rooms",
    "Stacca la camera, salta da una stanza all'altra del locale e gestisci le mod senza uscire dal gioco.":
        "Detach the camera, jump between the bar's rooms and manage mods without leaving the game.",
    "GIOCO": "GAME",
    "LOADER": "LOADER",
    "MOD ATTIVE": "ACTIVE MODS",
    "FREE CAM & STANZE": "FREE CAM & ROOMS",
    "MOD AGGIUNTE": "ADDED MODS",
    "Mancante": "Missing",
    " · aggiunge la pagina «{name}»": " · adds the “{name}” page",
    "MOD": "MODS",
    "Avvia il gioco per usare questa pagina: comunica con la mod mentre il gioco è aperto.": "Start the game to use this page: it talks to the mod while the game is open.",
    "La mod non risponde. È attiva e il gioco è stato riavviato dopo l'installazione?": "The mod isn't answering. Is it enabled, and was the game restarted after installing it?",
    "Loader spento": "Loader off",
    "Spenta": "Off",
    "Inclusa nel Mod Manager": "Included with the Mod Manager",
    "version.dll · avvia Free Cam & Stanze e le mod che aggiungi": "version.dll · starts Free Cam & Rooms and the mods you add",
    "Mod aggiunte da te": "Mods you added",
    "Serve alle pagine Free Cam e Stanze. Se la spegni, in gioco non funzionano.": "Powers the Free Cam and Rooms pages. Turn it off and they stop working in game.",
    "Nessuna mod aggiunta. Puoi installarne altre, per esempio da Nexus Mods.": "No mods added. You can install others, for example from Nexus Mods.",
    "Non avviato": "Not running",
    "Connesso": "Connected",
    "Attivo": "Active",
    "Spento": "Off",
    "Assente": "Missing",
    "Comandi rapidi": "Quick controls",
    "Con il gioco aperto": "With the game open",
    "Muovi la camera dove vuoi con WASD e mouse.": "Move the camera anywhere with WASD and the mouse.",
    "Prossima stanza": "Next room",
    "Bar → Bagno → Stanza di Fam → Opening (F7)": "Bar → Restroom → Fam's room → Opening (F7)",
    "Scansiona mondo": "Scan world",
    "Tasti in gioco": "In-game keys",
    "Free Cam on/off": "Free Cam on/off",
    "Mouse-look continuo": "Continuous mouse-look",
    "Porta il giocatore alla camera": "Bring the player to the camera",
    "Riallinea la camera": "Realign the camera",
    "Con la Free Cam premi F12 in gioco per una foto Steam: diventa uno sfondo del Mod Manager.":
        "With Free Cam on, press F12 in game for a Steam screenshot: it becomes a Mod Manager background.",
    # Mods
    "Gestione": "Manage",
    "Le DLL partono con il loader all'avvio del gioco. Gli archivi .pak, .utoc e .ucas vanno in Content/Paks/~mods.":
        "DLLs start with the loader when the game launches. .pak, .utoc and .ucas archives go to Content/Paks/~mods.",
    "Apri cartella": "Open folder",
    "Installa mod": "Install mod",
    "Loader": "Loader",
    "Carica le mod all'avvio": "Load mods at startup",
    "Attivo all'avvio del gioco": "On when the game starts",
    "Mod installate": "Installed mods",
    "{active} attive su {total}": "{active} of {total} enabled",
    "Trascina file .dll, .pak, .utoc, .ucas o .zip sulla finestra per installarli.":
        "Drop .dll, .pak, .utoc, .ucas or .zip files on the window to install them.",
    "Rilascia per installare.": "Release to install.",
    "Nessuna mod installata.": "No mods installed.",
    "Attiva": "Enabled",
    "Disattivata": "Disabled",
    "Rimuovi": "Remove",
    "La mod core si può disattivare ma non eliminare": "The core mod can be disabled but not deleted",
    "Elimina i file della mod": "Delete the mod's files",
    "Installato e attivo in Binaries/Win64": "Installed and active in Binaries/Win64",
    "Installato, ma il caricamento delle mod è spento": "Installed, but mod loading is off",
    "Non installato: il gioco parte senza mod": "Not installed: the game starts without mods",
    "Disinstalla": "Uninstall",
    "Installa loader": "Install loader",
    "Le mod DLL verranno caricate al prossimo avvio.": "DLL mods will load on the next launch.",
    "Le mod DLL non verranno caricate al prossimo avvio.": "DLL mods won't load on the next launch.",
    "Al prossimo avvio del gioco partono Free Cam & Stanze e le mod aggiunte.": "Free Cam & Rooms and your added mods start on the next game launch.",
    "Al prossimo avvio il gioco parte senza Free Cam & Stanze né mod aggiunte.": "On the next launch the game starts without Free Cam & Rooms or added mods.",
    " Riavvia il gioco per applicare.": " Restart the game to apply.",
    "Mod supportate (*.dll *.pak *.ucas *.utoc *.zip);;Tutti i file (*.*)": "Supported mods (*.dll *.pak *.ucas *.utoc *.zip);;All files (*.*)",
    "Rimuovi mod": "Remove mod",
    "Eliminare definitivamente «{name}»?": "Permanently delete “{name}”?",
    # Free cam
    "Camera libera": "Free camera",
    "I valori cambiano subito in gioco: puoi tenere questa finestra accanto al gioco e regolarli mentre ti muovi.":
        "Values apply in game right away: keep this window next to the game and tune them while you move.",
    "STATO": "STATE",
    "Gioco chiuso": "Game closed",
    "Parametri": "Settings",
    "Velocità": "Speed",
    "Turbo (Shift)": "Boost (Shift)",
    "Sensibilità mouse": "Mouse sensitivity",
    "Campo visivo": "Field of view",
    "Inclinazione (roll)": "Tilt (roll)",
    "Blocca il giocatore": "Freeze the player",
    "Il personaggio resta fermo mentre muovi la camera": "The character stays still while you move the camera",
    "Mouse-look continuo (F6)": "Continuous mouse-look (F6)",
    "Ruota la visuale senza tenere premuto il tasto destro": "Turn the view without holding the right mouse button",
    "Telemetria": "Telemetry",
    "In tempo reale": "Live",
    "CAMERA": "CAMERA",
    "ROTAZIONE": "ROTATION",
    "CAMPO VISIVO": "FIELD OF VIEW",
    "GIOCATORE": "PLAYER",
    "Nessun personaggio attivo": "No active character",
    "Azioni": "Actions",
    "Riallinea alla camera di gioco": "Realign to the game camera",
    "Porta il giocatore qui": "Bring the player here",
    "Salva posizione come segnalibro": "Save position as bookmark",
    "Controlli": "Controls",
    "Muovi": "Move",
    "Sali / scendi": "Up / down",
    "Tasto destro": "Right mouse",
    "Ruota la visuale": "Turn the view",
    "Ruota con le frecce": "Turn with arrow keys",
    "Turbo / precisione": "Boost / precision",
    "Roll sx / dx / azzera": "Roll left / right / reset",
    "Zoom": "Zoom",
    "Riallinea": "Realign",
    # Rooms
    "Selezione stanza": "Room select",
    "Seduto al bancone si attiva la Free Cam nella stanza scelta; in modalità ricerca si sposta il personaggio.":
        "Seated at the counter, Free Cam opens in the chosen room; in search mode the character moves there.",
    "CHI SI SPOSTA": "WHO MOVES",
    "Giocatore + camera": "Player + camera",
    "Solo camera": "Camera only",
    "Solo giocatore": "Player only",
    "Atmosfera e mappa": "Atmosphere and map",
    "Luci partita": "Match lights",
    "Ricerca vinta": "Search · won",
    "Ricerca persa": "Search · lost",
    "Evento 000": "Event 000",
    "Carica partita": "Load match",
    "Torna al titolo": "Back to title",
    "Dati dal gioco": "Live game data",
    "Avvia il gioco per vedere i dati live": "Start the game to see live data",
    "{sublevels} sublevel  ·  {points} punti scoperti": "{sublevels} sublevels  ·  {points} points found",
    "Sublevel": "Sublevels",
    "Punti scoperti": "Points found",
    "Segnalibri": "Bookmarks",
    "Caricato": "Loaded",
    "Visibile": "Visible",
    "Nascosto": "Hidden",
    "Sì": "Yes",
    "No": "No",
    "Mostra": "Show",
    "Nascondi": "Hide",
    "Carica": "Load",
    "Scarica": "Unload",
    "Categoria": "Category",
    "Oggetto / punto": "Object / point",
    "Filtra per stanza, oggetto o categoria (es. Toilet, FamRoom, Warp)": "Filter by room, object or category (e.g. Toilet, FamRoom, Warp)",
    "Vai": "Go",
    "Segnalibro": "Bookmark",
    "Vai alle coordinate": "Go to coordinates",
    "Salva posizione attuale": "Save current position",
    "Nuovo segnalibro": "New bookmark",
    "Nome del segnalibro:": "Bookmark name:",
    "Segnalibro «{name}» salvato.": "Bookmark “{name}” saved.",
    "Avvia il gioco per salvare la posizione attuale.": "Start the game to save the current position.",
    "Il gioco non è avviato: apri il gioco per usare i comandi live.": "The game isn't running: open it to use live controls.",
    "Vado in: {room}": "Going to: {room}",
    # Diagnostics
    "Log": "Logs",
    "Cosa hanno scritto il loader e la mod core all'ultimo avvio del gioco.": "What the loader and the core mod wrote on the last game launch.",
    "Apri cartella log": "Open log folder",
    "Aggiorna": "Refresh",
    "Percorsi": "Paths",
    "GRAFICA": "ARTWORK",
    "MOD DLL": "DLL MODS",
    "CONFIG": "CONFIG",
    "Ultimo avvio": "Last launch",
    "Digital Artbook (DLC) trovato · cache in {path}": "Digital Artbook (DLC) found · cached in {path}",
    "Screenshot dalla pagina Steam del gioco · cache in {path}": "Screenshots from the game's Steam page · cached in {path}",
    "Nessuna grafica: installa il Digital Artbook o attiva gli screenshot Steam": "No artwork: install the Digital Artbook or turn on Steam screenshots",
    "Screenshot dalla pagina Steam": "Screenshots from the Steam page",
    "Senza Digital Artbook usa gli screenshot pubblici del gioco, scaricati da Steam e tenuti solo sul tuo PC.":
        "Without the Digital Artbook, use the game's public screenshots, downloaded from Steam and kept on your PC only.",
    "Riavvia il Mod Manager per aggiornare la grafica.": "Restart the Mod Manager to update the artwork.",
    # mod_service
    "File sorgente non trovato: {path}": "Source file not found: {path}",
    "Loader version.dll installato correttamente.": "version.dll loader installed.",
    "Errore installazione (chiudi il gioco prima): {err}": "Install failed (close the game first): {err}",
    "Errore rimozione (chiudi il gioco prima): {err}": "Removal failed (close the game first): {err}",
    "Loader version.dll rimosso (gioco vanilla).": "version.dll loader removed (vanilla game).",
    "Mod Core: Free Cam 6DOF, Selezione Stanza, Sublevel e Warp Point Live": "Core mod: 6DOF Free Cam, room select, live sublevels and warp points",
    "Mod nativa DLL caricata tramite version.dll": "Native DLL mod loaded through version.dll",
    "Archivio contenuti UE5 ({exts})": "UE5 content archive ({exts})",
    "Mod DLL «{name}» abilitata.": "DLL mod “{name}” enabled.",
    "Mod DLL «{name}» disabilitata.": "DLL mod “{name}” disabled.",
    "Mod PAK «{name}» abilitata.": "PAK mod “{name}” enabled.",
    "Mod PAK «{name}» disabilitata.": "PAK mod “{name}” disabled.",
    "Errore gestione file PAK: {err}": "PAK file error: {err}",
    "Mod DLL «{name}» installata e abilitata.": "DLL mod “{name}” installed and enabled.",
    "Mod PAK installata e abilitata: {files}": "PAK mod installed and enabled: {files}",
    "Nessun file .dll, .pak, .ucas o .utoc trovato nello ZIP.": "No .dll, .pak, .ucas or .utoc file found in the ZIP.",
    "Installati da ZIP: {files}": "Installed from ZIP: {files}",
    "Formato non supportato. Usa .dll, .pak, .ucas, .utoc o .zip.": "Unsupported format. Use .dll, .pak, .ucas, .utoc or .zip.",
    "Errore installazione mod: {err}": "Mod install failed: {err}",
    "La mod core Free Cam & Stanze non può essere eliminata (puoi disabilitarla).": "The Free Cam & Rooms core mod can't be deleted (you can disable it).",
    "Mod «{name}» rimossa.": "Mod “{name}” removed.",
    "Errore rimozione: {err}": "Removal failed: {err}",
    "Avvio tramite Steam (AppID {app_id})...": "Launching through Steam (AppID {app_id})...",
    "Eseguibile non trovato: {path}": "Executable not found: {path}",
    "Gioco avviato direttamente.": "Game launched directly.",
    "Errore avvio gioco: {err}": "Launch failed: {err}",
    "(vuoto)": "(empty)",
    "(errore lettura: {err})": "(read error: {err})",
    "(non ancora generato — avvia il gioco)": "(not created yet — start the game)",
}


def localized(value, fallback: str = "") -> str:
    """Text from a mod manifest: a plain string or {"it": ..., "en": ...}."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in (LANG, "en", "it"):
            if isinstance(value.get(key), str):
                return value[key]
        for v in value.values():
            if isinstance(v, str):
                return v
    return fallback


def t(text: str, **kwargs) -> str:
    """Translates an Italian source string, then fills {placeholders}."""
    out = EN.get(text, text) if LANG == "en" else text
    return out.format(**kwargs) if kwargs else out


ROOM_NAMES = {
    "bar": "Bar principale",
    "toilet": "Bagno",
    "fam_room": "Stanza di Fam",
    "entrance": "Ingresso",
    "counter": "Dietro il bancone",
}

STATUS = {
    "it": {
        "ready": "Pronto",
        "room.bar": "Stanza: Bar principale",
        "room.toilet": "Stanza: Bagno",
        "room.fam_room": "Stanza: Stanza di Fam",
        "room.opening": "Stanza: Ingresso · Opening",
        "room.entrance": "Stanza: Ingresso",
        "room.counter": "Stanza: Dietro il bancone",
        "room.nospot": "«{room}»: punto non trovato, entra in modalità ricerca e premi Scansiona mondo",
        "noclip.on": "NoClip attivo: attraversi muri e porte (E/Q per salire e scendere)",
        "noclip.off": "NoClip spento",
        "noclip.unavailable": "NoClip disponibile solo quando controlli il personaggio (modalità ricerca)",
        "atmo.reset": "Atmosfera originale ripristinata",
        "room.toilet_door": "Apro la porta del bagno: il gioco ti accompagna dentro",
        "room.search_only": "«{room}» si raggiunge solo in modalità ricerca",
        "room.loading": "Caricamento di «{room}» in corso…",
        "room.wait": "«{room}»: attendo il caricamento dei sublevel…",
        "room.noanchor": "«{room}»: sublevel aggiornati, premi Scansiona mondo",
        "collision.on": "Collisioni di porte e muri attive",
        "collision.off": "NoClip porte attivo: collisioni spente",
        "atmo.maingame": "Atmosfera: luci della partita",
        "atmo.search_win": "Atmosfera: ricerca vinta",
        "atmo.search_lose": "Atmosfera: ricerca persa",
        "atmo.event000": "Atmosfera: evento 000",
        "preset.unknown": "Preset sconosciuto: {0}",
        "mouselook.on": "Mouse-look continuo attivo (F6)",
        "mouselook.off": "Mouse-look con tasto destro (F6)",
        "freecam.on": "Free Cam attiva",
        "freecam.off": "Free Cam spenta",
        "freecam.reset": "Camera riallineata a quella di gioco",
        "teleport": "Teletrasporto a ({0}, {1}, {2})",
        "player.teleported": "Giocatore portato alla posizione della camera",
        "player.teleport_failed": "Non posso spostare il giocatore in questo momento",
        "player.none": "Nessun personaggio attivo in questa scena",
        "sublevel": "Sublevel «{0}»: caricato {1}, visibile {2}",
        "map.loading": "Caricamento mappa «{0}»…",
        "map.notfound": "Mappa «{0}» non trovata",
        "scan.done": "Scansione completata: {0} sublevel, {1} punti",
    },
    "en": {
        "ready": "Ready",
        "room.bar": "Room: Main bar",
        "room.toilet": "Room: Restroom",
        "room.fam_room": "Room: Fam's room",
        "room.opening": "Room: Entrance · Opening",
        "room.entrance": "Room: Entrance",
        "room.counter": "Room: Behind the counter",
        "room.nospot": "“{room}”: spot not found, enter search mode and press Scan world",
        "noclip.on": "NoClip on: you walk through walls and doors (E/Q up and down)",
        "noclip.off": "NoClip off",
        "noclip.unavailable": "NoClip only works while you control the character (search mode)",
        "atmo.reset": "Original atmosphere restored",
        "room.toilet_door": "Opening the restroom door: the game walks you in",
        "room.search_only": "“{room}” can only be reached in search mode",
        "room.loading": "Loading “{room}”…",
        "room.wait": "“{room}”: waiting for sublevels to load…",
        "room.noanchor": "“{room}”: sublevels updated, press Scan world",
        "collision.on": "Door and wall collisions on",
        "collision.off": "Door NoClip on: collisions off",
        "atmo.maingame": "Atmosphere: match lights",
        "atmo.search_win": "Atmosphere: search won",
        "atmo.search_lose": "Atmosphere: search lost",
        "atmo.event000": "Atmosphere: event 000",
        "preset.unknown": "Unknown preset: {0}",
        "mouselook.on": "Continuous mouse-look on (F6)",
        "mouselook.off": "Mouse-look with right button (F6)",
        "freecam.on": "Free Cam on",
        "freecam.off": "Free Cam off",
        "freecam.reset": "Camera realigned to the game camera",
        "teleport": "Teleported to ({0}, {1}, {2})",
        "player.teleported": "Player moved to the camera position",
        "player.teleport_failed": "Can't move the player right now",
        "player.none": "No active character in this scene",
        "sublevel": "Sublevel “{0}”: loaded {1}, visible {2}",
        "map.loading": "Loading map “{0}”…",
        "map.notfound": "Map “{0}” not found",
        "scan.done": "Scan done: {0} sublevels, {1} points",
    },
}


def status_text(code: str) -> str:
    """Turns a status code from the DLL (e.g. "teleport|10|20|30") into text."""
    if not code:
        return ""
    key, *args = code.split("|")
    template = STATUS[LANG].get(key)
    if template is None:
        return code  # older DLL builds sent ready-made Italian text
    room = t(ROOM_NAMES.get(args[0], args[0])) if args else ""
    yes, no = ("sì", "no") if LANG == "it" else ("yes", "no")
    args = [yes if a == "true" else no if a == "false" else a for a in args]
    return template.format(*args, room=room)
