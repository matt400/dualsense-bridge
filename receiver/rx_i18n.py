"""Receiver: the window language - Polish (the texts in the code) or English (the EN dictionary below).

    _("Zapisz")                  -> "Zapisz" or "Save"
    _("Pad {n}").format(n=2)     -> a translated template, then the values are inserted

The language is chosen in the window (Settings -> Window), saved in settings.json; a change takes effect after a receiver restart
(the window is built once). Console logs stay in English. tests/test_i18n.py checks that every text
from _("...") in the code has a translation.
"""
from __future__ import annotations

from typing import Final

LANGS: Final = {"pl": "Polski", "en": "English"}
lang = "pl"


def set_lang(code: str) -> None:
    """Select the language (an unknown code falls back to Polish)."""
    global lang
    lang = code if code in LANGS else "pl"


def _(text: str) -> str:
    """Translate a Polish UI text.

    The EN dictionary entry in English mode, otherwise the text itself (the Polish text is the lookup key).
    """
    return EN.get(text, text) if lang == "en" else text


EN: Final[dict[str, str]] = {
    "Gry z haptyką DualSense (dźwięk z kanałów 3-4) wysyłają ją do pada przez nadajnik. Wymaga wirtualnego pada USB (profil "
    "composite) i nadajnika w wersji z haptyką. Jest wyłączona domyślnie: pierwsze włączenie instaluje sterownik jądra "
    "(usbip-win2), a Windows dodaje urządzenie dźwiękowe „Wireless Controller” (domyślne wyjście dźwięku zostaje bez zmian).":
        "Games with DualSense haptics (audio on channels 3-4) send it to the pad through the sender. It needs a virtual USB pad "
        "(the composite profile) and a sender version with haptics. It is off by default: the first use installs a kernel driver "
        "(usbip-win2) and Windows adds a \"Wireless Controller\" sound device (the default audio output stays as it is).",
    "{pad}: rodzaj pada: {kind}": "{pad}: pad type: {kind}",
    "inny pad": "other pad",
    "Wirtualny pad taki jak fizyczny (DualShock 4 → DS4, Xbox → Xbox 360)":
        "Virtual pad matches the physical one (DualShock 4 → DS4, Xbox → Xbox 360)",
    "RODZAJ PADA W GRZE": "PAD TYPE IN THE GAME",
    "HAPTYKA GRY": "GAME HAPTICS",
    "Haptyka gry jest tylko dla pada master (Ustawienia → Master).": "Game haptics are for the master pad only (Settings → Master).",
    "Haptyka gry (HD haptics)": "Game haptics (HD haptics)",
    "Haptyka gry (HD haptics) na tym padzie": "Game haptics (HD haptics) on this pad",
    "Pad nie jest podłączony.": "The pad is not connected.",
    "Próba": "Test",
    "Test haptyki": "Test haptics",
    "Ton próbny wysłany do pada.": "Test tone sent to the pad.",
    "Jingiel wysłany do pada.": "Jingle sent to the pad.",
    "Zmiana włączenia działa po ponownym połączeniu pada; siła - od razu.":
        "Turning it on or off applies when the pad reconnects; the strength applies at once.",
    "{pad}: Windows przełączył domyślne wyjście dźwięku na pada - przywrócono poprzednie":
        "{pad}: Windows switched the default audio output to the pad - the previous one was restored",
    "{pad}: gra daje haptykę - pominięta (haptyka gry tylko dla pada master)":
        "{pad}: the game sends haptics - skipped (game haptics are for the master pad only)",
    "{pad}: haptyka gry - nie udało się utworzyć pada USB (composite): {err} - pad działa bez haptyki":
        "{pad}: game haptics - the USB (composite) pad could not be created: {err} - the pad works without haptics",
    "{pad}: pad z haptyką gry (HD haptics przez nadajnik)": "{pad}: pad with game haptics (HD haptics through the sender)",
    "Haptyka i głośnik": "Haptics and speaker",
    "GŁOŚNIK PADA": "PAD SPEAKER",
    "Głośnik pada (dźwięk gry)": "Pad speaker (game sound)",
    "Głośnik pada (dźwięk gry) na tym padzie": "Pad speaker (game sound) on this pad",
    "Głośność": "Volume",
    "Test głośnika": "Test speaker",
    "Korektor (equalizer)": "Equalizer",
    "Płaski": "Flat",
    "Głos": "Voice",
    "Bas": "Bass",
    "Własny": "Custom",
    "Korektor działa na dźwięk gry przed wysłaniem na głośnik pada i ma to samo ustawienie własne / domyślne co pad. "
    "Test głośnika gra z pokazanymi ustawieniami.":
        "The equalizer shapes the game's sound before it goes to the pad's speaker and uses the same own / default setting as the pad. "
        "Test speaker plays with the settings shown.",
    "Dźwięk gry z wyjścia „Wireless Controller” (kanały 1-2) gra na głośniku pada przez nadajnik (Bluetooth, kodek Opus). "
    "Potrzebuje tego samego wirtualnego pada USB co haptyka, nadajnika w wersji z głośnikiem i biblioteki libopus na nadajniku. "
    "Jest wyłączony domyślnie. Ustawienia pada wyżej (własne lub domyślne) dotyczą też głośnika.":
        "The game's sound from the \"Wireless Controller\" output (channels 1-2) plays on the pad's speaker through the sender "
        "(Bluetooth, Opus codec). It needs the same virtual USB pad as haptics, a sender version with the speaker and the libopus "
        "library on the sender. It is off by default. The pad settings above (own or default) apply to the speaker as well.",
    "Zmiana włączenia działa po ponownym połączeniu pada; głośność - od razu.":
        "Turning it on or off applies when the pad reconnects; the volume applies at once.",
    "Głośnik pada jest tylko dla pada master (Ustawienia → Master).": "The pad speaker is for the master pad only (Settings → Master).",
    "{pad}: gra daje dźwięk - pominięty (głośnik pada tylko dla pada master)":
        "{pad}: the game sends sound - skipped (the pad speaker is for the master pad only)",
    "{pad}: pad z głośnikiem (dźwięk gry przez nadajnik)": "{pad}: pad with a speaker (game sound through the sender)",
    "Odrzucono pakiety nadajnika: inny klucz HMAC (key) w nadajniku i w receiverze - ustaw ten sam albo usuń go z obu":
        "Sender packets rejected: the HMAC key differs between the sender and the receiver - set the same key on both "
        "or remove it from both",
    "Odrzucono podpisane pakiety starego formatu (v2): nadajnik w starej wersji albo powtórzone nagranie "
    "- zaktualizuj nadajnik":
        "Signed packets in the old format (v2) rejected: an old sender version or a replayed recording - update the "
        "sender",
    "BEZPIECZEŃSTWO": "SECURITY",
    "Bezpieczeństwo": "Security",
    "Brak klucza HMAC: mysz z touchpada, akcje systemowe padów, tryb konsoli i dźwięk do pada są wyłączone, a "
    "nadajnik odrzuca z sieci aktualizację, wyłączanie padów i ustawienia Wake-on-LAN. Sparuj nadajnik poniżej albo "
    "ustaw ten sam klucz (key) w receiverze i w nadajniku.":
        "No HMAC key: the touchpad mouse, the pads' system actions, the console mode and the pad audio are off, and the "
        "sender refuses update, pad power-off and Wake-on-LAN settings from the network. Pair the sender below, or set the same key on the "
        "receiver and the sender.",
    # pairing with the sender (rx_qt_console_safety, rx_pairing)
    "PAROWANIE Z NADAJNIKIEM": "PAIRING WITH THE SENDER",
    "Sparuj z nadajnikiem": "Pair with the sender",
    "Zamiast przepisywać klucz: receiver i nadajnik uzgadniają go przez sieć, a Ty potwierdzasz go na padzie sekwencją "
    "przycisków, którą widać tylko tutaj. Ktoś w sieci jej nie zna, więc nie podszyje się pod żadną stronę. Na czas "
    "parowania pady nie sterują grą ani oknem.":
        "Instead of typing a key: the receiver and the sender agree on one over the network, and you confirm it on a pad "
        "with a button sequence shown only here. Nobody else on the network knows it, so they cannot pose as either side. "
        "While pairing, the pads control neither the game nor the window.",
    "przytrzymaj razem, aż pad mrugnie na niebiesko": "hold both until the pad flashes blue",
    "Łączenie z nadajnikiem…": "Connecting to the sender…",
    "Na dowolnym padzie przytrzymaj {arm}, potem wciśnij po kolei:": "On any pad hold {arm}, then press in this order:",
    "Wciśnij po kolei ({n} z {total}):": "Press in this order ({n} of {total}):",
    "✓ Sparowano - pakiety są podpisane kluczem {fp}.": "✓ Paired - packets are signed with key {fp}.",
    "Sparowano, ale receiver nie zapisał klucza ({err}) - po restarcie sparuj ponownie.":
        "Paired, but the receiver could not save the key ({err}) - pair again after a restart.",
    "Klucz jest ustawiony w konfiguracji receivera (key / --key / PADKEY) - parowanie go nie zastępuje.":
        "The key is set in the receiver configuration (key / --key / PADKEY) - pairing does not replace it.",
    "Parowanie jest wyłączone (pair_file = \"\" w receiver.toml).": "Pairing is switched off (pair_file = \"\" in receiver.toml).",
    "Nadajnik jest offline - parowanie zadziała, gdy się połączy.": "The sender is offline - pairing works once it connects.",
    "Nadajnik nie odpowiada na parowanie - zaktualizuj go (przycisk Aktualizuj) i spróbuj ponownie.":
        "The sender does not answer pairing - update it (the Update button) and try again.",
    "Zły przycisk - parowanie przerwane. Spróbuj jeszcze raz.": "Wrong button - pairing stopped. Try again.",
    "Czas minął - spróbuj jeszcze raz.": "Time is up - try again.",
    "Nadajnik ma klucz w konfiguracji (sender.toml / --key / PADKEY) - parowanie go nie zastępuje. Usuń go tam albo wpisz "
    "ten sam klucz w receiverze.":
        "The sender has a key in its configuration (sender.toml / --key / PADKEY) - pairing does not replace it. Remove it "
        "there, or enter the same key in the receiver.",
    "Nadajnik nie mógł zapisać klucza (pair_file) - sprawdź jego log.": "The sender could not save the key (pair_file) - check its log.",
    "Parowanie przerwane w nadajniku (zaczęte ponownie albo z innego okna).":
        "Pairing stopped on the sender (started again, or from another window).",
    "Parowanie jest wyłączone w nadajniku (pair_file = \"\" w sender.toml).":
        "Pairing is switched off on the sender (pair_file = \"\" in sender.toml).",
    "Parowanie nie powiodło się.": "Pairing failed.",
    "Za dużo prób parowania w krótkim czasie - spróbuj ponownie za 2 minuty.":
        "Too many pairing attempts in a short time - try again in 2 minutes.",
    "Sparuj teraz": "Pair now",
    "Wymagane sparowanie z nadajnikiem: do tego czasu mysz z touchpada, akcje systemowe padów i tryb konsoli są "
    "wyłączone.":
        "Pairing with the sender required: until then the touchpad mouse, the pads' system actions and the console mode "
        "are off.",
    "Receiver i nadajnik mają różne klucze - pady nie działają. Sparuj je ponownie.":
        "The receiver and the sender have different keys - the pads do not work. Pair them again.",
    "(Nadajnik offline - sparujesz, gdy się połączy.)": "(The sender is offline - you can pair once it connects.)",
    "Folder receivera może zmienić zwykły użytkownik (jest jego właścicielem albo ma prawo zapisu): dowolny program "
    "uruchomiony bez uprawnień może podmienić kod, który receiver wykonuje jako administrator. Aktualizacja jest "
    "wstrzymana. Użyj „Zabezpiecz folder”.":
        "A regular user can change the receiver folder (they own it or may write to it): any program running without "
        "privileges can replace code that the receiver runs as administrator. Updates are paused. Use "
        "\u201cSecure folder\u201d.",
    "Aktualizacja wstrzymana: folder receivera może zmienić zwykły użytkownik, a git działa jako administrator. "
    "Użyj Ustawienia → Bezpieczeństwo → „Zabezpiecz folder”.":
        "Update paused: a regular user can change the receiver folder, and git runs as administrator. Use "
        "Settings \u2192 Security \u2192 \u201cSecure folder\u201d.",
    "Folder zabezpieczony - zapis tylko dla administratorów": "Folder secured - only administrators can write to it",
    "Kopiuj nowy klucz": "Copy a new key",
    "Losowy klucz HMAC do schowka - wpisz go jako key w receiver.toml i w sender.toml":
        "A random HMAC key to the clipboard - put it as key in receiver.toml and in sender.toml",
    "Nie udało się zabezpieczyć folderu: {err}": "Could not secure the folder: {err}",
    "Potrzebne uprawnienia administratora": "Administrator rights needed",
    "Plik klucza parowania ({file}) mogą odczytać programy uruchomione bez uprawnień administratora: każdy z nich mógłby "
    "podszyć się pod nadajnik. Uruchom receiver jako administrator - zabezpieczy plik przy starcie.":
        "The paired key file ({file}) can be read by programs started without administrator rights: any of them could "
        "pose as the sender. Run the receiver as administrator - it protects the file at startup.",
    "Własny HIDMaestro.Core.dll (Ustawienia → Pady) leży w folderze, który może zmienić zwykły użytkownik: dowolny "
    "program może go podmienić, a receiver wczytuje go jako administrator. Przenieś go do folderu receivera albo "
    "wyczyść ścieżkę (wersja pobierana automatycznie jest sprawdzana sumą SHA-256).":
        "Your own HIDMaestro.Core.dll (Settings → Pads) is in a folder a regular user can change: any program can replace "
        "it, and the receiver loads it as administrator. Move it to the receiver folder or clear the path (the version "
        "downloaded automatically is checked against its SHA-256).",
    "Python jest zainstalowany tylko dla tego użytkownika ({dir}) - jego pliki też można podmienić bez uprawnień. "
    "Zainstaluj Pythona dla wszystkich użytkowników (Program Files).":
        "Python is installed for this user only ({dir}) - its files can also be replaced without privileges. Install "
        "Python for all users (Program Files).",
    "Receiver działa jako administrator i przyjmuje polecenia z sieci. Klucz HMAC (key, ten sam po obu stronach) "
    "podpisuje pakiety i chroni przed powtórzeniem nagranych; bez niego mysz, akcje systemowe padów, tryb konsoli i "
    "dźwięk do pada są wyłączone (gry działają). Szczegóły: docs/SECURITY.md.":
        "The receiver runs as administrator and accepts commands from the network. The HMAC key (key, the same on both "
        "sides) signs packets and blocks replayed recordings; without it the mouse, the pads' system actions, the console "
        "mode and the pad audio are off (games work). Details: docs/SECURITY.md.",
    "Serwer DSU jest dostępny z sieci (dsu_bind): każdy w sieci lokalnej widzi ruchy i przyciski padów. Ustaw "
    "dsu_bind = \"127.0.0.1\", jeśli emulator działa na tym komputerze.":
        "The DSU server is reachable from the network (dsu_bind): anyone on the local network sees pad motion and "
        "buttons. Set dsu_bind = \"127.0.0.1\" if the emulator runs on this PC.",
    "Zabezpiecz folder": "Secure folder",
    "Zapis w folderze receivera tylko dla administratorów (receiver dalej zapisuje ustawienia i się aktualizuje)":
        "Only administrators can write to the receiver folder (the receiver still saves settings and updates itself)",
    "✓ Nie wykryto problemów.": "✓ No problems found.",
    "✓ Nowy klucz w schowku - wpisz go jako key w receiver.toml i w sender.toml, potem uruchom oba programy ponownie.":
        "✓ New key in the clipboard - put it as key in receiver.toml and in sender.toml, then restart both programs.",
    "Odrzucono przeterminowane pakiety nadajnika (powtórzone nagranie albo problem z zegarem)":
        "Expired sender packets rejected (a replayed recording or a clock problem)",
    # ---------- main window ----------
    "Wynik": "Result",
    "Dostępna aktualizacja: {n}": "Update available: {n}",
    "Adres nadajnika: {ip}": "Sender address: {ip}",
    "Nadajnik ma inną wersję ({s}) niż receiver ({r}) - Aktualizuj pobierze tę samą na obu":
        "The sender has a different version ({s}) than the receiver ({r}) - Update gets the same one on both",
    "Kliknij Aktualizuj w oknie": "Click Update in the window",
    "{n} zmiana": "{n} change",
    "{n} zmiany": "{n} changes",
    "{n} zmian": "{n} changes",
    "Aktualizacja nie powiodła się: {err}": "Update failed: {err}",
    "Fizycznie": "Physical",
    "Pad {n}": "Pad {n}",
    "Wyłącz": "Power off",
    "Wyłączyć?": "Turn off?",
    "Rozłącza pada przez Bluetooth - pad się wyłącza": "Disconnects the pad over Bluetooth - it switches off",
    "Test wibracji": "Test rumble",
    "Krótka wibracja i mignięcie lightbara - sprawdza, czy wibracja dochodzi do pada":
        "A short rumble and lightbar flash - checks that rumble reaches the pad",
    "Pad master - kliknij, aby zdjąć": "Master pad - click to remove",
    "Kliknij: ten pad zostaje masterem": "Click: this pad becomes the master",
    "●  połączony": "●  connected",
    "●  brak sygnału": "●  no signal",
    "○  niepodłączony": "○  not connected",
    "b/d": "n/a",
    "Wirtualny pad: {pad}  ·  touchpad: {tp}": "Virtual pad: {pad}  ·  touchpad: {tp}",
    "dotyk w grze": "game touch",
    "wył.": "off",
    "mysz": "mouse",
    "profil: {name}": "profile: {name}",
    "domyślny": "default",
    "Touchpad jako mysz": "Touchpad as mouse",
    "Receiver (gesty receivera)": "Receiver (receiver gestures)",
    "Sterownik HIDMaestro (touchpad Windows)": "HIDMaestro driver (Windows touchpad)",
    "OBSŁUGA TOUCHPADA": "TOUCHPAD HANDLING",
    "Touchpad w trybie myszy obsługuje": "In mouse mode the touchpad is handled by",
    "Kursor, stuknięcia, przewijanie i gesty obsługuje Windows: Ustawienia → Bluetooth i urządzenia → Touchpad. Poniższe "
    "suwaki i PS + ↑ / ↓ dotyczą tylko obsługi receivera.":
        "Windows handles the cursor, taps, scrolling and gestures: Settings → Bluetooth & devices → Touchpad. The sliders "
        "below and PS + ↑ / ↓ only apply to the receiver's own handling.",
    "brak HIDMaestro.Core.dll": "HIDMaestro.Core.dll is missing",
    "Sterownik HIDMaestro jest niedostępny - touchpad obsługuje receiver. Powód: {why}":
        "The HIDMaestro driver is unavailable - the receiver handles the touchpad. Reason: {why}",
    "Touchpad ze sterownika niedostępny - działa obsługa receivera: {why}":
        "Driver touchpad unavailable - the receiver handles it: {why}",
    "Mysz ze sterownika niedostępna - kursor przez SendInput (nie działa m.in. na oknie UAC): {why}":
        "Driver mouse unavailable - the cursor uses SendInput (it does not reach the UAC prompt, among others): {why}",
    "Nowa wersja HIDMaestro: {v} (receiver używa przypiętej {p}) - przyjdzie z aktualizacją receivera":
        "New HIDMaestro version: {v} (the receiver uses the pinned {p}) - it arrives with a receiver update",
    "Haptyka i głośnik z gry wymagają HIDMaestro (pad USB composite) - {why}. Testy działają.":
        "Game haptics and speaker need HIDMaestro (USB composite pad) - {why}. The tests work.",
    "Touchpad jako dotyk DS4": "Touchpad as DS4 touch",
    "Ustawienia": "Settings",
    "Tryb konsoli, mysz touchpada, pad master, okno, język": "Console mode, touchpad mouse, master pad, window, language",
    "Uruchamia receiver od nowa (pady na chwilę znikną, niezapisane zmiany profilu przepadną)":
        "Restarts the receiver (pads disappear for a moment, unsaved profile changes are lost)",
    "Zakończ": "Quit",
    "Zakończyć?": "Quit?",
    "Zatrzymuje receiver - wirtualne pady znikają": "Stops the receiver - the virtual pads disappear",
    "Pełny ekran (F11)": "Full screen (F11)",
    "Wyjdź z pełnego ekranu (F11)": "Exit full screen (F11)",
    "Kliknij część pada, aby ją zremapować.": "Click any part of the pad to remap it.",
    "Wybrane": "Selected",
    "Gyro": "Gyro",
    "Dostępność": "Accessibility",
    "Zmiany": "Changes",
    "Zmiany ({n})": "Changes ({n})",
    "Zapisz": "Save",
    "Zapisz profil do remap.json (Ctrl+S)": "Write the profile to remap.json (Ctrl+S)",
    "Cofnij": "Revert",
    "Wróć do zapisanej wersji tego profilu": "Go back to the saved version of this profile",
    "Usuń wszystkie zmiany w tym profilu": "Clear every change in this profile",
    "Pokaż okno": "Show window",
    "●  Nadajnik online": "●  Sender online",
    "●  Nadajnik offline": "●  Sender offline",
    " (ładuje się)": " (charging)",
    "Bateria nadajnika: {pct}%": "Sender battery: {pct}%",
    "Niska bateria": "Low battery",
    "DualSense bridge - NISKA BATERIA": "DualSense bridge - LOW BATTERY",
    "Nadajnik": "Sender",
    "Brak podłączonych padów": "No pads connected",
    # ---------- panels ----------
    "Nowy profil dla gry": "New profile for a game",
    "Usuń": "Delete",
    "Usunąć?": "Sure?",
    "Nazwa programu jak w Menedżerze zadań → Szczegóły": "Program name as shown in Task Manager → Details",
    "Zacznij od bieżących ustawień": "Start from the current settings",
    "Utwórz": "Create",
    "Anuluj": "Cancel",
    "Program gry (jak w Menedżerze zadań → Szczegóły)": "Game program (as in Task Manager → Details)",
    "— wyłączony —": "— disabled —",
    "Kliknij przycisk, spust albo gałkę na rysunku pada, aby ją zremapować lub dostroić.":
        "Click a button, trigger or stick on the controller to remap or tune it.",
    "Działa jak": "Acts as",
    "Domyślnie": "Default",
    "Strefa martwa (ignoruj lekkie dotknięcia do)": "Deadzone (ignore light touches up to)",
    "Pełne wciśnięcie od": "Full press at",
    "Domyślna reakcja": "Default response",
    "Gra widzi dane tej gałki z": "The game sees this stick's data from",
    "Odwróć X": "Invert X",
    "Odwróć Y": "Invert Y",
    "Strefa martwa": "Deadzone",
    "Pełne wychylenie od": "Full tilt at",
    "Krzywa (powyżej 1 = dokładniejsze małe ruchy)": "Curve (above 1 = finer small moves)",
    "Anty-strefa martwa (pokonuje strefę martwą gry)": "Anti-deadzone (beats the game's own deadzone)",
    "Klik gałki ({b}) działa jak": "Stick click ({b}) acts as",
    "CELOWANIE ŻYROSKOPEM": "GYRO AIM",
    "Tryb": "Mode",
    "Obracaj padem, aby celować: jako prawa gałka (każda gra) albo jako mysz.":
        "Turn the pad to aim: as the right stick (any game) or as a mouse.",
    "Zawsze": "Always",
    "Aktywne (zawsze albo przy trzymanym przycisku)": "Active (always, or while holding the button)",
    "Czułość": "Sensitivity",
    "Odwróć w poziomie": "Invert horizontal",
    "Odwróć w pionie": "Invert vertical",
    "Anty-strefa martwa (małe obroty też ruszają widokiem)": "Anti-deadzone (small turns still move the view)",
    "Ten profil nie jest teraz używany.": "This profile is not in use right now.",
    "● Gyro aktywne": "● Gyro active",
    "Gyro nieaktywne": "Gyro idle",
    "Gyro nieaktywne — przytrzymaj {b}": "Gyro idle — hold {b}",
    "Usuń tę zmianę": "Remove this change",
    "Brak zmian - wszystko działa domyślnie.": "No changes - everything works as default.",
    # ---------- buttons and sticks ----------
    "Krzyżyk (X)": "Cross (X)",
    "Kółko (O)": "Circle (O)",
    "Trójkąt": "Triangle",
    "Kwadrat": "Square",
    "L1": "L1",
    "R1": "R1",
    "Share / Create": "Share / Create",
    "Options": "Options",
    "Przycisk PS": "PS button",
    "L3 (gałka)": "L3 (stick)",
    "R3 (gałka)": "R3 (stick)",
    "D-pad góra": "D-pad Up",
    "D-pad dół": "D-pad Down",
    "D-pad lewo": "D-pad Left",
    "D-pad prawo": "D-pad Right",
    "L2 (spust)": "L2 (trigger)",
    "R2 (spust)": "R2 (trigger)",
    "Lewa gałka": "Left stick",
    "Prawa gałka": "Right stick",
    "Wyłączona (środek)": "Disabled (centered)",
    "Lewa gałka (klik = L3)": "Left stick (click = L3)",
    "Prawa gałka (klik = R3)": "Right stick (click = R3)",
    "Wyłączone": "Off",
    "Prawa gałka (działa w każdej grze)": "Right stick (works in every game)",
    "Mysz (strzelanki na PC, menu)": "Mouse (PC shooters, menus)",
    "TOUCHPAD": "TOUCHPAD",
    # ---------- profile editor ----------
    "Wpisz nazwę pliku .exe gry, np. eldenring.exe": "Type the game's .exe file name, e.g. eldenring.exe",
    "Domyślny": "Default",
    "● = profil teraz w użyciu": "● = profile in use right now",
    "● Zastosowano na żywo - jeszcze niezapisane": "● Applied live - not saved yet",
    "● Profil gry jeszcze niezapisany": "● Game profile not saved yet",
    "✓ Zgodny z zapisanym profilem": "✓ Matches saved profile",
    "Używany teraz.": "In use right now.",
    "Używany automatycznie, gdy aktywnym oknem jest {name}.": "Used automatically while {name} is the active window.",
    "Używany, gdy żaden profil gry nie pasuje do aktywnego okna.": "Used when no game profile matches the active window.",
    "{text}  Aktywne okno: {game}.": "{text}  Active window: {game}.",
    "wyłączony": "disabled",
    "odwróć X": "invert X",
    "odwróć Y": "invert Y",
    "środek": "centered",
    "zawsze": "always",
    "przytrzymaj {b}": "hold {b}",
    "prawa gałka": "right stick",
    "Gyro: {mode}, {hold}, czułość {sens}×": "Gyro: {mode}, {hold}, sensitivity {sens}×",
    "Reakcja {b}: strefa martwa {dz}, pełne od {mx}": "{b} response: deadzone {dz}, full at {mx}",
    "strefa martwa": "deadzone",
    "pełne od": "full at",
    "krzywa": "curve",
    "anty-strefa martwa": "anti-deadzone",
    "{stick} - reakcja: {parts}": "{stick} response: {parts}",
    "Utworzono profil dla {exe} - zapisz go, żeby go zachować": "Profile for {exe} created - save it to keep it",
    "Profil usunięty": "Profile deleted",
    "Zastosowano (niezapisane)": "Applied (not saved)",
    "usuwać można tylko profile gier": "only game profiles can be deleted",
    "Zapisano - {file}": "Saved - {file}",
    "Usunięto - {file}": "Deleted - {file}",
    "Usunięto": "Deleted",
    "Zapis nieudany: {err}": "Save failed: {err}",
    # ---------- link ----------
    "ping {ms} ms": "ping {ms} ms",
    "strata {pct}%": "loss {pct}%",
    "pad {hz} Hz": "pad {hz} Hz",
    "{n} pkt/s": "{n} pkt/s",
    # ---------- settings window ----------
    "Tryb konsoli": "Console mode",
    "Mysz": "Mouse",
    "Master": "Master",
    "Okno": "Window",
    "Przetestuj": "Test",
    "Włącza tryb konsoli na kilka sekund z wartościami z tego okna, potem wraca do trybu rozszerzonego":
        "Turns console mode on for a few seconds with the values from this window, then back to extended mode",
    "Podwójne kliknięcie wybranego przycisku pada przełącza ekran i dźwięk między monitorem a telewizorem. "
    "Brak sygnału z pada przez ustawiony czas wraca do trybu rozszerzonego (oba ekrany).":
        "Double-pressing the chosen pad button switches the screen and sound between the monitor and the TV. "
        "No signal from the pad for the set time returns to extended mode (both screens).",
    "Przycisk pada (podwójne kliknięcie)": "Pad button (double press)",
    "Wybierz na padzie": "Pick on the pad",
    "Naciśnij przycisk na padzie… (klik = anuluj)": "Press a button on the pad… (click = cancel)",
    "Odstęp między kliknięciami": "Time between presses",
    "Auto-OFF po braku sygnału z pada": "Auto-OFF after no signal from the pad",
    "Dźwięk po włączeniu (TV)": "Sound when on (TV)",
    "Dźwięk po wyłączeniu (komputer)": "Sound when off (computer)",
    "Odśwież listę urządzeń": "Refresh device list",
    "— nie zmieniaj dźwięku —": "— don't change sound —",
    "{name} (niedostępne)": "{name} (unavailable)",
    "Rozdzielczość TV po włączeniu": "TV resolution when on",
    "Skalowanie TV": "TV scaling",
    "— bez zmiany —": "— no change —",
    "Ekran przy starcie receivera": "Screen when the receiver starts",
    "Rozszerz: oba ekrany aktywne": "Extend: both screens active",
    "Tylko monitor": "Monitor only",
    "Przełączanie działa tylko, gdy na pierwszym planie jest jeden z tych programów (jeden w linii) - "
    "w grze podwójne kliknięcie nic nie robi, a włączenie po połączeniu mastera czeka na wyjście z gry. "
    "Pusta lista = bez blokady.":
        "Switching works only while one of these programs is in the foreground (one per line) - in a game the "
        "double press does nothing and turning on after the master connects waits until you leave the game. "
        "Empty list = no blocking.",
    "Dozwolone programy (pulpit, Steam, launchery)": "Allowed programs (desktop, Steam, launchers)",
    "Przywróć domyślną listę": "Restore default list",
    "Zmiana trybu konsoli lub języka uruchamia receiver od nowa (pady na chwilę znikną). Niezapisane zmiany "
    "profilu (Zapisz w oknie głównym) zostaną utracone.":
        "Changing console mode or language restarts the receiver (pads disappear for a moment). Unsaved profile "
        "changes (Save in the main window) are lost.",
    "Touchpad jako mysz (PS + klik touchpada przełącza). Zmiany działają od razu po zapisie.":
        "Touchpad as a mouse (PS + touchpad click toggles). Changes apply right after saving.",
    "Czułość kursora": "Cursor sensitivity",
    "Kursor stoi po wciśnięciu i puszczeniu kliku [ms]": "Cursor holds still after press and release [ms]",
    "Cofnij ruch sprzed kliknięcia [ms] (docisk palca przesuwa kursor)":
        "Undo movement before the click [ms] (pressing the finger moves the cursor)",
    "Przeciąganie z wciśniętym klikiem zaczyna się po (jednostki touchpada)":
        "Dragging with the click held starts after (touchpad units)",
    "Domyślne": "Defaults",
    "0 ms wyłącza daną poprawkę. Gdy kursor wciąż ucieka przy kliknięciu - zwiększ oba czasy; gdy przeciąganie "
    "(np. okna) rusza za późno - zmniejsz ostatni suwak.":
        "0 ms turns a fix off. If the cursor still moves when clicking - raise both times; if dragging "
        "(e.g. a window) starts too late - lower the last slider.",
    "Master to jeden pad z dodatkowymi uprawnieniami (np. gdy grają dzieci). Szybka zmiana: korona na karcie "
    "pada w oknie głównym albo przytrzymanie PS + R3 na padzie, gdy master nie jest połączony.":
        "The master is one pad with extra rights (e.g. when kids play). Quick change: the crown on the pad card "
        "in the main window or holding PS + R3 on the pad while the master is not connected.",
    "Pad master": "Master pad",
    "TYLKO MASTER MOŻE": "ONLY THE MASTER CAN",
    "Gdy master nie jest podłączony": "When the master is not connected",
    "AKCJE: PS + PRZYCISK": "ACTIONS: PS + BUTTON",
    "  (przytrzymaj)": "  (hold)",
    "Przycisk z kombinacji nie trafia do gry. Akcje z dopiskiem \"przytrzymaj\" wymagają trzymania ok. 1 s "
    "(krótka wibracja = trzymaj dalej). Wyłączenie PC daje 10 s na \"shutdown /a\".":
        "The combo button does not reach the game. Actions marked \"hold\" need about 1 s (a short rumble = keep "
        "holding). Shutting down the PC gives 10 s for \"shutdown /a\".",
    "— brak mastera (każdy pad może wszystko) —": "— no master (every pad can do everything) —",
    "Pad {n}  ·  {key}": "Pad {n}  ·  {key}",
    "{key}  (niepodłączony)": "{key}  (not connected)",
    "Ekran, na którym pojawia się okno DualSense bridge": "Screen the DualSense bridge window opens on",
    "Okno otwiera się (z ikony w zasobniku, przy starcie) na środku wybranego ekranu. Gdy tego ekranu nie ma "
    "(np. monitor wyłączony w trybie konsoli), okno zostaje na dostępnym ekranie.":
        "The window opens (from the tray icon, at start) in the middle of the chosen screen. If that screen is "
        "missing (e.g. the monitor is off in console mode), the window stays on an available screen.",
    "Tam, gdzie okno było ostatnio": "Where the window was last",
    "Ekran {n}: {name}  ({w}×{h}){prim}": "Screen {n}: {name}  ({w}×{h}){prim}",
    "  · główny": "  · primary",
    "{key} (teraz niepodłączony)": "{key} (not connected now)",
    "Wygląd okna": "Window mode",
    "Okno na cały ekran roboczy": "Window filling the screen",
    "Okno o wybranej rozdzielczości": "Window with a chosen resolution",
    "Rozdzielczość okna": "Window resolution",
    "Pełny ekran": "Full screen",
    "Język": "Language",
    "Ten sam przycisk przypisano do dwóch akcji mastera.": "The same button is assigned to two master actions.",
    "Nie udało się zapisać {path}: {err}": "Could not save {path}: {err}",
    "✓ Zapisano - działa od razu.": "✓ Saved - works right away.",
    "Nie można odczytać urządzeń audio: {err} (pip install pycaw)": "Cannot read audio devices: {err} (pip install pycaw)",
    "Tryb konsoli nie działa w tym uruchomieniu.": "Console mode is not running in this session.",
    "Test: TV i dźwięk TV na {s} s, potem powrót do trybu rozszerzonego.":
        "Test: TV and TV sound for {s} s, then back to extended mode.",
    # ---------- master pad / mouse (rx_settings) ----------
    "Tryb konsoli (ekran i dźwięk)": "Console mode (screen and sound)",
    "Minimalizacja gry (tryb konsoli)": "Minimise the game (console mode)",
    "Minimalizacja gry z pada": "Minimise the game from the pad",
    "MINIMALIZACJA GRY": "MINIMISE THE GAME",
    "Przy włączonym trybie konsoli podwójne kliknięcie touchpada (pady bez touchpada: Share / View) "
    "minimalizuje grę i pokazuje wybrany ekran; to samo ponownie wraca do gry. Kto może: Ustawienia → Master.":
        "With the console mode on, a double touchpad click (pads without a touchpad: Share / View) minimises the game "
        "and shows the chosen screen; the same again returns to the game. Who may: Settings → Master.",
    "Zamiast gry pokaż": "Show instead of the game",
    "Okno receivera": "Receiver window",
    "Pulpit": "Desktop",
    "Minimalizacja gry - błąd: {err}": "Minimise the game - error: {err}",
    "{pad}: gra {exe} zminimalizowana": "{pad}: game {exe} minimised",
    "{pad}: powrót do gry {exe}": "{pad}: back to the game {exe}",
    "Akcje systemowe (PS + przycisk)": "System actions (PS + button)",
    "Przytrzymanie PS: Game Bar / Big Picture": "Holding PS: Game Bar / Big Picture",
    "PS w grze i w Steam (menu, nakładka)": "PS in games and Steam (menu, overlay)",
    "Zrzut ekranu (PS + Share)": "Screenshot (PS + Share)",
    "Zmiana profilu (PS + ← / →)": "Profile change (PS + ← / →)",
    "Touchpad jako mysz (PS + klik)": "Touchpad as mouse (PS + click)",
    "Czułość myszy (PS + ↑ / ↓)": "Mouse sensitivity (PS + ↑ / ↓)",
    "Pauza gry (Esc)": "Pause game (Esc)",
    "Zamknij grę": "Close game",
    "Uśpij komputer": "Sleep the PC",
    "Wyłącz komputer": "Shut down the PC",
    "Zamień graczy P1 ↔ P2 (przy dwóch padach)": "Swap players P1 ↔ P2 (with two pads)",
    "Gracze wrócili na swoje miejsca (P1 i P2 jak na początku)": "Players are back in their own places (P1 and P2 as at the start)",
    "Zamiana graczy działa tylko przy dwóch połączonych padach": "Swapping players only works with exactly two connected pads",
    "Zamieniono graczy: {a} steruje teraz jako P{pb}, {b} jako P{pa}": "Players swapped: {a} now plays as P{pb}, {b} as P{pa}",
    "Zamiana graczy wyłączona ({why})": "Player swap turned off ({why})",
    "pad się rozłączył": "a pad disconnected",
    "połączył się pad": "a pad connected",
    "każdy pad może wszystko": "every pad can do everything",
    "zastrzeżone funkcje są wyłączone": "restricted features are off",
    "Pad {n} nie przysłał jeszcze identyfikatora (MAC) - spróbuj za chwilę":
        "Pad {n} has not sent its ID (MAC) yet - try again in a moment",
    "Bez zmian": "No change",
    "Zapisano": "Saved",
    # ---------- console mode (notifications) ----------
    "Tryb konsoli włączony": "Console mode on",
    "Tryb konsoli wyłączony": "Console mode off",
    "Brak sygnału z pada przez {s} s": "No signal from the pad for {s} s",
    "koniec testu": "end of test",
    "połączono pad master (pad {n})": "master pad connected (pad {n})",
    "po restarcie receivera": "after receiver restart",
    "zamknięcie receivera": "receiver closing",
    "wyłączanie komputera": "shutting down the PC",
    "usypianie komputera": "putting the PC to sleep",
    "wyłączanie Windows": "Windows shutting down",
    # ---------- window layout (sections, buttons) ----------
    "PRZEŁĄCZANIE": "SWITCHING",
    "TELEWIZOR I DŹWIĘK": "TV AND SOUND",
    "BLOKADA W GRZE": "IN-GAME LOCK",
    "KURSOR": "CURSOR",
    "KLIKNIĘCIE": "CLICK",
    "OKNO": "WINDOW",
    "JĘZYK": "LANGUAGE",
    "PAD MASTER": "MASTER PAD",
    "Włącz po połączeniu pada master (bez mastera: pierwszego pada)":
        "Turn on when the master pad connects (no master: the first pad)",
    "Wyłączasz go tym samym podwójnym kliknięciem; zostaje wyłączony do następnego połączenia mastera.":
        "Turn it off with the same double press; it stays off until the master connects again.",
    "Zmiana języka działa po restarcie receivera.": "The language changes after the receiver restarts.",
    "Przejęcie na padzie: PS + R3 przez {s} s": "Take over on the pad: PS + R3 for {s} s",
    "Wibracja": "Rumble",
    "Wibracje": "Rumble",
    # ---------- rumble ----------
    "wibracja: niedostępna": "rumble: unavailable",
    "Na nadajniku: doas python3 sender_rumble.py --test": "On the sender: doas python3 sender_rumble.py --test",
    "wibracja: wyłączona": "rumble: off",
    "W sender.toml ustaw rumble = \"auto\".": "Set rumble = \"auto\" in sender.toml.",
    "wibracja: brak uprawnień": "rumble: no permission",
    "Nadajnik nie może otworzyć /dev/hidraw - uruchom go przez doas albo zainstaluj usługę: doas ./install-service.sh":
        "The sender cannot open /dev/hidraw - run it with doas or install the service: doas ./install-service.sh",
    "wibracja: brak w jądrze": "rumble: missing in kernel",
    "Jądro nadajnika nie ma CONFIG_PLAYSTATION_FF ani CONFIG_HIDRAW - bez jednej z nich pad nie wibruje.":
        "The sender's kernel has neither CONFIG_PLAYSTATION_FF nor CONFIG_HIDRAW - the pad cannot rumble without one of them.",
    "wibracja: nie znaleziono pada": "rumble: pad not found",
    "Nadajnik nie znalazł /dev/hidraw tego pada - na nadajniku: doas python3 sender_rumble.py --test":
        "The sender did not find /dev/hidraw of this pad - on the sender: doas python3 sender_rumble.py --test",
    "sterownik": "driver",
    "wibracja: {ways}": "rumble: {ways}",
    # ---------- update ----------
    "Aktualizuj": "Update",
    "Aktualizować?": "Update?",
    "Aktualizuję…": "Updating…",
    "Pobieranie aktualizacji…": "Downloading update…",
    "Pobiera nową wersję z GitHuba (git pull) dla receivera i nadajnika; oba uruchamiają się od nowa":
        "Downloads the new version from GitHub (git pull) for the receiver and the sender; both restart",
    "wersja {v}": "version {v}",
    "nieznana": "unknown",
    "Ostatnia zmiana: {s}": "Latest change: {s}",
    "Wersja nieznana - folder nie jest klonem git": "Version unknown - the folder is not a git clone",
    "Nadajnik: wersja {s}, receiver: {r} - kliknij Aktualizuj": "Sender: version {s}, receiver: {r} - click Update",
    "Nadajnik: wersja {s}": "Sender: version {s}",
    "Nadajnik nie podaje wersji (starsza wersja albo nie klon git)":
        "The sender does not report its version (older version or not a git clone)",
    "nadajnik niepołączony - zaktualizuje się następnym razem": "sender not connected - it will be updated next time",
    "nadajnik w starej wersji - zaktualizuj go raz ręcznie (git pull na urządzeniu nadajnika)":
        "the sender is too old - update it once by hand (git pull on the sender device)",
    "nadajnik: najnowsza wersja": "sender: latest version",
    "nadajnik: zaktualizowany, uruchamia się od nowa": "sender: updated, restarting",
    "nadajnik: jego folder to nie klon git - na urządzeniu nadajnika: "
    "git clone https://github.com/matt400/controller-udp-bridge i doas ./install-service.sh z nowego folderu":
        "sender: its folder is not a git clone - on the sender device: git clone https://github.com/matt400/controller-udp-bridge "
        "and doas ./install-service.sh from the new folder",
    "nadajnik: brak git na urządzeniu nadajnika (doas apk add git)": "sender: git missing on the sender device (doas apk add git)",
    "nadajnik: git pull nie powiódł się (szczegóły w logu nadajnika)": "sender: git pull failed (details in the sender log)",
    "nadajnik: git pull nie powiódł się: {msg}": "sender: git pull failed: {msg}",
    "usługa nadajnika nie ma dostępu do prywatnego repozytorium - na urządzeniu nadajnika raz: "
    "sender/setup-update-key.sh (klucz tylko do odczytu, instrukcja w skrypcie)":
        "the sender service has no access to the private repository - run once on the sender device: "
        "sender/setup-update-key.sh (read-only key, the script explains the steps)",
    "nadajnik nie odpowiedział": "the sender did not respond",
    "nadajnik jeszcze pobiera aktualizację - jego wersję zobaczysz przy „Nadajnik online”":
        "the sender is still updating - its version will show next to \"Sender online\"",
    "Czekam na nadajnik… {n} s": "Waiting for the sender… {n} s",
    "Instalacja bibliotek (pip) trwa zbyt długo - uruchom update.bat":
        "Installing libraries (pip) is taking too long - run update.bat",
    "Folder nie jest repozytorium git (pobrany jako ZIP?) - sklonuj: git clone https://github.com/matt400/controller-udp-bridge":
        "The folder is not a git repository (downloaded as ZIP?) - clone it: git clone https://github.com/matt400/controller-udp-bridge",
    "Nie znaleziono git w Program Files - zainstaluj Git for Windows dla wszystkich użytkowników (git-scm.com)":
        "git not found in Program Files - install Git for Windows for all users (git-scm.com)",
    "git pull nie powiódł się: {msg}": "git pull failed: {msg}",
    "Masz najnowszą wersję": "You have the latest version",
    "Zaktualizowano ({n} zmian): {old} → {new}": "Updated ({n} changes): {old} → {new}",
    "pip nie zadziałał ({msg}) - uruchom jako administrator: {cmd}": "pip failed ({msg}) - run as administrator: {cmd}",
    "pip: {msg}": "pip: {msg}",
    "nowe biblioteki zainstalowane": "new libraries installed",
    "Uruchom ponownie receiver (przycisk Restart w oknie), żeby działał nowy kod.":
        "Restart the receiver (Restart button in the window) to run the new code.",
    # ---------- icons ----------
    "Ekran": "Screen",
    "Uruchom ponownie": "Restart",
    "Kopie ustawień": "Settings backups",
    "Opóźnienie": "Latency",
    "Nowy profil gry": "New game profile",
    # ---------- latency pad -> game ----------
    "Opóźnienie pad → gra": "Latency pad → game",
    "średnia · {stats} ms · {n} próbek z 5 s": "average · {stats} ms · {n} samples from 5 s",
    "Bluetooth (ponad minimum)": "Bluetooth (above minimum)",
    "Nadajnik (jądro → wysłanie)": "Sender (kernel → send)",
    "Sieć": "Network",
    "PC (odbiór → wirtualny pad)": "PC (receive → virtual pad)",
    "Brak pomiaru: pad leży albo nadajnik jest w starszej wersji (Aktualizuj).":
        "No measurement: the pad is idle or the sender is an older version (Update).",
    "Średnie odcinków. Stała część radia Bluetooth (~1–2 ms) jest niemierzalna.":
        "Segment averages. The fixed part of the Bluetooth radio (~1–2 ms) cannot be measured.",
    "zwykle ≤ {p95} · max {max}": "usually ≤ {p95} · max {max}",
    "zwykle = 95 na 100 pomiarów było tak szybkich albo szybszych, max = najwolniejszy pomiar":
        "usually = 95 of 100 measurements were this fast or faster, max = the slowest measurement",
    "Przycisk → gra": "Button → game",
    "średnia · {stats} ms · {n} z ostatnich {keep} naciśnięć": "average · {stats} ms · {n} of the last {keep} presses",
    "Tylko przyciski, D-pad i spusty (wciśnięcie / puszczenie) - bez gałek i żyroskopu.":
        "Buttons, D-pad and triggers only (press / release) - no sticks or gyro.",
    "Wyzeruj pomiar przycisk → gra": "Reset the button → game measurement",
    "Wyzeruj": "Reset",
    # ---------- trigger effects ----------
    "EFEKT SPUSTU": "TRIGGER EFFECT",
    "Efekt": "Effect",
    "Jak w profilu pada": "As in the pad profile",
    "W tej grze spust działa tak, jak ustawiono w profilu domyślnym pada.":
        "In this game the trigger works as set in the pad's default profile.",
    "Wyłączony": "Off",
    "Spust bez efektu.": "Trigger without an effect.",
    "Opór": "Resistance",
    "Stały opór od wybranego miejsca skoku, np. gaz i hamulec w wyścigach.":
        "Constant resistance from the chosen point of travel, e.g. throttle and brake in racing games.",
    "Klik": "Click",
    "Opór narasta do wybranego punktu i puszcza z kliknięciem - jak spust broni.":
        "Resistance builds up to the chosen point and releases with a click - like a gun trigger.",
    "Drgania": "Vibration",
    "Spust drga stale od wybranego miejsca skoku.": "The trigger vibrates constantly from the chosen point of travel.",
    "Od (skok spustu)": "From (trigger travel)",
    "Punkt kliku (skok spustu)": "Click point (trigger travel)",
    "Siła": "Strength",
    "Siła drgań": "Vibration strength",
    "Częstotliwość drgań": "Vibration frequency",
    "Gra przez DS4 nie ustawi efektów DualSense, więc robi to nadajnik. W profilu gry „Jak w profilu pada” bierze "
    "ustawienie z profilu domyślnego.":
        "A game talking to a DS4 can't set DualSense effects, so the sender does. In a game profile "
        "“As in the pad profile” takes the setting from the default profile.",
    "WIBRACJA Z GRY NA SPUSTACH": "GAME RUMBLE ON TRIGGERS",
    "Wibracja z gry": "Game rumble",
    "Włączona": "On",
    "Wyłączona": "Off",
    "Siła (względem wibracji pada)": "Strength (relative to pad rumble)",
    "Namiastka wibracji spustów: L2 drga jak duży silnik pada, R2 jak mały. Na czas wibracji zastępuje efekt spustu, "
    "po chwili ciszy efekt wraca. Wspólne dla L2 i R2.":
        "A stand-in for trigger rumble: L2 vibrates like the pad's large motor, R2 like the small one. While it "
        "vibrates it replaces the trigger effect, which comes back after a short pause. Shared by L2 and R2.",
    "Efekty spustów są tylko dla pada master (Ustawienia -> Master).":
        "Trigger effects are for the master pad only (Settings -> Master).",
    "Efekty spustów (opór, klik, wibracja)": "Trigger effects (resistance, click, vibration)",
    "Klik {b}: w {pos}%, siła {force}/8": "Click {b}: at {pos}%, strength {force}/8",
    "Wibracja {b}: od {start}%, siła {amp}/8, {freq} Hz": "Vibration {b}: from {start}%, strength {amp}/8, {freq} Hz",
    "Efekt {b}: wyłączony": "Effect {b}: off",
    "Wibracja z gry na spustach: siła {gain}%, {freq} Hz": "Game rumble on triggers: strength {gain}%, {freq} Hz",
    "Wibracja z gry na spustach: wyłączona": "Game rumble on triggers: off",
    "klik {n}": "click {n}",
    "drgania {n}": "vibr {n}",
    "bez efektu": "no effect",
    "wibr. gry": "game rumble",
    "Opór wymaga raportu HID w nadajniku (jak wibracja przez HID) - nadajnik go nie ma.":
        "Resistance needs the HID report in the sender (like rumble via HID) - the sender doesn't have it.",
    "Opór {b}: od {start}%, siła {force}/8": "Resistance {b}: from {start}%, strength {force}/8",
    "opór {n}": "resist {n}",
    "ZAAWANSOWANE: REAKCJA SPUSTU": "ADVANCED: TRIGGER RESPONSE",
    "ZAAWANSOWANE: REAKCJA GAŁKI": "ADVANCED: STICK RESPONSE",
    "Usuń wszystkie": "Remove all",
    "Usunąć wszystkie?": "Remove all?",
    # ---------- settings backups ----------
    "Kopie": "Backups",
    "KOPIE USTAWIEŃ": "SETTINGS BACKUPS",
    "Przed każdą aktualizacją receiver kopiuje settings.json, console.json, remap.json, padcal.json "
    "i gyrostick.json (zostaje {n} ostatnich). Przywrócenie najpierw zapisuje kopię bieżących plików - "
    "też da się je cofnąć - a potem uruchamia receiver od nowa.":
        "Before every update the receiver copies settings.json, console.json, remap.json, padcal.json and gyrostick.json "
        "(the last {n} are kept). Restoring first backs up the current files - so it can be undone too - and then restarts "
        "the receiver.",
    "Zrób kopię teraz": "Back up now",
    "{pad}: {exe} ustawia efekty spustów - pominięte (efekty spustów tylko dla pada master)":
        "{pad}: {exe} sets trigger effects - ignored (trigger effects are master pad only)",
    "{pad}: {exe} ustawia efekty spustów - idą do pada (spust z efektem w profilu zostaje z profilu)":
        "{pad}: {exe} sets trigger effects - passed to the pad (a trigger with an effect in the profile keeps the profile's)",
    "Nie ma jeszcze żadnej kopii.": "No backups yet.",
    "Przywróć": "Restore",
    "Przywrócić?": "Restore?",
    "Zastępuje bieżące ustawienia tymi z kopii i uruchamia receiver od nowa":
        "Replaces the current settings with the ones from the backup and restarts the receiver",
    "Nie udało się zrobić kopii: {err}": "Could not create a backup: {err}",
    "✓ Kopia zapisana.": "✓ Backup saved.",
    "Nie ma jeszcze plików ustawień do skopiowania.": "There are no settings files to back up yet.",
    "przed aktualizacją": "before update",
    "przed przywróceniem kopii": "before restoring a backup",
    "zrobiona ręcznie": "made manually",
    "Nie ma takiej kopii": "No such backup",
    "Kopia jest pusta": "The backup is empty",
    "Nie udało się przywrócić kopii: {err}": "Could not restore the backup: {err}",
    "Przywrócono kopię z {when} - receiver uruchomi się od nowa": "Restored the backup from {when} - the receiver will restart",
    "kopia ustawień zapisana": "settings backed up",
    "brak ustawień do skopiowania": "no settings to back up",
    "kopia ustawień nieudana: {err}": "settings backup failed: {err}",
    # ---------- event log ----------
    "Dziennik zdarzeń": "Event log",
    "DZIENNIK ZDARZEŃ": "EVENT LOG",
    "Schowaj dziennik zdarzeń": "Hide the event log",
    "Połączenia padów, master, tryb konsoli, błędy, aktualizacje": "Pad connections, master, console mode, errors, updates",
    "Wszystko": "Everything",
    "Ostrzeżenia i błędy": "Warnings and errors",
    "Tylko błędy": "Errors only",
    "Które wpisy pokazywać": "Which entries to show",
    " linii": " lines",
    "Limit linii w panelu (starsze znikają)": "Line limit in the panel (older lines disappear)",
    "Kopiuj": "Copy",
    "Kopiuj widoczne wpisy do schowka": "Copy the visible entries to the clipboard",
    "Wyczyść": "Clear",
    "Wyczyścić?": "Clear?",
    "Wyczyść dziennik": "Clear the log",
    "Zdarzenia z nadajnika: włączone": "Sender events: on",
    "Zdarzenia z nadajnika: wyłączone": "Sender events: off",
    "połączenia padów z nadajnikiem, Wake-on-LAN, błędy nadajnika": "pad connections to the sender, Wake-on-LAN, sender errors",
    "{pad} połączony": "{pad} connected",
    "{pad} rozłączony": "{pad} disconnected",
    "{pad}: pad {id}": "{pad}: pad {id}",
    "{pad}: brak sygnału przez {s} s - odłączony": "{pad}: no signal for {s} s - unplugged",
    "{pad}: przerwa w sygnale ponad {s} s": "{pad}: signal gap over {s} s",
    "{pad}: niska bateria ({pct}%)": "{pad}: low battery ({pct}%)",
    "{pad}: akcja mastera {action} nieudana: {err}": "{pad}: master action {action} failed: {err}",
    "Autostart ustawiony na uprawnienia administratora (HIDMaestro)": "Autostart set to administrator rights (HIDMaestro)",
    "Pady": "Pads",
    "Uruchom ponownie jako administrator": "Restart as administrator",
    "Stała kolejność graczy": "Fixed player order",
    "WIRTUALNE PADY": "VIRTUAL PADS",
    "Własna HIDMaestro.Core.dll (plik albo folder; puste = pobrana automatycznie)":
        "Own HIDMaestro.Core.dll (file or folder; empty = downloaded automatically)",
    "Pobieraj HIDMaestro automatycznie (GitHub, przypięta wersja)":
        "Download HIDMaestro automatically (GitHub, pinned version)",
    "HIDMaestro: sprawdzanie / pobieranie…": "HIDMaestro: checking / downloading…",
    "HIDMaestro {v} pobrany": "HIDMaestro {v} downloaded",
    " (przypięta wersja: {v})": " (pinned version: {v})",
    "Pobieranie HIDMaestro: {err}": "HIDMaestro download: {err}",
    "automatycznie": "automatic",
    "Kopiuj polecenie instalacji .NET 10": "Copy the .NET 10 install command",
    " (i {n} kolejnych od ostatniego zgłoszenia)": " (and {n} more since the last report)",
    "Receiver działa jako administrator, ale bez -E -s: Python wczytał pakiety z profilu użytkownika i zmienne PYTHON*, "
    "które może zmienić każdy program. Uruchom go ponownie przyciskiem w oknie albo z autostartu (te dodają -E -s same).":
        "The receiver runs as administrator but without -E -s: Python loaded packages from the user profile and PYTHON* "
        "variables, which any program can change. Restart it with the button in the window or from autostart (those add "
        "-E -s themselves).",
    "Skopiowano: {cmd} - wklej w zwykłym terminalu (bez administratora), potem „Sprawdź teraz”.":
        "Copied: {cmd} - paste it into an ordinary terminal (not as administrator), then \"Check now\".",
    "Brakuje .NET 10 - HIDMaestro go wymaga. Zainstaluj go poleceniem (przycisk niżej) albo ze strony {url}.":
        ".NET 10 is missing - HIDMaestro needs it. Install it with the command (button below) or from {url}.",
    "HIDMaestro {v} pobrany - zadziała po restarcie receivera": "HIDMaestro {v} downloaded - takes effect after a receiver restart",
    "Uruchom ponownie, by użyć HIDMaestro {v}": "Restart to use HIDMaestro {v}",
    "Pierwszy start z nową wersją HIDMaestro instaluje jej sterownik - trwa to chwilę.":
        "The first start with a new HIDMaestro version installs its driver - it takes a moment.",
    "Wersje HIDMaestro, które nie zadziałały: {v}": "HIDMaestro versions that did not work: {v}",
    "Zainstaluj zależności": "Install dependencies",
    "Instaluje biblioteki receivera z receiver\\requirements.txt (sprawdzone wersje i SHA-256) tam, gdzie widzi je receiver "
    "działający jako administrator.":
        "Installs the receiver's libraries from receiver\\requirements.txt (pinned versions and SHA-256) where a receiver "
        "running as administrator sees them.",
    "Instalowanie zależności (pip)…": "Installing dependencies (pip)…",
    "✓ Zależności zainstalowane - wirtualne pady powstają teraz": "✓ Dependencies installed - virtual pads are being created now",
    "Sprawdź teraz": "Check now",
    "KOLEJNOŚĆ GRACZY": "PLAYER ORDER",
    "Gry i Steam numerują pady wg kolejności podłączenia. Gdy pad 2 włączy się pierwszy, czeka ~1 s na pad 1: pady "
    "włączone razem powstają po kolei bez żadnego dodatkowego urządzenia (Steam Input nic nie widzi). Dopiero gdy pad 1 "
    "jest spóźniony, slot 1 dostaje pad zastępczy, który pad 1 potem przejmuje. Tryb „czekaj” nie tworzy zastępczego, ale "
    "pad 2 może wtedy zostać graczem 1. Który fizyczny pad to pad 1 / 2, pamięta nadajnik (slots.json, wg MAC).":
        "Games and Steam number pads in the order they connect. When pad 2 turns on first, it waits ~1 s for pad 1: pads "
        "switched on together are created in order with no extra device (Steam Input sees nothing). Only if pad 1 is late "
        "does slot 1 get a placeholder pad, which pad 1 takes over later. The wait mode never creates a placeholder, but "
        "pad 2 may then become player 1. The sender remembers which physical pad is pad 1 / 2 (slots.json, by MAC).",
    "Sposób": "Method",
    "Czekanie na pad 1 przed padem zastępczym": "Wait for pad 1 before using a placeholder pad",
    "Pad zastępczy tylko gdy pad 1 nie dołączy w ~1 s": "Placeholder pad only if pad 1 does not join within ~1 s",
    "Czekaj do 6 s na pad 1 (bez pada zastępczego)": "Wait up to 6 s for pad 1 (no placeholder pad)",
    "Teraz: {kinds}": "Now: {kinds}",
    "Teraz: żaden wirtualny pad nie jest podłączony": "Now: no virtual pad is plugged in",
    "Receiver działa bez uprawnień administratora - HIDMaestro nie utworzy padów.":
        "The receiver runs without administrator rights - HIDMaestro cannot create pads.",
    "Nadajnik online ({ip})": "Sender online ({ip})",
    "Nadajnik offline - brak pakietów od {s} s": "Sender offline - no packets for {s} s",
    "Błąd obsługi pakietu: {err}": "Packet handling error: {err}",
    "Master: {pad}": "Master: {pad}",
    "{pad}: {feature} - tylko pad master (Ustawienia → Master)": "{pad}: {feature} - master pad only (Settings → Master)",
    "{pad}: {feature} - wymaga sparowania z nadajnikiem": "{pad}: {feature} - needs pairing with the sender",
    "Przejęcie mastera (PS + R3)": "Taking the master over (PS + R3)",
    "brak": "none",
    "Tryb konsoli: {what} - błąd: {err}": "Console mode: {what} - error: {err}",
    "Tryb konsoli: przełączenie pominięte - na pierwszym planie {exe}": "Console mode: switch skipped - {exe} in the foreground",
    "Dostępna aktualizacja - nowych zmian: {n}": "Update available - new changes: {n}",
    "Aktualizacja: {text}": "Update: {text}",
    "Nadajnik uruchomiony (wersja {arg})": "Sender started (version {arg})",
    "Pad {n} połączony z nadajnikiem ({arg})": "Pad {n} connected to the sender ({arg})",
    "Pad {n} rozłączony od nadajnika": "Pad {n} disconnected from the sender",
    "Pad {n} wyłączony przez nadajnik ({arg})": "Pad {n} switched off by the sender ({arg})",
    "Wysłano Wake-on-LAN do {arg} (pad {n})": "Wake-on-LAN sent to {arg} (pad {n})",
    "Wake-on-LAN nieudany: {arg}": "Wake-on-LAN failed: {arg}",
    "Nadajnik stracił kontakt z receiverem": "The sender lost contact with the receiver",
    "Sieć na nadajniku niedostępna": "Network on the sender unavailable",
    "Błąd nadajnika: {arg}": "Sender error: {arg}",
    "Pad {arg} pominięty - wszystkie sloty nadajnika zajęte (max_pads w sender.toml)":
        "Pad {arg} ignored - all sender slots are taken (max_pads in sender.toml)",
    "Zdarzenie nadajnika {code}: {arg}": "Sender event {code}: {arg}",
    # ---------- lightbar ----------
    "Lightbar": "Lightbar",
    "NISKA BATERIA": "LOW BATTERY",
    "Próg niskiej baterii": "Low battery threshold",
    "Ten sam próg ma ostrzeżenie na karcie pada i powiadomienie z zasobnika. Ładujący się pad nie miga.":
        "The pad card warning and the tray notification use the same threshold. A charging pad doesn't blink.",
    "KOLOR LIGHTBARA": "LIGHTBAR COLOUR",
    "Poza grą (pulpit, Steam, launchery - lista w Trybie konsoli) zawsze świeci ten kolor. W grze może go zastąpić "
    "kolor gry, chyba że wyłączysz „Gra może zmienić kolor”. Miganie przy niskiej baterii działa zawsze, a potwierdzenia "
    "(np. złoty błysk mastera) są na wierzchu.":
        "Outside a game (desktop, Steam, launchers - the list in Console mode) this colour always shows. In a game the "
        "game's colour can replace it, unless you turn off \"A game can change the colour\". Low battery blinking always "
        "works, and confirmations (e.g. the master's gold flash) are on top.",
    "Aktualizacja nie odpowiada (git) - spróbuj ponownie albo uruchom update.bat":
        "The update isn't responding (git) - try again or run update.bat",
    "Gra może zmienić kolor (tylko w trakcie gry; wyłączone = zawsze ten kolor)":
        "A game can change the colour (only while playing; off = always this colour)",
    "{pad}: gra ustawiła kolor lightbara {hex} - ma pierwszeństwo przed kolorem z ustawień "
    "(Ustawienia → Lightbar → „Gra może zmienić kolor”)":
        "{pad}: the game set the lightbar colour {hex} - it takes priority over the colour from "
        "settings (Settings → Lightbar → \"A game can change the colour\")",
    "{pad}: program na PC ustawił kolor lightbara {hex} - poza grą świeci kolor z ustawień, w grze ten":
        "{pad}: a program on the PC set the lightbar colour {hex} - outside a game the colour from settings shows, in a "
        "game this one",
    "{pad}: program na PC ustawił kolor lightbara {hex} - pominięty (zawsze kolor z ustawień)":
        "{pad}: a program on the PC set the lightbar colour {hex} - ignored (always the colour from settings)",
    "Pad": "Pad",
    "Ustawienia domyślne": "Default settings",
    "Włączone: edytujesz ustawienia, które dostają pady bez własnego. Wyłączone: edytujesz wybrany pad.":
        "On: you edit the settings that pads without their own one get. Off: you edit the chosen pad.",
    "Przywróć ustawienia domyślne dla tego pada": "Use the default settings for this pad again",
    "Edytujesz ustawienia domyślne: dostają je pady bez własnego ustawienia.":
        "You are editing the default settings: pads without their own setting get them.",
    "Ten pad ma własne ustawienie.": "This pad has its own setting.",
    "Ten pad używa ustawień domyślnych. Zmiana poniżej da mu własne ustawienie.":
        "This pad uses the default settings. Changing anything below gives it its own setting.",
    "Kolor": "Colour",
    "Stały kolor": "Solid colour",
    "Kolor wg stanu baterii": "Colour by battery level",
    "Wybierz kolor": "Pick a colour",
    "Kolor lightbara": "Lightbar colour",
    "Kolor domyślny (idle_lightbar z receiver.toml)": "Default colour (idle_lightbar from receiver.toml)",
    "  (domyślny)": "  (default)",
    "Miganie na czerwono przy niskiej baterii (także w grze)": "Blink red on low battery (also in games)",
    # ---------- Wake-on-LAN ----------
    "Wake-on-LAN": "Wake-on-LAN",
    "WAKE-ON-LAN": "WAKE-ON-LAN",
    "Budzenie komputera z pada": "Wake the computer from the pad",
    "Gdy komputer nie odpowiada (wyłączony / uśpiony), przytrzymanie tej kombinacji na padzie wysyła z nadajnika magic "
    "packet. Przy działającym komputerze kombinacja idzie do receivera jak zwykle (np. pauza mastera), więc nic nie "
    "koliduje. Pad potwierdza wysłanie białym błyskiem, błąd - czerwonym.":
        "When the computer doesn't respond (off / asleep), holding this combination on the pad makes the sender send a "
        "magic packet. While the computer is running, the combination goes to the receiver as usual (e.g. the master's "
        "pause), so nothing clashes. The pad confirms with a white flash, an error with a red one.",
    "Kombinacja na padzie": "Combination on the pad",
    "Przytrzymanie": "Hold",
    "ADRESY": "ADDRESSES",
    "MAC karty sieciowej komputera": "Computer network card MAC",
    "Adres broadcast": "Broadcast address",
    "Puste = automatycznie: nadajnik zapamiętuje MAC komputera z tablicy ARP nadajnika, póki komputer działa, i wysyła "
    "na broadcast swojej sieci. Komputer musi mieć włączony Wake-on-LAN w BIOS / UEFI i we właściwościach karty "
    "sieciowej (najlepiej przewodowej).":
        "Empty = automatic: the sender remembers the computer's MAC from the sender's ARP table while the computer is "
        "running, and sends to its network's broadcast. Wake-on-LAN must be enabled in the BIOS / UEFI and in the "
        "network card properties (preferably wired).",
    "auto: {v}": "auto: {v}",
    "Nadajnik nie podał jeszcze adresów (offline albo starsza wersja - Aktualizuj).":
        "The sender hasn't reported its addresses yet (offline or an older version - Update).",
    "Nadajnik użyje: MAC {mac}, broadcast {bcast}.": "The sender will use: MAC {mac}, broadcast {bcast}.",
    "nieznany - wpisz go albo uruchom receiver, gdy nadajnik działa": "unknown - enter it, or run the receiver while the sender is running",
    "Zły adres MAC - wpisz np. aa:bb:cc:dd:ee:ff albo zostaw puste.":
        "Invalid MAC address - enter e.g. aa:bb:cc:dd:ee:ff or leave it empty.",
    "Zły adres broadcast - wpisz np. 192.168.1.255 albo zostaw puste.":
        "Invalid broadcast address - enter e.g. 192.168.1.255 or leave it empty.",
    # ---------- Test view ----------
    "Test": "Test",
    "Wynik = to, co dostaje gra po remapowaniu. Fizycznie = to, co robi sam pad. Test = przyciski, spusty, gałki, "
    "touchpad i ruch na żywo, dryf gałek, kalibracja żyroskopu.":
        "Result = what the game gets after remapping. Physical = what the pad itself does. Test = buttons, triggers, "
        "sticks, touchpad and motion live, stick drift, gyro calibration.",
    "Naciskaj przyciski, ruszaj gałkami, dotykaj touchpada - wszystko widać na żywo.":
        "Press buttons, move the sticks, touch the touchpad - everything shows live.",
    "Przytrzymaj ○, aby wyjść z testu.": "Hold ○ to leave the test.",
    "Blokuj wyjście do gry": "Block output to games",
    "Blokada wyjścia do gry": "Output to games blocked",
    "Na czas testu gra dostaje puszczone przyciski i gałki w środku tego pada; skróty pada, gyro-mysz i tryb konsoli "
    "też nie reagują. Touchpad jako mysz dalej steruje oknem (przycisk „Testuj touchpad” przechwytuje go na chwilę). "
    "Działa tylko przy aktywnym oknie - po przejściu do gry albo wyjściu z testu pad od razu do niej wraca.":
        "During the test, games get this pad with released buttons and centred sticks; pad shortcuts, gyro mouse "
        "and console mode don't react either. The touchpad mouse still operates the window (the \"Test touchpad\" "
        "button captures it for a moment). Only while this window is active - switching to the game or leaving the "
        "test gives the pad back right away.",
    "Testuj touchpad": "Test touchpad",
    "Zakończ test touchpada ({s} s)": "End touchpad test ({s} s)",
    "Touchpad steruje teraz kursorem. Po kliknięciu kursor stanie, a palce i klik pokażą się na rysunku pada.":
        "The touchpad moves the cursor now. After you click, the cursor stands and the fingers and the click show on "
        "the pad drawing.",
    "Kursor stoi - dotykaj touchpada, palce i klik widać na rysunku pada. Koniec: przycisk PS na padzie, {s} s bez "
    "dotyku albo ten przycisk (myszą).":
        "The cursor stands - touch the touchpad, the fingers and the click show on the pad drawing. To finish: the PS "
        "button on the pad, {s} s without a touch, or this button (with a mouse).",
    "BLOKADA": "OUTPUT LOCK",
    "RUCH": "MOTION",
    "Ruch pada": "Pad motion",
    "Akcelerometr": "Accelerometer",
    "GAŁKI - DRYF": "STICKS - DRIFT",
    "Dryf gałek": "Stick drift",
    "Skala pierwiastkowa: małe odchyłki są powiększone. Kropkowane okręgi: 5% i 25% wychylenia; niebieski: strefa "
    "martwa z korekcji dryfu; żółty: szczyt ostatniego pomiaru; zielony: zasięg z trybu dostępności.":
        "Square-root scale: small deviations are magnified. Dotted circles: 5% and 25% deflection; blue: deadzone from "
        "the drift correction; yellow: peak of the last measurement; green: range from the accessibility mode.",
    "Tryb dostępności tego pada": "Accessibility mode for this pad",
    "Zasięg, strefa martwa, krzywa i tłumienie drżenia gałek tego pada - działa od razu we wszystkich jego profilach "
    "(także profilach gier). Po wyłączeniu ustawienia zostają zapisane.":
        "Range, deadzone, curve and tremor damping of this pad's sticks - applies at once in all its profiles (game "
        "profiles too). The settings stay saved when it is switched off.",
    "Gałka": "Stick",
    "Obie gałki": "Both sticks",
    "Zasięg - przy tylu % wychylenia gra dostaje pełne": "Range - the game gets full deflection at this % of the travel",
    "Krzywa odpowiedzi (poniżej 1× małe ruchy mocniejsze)": "Response curve (below 1× small movements are stronger)",
    "Tłumienie drżenia": "Tremor damping",
    "Ruch gałki mniejszy niż ten próg (od ostatniej wartości) jest ignorowany - bez opóźnienia, ale też bez wygładzania "
    "dużych ruchów.":
        "A stick movement smaller than this threshold (from the last value) is ignored - no added delay, but large "
        "movements are not smoothed either.",
    "Przywróć zalecane": "Restore recommended",
    "Wraca do wartości z ostatniego kreatora (dla tej gałki).": "Goes back to the values from the last wizard run (for this stick).",
    "Usuwa ustawienia trybu dostępności tego pada": "Removes this pad's accessibility settings",
    "Ustawienia trybu dostępności usunięte": "Accessibility settings removed",
    "Kreator mierzy dryf w spoczynku, a potem zasięg: obracaj gałką dookoła, tak daleko, jak jest wygodnie. Wyniki "
    "trafiają do suwaków - możesz je dalej zmieniać.":
        "The wizard measures drift at rest, then the reach: circle the stick as far as is comfortable. The results go "
        "into the sliders - you can still change them.",
    "Gałki do kalibracji": "Sticks to calibrate",
    "Dostosuj do ręki": "Adjust to the hand",
    "Przerwij": "Stop",
    "Puść gałki i odłóż pad - mierzę dryf…": "Let go of the sticks and put the pad down - measuring drift…",
    "Przygotuj się: za chwilę obracaj gałką dookoła ({s}).": "Get ready: in a moment circle the stick around ({s}).",
    "Obracaj gałką dookoła, tak daleko jak wygodnie ({s})…": "Circle the stick around, as far as is comfortable ({s})…",
    "Gałka się ruszała - puść obie gałki i zacznij jeszcze raz.": "A stick was moving - let go of both sticks and start again.",
    "{s}: nie widzę pełnego koła - obróć gałką dookoła, w każdą stronę.":
        "{s}: I do not see a full circle - turn the stick all the way around, in every direction.",
    "{s}: gałka prawie się nie ruszała - spróbuj jeszcze raz.": "{s}: the stick hardly moved - try again.",
    "Gotowe - tryb dostępności włączony.": "Done - accessibility mode is on.",
    "{s}: zasięg {o}, strefa martwa {d}": "{s}: range {o}, deadzone {d}",
    "Puść gałki i odłóż pad - pomiar trwa {s} s.": "Let go of the sticks and put the pad down - the measurement takes {s} s.",
    "Zmierz dryf": "Measure drift",
    "SELF-TEST PADA": "PAD SELF-TEST",
    ("Jeden przebieg mierzy sieć, opóźnienie, wibracje, haptykę i głośnik oraz procesor nadajnika, "
     "a potem daje raport do skopiowania (dla Claude'a). Wyjście do gry jest zablokowane na czas testu."):
        ("One run measures the network, latency, vibration, haptics, speaker and the sender's processor, then gives a "
         "report to copy (for Claude). The output to the game is blocked during the test."),
    "Okno pomiaru opóźnienia:": "Latency measurement window:",
    "Uruchom self-test": "Run self-test",
    "Przerwij self-test": "Stop self-test",
    "Kopiuj raport": "Copy report",
    "{n} próbek": "{n} samples",
    "Raport zapisany: {path}": "Report saved: {path}",
    "Test przerwany - raport z tego, co zdążono zmierzyć: {path}": "Test stopped - report of what was measured so far: {path}",
    "Nie udało się zapisać raportu ({err}) - można go skopiować.": "Could not save the report ({err}) - you can still copy it.",
    "Raport skopiowany do schowka (plik: {path}).": "Report copied to the clipboard (file: {path}).",
    "Metadane: wersje, pad, wirtualny pad": "Metadata: versions, pad, virtual pad",
    "Sieć i Bluetooth w spoczynku - nie dotykaj pada": "Network and Bluetooth at rest - do not touch the pad",
    "Opóźnienie - naciskaj przyciski i ruszaj gałkami": "Latency - press buttons and move the sticks",
    "Wibracje: impulsy, zatrzymanie, brak odświeżeń": "Vibration: pulses, stopping, no refreshes",
    "Strumień haptyki i głośnika (ścieżka, nie dźwięk)": "Haptics and speaker stream (the path, not the sound)",
    "Procesor i zapisy nadajnika": "Sender processor and writes",
    "Mikrofon (nieobsługiwany)": "Microphone (not supported)",
    "Wyjście do gry nie jest zablokowane - self-test działa w aktywnym oknie, w widoku Test.":
        "The output to the game is not blocked - the self-test runs in the active window, in the Test view.",
    "Mierzę…": "Measuring…",
    "Zastosuj": "Apply",
    "Zapisuje proponowaną strefę martwą jako korekcję dryfu tego pada - działa od razu we wszystkich jego profilach "
    "(także profilach gier).":
        "Saves the proposed deadzone as this pad's drift correction - it works right away in all of its profiles "
        "(game profiles too).",
    "Zastosowano: L {l}, R {r}": "Applied: L {l}, R {r}",
    "Korekcja dryfu usunięta": "Drift correction removed",
    "Usuwa korekcję dryfu tego pada": "Removes this pad's drift correction",
    "Korekcja dryfu: L {l} · R {r}": "Drift correction: L {l} · R {r}",
    "Bez korekcji dryfu - strefa martwa tylko z profilu.": "No drift correction - deadzone from the profile only.",
    "Brak próbek - pad niepodłączony?": "No samples - is the pad disconnected?",
    "Gałka się ruszała - puść obie gałki i zmierz jeszcze raz.": "A stick was moving - let go of both sticks and measure again.",
    "Lewa": "Left",
    "Prawa": "Right",
    "{s}: dryf {peak} → strefa martwa {dz}": "{s}: drift {peak} → deadzone {dz}",
    "ŻYROSKOP - KALIBRACJA": "GYRO - CALIBRATION",
    "Kalibracja żyroskopu": "Gyro calibration",
    "Połóż pad na płaskiej, stabilnej powierzchni i nie dotykaj go przez {s} s.":
        "Put the pad on a flat, steady surface and don't touch it for {s} s.",
    "Kalibruj żyroskop": "Calibrate gyro",
    "Nadajnik liczy offset żyroskopu i zapisuje go u siebie dla tego pada - po restarcie nie trzeba już kalibrować "
    "przy starcie.":
        "The sender measures the gyro offset and saves it itself for this pad - after a restart there's no need "
        "to calibrate at startup any more.",
    "Kalibruję - nie ruszaj pada…": "Calibrating - don't move the pad…",
    "Skalibrowano i zapisano w nadajniku.": "Calibrated and saved in the sender.",
    "Skalibrowano (pad bez MAC - bez zapisu, do restartu nadajnika).":
        "Calibrated (pad without a MAC - not saved, until the sender restarts).",
    "Pad się ruszał - połóż go nieruchomo i spróbuj jeszcze raz.": "The pad was moving - put it down still and try again.",
    "Brak danych z czujnika ruchu pada.": "No data from the pad's motion sensor.",
    "Brak odpowiedzi nadajnika.": "No reply from the sender.",
    "Pad niepodłączony.": "Pad not connected.",
    "Sprawdzam stan kalibracji…": "Checking calibration…",
    "Zapisana kalibracja z {date}.": "Saved calibration from {date}.",
    "Brak zapisanej kalibracji - nadajnik kalibruje pad przy starcie (pad musi wtedy leżeć).":
        "No saved calibration - the sender calibrates the pad at startup (it must lie still then).",
    "Offset teraz [°/s]: {v}": "Current offset [°/s]: {v}",
    "{pad}: żyroskop skalibrowany": "{pad}: gyro calibrated",
    "{pad}: kalibracja żyroskopu przerwana - pad się ruszał": "{pad}: gyro calibration aborted - the pad was moving",
    # ---------- Test view: leaving the pad ----------
    "{pad}: wyjście z widoku Test (Options + Create)": "{pad}: left the Test view (Options + Create)",
    "Wyjście z widoku Test z pada (Options + Create)": "Left the Test view from the pad (Options + Create)",
    "Skróty padów nie działają; Options + Create (pad master) kończy test.":
        "Pad shortcuts are off; Options + Create (master pad) ends the test.",
    # ---------- the sender's Bluetooth (rx_bt, the panel in the window) ----------
    "Bluetooth nadajnika: brak danych (nadajnik offline albo starsza wersja - Aktualizuj)":
        "Sender Bluetooth: no data (sender offline or an older version - Update)",
    "Bluetooth nadajnika: brak danych od {s} s": "Sender Bluetooth: no data for {s} s",
    "Bluetooth nadajnika: {state}": "Sender Bluetooth: {state}",
    "połączone: {n}": "connected: {n}",
    "skanowanie {s} s": "scanning {s} s",
    "włączony": "on",
    "zablokowany (rfkill)": "blocked (rfkill)",
    "brak adaptera": "no adapter",
    "usługa bluetooth nie działa": "bluetooth service not running",
    "brak uprawnień (nadajnik musi działać jako root)": "no permission (the sender must run as root)",
    "brak busctl (systemd) na nadajniku": "no busctl (systemd) on the sender",
    "błąd odczytu stanu": "cannot read the state",
    "Parowanie": "Pairing",
    "Łączenie": "Connecting",
    "Rozłączanie": "Disconnecting",
    "Usuwanie": "Removing",
    "Zasilanie Bluetooth": "Bluetooth power",
    "Zmiana kontrolera": "Controller change",
    "dongle USB": "USB dongle",
    "Kontroler Bluetooth": "Bluetooth controller",
    "Auto": "Auto",
    "Ręcznie": "Manual",
    "Wybrany": "Selected",
    "Zawsze kontroler wybrany przyciskiem Użyj (gdy go nie ma - jak Auto)":
        "Always the controller chosen with Use (if it is missing - like Auto)",
    "wewnętrzny USB": "internal USB",
    "wbudowany": "built-in",
    "Użyj": "Use",
    "używany": "in use",
    "wybrany": "selected",
    "Najlepszy kontroler: dongle USB przed wbudowanym (zwykle mniejsze opóźnienie), pozostałe wyłączone":
        "Best controller: USB dongle before built-in (usually lower latency), the others off",
    "Nadajnik nie zmienia kontrolerów - ustawiasz je sam (rfkill, bluetoothctl)":
        "The sender leaves controllers alone - set them yourself (rfkill, bluetoothctl)",
    "Dongle Bluetooth USB zwykle zmniejsza opóźnienie padów": "A USB Bluetooth dongle usually lowers pad latency",
    "Po zmianie kontrolera sparuj pady ponownie (każdy ma własny adres)":
        "After switching controllers pair the pads again (each has its own address)",
    "Skanowanie": "Scanning",
    "Operacja": "Operation",
    "sparowano i połączono": "paired and connected",
    "połączono": "connected",
    "rozłączono": "disconnected",
    "usunięto z nadajnika": "removed from the sender",
    "gotowe": "done",
    "rozpoczęte": "started",
    "nie udało się": "failed",
    "brak odpowiedzi urządzenia": "no answer from the device",
    "nadajnik nie widzi urządzenia - uruchom skanowanie": "the sender can't see the device - start scanning",
    "parowanie odrzucone - włącz tryb parowania na padzie": "pairing rejected - put the pad in pairing mode",
    "brak uprawnień": "no permission",
    "Bluetooth nadajnika wyłączony": "the sender's Bluetooth is off",
    "trwa inna operacja - spróbuj za chwilę": "another operation is running - try again in a moment",
    "wymaga sparowania z nadajnikiem": "needs pairing with the sender",
    "BLUETOOTH NADAJNIKA": "SENDER BLUETOOTH",
    "Bluetooth nadajnika": "Sender Bluetooth",
    "Brak urządzeń - uruchom skanowanie i włącz tryb parowania na padzie.":
        "No devices - start scanning and put the pad in pairing mode.",
    "Kliknij: skanowanie, parowanie i łączenie padów z nadajnikiem": "Click: scan, pair and connect pads with the sender",
    "Lista niedostępna - Bluetooth nadajnika nie działa albo nadajnik jest offline.":
        "List unavailable - the sender's Bluetooth isn't working or the sender is offline.",
    "Połącz": "Connect",
    "Rozłącz": "Disconnect",
    "Sparuj": "Pair",
    "Skanuj ({s} s)": "Scan ({s} s)",
    "Zatrzymaj skanowanie ({s} s)": "Stop scanning ({s} s)",
    "Sygnał widać w trakcie skanowania": "Signal strength is shown while scanning",
    "Tryb parowania DualSense: przytrzymaj Create + PS, aż lightbar zacznie szybko migać. Skan zabiera radio "
    "połączonym padom - kończy się sam po {s} s.":
        "DualSense pairing mode: hold Create + PS until the light bar blinks fast. Scanning takes radio time from "
        "connected pads - it stops by itself after {s} s.",
    "Usuwa parowanie z nadajnika (np. pad sparowany potem z konsolą trzeba sparować od nowa)":
        "Removes the pairing from the sender (e.g. a pad later paired with a console must be paired again)",
    "Włącz Bluetooth": "Turn Bluetooth on",
    "Zamknij": "Close",
    "Zamknij panel (Esc, ○ na padzie)": "Close the panel (Esc, ○ on the pad)",
    "Zapomnij": "Forget",
    "Zapomnieć?": "Forget?",
    "nowy": "new",
    "połączony": "connected",
    "sparowany": "paired",
    # ---------- pad shortcuts panel ----------
    '2 palce': '2 fingers',
    'Brak przypisanych akcji (Ustawienia → Master).': 'No actions assigned (Settings → Master).',
    'Czułość myszy touchpada +15 %': 'Touchpad mouse sensitivity +15 %',
    'Czułość myszy touchpada −15 %': 'Touchpad mouse sensitivity −15 %',
    'Działa tylko na pulpicie, w Steam i launcherach (lista w Ustawieniach), nie w grze.':
        'Works only on the desktop, in Steam and launchers (list in Settings), not in a game.',
    'Korona = tylko pad master (Ustawienia → Master).': 'Crown = master pad only (Settings → Master).',
    'Krótko: PS dla gry i Steam (po puszczeniu)': 'Short: PS for the game and Steam (on release)',
    'Mysz: lewy przycisk': 'Mouse: left button',
    'Mysz: lewy przycisk (fizyczny klik; 2 palce = prawy)': 'Mouse: left button (physical click; 2 fingers = right)',
    'Mysz: prawy przycisk (stuknięcie dwoma palcami)': 'Mouse: right button (two-finger tap)',
    'Mysz: przewijanie (ruch dwoma palcami)': 'Mouse: scrolling (two-finger move)',
    'Następny profil pada': 'Next pad profile',
    'PS dla gry i Steam (od razu)': 'PS for the game and Steam (immediately)',
    'Poprzedni / następny pad': 'Previous / next pad',
    'Poprzedni profil pada': 'Previous pad profile',
    'Poruszanie się, suwaki, zakładki': 'Move around, sliders, tabs',
    'Przełącz: mysz ↔ dotyk DS4 (klik touchpada)': 'Toggle: mouse ↔ DS4 touch (touchpad click)',
    'SKRÓTY PADA': 'PAD SHORTCUTS',
    'Skróty pada': 'Pad shortcuts',
    'Skróty z PS': 'PS shortcuts',
    'Skróty z PS są wyłączone (ps_modifier = false).': 'PS shortcuts are off (ps_modifier = false).',
    'Ten pad zostaje masterem, gdy master nie jest połączony (mignie na złoto)':
        'This pad becomes the master while the master is not connected (flashes gold)',
    'Touchpad': 'Touchpad',
    'Tryb TV (okno na pełnym ekranie i aktywne)': 'TV mode (window fullscreen and active)',
    'Tylko pad master': 'Master pad only',
    'W widoku Test pozostałe skróty nie działają.': 'In the Test view the other shortcuts are off.',
    'Widok Test': 'Test view',
    'Wstecz: zamknij panel, Ustawienia, wyjdź z pełnego ekranu': 'Back: close the panel, Settings, leave fullscreen',
    'Wszystkie skróty działają na każdym podłączonym padzie.': 'All shortcuts work on every connected pad.',
    'Wszystkie skróty pada w tym receiverze': 'All pad shortcuts of this receiver',
    'Wybór / kliknięcie': 'Select / click',
    'Wyjście awaryjne z testu (pad master; działa też przy schowanym oknie)':
        'Emergency exit from the test (master pad; works with the window hidden too)',
    'Wyjście z testu w trybie TV (testowany pad)': 'Leave the test in TV mode (pad under test)',
    'Włącz / wyłącz: ekran i dźwięk na TV (dwa naciśnięcia w {ms} ms)': 'On / off: screen and sound on the TV (two presses within {ms} ms)',
    'klik': 'click',
    'stuknięcie': 'tap',
    'Xbox Game Bar (Win+G)': 'Xbox Game Bar (Win+G)',
    'Steam Big Picture': 'Steam Big Picture',
    'Zrzut ekranu (Obrazy\\Zrzuty ekranu)': 'Screenshot (Pictures\\Screenshots)',
    'Zrzut ekranu przez Game Bar': 'Screenshot via Game Bar',
    # ---------- autostart, console mode at startup ----------
    "Autostart przeniesiony do Harmonogramu zadań - receiver startuje zaraz po zalogowaniu":
        "Autostart moved to Task Scheduler - the receiver starts right after logon",
    "Receiver uruchomiony {s} s po starcie Windows": "Receiver started {s} s after Windows start",
    "Receiver uruchomiony {s} s po zalogowaniu do Windows": "Receiver started {s} s after Windows logon",
    "Tryb konsoli czeka - na pierwszym planie {exe} (dodaj go do listy programów w Ustawieniach, jeśli to nie gra)":
        "Console mode waits - {exe} is in the foreground (add it to the program list in Settings if it is not a game)",
    "połączono pad master (pad {n}), po {s} s czekania": "master pad connected (pad {n}), after waiting {s} s",
    "Tryb konsoli: auto-włączenie pominięte - restart receivera przy wyłączonym trybie":
        "Console mode: auto-on skipped - receiver restarted with console mode off",
    "Tryb konsoli: błąd - {err}": "Console mode: error - {err}",
    "Tryb konsoli: Windows przywrócił oba ekrany - ponowne przełączenie na TV":
        "Console mode: Windows restored both screens - switching to the TV again",
    # the "Przechył" (tilt) card (rx_qt_gstick)
    "PRZECHYŁ: PODSTAWOWE": "TILT: BASICS",
    "PRZECHYŁ: ZAKRES I FILTR": "TILT: RANGE AND FILTER",
    "PRZECHYŁ: AUTOMATYKA": "TILT: AUTOMATION",
    "PRZECHYŁ: SYGNAŁ ZWROTNY": "TILT: FEEDBACK",
    "PRZECHYŁ - PODGLĄD": "TILT - PREVIEW",
    "Przechyl pada: przód w dół = gałka w górę, na bok = gałka w bok. Gałka na rysunku pada porusza się razem z nim.":
        "Tilt the pad: front down = stick up, sideways = stick sideways. The stick in the pad drawing moves with it.",
    "Włącz (dla tego pada)": "Enable (for this pad)",
    "Zastępuje wejście pada": "Replaces pad input",
    "Aktywne (sprzęgło)": "Active (clutch)",
    "Brak": "None",
    "Przycisk na skraju zakresu": "Button at full tilt",
    "Krzywa odpowiedzi": "Response curve",
    "Odwróć pitch": "Invert pitch",
    "Odwróć roll": "Invert roll",
    "Martwa strefa": "Deadzone",
    "Maksymalne wychylenie": "Max outer zone",
    "Wygładzanie": "Smoothing",
    "Czułość pionu względem poziomu": "Vertical vs horizontal sensitivity",
    "Uśpienie po bezruchu (0 = wyłączone)": "Auto-sleep when still (0 = off)",
    "Najmniejsza wysyłana zmiana": "Smallest change sent",
    "Przycisk od tylu % zasięgu": "Button from this % of range",
    "Zeruj po zmianie okna": "Zero on window change",
    "Zeruje gałkę, gdy na pierwszym planie zmieni się program": "Zeroes the stick when the foreground program changes",
    "Ustaw środek": "Set center",
    "Bieżące położenie pada staje się środkiem (0, 0) - trzymaj pada nieruchomo":
        "The current pad position becomes the center (0, 0) - hold the pad still",
    "Zeruj środek": "Reset center",
    "Raw: pitch {p:+.1f}°  roll {r:+.1f}°\nFiltered output: X {x:+.0f}%  Y {y:+.0f}%{s}":
        "Raw: pitch {p:+.1f}°  roll {r:+.1f}°\nFiltered output: X {x:+.0f}%  Y {y:+.0f}%{s}",
    "D-pad": "D-pad",
    "Brak (tylko podgląd)": "None (preview only)",
    "Liniowa": "Linear",
    "Wykładnicza (sześcienna)": "Exponential (cubic)",
    "Agresywna": "Aggressive",
    "Czeka na sprzęgło": "Waiting for the clutch",
    "Ustaw pada blisko środka": "Bring the pad close to center",
    "Uśpione (pad nieruchomy)": "Asleep (pad still)",
    "Kalibracja...": "Calibrating...",
    "● Steruje": "● Driving",
    "Wibracja i kolor": "Rumble and colour",
    "Sygnał przy skraju zakresu i powrocie do środka": "Signal at full tilt and when back in the center",
    "Podgląd - funkcja jest wyłączona": "Preview - the feature is off",
    "Środek ustawiony.": "Center set.",
    "Kalibracja nie wyszła - trzymaj pada nieruchomo przez chwilę.": "Calibration failed - hold the pad still for a moment.",
    "PADY": "PADS",
    "Zwiń kolumnę padów": "Collapse the pad column",
    "Rozwiń kolumnę padów": "Expand the pad column",
    "CELOWANIE - PODGLĄD": "AIMING - PREVIEW",
    "Obrót: poziomo {x:+.0f}°/s  pionowo {y:+.0f}°/s": "Rotation: horizontal {x:+.0f}°/s  vertical {y:+.0f}°/s",
    "Prawa gałka (wyjście): X {x:+.0f}%  Y {y:+.0f}%": "Right stick (output): X {x:+.0f}%  Y {y:+.0f}%",
    "Kursor: {x:+.0f} / {y:+.0f} px/s": "Cursor: {x:+.0f} / {y:+.0f} px/s",
    "Podgląd - gyro jest wyłączone": "Preview - the gyro is off",
    "PADY W OKNIE": "PADS IN THE WINDOW",
    "Liczba padów": "Number of pads",
    "Dynamiczna: tylko podłączone pady": "Dynamic: only connected pads",
    "Stała: zawsze te same sloty": "Fixed: always the same slots",
    "Liczba padów, które są zawsze widoczne": "Number of pads that are always shown",
    "Dynamiczna: kolumna po lewej pokazuje tylko podłączone pady. Stała: zawsze widać pierwsze pady z listy (także "
    "rozłączone); podłączony pad spoza tej liczby też się pojawia. Działa od razu po zapisaniu.":
        "Dynamic: the left column shows only connected pads. Fixed: the first pads of the list are always shown (also "
        "disconnected ones); a connected pad beyond that number appears too. Takes effect right after saving.",
    "Liczba slotów w receiverze: {n} (opcja pads w receiver.toml albo --pads) - więcej wymaga zmiany tej wartości i restartu.":
        "Slots in the receiver: {n} (the pads option in receiver.toml or --pads) - more needs that value changed and a restart.",
    "Diagnostyka": "Diagnostics",
    "Zamknij diagnostykę": "Close diagnostics",
    "Opóźnienie, jitter i straty pakietów w sieci oraz jakość łącza Bluetooth każdego pada na żywo":
        "Live network delay, jitter and packet loss, and the Bluetooth link quality of each pad",
    "SIEĆ  ·  NADAJNIK ↔ RECEIVER": "NETWORK  ·  SENDER ↔ RECEIVER",
    "Opóźnienie sieci (RTT)": "Network delay (RTT)",
    "Czas obiegu pinga: receiver → nadajnik → receiver (mediana z ostatnich pomiarów nadajnika). Na kablu zwykle poniżej 2 ms.":
        "Ping round trip: receiver → sender → receiver (the median of the sender's latest measurements). Usually under 2 ms "
        "on a cable.",
    "Jitter": "Jitter",
    "Jak bardzo odstępy między pingami nadajnika różnią się po drodze (RFC 3550). Skoki jittera to opóźnienia, które czujesz "
    "jako szarpnięcia.":
        "How much the spacing of the sender's pings changes on the way (RFC 3550). Jitter spikes are delays you feel as stutter.",
    "Utrata pakietów": "Packet loss",
    "Odsetek pakietów nadajnika, których zabrakło w ostatniej sekundzie (luki w numeracji). Spóźnione i zdublowane pakiety są "
    "liczone osobno i nie wliczają się do strat.":
        "The share of the sender's packets missing in the last second (gaps in the numbering). Late and duplicated packets are "
        "counted separately and are not part of the loss.",
    "Pakiety stanu na sekundę": "State packets per second",
    "Ile pakietów stanu padów dociera na sekundę (wszystkie pady razem).":
        "How many pad state packets arrive per second (all pads together).",
    "Raport pada (Bluetooth)": "Pad report rate (Bluetooth)",
    "Ile raportów na sekundę nadajnik dostaje od pada przez Bluetooth. Spadki oznaczają, że radio gubi albo opóźnia pakiety.":
        "How many reports per second the sender gets from the pad over Bluetooth. Drops mean the radio loses or delays packets.",
    "Sygnał Bluetooth (RSSI)": "Bluetooth signal (RSSI)",
    "Moc sygnału pada odczytana przez kontroler Bluetooth nadajnika, w dBm: im bliżej zera, tym lepiej "
    "(powyżej -65 dobrze, poniżej -80 słabo). Brak danych: starszy nadajnik albo kontroler nie podaje odczytu.":
        "The pad's signal power as read by the sender's Bluetooth controller, in dBm: the closer to zero the better "
        "(above -65 is good, below -80 is poor). No data: an older sender, or the controller gives no reading.",
    "Jakość łącza Bluetooth": "Bluetooth link quality",
    "Jakość łącza według kontrolera Bluetooth nadajnika (0-100 %). Wiele kontrolerów jej nie liczy - wtedy widać kreskę.":
        "Link quality as reported by the sender's Bluetooth controller (0-100 %). "
        "Many controllers do not compute it - then a dash is shown.",
    "min {lo} · śr {avg} · max {hi}": "min {lo} · avg {avg} · max {hi}",
    "utracone {lost} · spóźnione {late} · zdublowane {dup}": "lost {lost} · late {late} · duplicated {dup}",
    "połączony od {t}": "connected for {t}",
    "ponowne połączenia: {n}": "reconnects: {n}",
    "Połączony od {t}": "Connected since {t}",
    "Największa liczba padów": "Maximum number of pads",
    ("Ile padów nadajnik obsługuje naraz (sloty 1-8). Kolejny pad ponad limit jest ignorowany. "
     "Zmniejszenie nie rozłącza padów, które już grają."):
        ("How many pads the sender serves at once (slots 1-8). A pad over the limit is ignored. Lowering it "
         "does not disconnect pads that are already playing."),
    "Przejmij pada na wyłączność": "Grab the pad exclusively",
    ("Nadajnik przejmuje urządzenie wejściowe pada na wyłączność, więc system nadajnika (np. telefonu) nie"
     " reaguje na jego przyciski. Wyłącz, jeśli pad ma też sterować samym nadajnikiem."):
        ("The sender takes the pad's input device exclusively, so the sender's own system (e.g. a phone) does "
         "not react to its buttons. Turn it off if the pad should also control the sender itself."),
    "Przejmij panel dotykowy na wyłączność": "Grab the touchpad exclusively",
    "To samo dla panelu dotykowego pada: bez tego system nadajnika porusza własnym kursorem.":
        "The same for the pad's touchpad: without it the sender's system moves its own cursor.",
    "Wyłącz bezczynnego pada po": "Switch an idle pad off after",
    ("Po tylu minutach bez dotknięcia gałek i przycisków nadajnik rozłącza pada (Bluetooth), żeby nie "
     "wyczerpał baterii. 0 = nigdy."):
        ("After this many minutes without a touch of the sticks or buttons the sender disconnects the pad "
         "(Bluetooth) so its battery does not run down. 0 = never."),
    "Odczyt baterii pada co": "Read the pad battery every",
    ("Jak często nadajnik pyta o poziom baterii pada. Rzadziej = mniej ruchu, wolniejsza reakcja ikony "
     "baterii."):
        ("How often the sender asks for the pad's battery level. Less often = less traffic, a slower battery "
         "icon."),
    "Zapasowe skanowanie padów co": "Fallback pad scan every",
    ("Nowy pad jest wykrywany od razu (inotify na /dev/input); to skanowanie łapie tylko to, co "
     "powiadomienie przegapiło."):
        ("A new pad is detected at once (inotify on /dev/input); this scan only catches what the notification "
         "missed."),
    "Martwa strefa gałek": "Stick deadzone",
    ("Wychylenie gałki poniżej tej wartości (w jednostkach 0-255 wokół środka) nadajnik wysyła jako "
     "środek. Duża strefa ukrywa dryf, ale też drobne ruchy. Dotyczy od razu padów, które już grają."):
        ("A stick deflection below this value (in 0-255 units around the centre) is sent as the centre. A "
         "large zone hides drift but also small movements. Applies at once to pads that are already playing."),
    "Próg szumu żyroskopu": "Gyro noise threshold",
    ("Zmiany odczytu żyroskopu mniejsze niż ta wartość nie wywołują nowego pakietu ruchu (nieruchomy pad "
     "nie zalewa sieci szumem). 0 = wysyłaj każdą zmianę."):
        ("Gyro changes smaller than this value do not produce a new motion packet (a pad lying still does not "
         "flood the network with noise). 0 = send every change."),
    "Próg szumu akcelerometru": "Accelerometer noise threshold",
    "To samo dla akcelerometru. 0 = wysyłaj każdą zmianę.": "The same for the accelerometer. 0 = send every change.",
    "Kalibracja żyroskopu przy starcie": "Gyro calibration at start",
    ("Jak długo nadajnik mierzy spoczynkowy odczyt żyroskopu, gdy pad się połączy (pad musi leżeć "
     "nieruchomo). Pad skalibrowany z okna odbiornika pomija ten krok. 0 = bez kalibracji. Dotyczy "
     "kolejnego połączenia pada."):
        ("How long the sender measures the resting gyro reading when a pad connects (the pad must lie still). "
         "A pad calibrated from the receiver window skips this step. 0 = no calibration. Applies to the next "
         "pad connection."),
    "Największy odczyt uznany za spoczynek": "Largest reading taken as rest",
    ("Jeśli podczas kalibracji odczyt żyroskopu jest większy, pad uznany jest za ruszany i kalibracja jest"
     " powtarzana. Dotyczy kolejnego połączenia pada."):
        ("If the gyro reading during calibration is larger, the pad is considered moved and the calibration is"
         " repeated. Applies to the next pad connection."),
    "Automatyczna korekta dryfu żyroskopu": "Automatic gyro drift correction",
    ("Gdy pad leży nieruchomo, nadajnik na bieżąco poprawia zerowy odczyt żyroskopu, żeby kamera w grze "
     "nie uciekała."):
        ("While the pad lies still the sender keeps correcting the gyro's zero reading so the in-game camera "
         "does not drift."),
    "Czas bezruchu przed korektą": "Stillness time before correcting",
    "Tak długo pad musi leżeć nieruchomo, zanim zacznie się korekta dryfu.":
        "How long the pad must lie still before the drift correction starts.",
    "Zakres uznawany za bezruch": "Range counted as stillness",
    "Odczyty żyroskopu w tym zakresie liczą się jako bezruch dla korekty dryfu.":
        "Gyro readings within this range count as stillness for the drift correction.",
    "Pakiet podtrzymujący co": "Keep-alive packet every",
    ("Gdy nic się nie zmienia, nadajnik i tak wysyła stan pada co tyle sekund: odbiornik wie, że pad żyje,"
     " a zgubiony pakiet jest szybko nadrabiany. Mniej = pewniej, więcej ruchu sieciowego."):
        ("When nothing changes the sender still sends the pad state this often: the receiver knows the pad is "
         "alive and a lost packet is made up quickly. Less = safer, more network traffic."),
    "Najmniejszy odstęp pakietów stanu": "Smallest gap between state packets",
    ("Najczęściej co tyle sekund idzie pakiet stanu (0,001 s = 1000 Hz). Pierwsza zmiana po ciszy wychodzi"
     " od razu, zmiany w oknie łączą się w jeden pakiet. Większy odstęp oszczędza sieć i procesor kosztem "
     "opóźnienia gałek. 0 = bez limitu."):
        ("A state packet goes out at most this often (0.001 s = 1000 Hz). The first change after silence goes "
         "out at once, changes inside the window merge into one packet. A larger gap saves network and CPU at "
         "the cost of stick latency. 0 = no limit."),
    "Najmniejszy odstęp pakietów ruchu": "Smallest gap between motion packets",
    "To samo dla żyroskopu i akcelerometru; próbki z okna są uśredniane. 0 = bez limitu.":
        "The same for gyro and accelerometer; the samples inside the window are averaged. 0 = no limit.",
    "Stuknięcie w panel = klik": "Tap on the pad = click",
    "Krótkie stuknięcie palcem w panel dotykowy jest klikiem myszy (gdy panel steruje myszą).":
        "A short tap on the touchpad is a mouse click (when the touchpad drives the mouse).",
    "Najdłuższe stuknięcie": "Longest tap",
    "Dłuższy dotyk nie jest stuknięciem, tylko przytrzymaniem.": "A longer touch is not a tap but a hold.",
    "Największy ruch podczas stuknięcia": "Largest movement during a tap",
    "Dotyk, w którym palec przesunął się dalej (w jednostkach panelu 1920x1080), nie jest stuknięciem.":
        "A touch where the finger moved farther (in touchpad units, 1920x1080) is not a tap.",
    "Łączenie dotyku (DS4 / DSU)": "Touch coalescing (DS4 / DSU)",
    "Dotyk dla pada DS4 i serwera DSU wychodzi najwyżej raz na tyle milisekund. 0 = każda zmiana.":
        ("Touch for the DS4 pad and the DSU server goes out at most once per this many milliseconds. 0 = every"
         " change."),
    "Próg szumu dotyku": "Touch noise threshold",
    "Zmiany położenia palca mniejsze niż ta wartość są ignorowane (szum czujnika).":
        "Finger position changes smaller than this value are ignored (sensor noise).",
    "Ruch przed startem kursora": "Movement before the cursor starts",
    "Kursor myszy rusza dopiero po tak dużym przesunięciu palca, więc stuknięcie nie drży.":
        "The mouse cursor only starts moving after the finger travels this far, so a tap does not jitter.",
    "Gesty dwoma palcami": "Two-finger gestures",
    "Dwa palce = przewijanie, stuknięcie dwoma palcami = prawy przycisk myszy.":
        "Two fingers = scrolling, a two-finger tap = the right mouse button.",
    ("Którędy nadajnik wysyła wibracje do pada: auto = sterownik evdev i raport HID naraz, evdev albo "
     "hidraw osobno, off = wyłączone. Dotyczy kolejnego połączenia pada."):
        ("How the sender delivers rumble to the pad: auto = the evdev driver and a HID report at once, evdev "
         "or hidraw alone, off = no rumble. Applies to the next pad connection."),
    "Wibracje podczas haptyki": "Rumble during haptics",
    ("Gdy gra gra haptykę i jednocześnie wibruje silnikami: haptyka ma pierwszeństwo (silniki czekają) "
     "albo wibracja (haptyka pauzuje). Dotyczy kolejnego połączenia pada."):
        ("When a game plays haptics and rumbles the motors at the same time: haptics win (the motors wait) or "
         "rumble wins (haptics pause). Applies to the next pad connection."),
    "Bufor haptyki": "Haptics buffer",
    ("Bufor przed padem (Bluetooth), 10-200 ms. Większy = mniej przerw w haptyce, większe opóźnienie. "
     "Zmiana działa od następnego strumienia haptyki."):
        ("Buffer before the pad (Bluetooth), 10-200 ms. Larger = fewer haptics dropouts, more delay. Applies "
         "from the next haptics stream."),
    "Bufor głośnika pada": "Pad speaker buffer",
    ("Bufor przed głośnikiem pada, 20-200 ms. Większy = mniej przerw, większe opóźnienie. Zmiana działa od"
     " następnego strumienia dźwięku."):
        ("Buffer before the pad's speaker, 20-200 ms. Larger = fewer dropouts, more delay. Applies from the "
         "next sound stream."),
    "Głośność głośnika pada": "Pad speaker volume",
    ("Głośność sprzętowa głośnika pada, 0-255 (osobno od siły dźwięku z odbiornika). Zmiana działa od "
     "następnego strumienia dźwięku."):
        ("The hardware volume of the pad's speaker, 0-255 (separate from the sound level set in the receiver)."
         " Applies from the next sound stream."),
    "Bajtów Opus na ramkę 10 ms": "Opus bytes per 10 ms frame",
    ("Jakość dźwięku wysyłanego na głośnik: 80 = 64 kbit/s. Więcej = lepszy dźwięk i więcej ruchu "
     "Bluetooth. Zmiana działa od następnego strumienia dźwięku."):
        ("Quality of the sound sent to the speaker: 80 = 64 kbit/s. More = better sound and more Bluetooth "
         "traffic. Applies from the next sound stream."),
    "Tryb Opus": "Opus mode",
    ("hybrid daje czysty głos na padzie; celt to stary tryb (spadek poziomu na brzegu każdej ramki, "
     "robotyczny głos). Zmiana działa od następnego strumienia dźwięku."):
        ("hybrid gives a clean voice on the pad; celt is the old mode (a level dip at every frame edge, a "
         "robotic voice). Applies from the next sound stream."),
    "Wysiłek kodera Opus": "Opus encoder effort",
    ("0-10: niżej = mniej procesora w nadajniku (np. w telefonie), -1 = automatycznie. Zmiana działa od "
     "następnego strumienia dźwięku."):
        ("0-10: lower = less CPU on the sender (e.g. a phone), -1 = automatic. Applies from the next sound "
         "stream."),
    "Priorytet czasu rzeczywistego": "Real-time priority",
    ("Nadajnik działa w SCHED_FIFO z tym priorytetem (1-99); 0 = zwykły planista. Wymaga uprawnień roota "
     "na nadajniku; bez nich zmiana jest zapisana, ale nie działa."):
        ("The sender runs as SCHED_FIFO with this priority (1-99); 0 = the normal scheduler. Needs root on the"
         " sender; without it the change is saved but has no effect."),
    "Tryb małego opóźnienia": "Low-latency mode",
    "Bez głębokiego uśpienia procesora i na najszybszych rdzeniach (wymaga roota na nadajniku).":
        "No deep CPU sleep and the fastest cores (needs root on the sender).",
    "Najdłuższe wybudzenie procesora": "Longest CPU wake-up",
    ("Dla trybu małego opóźnienia: ile najwyżej µs może trwać wybudzenie procesora (głębokie stany "
     "uśpienia potrafią do ok. 6,5 ms)."):
        ("For the low-latency mode: the longest CPU wake-up allowed, in µs (deep sleep states take up to ~6.5 "
         "ms)."),
    "PADY I OSZCZĘDZANIE ENERGII": "PADS AND POWER SAVING",
    "GAŁKI I ŻYROSKOP": "STICKS AND GYRO",
    "CZĘSTOŚĆ PAKIETÓW": "PACKET RATE",
    "PANEL DOTYKOWY": "TOUCHPAD",
    "WIBRACJE, HAPTYKA I GŁOŚNIK": "RUMBLE, HAPTICS AND SPEAKER",
    "MAŁE OPÓŹNIENIA SYSTEMU (wymaga roota na nadajniku)": "LOW SYSTEM LATENCY (needs root on the sender)",
    "automatycznie (evdev i hidraw naraz)": "automatic (evdev and hidraw at once)",
    "tylko sterownik evdev": "the evdev driver only",
    "tylko raport HID (hidraw)": "the HID report only (hidraw)",
    "wyłączone": "off",
    "haptyka ma pierwszeństwo": "haptics win",
    "wibracja ma pierwszeństwo": "rumble wins",
    "hybrid (czysty głos)": "hybrid (clean voice)",
    "celt (stary tryb)": "celt (old mode)",
    "USTAWIENIA NADAJNIKA": "SENDER SETTINGS",
    "Odczytaj z nadajnika": "Read from the sender",
    "Wszystko z pliku konfiguracji": "Everything back to the config file",
    "Z pliku konfiguracji": "Back to the config file",
    ("Zmiany stosują się na nadajniku od razu, bez restartu, i zostają po jego restarcie (plik "
     "remote_cfg.json na nadajniku; sender.toml nie jest ruszany). Wymagają klucza HMAC po obu stronach i "
     "protokołu v3. Tu są tylko ustawienia, których nie ma w innych zakładkach; adres, port, klucz i "
     "ścieżki plików ustawia się wyłącznie na nadajniku."):
        ("Changes apply on the sender at once, without a restart, and survive its restart (remote_cfg.json on "
         "the sender; sender.toml is not touched). They need the HMAC key on both sides and protocol v3. Only "
         "settings that are not in other tabs are here; the address, port, key and file paths are set on the "
         "sender only."),
    "w pliku nadajnika: {v}": "in the sender's file: {v}",
    "zmienione tutaj": "changed here",
    "zmienione tutaj - zapisz, żeby wysłać": "changed here - save to send",
    "zadziała od razu": "applies at once",
    "zadziała od następnego strumienia dźwięku": "applies from the next sound stream",
    "zadziała po ponownym połączeniu pada": "applies after the pad reconnects",
    "tak": "yes",
    "nie": "no",
    "Nadajnik offline - ustawienia zostaną wysłane, gdy wróci.":
        "The sender is offline - the settings will be sent when it is back.",
    ("Zmiana ustawień nadajnika wymaga klucza HMAC w odbiorniku i protokołu v3 (klucz w obu miejscach, ten"
     " sam)."):
        ("Changing the sender's settings needs an HMAC key in the receiver and protocol v3 (the same key on "
         "both sides)."),
    "Nadajnik nie ma klucza HMAC, więc odmawia zmian.": "The sender has no HMAC key, so it refuses changes.",
    "Nadajnik ma wyłączone zmiany z odbiornika (remote_cfg_file = \"\").":
        "The sender has changes from the receiver switched off (remote_cfg_file = \"\").",
    ("Brak odpowiedzi nadajnika - starsza wersja nie zna tych pakietów, albo odpowiedź jeszcze nie "
     "dotarła."):
        ("No answer from the sender - an older version does not know these packets, or the answer has not "
         "arrived yet."),
    "Nadajnik zgłosił {n} z {total} ustawień.": "The sender reported {n} of {total} settings.",
    "Nadajnik zna {n} z {total} ustawień - pozostałe wymagają nowszej wersji nadajnika (kliknij Aktualizuj).":
        "The sender knows {n} of {total} settings - the others need a newer sender version (click Update).",
    "Nadajnik odrzucił wartość ustawienia {name}": "The sender rejected the value of the setting {name}",
    "Ustawienia nadajnika z tego komputera wysłane ponownie ({n})": "Sender settings from this computer sent again ({n})",
    "Głośnik tego pada nie odtworzy dźwięku (potrzebny DualSense przez Bluetooth, raport HID i libopus na nadajniku).":
        "This pad's speaker will not play sound (it needs a DualSense over Bluetooth, the HID report and libopus on the sender).",
    "Nadajnik jest w innej wersji niż odbiornik - kliknij Aktualizuj.":
        "The sender runs a different version than the receiver - click Update.",
    "Nadajnik jeszcze nie opisał tego pada - chwilę…":
        "The sender has not described this pad yet - one moment…",
    "Nadajnik nie przysłał jeszcze opisu tego pada.":
        "The sender has not described this pad yet.",
    "Ten pad nie odtworzy haptyki (potrzebny DualSense przez Bluetooth i raport HID na nadajniku).":
        "This pad will not play haptics (it needs a DualSense over Bluetooth and the HID report on the sender).",
    "wibracja: brak danych":
        "rumble: no data",
    "wibracja: inna wersja nadajnika":
        "rumble: different sender version",
    "{pad}: gra daje dźwięk - głośnik tego pada go nie odtworzy (potrzebny DualSense przez Bluetooth, raport HID i libopus na nadajniku)":
        "{pad}: the game plays sound - this pad's speaker will not play it (it needs a DualSense over Bluetooth, the "
        "HID report and libopus on the sender)",
    "{pad}: gra daje haptykę - ten pad jej nie odtworzy (potrzebny DualSense przez Bluetooth i raport HID na nadajniku)":
        "{pad}: the game sends haptics - this pad will not play them (it needs a DualSense over Bluetooth and the HID "
        "report on the sender)",
    "{pad}: głośnik pada jest włączony, ale ten pad go nie odtworzy (potrzebny DualSense przez Bluetooth, raport "
    "HID i libopus na nadajniku)":
        "{pad}: the pad speaker is on, but this pad will not play it (it needs a DualSense over Bluetooth, the HID "
        "report and libopus on the sender)",
    "{pad}: haptyka gry jest włączona, ale ten pad jej nie odtworzy (potrzebny DualSense przez Bluetooth i raport HID na nadajniku)":
        "{pad}: game haptics are on, but this pad will not play them (it needs a DualSense over Bluetooth and the HID "
        "report on the sender)",
    "{pad}: nadajnik w innej wersji (v{tx}, odbiornik v{rx}) - kliknij Aktualizuj":
        "{pad}: the sender runs another version (v{tx}, receiver v{rx}) - click Update",
    "Brak wirtualnego pada - gra go nie widzi": "No virtual pad - the game does not see it",
    "Dopóki HIDMaestro nie działa, gry nie widzą żadnego pada. Pad spróbuje ponownie przy następnym połączeniu (albo od razu po "
    "pobraniu HIDMaestro / instalacji .NET 10).":
        "While HIDMaestro does not work, games see no pad at all. A pad tries again on its next connection (or right after "
        "HIDMaestro is downloaded / .NET 10 is installed).",
    "HIDMaestro jest jeszcze pobierany": "HIDMaestro is still being downloaded",
    "HIDMaestro nie działa": "HIDMaestro does not work",
    "HIDMaestro nie działa: {why}": "HIDMaestro does not work: {why}",
    "HIDMaestro tworzy natywne pady (DualSense, DualShock 4, Xbox 360) sterownikiem w trybie użytkownika. Wymaga uprawnień "
    "administratora i .NET 10: receiver pobiera przypiętą wersję sam i uruchamia się jako administrator. Bez HIDMaestro nie "
    "powstaje żaden wirtualny pad.":
        "HIDMaestro creates native pads (DualSense, DualShock 4, Xbox 360) with a user-mode driver. It needs administrator rights "
        "and .NET 10: the receiver downloads the pinned version itself and runs as administrator. Without HIDMaestro no virtual "
        "pad is created.",
    "HIDMaestro {v} pobrany - wirtualne pady powstają teraz": "HIDMaestro {v} downloaded - creating the virtual pads now",
    "Włączone: pad DualSense widać w grze jako DualSense, DualShock 4 jako DS4, a pady Xbox (i inne, np. Switch Pro) jako "
    "Xbox 360 - gra pokazuje właściwe ikony przycisków. Wyłączone: zawsze DualSense.":
        "On: a DualSense shows up in games as a DualSense, a DualShock 4 as a DS4 and Xbox pads (and others, e.g. Switch Pro) as "
        "an Xbox 360 pad - the game shows the right button icons. Off: always a DualSense.",
    "{pad}: brak wirtualnego pada - {err}. Następne połączenie pada spróbuje ponownie.":
        "{pad}: no virtual pad - {err}. The pad's next connection tries again.",
    "{pad}: błąd wirtualnego pada: {err}": "{pad}: virtual pad error: {err}",
    "{why}\nPad spróbuje ponownie przy następnym połączeniu.": "{why}\nThe pad tries again on its next connection.",
    "✓ .NET 10 zainstalowany - wirtualne pady powstają teraz": "✓ .NET 10 installed - creating the virtual pads now",
    # feedback intensity: main settings (Haptics and speaker) and profile overrides (editor -> Vibration)
    "INTENSYWNOŚĆ": "INTENSITY",
    "Intensywność wibracji (rumble i haptyka)": "Vibration intensity (rumble and haptics)",
    "Intensywność efektów spustów": "Trigger effect intensity",
    "Intensywność wibracji: {v}": "Vibration intensity: {v}",
    "Intensywność efektów spustów: {v}": "Trigger effect intensity: {v}",
    "Moc silników pada, jak w ustawieniach PS5: 100% to pełna moc, każdy krok to 12,5% mniej. Działa na rumble, haptykę gry "
    "i efekty spustów (także te ustawione przez grę). Profile gier mogą to zmienić na czas gry (edytor profilu -> Wibracje).":
        "The pad's motor power, like the PS5 settings: 100% is full power, each step is 12.5% less. It applies to rumble, game "
        "haptics and trigger effects (the game's own too). Game profiles can change it while the game runs (profile editor -> "
        "Vibration).",
    "Wibracja z gry na spustach": "Game rumble on the triggers",
    "Wibracja z gry na spustach: L2 drga jak duży silnik pada, R2 jak mały. Profil pada lub gry może ją włączyć albo wyłączyć "
    "po swojemu.":
        "Game rumble on the triggers: L2 vibrates like the pad's large motor, R2 like the small one. A pad or game profile can "
        "switch it on or off its own way.",
    "Efekty spustów są wyłączone (intensywność efektów spustów: wył.).": "Trigger effects are off (trigger effect intensity: off).",
    "SIŁA W TYM PROFILU": "STRENGTH IN THIS PROFILE",
    "własna wartość": "own value",
    "Jak w ustawieniach": "As in Settings",
    "Siła haptyki gry (HD haptics)": "Game haptics strength (HD haptics)",
    "Siła haptyki gry: {v}%": "Game haptics strength: {v}%",
    "Głośność głośnika pada: {v}%": "Pad speaker volume: {v}%",
    "Bez „własnej” wartości profil gry bierze ją z profilu pada, a profil pada z Ustawień (Haptyka i głośnik).":
        "Without an \"own value\" a game profile takes it from the pad profile, and the pad profile from Settings (Haptics "
        "and speaker).",
    "Bez „własnej” wartości działa ustawienie z Ustawień (Haptyka i głośnik). Profile gier mogą je zmienić na czas gry.":
        "Without an \"own value\" the setting from Settings (Haptics and speaker) applies. Game profiles can change it while "
        "the game runs.",
}
