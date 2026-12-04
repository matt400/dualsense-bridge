# Rozwój

[English](DEVELOPMENT.md) | **Polski**

## Struktura

```
receiver/   Windows: receiver_controller.py (start), rx_*.py (moduły), rx_qt*.py (okno)
sender/     Linux:   sender_controller.py (start), sender_*.py (moduły)
tests/      testy na Linuksie z zaślepkami Windows i urządzeń evdev
```

`proto.py` (format pakietów) i `gitupdate.py` (aktualizacja przez git po obu stronach) leżą w `common/` i są wspólne dla
`receiver/` i `sender/`; jest tylko jedna kopia.

## Zrzuty ekranu

```
pip install PySide6-Essentials
python3 tools/screenshots.py          # -> docs/img/*.png (albo: python3 tools/screenshots.py KATALOG)
```

Rysuje okno receivera bez ekranu (Qt offscreen, bez Windowsa) na zaślepkach z testów i danych-atrapie: dwa pady,
bateria, opóźnienie, profil z remapem, widok Test, panel Bluetooth i dwie zakładki ustawień. UI po angielsku.
Uruchom po zmianach w oknie i dodaj nowe PNG do commita.

## Testy

```
pip install evdev ruff mypy PySide6-Essentials
./tests/run_tests.sh
```

`ruff` i `mypy` (reguły w `pyproject.toml`; mypy w trybie ścisłym) sprawdzają cały kod przed testami; `mypy` działa osobno
dla każdego pakietu (receiver jak na Windowsie, sender jak na Linuksie), bo moduły importują się po płaskich nazwach. GitHub
Actions uruchamia to samo przy każdym pushu i PR (`.github/workflows/tests.yml`).

`COVERAGE=1 ./tests/run_tests.sh` (wymaga `pip install coverage`) uruchamia każdy test pod coverage.py i wypisuje łączny
raport oraz `coverage.xml` i `htmlcov/`; kończy się błędem poniżej `fail_under` z `pyproject.toml`. CI mierzy pokrycie na
Pythonie 3.13, pokazuje raport w podsumowaniu przebiegu i zachowuje go jako artefakt `coverage`.

Testy obejmują:
- logikę obu stron: touchpad, gesty, limiter, przepełnienie bufora, skróty, profile, gyro, kształtowanie gałek;
- komunikację end-to-end przez UDP;
- start prawdziwych procesów oraz czyste zamknięcie przy restarcie z ustawień (porty UDP, wirtualne DS4, blokada instancji);
- tryb konsoli z zaślepionymi poleceniami ekranu, dźwięku i powiadomień (config, podwójne kliknięcie, auto-OFF, błędy);
- pad master (uprawnienia, akcje PS + przycisk, przejęcie), auto-ON trybu konsoli, R2 z histerezą,
  stabilizację kliku touchpada, `slots.json`;
- okno receivera (Qt offscreen, bez ekranu);
- kopie ustawień, pomiar opóźnienia (state2 / pong2, zegar PC, Bluetooth) i opór spustów w raporcie HID
  (`test_features.py`, `test_features_tx.py`);
- efekty spustów: klik, drgania, wibracja z gry, efekty gry w trig3, dziedziczenie w profilu gry,
  tylko master (`test_trigfx.py`, `test_trigfx_tx.py`); efekty spustów z gry (HIDMaestro, trig3): odczyt z raportu
  wyjściowego, profil wygrywa per spust, zwolnienie po zamknięciu programu (`test_gametrig.py`, `test_gametrig_tx.py`);
