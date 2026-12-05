# Bezpieczeństwo

[English](SECURITY.md) | **Polski**

Receiver działa na PC **jako administrator**, nadajnik **jako root**, a rozmawiają przez UDP w sieci lokalnej. Bez
klucza każdy w tej sieci może im wysyłać pakiety, dlatego do sparowania (albo wspólnego `key`) obie strony działają
w trybie **fail-closed**.

## Co działa bez klucza

Gry działają: wejście z padów trafia do wirtualnych padów, razem z PS w grze, efektami spustów i zmianą profilu
mapowania. Wyłączone jest wszystko, co wychodzi poza grę:
- receiver: mysz z touchpada i żyroskopu (także na oknie UAC), skróty PS i akcje pada master (uśpienie, wyłączenie,
  zamknięcie gry, zamiana graczy), przejęcie mastera przez PS + R3, tryb konsoli i minimalizacja gry, dźwięk gry i haptyka HD wysyłane do pada;
- okno receivera w trybie TV: pad steruje tylko paskiem parowania i blokiem parowania w Ustawienia → Bezpieczeństwo;
- nadajnik: aktualizacja, wyłączanie padów i ustawienia Wake-on-LAN / zdarzeń do dziennika z sieci są odrzucane
  (Wake-on-LAN z pada działa z ostatnio zapisanymi ustawieniami); z operacji Bluetooth działają tylko lista, skan,
  parowanie i łączenie (żeby pierwszy pad dało się sparować z nadajnikiem bez ekranu) - rozłączanie, usuwanie,
  zasilanie i wybór kontrolera odpowiadają „wymaga sparowania”.

Z tym samym `key` po obu stronach każdy pakiet jest podpisany (HMAC-SHA256) i wysyłany w **protokole v3**: każdy
pakiet ma też znacznik świeżości, więc nagrany pakiet wysłany ponownie później jest odrzucany (ochrona przed replay).

## Parowanie (najprościej)

Zostaw `key` puste po obu stronach i sparuj w oknie: Ustawienia → Bezpieczeństwo → **Sparuj z nadajnikiem**. Do tego
czasu pasek na ekranie głównym mówi, że parowanie jest wymagane (albo że klucze się różnią); jego przycisk **Sparuj
teraz** je zaczyna.

1. Okno pokazuje sześć przycisków (krzyżyk, kółko, trójkąt, kwadrat, L1, R1 w jakiejś kolejności), z napisami
   podłączonych padów: na padzie Xbox to A / B / Y / X / LB / RB (uzbrojenie: View + Menu), na Switch Pro B / A / X / Y /
   L / R (Minus + Plus), na nieznanym padzie kierunek. Liczy się położenie przycisku, tak jak nadajnik mapuje je w grze.
2. Na dowolnym padzie przytrzymaj **Create + Options**, aż mrugnie na niebiesko, potem wciśnij te sześć przycisków po
   kolei. Po udanym parowaniu pad mrugnie na zielono, po złym przycisku na czerwono (zacznij od nowa).
