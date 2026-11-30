# Controller UDP bridge

[English](README.md) | **Polski**

> **Projekt w trakcie prac (WIP).** To jeszcze nie jest stabilny program: spodziewaj się błędów i zmian łamiących zgodność.

Mostek UDP, który przenosi pady do komputera z Windows przez sieć lokalną: DualSense (PS5), DualShock 4, Xbox,
Switch Pro i inne. Na PC każdy z nich działa jako wirtualny pad (przez HIDMaestro): DualSense jako DualSense,
DualShock 4 jako DualShock 4, pozostałe jako pad Xbox 360. Najwięcej daje DualSense: przyciski, gałki, żyroskop,
touchpad, a w drugą stronę wibracje, lightbar, adaptacyjne triggery, haptyka i głośnik.

Pad łączy się przez Bluetooth z **nadajnikiem**, czyli małym urządzeniem z Linuksem w pobliżu, np. Raspberry Pi albo
starym telefonem z postmarketOS. Nadajnik od razu wysyła do PC każdą zmianę stanu pada.

Używam go razem z kablem HDMI 2.1 AOC: obraz i dźwięk idą z komputera do telewizora kablem, a pad przez ten mostek.
Dzięki temu PC może stać w innym pokoju, a grasz z kanapy przed telewizorem.

Na PC jest okno do sterowania wszystkim, także samym padem:
- przełączenie obrazu i dźwięku na TV jednym skrótem (tryb konsoli),
- remapowanie przycisków, gałek i żyroskopu, z profilami per pad i per gra,
- touchpad jako mysz,
- parowanie padów z nadajnikiem bez podchodzenia do niego,
- pad master, któremu wolno więcej (np. gdy grają dzieci).

![Okno receivera: pady z baterią i opóźnieniem, rysunek pada do remapowania](docs/img/main.png)