- regresje z przeglądu bugów (testy nazwane tematem, np. `test_master_follow.py`, `test_hidraw_write_retry_tx.py`, i te poniżej) - m.in. start / stop skanu
  Bluetooth naraz, palec leżący na touchpadzie przy połączeniu, klik touchpada puszczony w widoku Test, skróty z PS
  w trybie TV, obiekty COM audio zwalniane przed CoUninitialize (`test_audio_com.py`); skróty, akcje mastera i przycisk trybu
  konsoli na granicy widoku Test liczone od trzymanych wejść, Bluetooth nadajnika bez busctl / uprawnień, autobias
  po kalibracji z okna (`test_input_state_boundaries.py`, `test_bt_window_errors_tx.py`); nowy klient DSU od razu dostaje stan, zapis plików
  ustawień atomowy z fsync - `fileio.write_file` / `write_json` (`test_atomic_writes.py`, `test_atomic_writes_tx.py`); HIDMaestro
  pobierany jednym zapytaniem Range na plik (odpowiedź 200 = błąd), start jako administrator bez okna UAC dla drugiej
  kopii i bez pętli przy folderze tylko do odczytu, blokada receivera-administratora widziana z procesu bez uprawnień,
  zadania autostartu z własnymi argumentami (`test_hm_download_elevation.py`);
  bez mastera restart przy wyłączonym trybie konsoli nie włącza go identyfikatorem pada (`test_console.py`), okno
  wraca na środek po wyjściu z gry, która zmieniła rozdzielczość (`test_settings_gui.py`), polecenia Bluetooth jako
  ten sam pakiet powtórzony (`test_bt.py`);
  bateria wirtualnego DualSense w skali 0-10 (pełny pad bez kabla to 100 %, nie 85 %) (`test_vpad.py`), wybór
  kontrolera Bluetooth odporny na błąd rfkill w połowie - wybrany odblokowany przed blokowaniem reszty, nieudana
  zmiana ponawiana (`test_btadapter_tx.py`);
  przy kilku kontrolerach Bluetooth (wbudowany zablokowany + dongle) skan z okna na wybranym kontrolerze
  (`select` w bluetoothctl, limit czasu po naszej stronie) i wyłączanie pada przez D-Bus na kontrolerze, z którym
  jest połączony (`test_bt_multi_adapter_tx.py`);
  wybór kontrolera Bluetooth i link policy bez SNIFF także bez receivera (PC wyłączony, Wake-on-LAN), SNIFF
  poprawiany po każdym włączeniu kontrolera - układ `hci_dev_info` jak w jądrze (`test_bt_link_policy_tx.py`); okno na wierzch
  tylko przy nowym połączeniu pada, nie po chwilowej przerwie w sygnale (`test_settings_gui.py`); aktualizacja
  HIDMaestro w trakcie pracy nie usuwa folderu wersji załadowanej w procesie (zależności DLL wczytują się leniwie) -
  znika dopiero po restarcie (`test_hm_update.py`);
- przycisk → gra, dziennik zdarzeń (też zdarzenia nadajnika end-to-end), lightbar od baterii, ustawienia dla nadajnika
  (`test_extras.py`, `test_extras_gui.py`) oraz Wake-on-LAN po stronie nadajnika - kombinacja, ARP, broadcast, magic
  packet, `wol.json` (`test_wol_tx.py`);
- widok Test: pomiar dryfu i propozycja strefy martwej, korekcja dryfu we wszystkich profilach pada, blokada wyjścia
  do gry (DS4, DSU, mysz, skróty), kalibracja żyroskopu z okna i jej zapis na nadajniku, gałki bez strefy martwej
  nadajnika na czas pomiaru, wyłączone skróty i wyjście Options + Create (`test_padtest.py`, `test_padtest_gui.py`,
  `test_calib_tx.py`);
- self-test pada: liczby (percentyle, najbliższa ranga, przejście zegara przez 32 bity), łączenie naszych pakietów rumble z
  rekordami zapisu z nadajnika, rekordy nadajnika przez UDP, cały przebieg na symulowanym nadajniku (i na starym, który nie
  może dostać nic z testu), format i plik raportu, blok w oknie (`test_selftest.py`, `test_selftest_gui.py`) oraz strona
  nadajnika - sztuczny sysfs, rekordy zapisu z wątku writera, rekord watchdoga, wyniki na żądanie (`test_selftest_tx.py`);
  pakiety `stcmd` / `stres` są przypięte w `test_proto_golden.py`. Nadajnik zna test od wersji 19
  (`proto.SELFTEST_SENDER`; w pakiecie wersji nie ma wolnego bitu na flagę CAP), więc odbiornik nigdy nie wysyła go
  starszemu;
- Bluetooth nadajnika z okna: protokół, BlueZ przez podstawiony `busctl`, skan na prawdziwym procesie z limitem,
  błędy adaptera / uprawnień / programów, lista rundami, całość przez UDP (`test_bt.py`) i panel w oknie z obsługą
  padem (`test_bt_gui.py`);
- panel skrótów pada (`test_keys_gui.py`) i autostart przez Harmonogram zadań z migracją wpisu Run (`test_autostart.py`);
- wydajność i niezawodność: SCHED_FIFO na musl przez syscall (`test_rt_tx.py`), wykrywanie pada przez inotify
  na `/dev/input` i powtórki bye / poleceń / spustów jako ten sam pakiet rozłożony w czasie (`test_devwatch_tx.py`,
  `test_receiver_core.py`, `test_e2e.py`), odczyt tylko potrzebnych bajtów raportu wyjściowego HIDMaestro (`test_vpad.py`),
  limit czasu odbioru w jądrze (SO_RCVTIMEO) zamiast select() przed każdym pakietem (`test_receiver_core.py`);