3. Obie strony używają teraz tego samego klucza, zapisanego w `paired.json` obok każdego programu (w nadajniku z prawami
   0600, na Windows zaszyfrowany i do odczytu tylko dla administratorów - zob. [Pliki i uprawnienia](#pliki-i-uprawnienia)).
   Nic nie trzeba uruchamiać ponownie.

Jak to działa: receiver i nadajnik uzgadniają klucz wymianą Diffiego-Hellmana (grupa 2048-bitowa, RFC 3526), której
podsłuch w sieci nie zamieni w klucz. Ktoś, kto odpowie zamiast którejś strony, dostaje inny klucz z każdą z nich, a
wtedy nadajnik oczekuje innej sekwencji niż ta w oknie: pierwsze wciśnięcie się nie zgodzi. Receiver najpierw wysyła
tylko skrót (zobowiązanie) swoich wartości, a ujawnia je dopiero po odpowiedzi nadajnika, więc ktoś pośrodku musi ustalić
swoje wartości, zanim zobaczy nasze, i nie może ich dobrać tak, żeby obie sekwencje wyszły takie same: każda wymiana daje
mu szansę 1 na 46 656. Nadajnik kończy najwyżej 3 wymiany w ciągu 2 minut (potem okno pokazuje „za dużo prób
parowania”), co ogranicza liczbę jego prób przeciw sekwencji na Twoim ekranie. Nadajnik udowadnia, że zapisał klucz
(HMAC tym kluczem), zanim receiver się przełączy. Na czas parowania pady nie sterują grą ani oknem, a nadajnik czeka na sekwencję dopiero
po przytrzymaniu Create + Options, więc przypadkowe żądanie parowania nie zamieni zwykłej gry w zgadywanie.

Klucz ustawiony w `receiver.toml` / `sender.toml` / `--key` / `PADKEY` zawsze wygrywa: parowanie go nie zastępuje (okno
mówi, po której stronie jest). `pair_file = ""` wyłącza parowanie. Sparować można ponownie w każdej chwili, żeby dostać
nowy klucz.

## Ręczne ustawienie klucza

1. Wygeneruj: Ustawienia → Bezpieczeństwo → **Kopiuj nowy klucz** albo
   `python -c "import secrets; print(secrets.token_urlsafe(24))"`.
2. Receiver: `key = "..."` w `receiver.toml` (albo zmienna środowiskowa `PADKEY`).
3. Nadajnik: `key = "..."` w `sender.toml` albo `sudo ./install-service.sh <IP PC> --key "..."` - instalator wpisuje
   klucz do `/etc/dualsense-sender.env` (prawa 0600), a nie do polecenia usługi, które każdy użytkownik widzi w `ps`.
4. Uruchom oba ponownie. Inny klucz po obu stronach okno zgłasza w dzienniku zdarzeń.

Obie strony muszą mieć tę samą wersję (aktualizuj je razem przyciskiem Aktualizuj). Plik `auth.json` po starszej
wersji nie jest już używany i można go usunąć.

## Inne ustawienia

| Ustawienie | Gdzie | Domyślnie | Po co |
|---|---|---|---|
| `allow` | receiver | "" | przyjmuj pakiety tylko z tego IP (nadajnika); to filtr, nie ochrona: adres nadawcy UDP łatwo podrobić w sieci lokalnej, uwierzytelnia tylko klucz |
| `dsu_bind` | receiver | `127.0.0.1` | serwer DSU (żyroskop dla emulatorów) tylko dla tego komputera; `0.0.0.0` = emulator na innym urządzeniu, ale wtedy każdy w sieci widzi ruchy i przyciski padów, a zapytanie z podrobionym adresem każe receiverowi wysyłać strumień komuś innemu (najwyżej `dsu_max_clients`) |
| `dsu_max_clients` | receiver | 4 | najwyżej tylu subskrybentów DSU (każdy dostaje strumień do `dsu_hz` pakietów/s) |

## Pliki i uprawnienia

- **Klucz z parowania (`paired.json`).** Na Windows receiver zapisuje go z własnymi uprawnieniami, nie folderu: otworzyć
  go mogą tylko SYSTEM i Administratorzy, więc program uruchomiony bez podniesionych uprawnień nie odczyta klucza i nie
  podszyje się pod nadajnik. Klucz w środku jest zaszyfrowany DPAPI dla tego komputera, więc kopia pliku (backup,
  synchronizowany folder) jest bezużyteczna gdzie indziej. Plik zapisany przez starszą wersję albo taki, który stracił te
  uprawnienia (**Zabezpiecz folder** je resetuje), receiver przepisuje tak przy starcie jako administrator - bez
  ponownego parowania. Receiver uruchomiony bez uprawnień administratora dalej zapisuje i używa klucza, a Ustawienia →
  Bezpieczeństwo zgłaszają, że plik jest czytelny. Nie dotyczy to klucza wpisanego ręcznie w `receiver.toml`: ten plik
  ma uprawnienia folderu.
- **Folder receivera.** Receiver (i zadanie autostartu z najwyższymi uprawnieniami) uruchamia kod ze swojego folderu
  jako administrator. Jeśli folder należy do Twojego zwykłego konta, każdy uruchomiony przez Ciebie program może ten kod
  zmienić. Ustawienia → Bezpieczeństwo → **Zabezpiecz folder** oddaje folder Administratorom (zwykli użytkownicy
  tylko czytają); receiver dalej zapisuje ustawienia i się aktualizuje. Gdy receiver działa z klona gita, obejmuje to
  całe repozytorium razem z `.git`: aktualizacja uruchamia tam git jako administrator, więc `.git` zapisywalny dla
  Ciebie (hooki, konfiguracja) uruchomiłby kod jako administrator przy następnym sprawdzeniu aktualizacji. Sprawdzany jest
  właściciel **i** uprawnienia: folder utworzony przez administratora w `C:\` należy do Administratorów, ale dziedziczy z
  dysku „Użytkownicy uwierzytelnieni: Modyfikacja”, więc też jest narażony. Dopóki folder jest narażony, receiver w ogóle
  nie uruchamia gita (brak sprawdzania aktualizacji, przycisk Aktualizuj wyjaśnia dlaczego), aż go zabezpieczysz. Python
  zainstalowany „tylko dla tego użytkownika” ma ten sam problem - zainstaluj go dla wszystkich użytkowników.
- **Co działa jako administrator.** Każdy Python uruchamiany przez receiver (restart, podniesienie uprawnień, zadania
  autostartu i DualSenseBridgeAdmin, pip) dostaje `-E -s`: bez zmiennych `PYTHON*` i bez pakietów z Twojego profilu
  (`%APPDATA%\Python`), które może zmienić każdy Twój program. Zadanie utworzone przez starszą wersję dostaje te flagi
  przy następnym starcie jako administrator; receiver uruchomiony ręcznie jako administrator bez nich jest zgłaszany w
  Ustawienia → Bezpieczeństwo. Narzędzia systemowe (schtasks, icacls, shutdown, DisplaySwitch) są uruchamiane z System32
  pełną ścieżką, a aktualizacja jako administrator używa tylko Gita zainstalowanego dla wszystkich użytkowników (Program
  Files), nigdy z `PATH` ani z Twojego profilu. Steam Big Picture (długie PS, minimalizacja do Steam) jest otwierany
  przez Eksplorator, więc Steam startuje z Twoimi uprawnieniami, a nie jako administrator: obsługa `steam://` jest
  czytana z części rejestru, do której Twoje programy mogą pisać. .NET 10 nie jest instalowany przez receiver (winget leży w folderze, do
  którego Twoje programy mogą pisać): Ustawienia → Pady kopiują polecenie instalacji do zwykłego terminala, potem
  **Sprawdź teraz** go wykrywa.
  Proces administratora dziedziczy też Twoje zmienne środowiskowe, które może zmienić każdy Twój program, więc
  receiver przy starcie usuwa te, przez które git, pip, .NET albo OpenSSL wczytałyby lub uruchomiły coś Twojego:
  `GIT_*`, `GCM_*`, `PIP_*`, `DOTNET_*`, `COMPlus_*`, `CORECLR_*`, `PYTHONNET_*`, `OPENSSL_*`, `SSL_CERT_*` i kilka innych
  (w logu ich nazwy, bez wartości). Git jako administrator pomija Twój `%USERPROFILE%\.gitconfig` (hooki, fsmonitor,
  pomocnicy logowania z niego działali jako administrator), a przy zdalnym repozytorium po SSH także `.ssh\config`; pip
  pomija `pip.ini` i `PIP_*`. .NET zainstalowany tylko w Twoim profilu (`DOTNET_ROOT`) nie jest używany - zainstaluj go
  dla wszystkich użytkowników.
- **Narzędzia nadajnika.** Nadajnik (root) uruchamia busctl, bluetoothctl, hciconfig i ip pełną ścieżką tylko z
  `/usr/sbin`, `/usr/bin`, `/sbin` i `/bin`, nigdy z `PATH`.
- **Folder nadajnika.** Usługa działa jako root, a kod leży w folderze użytkownika. `sudo ./install-service.sh
  --own-root ...` oddaje repozytorium rootowi (przycisk Aktualizuj dalej działa; `setup-update-key.sh` uruchamiaj
  potem przez `sudo`/`doas`). To pomaga tylko wtedy, gdy każdy folder nad repozytorium też należy do roota: w
  `/home/UŻYTKOWNIK` Twój użytkownik mógłby zmienić nazwę repozytorium i podłożyć własne, więc `--own-root` tam odmawia.
  Najpierw je przenieś, np. `sudo mv ~/controller-udp-bridge /opt/`, i uruchom instalator z
  `/opt/controller-udp-bridge/sender`. Usługa uruchamia Pythona z `-E -s` (bez zmiennych `PYTHON*` i bez pakietów z
  katalogu domowego roota).
- **systemd.** Usługa działa z `NoNewPrivileges`, systemem plików tylko do odczytu poza repozytorium
  (`ProtectSystem=strict`), `/home` tylko do odczytu, prywatnym `/tmp`, tylko z potrzebnymi uprawnieniami (surowe
  gniazda Bluetooth, szeregowanie czasu rzeczywistego, `mknod`, git jako właściciel repozytorium, zapis w tym folderze),
  tylko z używanymi rodzinami adresów sieci i bez przestrzeni nazw, montowania, modułów jądra i wywołań debugujących
  (resztę pokazuje `systemd-analyze security dualsense-sender`). Coś przestało działać w Twoim systemie?
  `sudo systemctl edit dualsense-sender` i wyzeruj winną opcję.

## Ustawienia nadajnika z okna

Zmiana ustawień nadajnika (Ustawienia → Nadajnik) jest przyjmowana tylko w protokole v3 z poprawnym HMAC: nadajnik bez
klucza albo pakiet w v2 dostaje odmowę i nic się nie zmienia (zob. też „Co działa bez klucza” wyżej). Każdą wartość
nadajnik sprawdza pod kątem zakresu; adresu, portu, klucza i ścieżek plików nie da się tak zmienić. `remote_cfg_file =
""` w `sender.toml` wyłącza tę funkcję.

## Bluetooth z okna

Parowanie z okna działa tylko dla padów do gier; tylko pady dostają flagę „zaufany” (zaufane urządzenie może łączyć
się samo). Po parowaniu adapter przestaje przyjmować parowanie. Urządzenie wciąż może udawać pada - paruj tylko,
patrząc na listę.

## Tekst z sieci w oknie

Nazwy i komunikaty spoza receivera - nazwy urządzeń i adapterów Bluetooth, błąd aktualizacji nadajnika, opis commita -
okno pokazuje jako zwykły tekst, także w podpowiedziach. HTML w nich widać dosłownie, więc nazwa nie narysuje fałszywych
elementów okna ani nie każe receiverowi otworzyć pliku czy udziału sieciowego (w Windows wysłałoby to skrót Twojego
hasła temu, kto udostępnia ten udział).

## Zgłaszanie problemu

Załóż zgłoszenie (issue) na GitHubie. Coś, co nie powinno być publiczne: prywatne zgłoszenie podatności na GitHubie
(zakładka Security → Report a vulnerability).