Więcej zrzutów: [docs/FUNKCJE.pl.md](docs/FUNKCJE.pl.md#zrzuty-ekranu).

```
      Pad ──Bluetooth──> nadajnik (sender/) ──sieć, UDP 5005──> PC (receiver/) ──> wirtualny DualSense / DS4 / Xbox 360 ──> gry
                                                                       └──> serwer DSU (gyro dla emulatorów)
```

## Czego potrzebujesz

| | PC | Nadajnik |
|---|---|---|
| Sprzęt | komputer z Windows 10 / 11 | Raspberry Pi, stary telefon z postmarketOS albo inny komputer z Linuksem i Bluetooth |
| Oprogramowanie | [Python 3.11+](https://www.python.org/downloads/), [Git for Windows](https://git-scm.com/download/win), [.NET 10](https://dotnet.microsoft.com/download/dotnet/10.0) (dla HIDMaestro) | Python 3.11+, `git`, BlueZ, systemd, jądro ze sterownikiem `hid-playstation` |
| Sieć | ta sama sieć lokalna co nadajnik | najlepiej kabel (Ethernet); Wi-Fi działa, ale daje skoki opóźnienia |
| Bluetooth | - | wbudowany wystarczy; dongle USB (np. TP-Link UB500) często ma wyraźnie mniejsze opóźnienie - nadajnik wybiera go sam |

## Obsługa pada

Co działa z DualSense, a czego jeszcze brakuje; inne pady są w ostatnim wierszu.

| Element pada | Status | Uwagi |
|---|---|---|
| Przyciski (krzyżyk, kółko, kwadrat, trójkąt, L1/R1, L3/R3, D-pad, Create, Options, PS) | ✅ | remapowanie, profile per pad i per gra |
| Gałki analogowe | ✅ | remap, deadzone, krzywe, test dryfu |
| Triggery L2/R2 (wartość analogowa) | ✅ | remapowanie i regulacja progu |
| Żyroskop i akcelerometr | ✅ | DSU dla emulatorów, celowanie, pochylenie jako gałka, kalibracja |
| Touchpad (kliknięcie, 2 palce) | ✅ | dotyk w grach albo mysz (kursor, scroll, prawy przycisk) |
| Bateria i ładowanie | ✅ | poziom, ostrzeżenie, kolor lightbara od baterii |
| Lightbar | ✅ | kolor własny per pad lub z gry |
| Wibracje (2 silniki) | ✅ | przez sterownik i HID jednocześnie |
| Adaptacyjne triggery | ✅ | opór, klik, wibracja; z profilu lub z gry (HIDMaestro) |
| Haptyka HD (prawdziwa, nie 2 silniki) | ✅ | do włączenia, z dźwięku gry (pad composite HIDMaestro), per pad |
| Parowanie i wyłączanie pada | ✅ | z okna na PC, bez podchodzenia do sendera |
| Przycisk mute i jego dioda | ✅ | przycisk trafia na PC jako przycisk mute DualSense, dioda wykonuje to, co ustawi gra / program |
| Mikrofon | ❌ | |
| Głośnik | ✅ | do włączenia, dźwięk gry gra na głośniku pada przez Bluetooth (Opus); wymaga libopus na nadajniku, tylko pad master |
| Gniazdo słuchawkowe | ❌ | |
| Diody gracza (pod lightbarem) | ✅ | wykonują to, co ustawi gra |
| DualSense Edge (tylne przyciski, Fn) | ❌ | |
| DualShock 4, Xbox 360 / One / Series, Switch Pro | ✅ | przyciski, gałki, spusty, wibracje (DualShock 4: także żyroskop i touchpad); wirtualny pad to DS4 / Xbox 360 (HIDMaestro) |

## Instalacja

### 1. PC (Windows)

W PowerShellu albo wierszu poleceń:

```
git clone https://github.com/matt400/controller-udp-bridge
cd controller-udp-bridge\receiver
pip install -r requirements.txt
python receiver_controller.py --autostart on
python receiver_controller.py
```

- **Wirtualne pady:** [HIDMaestro](https://github.com/hifihedgehog/HIDMaestro) (natywne pady DualSense, DualShock 4
  i Xbox 360, rozwijany) receiver pobiera sam (~56 MB, chwilę po pierwszym starcie), w wersji przypiętej w repo;
  nowsze przychodzą z aktualizacjami. HIDMaestro wymaga
  **.NET 10** (Ustawienia → Pady proponują instalację) i **uprawnień administratora**, więc receiver uruchamia się jako
  administrator. Okno UAC pojawia się tylko przy pierwszym starcie: potem receiver startuje przez zadanie Harmonogramu
  z najwyższymi uprawnieniami (`DualSenseBridgeAdmin`, autostart tak samo). `--no-elevate` wyłącza samo podnoszenie
  uprawnień (wtedy żaden wirtualny pad nie powstanie).
- HIDMaestro to jedyny sterownik wirtualnych padów. Gdy nie może działać, gry nie widzą pada: okno mówi dlaczego
  (karta pada, Ustawienia → Pady, dziennik), a pad próbuje ponownie przy następnym połączeniu.
- Przy pierwszym starcie zapora Windows zapyta o dostęp do sieci. Zezwól w **sieciach prywatnych** (UDP 5005).
- `--autostart on` uruchamia receiver zaraz po zalogowaniu do Windows (`--autostart off` wyłącza).
- Receiver działa w zasobniku. Kliknij jego ikonę, żeby otworzyć okno.
- Zapisz adres IP komputera (`ipconfig` → „Adres IPv4”, np. `192.168.1.10`). Będzie potrzebny nadajnikowi.

### 2. Nadajnik (Linux)

Raspberry Pi OS / Debian / Ubuntu:

```
sudo apt install python3 python3-evdev bluez git
git clone https://github.com/matt400/controller-udp-bridge
cd controller-udp-bridge/sender
cp sender.example.toml sender.toml
nano sender.toml                        # odkomentuj i ustaw: host = "IP komputera"
sudo ./install-service.sh
```

postmarketOS / Alpine: `doas apk add python3 py3-evdev bluez git`, a w pozostałych poleceniach `doas` zamiast `sudo`.

Nadajnik działa jako usługa systemd i startuje sam po włączeniu urządzenia. Log: `journalctl -u dualsense-sender -f`.
Usunięcie usługi: `sudo ./install-service.sh --remove`.

### 3. Pad

1. W oknie na PC kliknij ikonę **Bluetooth** w menu bocznym, potem **Skanuj**.
2. Na padzie przytrzymaj **Create + PS**, aż lightbar zacznie szybko migać.
3. Przy padzie na liście kliknij **Sparuj**.

Potem wystarczy włączyć pada przyciskiem PS, a połączy się sam. Pojawi się w oknie i w grach.
Kolejność graczy jest stała: pad 2 nie zostanie graczem 1, nawet gdy włączysz go pierwszy.

## Pierwsze kroki

- **Skróty pada:** ikona pada w menu bocznym pokazuje wszystkie skróty (np. PS + Share = zrzut ekranu).
- **Tryb konsoli** (obraz i dźwięk na TV): w Ustawieniach → Tryb konsoli wybierz urządzenia audio TV i PC. Tryb
  włącza się po połączeniu pada master, a dwa naciśnięcia R2 go przełączają (nie w trakcie gry).
- **Remapowanie:** kliknij przycisk albo gałkę na rysunku pada w oknie. **Zapisz** zapisuje profil.
- **Pełny ekran** (F11 albo ikona) to tryb TV: większe okno sterowane padem.

## Aktualizacja

Przycisk **Aktualizuj** w oknie pobiera nową wersję na PC i na nadajniku (`git pull`) i uruchamia obie strony od nowa.
Ustawienia i profile zostają, a receiver robi ich kopię (Ustawienia → Kopie).

## Problemy

Najczęstsze:
- **Pad nie pojawia się w grach:** karta pada i Ustawienia → Pady pokazują, czego brakuje (HIDMaestro jeszcze się
  pobiera, .NET 10 albo uprawnienia administratora).
- **„Nadajnik offline” w oknie:** zły `host` w `sender.toml`, zapora Windows (UDP 5005) albo nadajnik w innej sieci.
- **Skoki opóźnienia:** nadajnik na Wi-Fi. Podłącz go kablem.

W sieci dzielonej z innymi ustaw ten sam `key` po obu stronach: [docs/BEZPIECZENSTWO.pl.md](docs/BEZPIECZENSTWO.pl.md).

Pełna lista: [docs/PROBLEMY.pl.md](docs/PROBLEMY.pl.md).

## Więcej

- [docs/FUNKCJE.pl.md](docs/FUNKCJE.pl.md) – wszystkie funkcje okna, trybu konsoli, pada master, Wake-on-LAN i widoku Test
- [docs/KONFIGURACJA.pl.md](docs/KONFIGURACJA.pl.md) – pliki ustawień (`sender.toml`, `receiver.toml`, `console.json`) i aktualizacja
- [docs/BEZPIECZENSTWO.pl.md](docs/BEZPIECZENSTWO.pl.md) – klucz HMAC, ochrona przed replay, co działa z jakimi uprawnieniami
- [docs/ROZWOJ.pl.md](docs/ROZWOJ.pl.md) – struktura kodu i testy

## Licencja

[MIT](LICENSE)