- wirtualne pady (HIDMaestro, udawany przez `rxenv.fake_hm`): pad zastępczy dla stałej kolejności graczy, raport
  DualSense, feedback z raportu wyjściowego DualSense, brak pada i jasny powód, gdy HIDMaestro zawodzi, ponowna próba
  przy następnym połączeniu (`test_vpad.py`, `test_ds4_push.py`, zakładka Pady w `test_settings_gui.py`,
  `test_hm_options_gui.py`); pady DS4 i Xbox 360, pakiety wibracji XInput i wirtualny pad taki jak fizyczny
  (`test_hm_pads.py`, `test_padkind.py`); pobieranie HIDMaestro przez HTTP Range, wersje, błędy zipa / sieci
  i uruchamianie jako administrator (`test_hm_update.py`); pomocnicze metody IL na prawdziwym CoreCLR, a z
  `HM_DLL=ścieżka/do/HIDMaestro.Core.dll` także profile, delegaty i wartości enumów przypiętej DLL (`test_hm_il.py`,
  pomija się bez pythonnet / .NET 10);
- bezpieczeństwo: protokół v3 z kluczem - znacznik świeżości, dokładne powtórki, podpisane v2 zawsze odrzucane,
  zegar PC nadajnika po restarcie receivera, powtórzony ping nie
  cofa zegara nadajnika, koniec do końca przez UDP z ponownie wysłanym nagraniem (`test_security_tx.py`,
  `test_security.py`, `test_e2e_key.py`); DSU tylko na 127.0.0.1 z limitem klientów, nowe wydanie HIDMaestro czeka,
  lista w zakładce Bezpieczeństwo, zwykły tekst w etykietach okna (`test_security.py`); parowanie z okna tylko padów,
  adapter nie zostaje otwarty na parowanie, zaufanie tylko dla padów (`test_bt.py`); klucz w
  `/etc/dualsense-sender.env` zamiast `ExecStart`, ograniczenia systemd (`test_service_tx.py`).

Działanie z prawdziwym padem, urządzeniami HIDMaestro (sterownik, XInput, gry), `DisplaySwitch.exe`, przełączaniem dźwięku (pycaw) i powiadomieniami Windows trzeba
sprawdzić ręcznie.

## Zależności receivera

`receiver/requirements.in` wymienia pakiety z luźnymi wersjami; `receiver/requirements.txt` to wygenerowany z niego plik blokady: dokładne wersje i SHA-256 każdego pliku. Aktualizacja instaluje go jako administrator z `--require-hashes --only-binary :all:`, więc podmieniony lub nowszy plik na PyPI albo sdist ze skryptem budowania zostanie odrzucony. Żeby dodać lub podnieść pakiet, zmień `requirements.in` i uruchom polecenie `uv pip compile ...` z nagłówka blokady (w `receiver/`, `pip install uv`); `test_dependency_lock.py` sprawdza, że każdy pakiet ma wersję i hashe.

## Przesuwanie przypięcia HIDMaestro

Receiver instaluje dokładnie jedną wersję HIDMaestro: tag z `receiver/hm_pin.json`, pobieraną ze stałego linku, który z niego wynika (`zip_url`), z SHA-256 pliku `HIDMaestro.Core.dll` i dwóch DLL Windows SDK obok niego. Żeby przejść na nowsze wydanie, uruchom `python3 tools/hm_pin.py vX.Y.Z`: pobiera te pliki (HTTP Range, ten sam kod co w receiverze), liczy hashe, porównuje DLL z „SDK SHA-256” z notatek wydania (skrócony hash porównuje jako prefiks; `--verify-zip` porównuje też cały zip) i zapisuje pin tylko wtedy, gdy notatki to potwierdzą (`--no-notes` po ręcznym sprawdzeniu). Obejrzyj diff, uruchom `./tests/run_tests.sh`, potem sprawdź pad na Windowsie (pierwsze utworzenie instaluje nowy sterownik). Receiver, który pobierze ten commit, zainstaluje nową wersję przy najbliższym sprawdzeniu, bez czekania. `python3 tools/hm_pin.py --check` sprawdza, czy przypięte wydanie nadal zgadza się z pinem; workflow `hm-pin` uruchamia to co tydzień i przy pull requestach zmieniających pin, więc usunięte albo podmienione wydanie wychodzi na jaw, zanim trafi na użytkownika. Poprzednia wersja zostaje obok nowej (`KEEP = 2` w `rx_hm_update`). Gdy wersja się nie załaduje, a istnieje starsza, `rx_hm` oznacza ją jako złą w `hidmaestro/state.json`: `candidates()` ją pomija, aktualizator nie pobiera jej ponownie, a starsza ładuje się po restarcie (CLR nie przyjmie drugiej kopii assembly w procesie, więc nie ma przełączenia w locie). Nie ma trybu „najnowsze wydanie”: żeby wypróbować inną wersję na jednym komputerze, wskaż jej DLL w Ustawienia → Pady. `rx_hm.MIN_VERSION` to najstarsze wydanie, pod które napisany jest kod (starsza DLL jest odrzucana przy ładowaniu); podnoś go razem z pinem, gdy kod zaczyna używać nowszego API, i usuwaj stare ścieżki zamiast trzymać sprawdzanie wersji.
