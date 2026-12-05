# Funkcje

[English](FEATURES.md) | **Polski**

- **Wirtualne pady przez HIDMaestro** - DualSense, DualShock 4 albo pad Xbox 360, z przyciskami, gałkami, spustami,
  touchpadem, żyroskopem, wibracjami z gry i kolorem lightbara, a do tego wszystko, co dodaje DualSense: efekty spustów
  adaptacyjnych, diody graczy i dioda mute ustawiane przez grę, przycisk mute jako przycisk, haptyka HD z gry i głośnik pada
  (opcjonalnie, pad złożony). HIDMaestro to jedyny backend: wymaga uprawnień administratora i .NET 10 (Ustawienia → Pady
  proponują instalację). Pobiera się sam z GitHuba - wersja przypięta w `receiver/hm_pin.json` (stały link, sprawdzany
  SHA-256 każdego pliku), więc wydanie, które autor opublikuje później, nie instaluje się samo; przypięcie przesuwa się razem
  z aktualizacją receivera (tylko DLL i jej zależności z zipa wydania, przez HTTP Range), a receiver uruchamia się jako
  administrator (UAC; zadanie autostartu z najwyższymi uprawnieniami). Własna `HIDMaestro.Core.dll` (Ustawienia → Pady)
  działa od razu (pady powstają od nowa); trzymaj ją w folderze, który mogą zmienić tylko administratorzy (folder
  receivera), inaczej Ustawienia → Bezpieczeństwo ostrzega: DLL jest wczytywana jako administrator i nie ma przypiętej sumy. Karta pada (ikona touchpada) pokazuje, jakim padem jest slot.

  Gdy HIDMaestro nie może działać (jeszcze się pobiera, brak .NET 10, brak uprawnień administratora, błąd sterownika) albo
  odmawia utworzenia pada, wirtualnego pada nie ma i nie ma zapasu: karta pada pokazuje „Brak wirtualnego pada” z powodem,
  Ustawienia → Pady go podają, a dziennik dostaje błąd. Pad próbuje ponownie przy następnym połączeniu albo od razu po
  pobraniu HIDMaestro lub instalacji .NET 10. W tym czasie okno ustawień wyszarza to, co wymaga HIDMaestro - haptykę z gry
  i głośnik (przyciski testów dalej działają) oraz touchpad ze sterownika - i mówi dlaczego.
- **DualShock 4, Xbox i inne pady** obok DualSense (nadajnik v18+). Nadajnik rozpoznaje pad po USB id (DualSense, DualShock 4,
  Xbox 360 / One / Series, Switch Pro; nieznany pad, który nazywa się „Xbox”, liczy się jako Xbox) i tłumaczy go na jeden układ, którym
  mówi cały most, więc remapowanie, profile, skróty i okno działają dla każdego pada. Prawa gałka i spusty są wyszukiwane z tego, co
  zgłasza sterownik jądra (xpad, xpadneo, hid-microsoft, hid-sony, hid-playstation i hid-nintendo różnią się tym, gdzie je trzymają);
  przyciski X / Y z Xboxa trafiają na kwadrat / trójkąt wg położenia; krzyżak lub spusty będące przyciskami (Switch Pro) stają się hatem
  i pełnymi spustami. Nadajnik mówi receiverowi, czym jest pad (pakiet `padkind`), a wirtualny pad za nim idzie - **DualSense → DualSense**,
  **DualShock 4 → DS4**, **Xbox / inny → Xbox 360** (wszystkie trzy przez HIDMaestro), więc gra pokazuje właściwe ikony przycisków. Pad
  Xbox 360 trafia do XInput przez towarzyszący sterownik XUSB z HIDMaestro, który oddaje też wibracje z XInput. Ustawienia → Pady → „Rodzaj
  pada w grze” wyłącza to (zawsze DualSense). Czego pad nie ma, tego nie ma: pady Xbox i inne nie mają żyroskopu, touchpada, lightbara, spustów adaptacyjnych, haptyki ani
  głośnika; DualShock 4 ma żyroskop, touchpad i wibracje (jego lightbar działa tylko ze sterownikiem hid-playstation, który wystawia go jako diodę RGB). Wibracje tych padów idą przez sterownik
  jądra (evdev), nigdy przez raport HID DualSense.
- **Serwer DSU (Cemuhook)** z ruchem i dotykiem dla emulatorów (Cemu, Yuzu/Ryujinx, Dolphin) na tym komputerze;
  emulator na innym urządzeniu wymaga `dsu_bind = "0.0.0.0"`.
- **Kto obsługuje touchpad** (Ustawienia → Mysz): receiver (domyślnie, opis niżej) albo **sterownik HIDMaestro**,
  który tworzy precyzyjny touchpad Windows - szybkość kursora, stuknięcia, przewijanie i gesty pochodzą wtedy
  z ustawień Windows → Touchpad, a suwaki zakładki Mysz nie działają. Dopóki HIDMaestro nie działa, obsługuje go
  receiver, a zakładka mówi dlaczego. O nowszym HIDMaestro na GitHubie informuje pasek pod nagłówkiem;
  instaluje się dopiero, gdy projekt przesunie przypiętą wersję.
- **Touchpad jako mysz:** kursor, tap = lewy przycisk, przewijanie dwoma palcami, tap dwoma palcami = prawy przycisk.
  Przełączanie: PS + klik touchpada. Fizyczny klik nie przesuwa kursora: ruch z ostatnich ~80 ms przed kliknięciem
  jest cofany, przez ~150 ms po wciśnięciu i puszczeniu kursor stoi, a przeciąganie z wciśniętym klikiem zaczyna się
  dopiero po wyraźnym ruchu palca. Czułość i te czasy: Ustawienia → Mysz (działa od razu).
  Kursor (touchpad i żyroskop) idzie przez wirtualną mysz HID z HIDMaestro, więc działa też na oknie UAC i w oknach,
  które ignorują symulowane wejście (np. aplikacja EA); dopóki HIDMaestro nie działa, kursor idzie przez SendInput.
- **Jedno okno do wszystkiego** (PySide6, ikona w zasobniku):
  - po lewej karty padów: bateria, **prawdziwe opóźnienie pad → gra** (średnia, „zwykle ≤” = 95 na 100 pomiarów i max z 5 s, z paskiem odcinków:
    Bluetooth / nadajnik / sieć / PC), pod nim **przycisk → gra** (to samo tylko dla naciśnięć - ostatnie 100, z resetem),
    aktywny profil, test wibracji, wyłączenie pada, korona mastera; ping, utrata pakietów i Hz w podpowiedzi;
    niepodłączony pad to sama nazwa. Które karty widać, ustawiasz w Ustawienia → Pady: **dynamicznie** - tylko podłączone
    pady, albo **stała liczba** - zawsze pierwsze N slotów (podłączony pad spoza nich też się pojawia). Strzałka w
    nagłówku kolumny zwija ją do wąskiego paska z numerami padów (więcej miejsca na rysunek i edytor); wybór jest
    zapamiętywany;
  - **dziennik zdarzeń** na dole okna (ikona listy w menu bocznym): połączenia i rozłączenia padów, nadajnik online /
    offline, zmiana mastera, tryb konsoli, błędy, aktualizacje, niska bateria; filtr poziomu (wszystko / ostrzeżenia i
    błędy / tylko błędy), limit linii, kopiowanie, czyszczenie (dwa kliknięcia). Ikona nadajnika włącza **zdarzenia z
    nadajnika** (domyślnie wyłączone): połączenie pada z nadajnikiem, wysłany Wake-on-LAN, utrata kontaktu z receiverem,
    błędy - nadajnik trzyma je, póki receiver nie odpowiada, więc np. Wake-on-LAN pojawia się po starcie komputera
    z prawdziwą godziną. Dziennik jest tylko w pamięci (restart go czyści), wysokość panelu da się przeciągnąć;
  - **pigułka nadajnika** w nagłówku („● Nadajnik online”): gdy urządzenie z nadajnikiem ma baterię (telefon, laptop),
    w nawiasie widać procenty, a pigułka jest wypełniona do poziomu naładowania (zielona, bursztynowa do 30 %, czerwona
    przy niskim); podczas ładowania po jej górnej krawędzi płynie fala. Raspberry Pi i inne urządzenia bez baterii
    nie pokazują procentów;
  - na środku rysunek pada na żywo: kliknij przycisk, spust albo gałkę, żeby ją zremapować lub dostroić;
  - po prawej profil (domyślny / per gra), pionowe zakładki po lewej: **Selected**, **Rumble**, **Gyro**, **Accessibility**, **Changes** i przycisk **Save** (Ctrl+S);
  - remapowanie przycisków i gałek, celowanie żyroskopem (prawa gałka / mysz); strefy martwe, krzywe i
    anti-deadzone w zwijanej sekcji „Zaawansowane” (otwiera się sama, gdy coś w niej zmieniono). Gdy sekcja
    **Celowanie żyroskopem** jest rozwinięta, w prawym górnym rogu rysunku pada pojawia się podgląd na żywo (jak przy
    przechyle; gdy otwarte są oba, leżą jeden pod drugim): obrót pada, pierścień anty-strefy martwej i - w trybie
    gałki - prawa gałka, którą dostaje gra, w trybie myszy prędkość kursora;
  - **przechył pada jako gałka** (zakładka **Gyro**: zwinięte kategorie - podstawowe, zakres i filtr, automatyka, sygnał zwrotny; gdy któraś jest rozwinięta, w prawym górnym rogu rysunku pada pojawia się podgląd na żywo, a gałka na rysunku rusza się razem z przechyłem): przechył pada steruje gałką analogową (albo D-padem), osobno dla każdego pada (zapis po MAC w
    `gyrostick.json` obok `remap.json`, działa od razu - nie jest częścią profilu). Przód w dół = gałka w górę, lewo /
    prawo = gałka w lewo / prawo, pełny zakres 360°. Ustawienia: martwa strefa, maksymalne wychylenie, wygładzanie (EMA),
    stosunek pion / poziom, krzywa odpowiedzi (liniowa / sześcienna / agresywna), odwrócenie pitch / roll, przycisk
    sprzęgła (przechył działa tylko, gdy jest trzymany), uśpienie po bezruchu pada, przycisk wciskany na skraju zakresu
    (np. L3 jako sprint), kalibracja środka i podgląd 2D na żywo z wartościami surowymi i po filtrze. Powrót do martwej
    strefy zeruje gałkę od razu (bez opóźnienia filtra), drobne zmiany nie są wysyłane, a gałka jest zwalniana przy zmianie
    okna na pierwszym planie, utracie pada, zmianie profilu i wyłączeniu funkcji. Opcjonalnie pad sygnalizuje osiągnięcie pełnego przechyłu (mocne stuknięcie /
    pomarańczowy błysk) i powrót do martwej strefy (lekkie stuknięcie / niebieski błysk) - wibracją, kolorem lightbara albo oboma;
  - **efekty spustów** (adaptive triggers) L2 / R2 w profilu: **opór** (siła 1-8, od którego miejsca skoku),
    **klik** jak spust broni (punkt 20-70 % skoku i siła) albo **drgania** (od którego miejsca, siła,
    częstotliwość). Gra przez wirtualnego DS4 tego nie wyśle, więc ustawia to nadajnik raportem HID. Profil gry
    może je nadpisać albo zostawić „jak w profilu pada”; w Ustawienia → Master można je zastrzec tylko dla mastera;
  - **wibracja z gry na spustach** (zakładka **Rumble**, namiastka): L2 drga jak duży silnik, R2 jak mały, z ustawianą siłą
    i częstotliwością; na czas wibracji zastępuje efekt spustu, po chwili ciszy efekt wraca. Główne ustawienie jest w Ustawienia →
    Haptyka i głośnik; profil pada lub gry może ją włączyć albo wyłączyć po swojemu. Liczy to nadajnik
    z tych samych pakietów wibracji - bez dodatkowego ruchu w sieci. Klik, drgania i wibracja z gry wymagają
    nadajnika v8 (starszy dostaje sam opór);
  - **efekty spustów z gry**: gra z obsługą DualSense ustawia je na wirtualnym DualSense (HIDMaestro), a receiver
    przekazuje je do pada bez zmian (każdy tryb, jaki wyśle gra). Na spuście z efektem w profilu wygrywa profil;
    gdy gra sama steruje spustami, wibracja z gry na spustach jest wyłączona. Działają w każdym programie (także
    Steam), zostają przy alt-tab i znikają po zamknięciu programu, który je ustawił, albo po odłączeniu pada.
    Funkcja mastera „Efekty spustów” obejmuje też je. Wymagają nadajnika v11; pierwszy efekt gry trafia do dziennika;
  - profile per gra (`gra.exe`), które włączają się same, gdy gra jest aktywnym oknem;
  - zmiany działają na padzie od razu, zapis do `remap.json` jest osobno;
  - akcje nieodwracalne (wyłączenie pada, usunięcie profilu, reset, restart receivera) wymagają drugiego kliknięcia;
  - **pionowe menu boczne z samymi ikonami** obok listy padów, pogrupowane według przeznaczenia: Diagnostyka,
    Bluetooth, skróty pada, dziennik zdarzeń | pełny ekran, ustawienia | (na dole) aktualizuj, restart, zakończ - opis
    w podpowiedzi. Aktualizacja, restart i zakończenie nadal wymagają drugiego kliknięcia (czerwony przycisk, pytanie
    w podpowiedzi). Pigułka nadajnika jest po prawej stronie nagłówka;
  - **Diagnostyka** (pierwsza ikona menu bocznego): monitorowanie łącza na żywo w osobnej zakładce. Górna karta to
    łącze sieciowe z nadajnikiem: opóźnienie (RTT), jitter (RFC 3550, z pingów nadajnika, bez wspólnego zegara),
    utrata pakietów (luki w numeracji) z sumami utraconych / spóźnionych / zdublowanych, pakiety stanu na sekundę.
    Niżej karta każdego podłączonego pada: częstotliwość raportów przez Bluetooth, sygnał (RSSI) i jakość łącza
    odczytane przez kontroler Bluetooth nadajnika, czas połączenia pada i liczba ponownych połączeń. Każda wartość ma
    wykres z ostatniej minuty oraz min / śr / max; zielony / bursztynowy / czerwony oznacza stan. Czas połączenia widać
    też małym tekstem na karcie pada. RSSI i jakość łącza przychodzą w nowym pakiecie `btlink` (nadajnik pyta kontroler
    poleceniami HCI Read RSSI / Read Link Quality, wymaga roota); starszy nadajnik albo kontroler bez tych poleceń
    pokazuje kreskę. RSSI jest w dBm, tak jak podaje kontroler (powyżej -65 zielone, poniżej -80 czerwone); wiele
    kontrolerów nie liczy jakości łącza (odpowiadają 0) i wtedy zamiast 0 % widać kreskę;
    **Restart** jest też w menu zasobnika;
  - **pełny ekran = tryb TV:** większy interfejs (czytelny z kanapy) i sterowanie oknem padem, gdy okno jest
    aktywne: D-pad - poruszanie się, ✕ - wybór, ○ - wstecz / wyjście z pełnego ekranu, L1 / R1 - poprzedni / następny
    pad, PS trzymane - zwykłe skróty;
  - przyciski pada pokazane jako ikony (z pełną nazwą w podpowiedzi);
  - **Skróty pada** (ikona pada w menu bocznym): wysuwany z prawej panel ze wszystkimi skrótami pada, zbudowany z
    bieżących ustawień (przycisk trybu konsoli, akcje mastera, długie PS); korona = tylko pad master. W trybie TV:
    D-pad do ikony, ✕ otwiera, D-pad przewija, ○ zamyka;
  - **Bluetooth nadajnika z okna** (nadajnik za telewizorem nie potrzebuje ekranu): ikona Bluetooth w menu bocznym z kropką
    stanu (zielona - działa, niebieska - skanuje, żółta - wyłączony, czerwona - błąd, szara - brak danych) otwiera
    wysuwany z prawej panel: **skanowanie** (z odliczaniem, samo kończy się po 30 s - skan zabiera radio połączonym
    padom), lista urządzeń (pady na górze, siła sygnału w trakcie skanu, stan) i przyciski **Sparuj** (parowanie,
    zaufanie i połączenie), **Połącz**, **Rozłącz**, **Zapomnij**, a przy wyłączonym adapterze **Włącz Bluetooth**.
    W trybie TV: D-pad do ikony, ✕ otwiera, D-pad chodzi tylko po panelu, ✕ klika, ○ zamyka. Tryb parowania
    DualSense: Create + PS, aż lightbar szybko miga. Wymaga nadajnika v10 (systemd: `busctl`, BlueZ: `bluetoothctl`);
    **Kontroler Bluetooth**: lista wszystkich modułów nadajnika z nazwą urządzenia (np. „Qualcomm WCN3990”,
    „Realtek TP-Link UB5A Adapter”), rodzajem (wbudowany / dongle USB), numerem hciN i stanem; **Użyj** wybiera
    moduł na stałe (zapamiętany po urządzeniu, nie po numerze). **Auto** - dongle USB przed wbudowanym; **Ręcznie** -
    nadajnik nic nie zmienia. Niewybrane są wyłączone (rfkill), wybrany działa bez trybu SNIFF (pad nie usypia
    łącza); wpięcie / wyjęcie dongla bez restartu. Domyślny tryb: `bt_adapter` w `sender.toml`;
  - **tryb dostępności** (zakładka **Dostępność**, per pad, dla gracza, który nie dociąga gałki do końca,
    np. z nakładką na pada): przełącznik i suwaki dla wybranej gałki - **zasięg** (gra dostaje pełne wychylenie np. przy 70 % drogi gałki, skalowane
    promieniowo), wewnętrzna strefa martwa, krzywa odpowiedzi i **tłumienie drżenia** (ruch poniżej progu jest
    ignorowany; próg, nie filtr, więc bez dodatkowego opóźnienia). Działa na gałce fizycznej przed profilem, więc
    idzie za gałką przy zamianie i obowiązuje we wszystkich profilach, także w profilach gier; wartości zostają
    zapisane po wyłączeniu przełącznika (`receiver/padcal.json`). „Dostosuj do ręki” to kreator: dryf w spoczynku,
    potem gracz obraca gałką dookoła, tak daleko, jak jest wygodnie (6 s) - zasięg to najsłabszy kierunek, więc
    każdy kierunek sięga 100 %. Wynik trafia do suwaków (dalej do zmiany, „Przywróć zalecane”); całość da się
    obsłużyć innym padem przez tryb TV. Zielony pierścień na podglądzie gałek w widoku Test pokazuje zasięg. Gdy
    kreator działa, gra dostaje neutralny pad;
  - **widok Test** (trzeci przełącznik pod padem: Wynik / Fizycznie / Test) dla wybranego pada:
    - na rysunku na żywo przyciski, wartości spustów (0-255), gałki, palce i klik touchpada (także w trybie myszy);
    - po prawej wykresy gyro [°/s] i akcelerometru [g] (3 osie, ostatnie 5 s, skala sama się dopasowuje) i
      położenie obu gałek w skali pierwiastkowej (dryf rzędu 1-2 % jest dobrze widoczny);
    - **dryf gałek:** „Zmierz dryf” - puszczone gałki przez 3 s (nadajnik na ten czas wyłącza swoją strefę martwą,
      inaczej przyciąłby odchyłki do ~2 %), wynik: największe wychylenie w spoczynku i propozycja strefy martwej
      (×1,25, w górę do 1 %, min. 3 %); „Zastosuj” zapisuje ją od razu jako **korekcję dryfu pada**
      (`receiver/padcal.json`, per MAC). Działa we wszystkich profilach tego pada, także w profilach gier, jako
      minimum strefy martwej (większa z profilu zostaje) i idzie za gałką fizyczną przy zamianie gałek;
    - **kalibracja żyroskopu:** pad leży nieruchomo 3 s, nadajnik liczy offset i zapisuje go na nadajniku per pad
      (`sender/gyro_cal.json`); skalibrowany pad nie kalibruje się już przy starcie nadajnika (nie trzeba go wtedy
      odkładać), autobias dalej dostraja offset w pamięci. Wymaga nadajnika v9;
    - na czas testu gra dostaje neutralny stan testowanego pada (przełącznik „Blokuj wyjście do gry”, domyślnie
      włączony): przyciski, gałki, ruch i dotyk nie idą do gry, gyro-mysz, skróty PS i tryb
      konsoli nie reagują. Blokada działa tylko przy aktywnym oknie receivera: znika po przejściu do gry (inne okno
      na pierwszym planie), wyjściu z widoku Test, minimalizacji / schowaniu okna i zamknięciu receivera;
    - **touchpad jako mysz (pad master):** w widoku Test dalej rusza kursorem, więc można nim obsługiwać okno. Przycisk
      „Testuj touchpad” go przechwytuje: kursor stoi, tapnięcia i kliknięcia nie są wykonywane, a palce i klik widać na
      rysunku pada. Przechwyt kończy przycisk PS na padzie, 8 s bez dotyku, ten sam przycisk (myszą), wyjście z widoku
      Test albo utrata fokusu okna;
    - **self-test pada:** jeden przycisk uruchamia scenariusz pomiarowy na wybranym padzie i zostawia **raport** (tekst:
      tabele Markdown i jeden blok JSON), który kopiujesz („Kopiuj raport”) i wklejasz do rozmowy - jest pisany dla
      Claude'a, żeby problem z wibracją, opóźnieniem albo dźwiękiem diagnozować na liczbach. Wyjście do gry jest zablokowane
      przez cały przebieg (także przy wyłączonym przełączniku blokady); wyjście z widoku Test, inny pad albo przycisk
      przerywają test, a to, co zdążono zmierzyć, i tak trafia do raportu. Raport zapisuje się też w
      `receiver/reports/selftest-RRRR-MM-DD-GGMMSS.md`. Kroki (każdy z limitem czasu): metadane (wersje, pad, rodzaj
      wirtualnego pada, tryby rumble, firmware pada, adapter Bluetooth); ok. 10 s sieci i Bluetooth w spoczynku (RTT,
      jitter, utrata, RSSI, jakość łącza, tempo raportów); **opóźnienie** w wybranym oknie (5 / 15 / 30 / 60 s -
      naciskaj przyciski i ruszaj gałkami): p50 / p95 / p99 / max sumy i segmentów Bluetooth / telefon / sieć / PC wraz z
      liczbą próbek; **wibracje** - impulsy silnika małego i dużego na kilku poziomach, od wysłania przez PC do końca
      zapisu do pada na nadajniku (offset zegara z pakietów `pong2`), potem zatrzymanie po ostatniej komendzie (watchdog
      nadajnika, 1,5 s) i przypadek „gra przestała wysyłać” (silniki wyłączone po ok. 1 s bez raportów rumble albo po
      0,25 s raportów bez silników); **haptyka i głośnik** - strumień testowy (ton, cisza, sweep) z licznikami obu
      końców: ramki wysłane i odebrane, niedobory, nadmiary, odrzucone, głębokość bufora, czas zapisu; **procesor
      nadajnika** (governor, zegary, obciążenie, tryb czasu rzeczywistego) i liczby zapisów hidraw. Mikrofon nie jest
      obsługiwany - tylko flaga. Raport sam podaje swoje ograniczenia: wibracja jest mierzona do końca zapisu, nie do
      silnika; czasy nadajnika mają błąd zegara do połowy RTT; krok audio mierzy ścieżkę, nie dźwięk. Wymaga nadajnika v19:
      ze starszym kroki, które go potrzebują, są pomijane i nic z testu do niego nie jest wysyłane;
    - w trybie TV testowany pad nie steruje oknem; przytrzymanie ○ przez 1 s wychodzi z testu;
    - przy otwartym widoku Test **żaden pad nie uruchamia skrótów** (PS + przycisk, akcje i przejęcie mastera, tryb
      konsoli, PS + klik touchpada) - testowanie przycisków niczego nie przełączy;
    - **wyjście awaryjne z pada: Options + Create** (naciśnięte razem) na padzie master (bez mastera w ustawieniach -
      na dowolnym) kończy test bez myszy, także przy schowanym oknie i gdy testowany jest sam master: blokada znika od razu, a
      trzymane w tej chwili przyciski gra dostaje jako puszczone, dopóki ich nie puścisz. Bez PS, więc długie PS + △
      (wyłącza pada) go nie uruchomi.
- **Skróty z PS:**

  | Skrót | Działanie |
  |---|---|
  | PS + Share | zrzut ekranu |
  | PS + d-pad góra / dół | czułość myszy |
  | PS + d-pad lewo / prawo | zmiana profilu |
  | długie PS | Xbox Game Bar albo Steam Big Picture |

  PS trzymane już w chwili połączenia pada (włączanie pada przytrzymaniem PS) nie otwiera Game Bar i nie idzie do gry.
  Receiver wyłącza otwieranie Game Bar przyciskiem pada (Windows brał PS za przycisk Xbox), a gdy Game Bar nie jest
  zainstalowany, linki `ms-gamebar` dostają cichy program - nie wyskakuje okno „Wybierz aplikację”.

- **Tryb konsoli:** podwójne kliknięcie wybranego przycisku pada (domyślnie **R2**) przełącza ekran i dźwięk między
  monitorem a telewizorem. R2 liczy się tylko przy głębokim naciśnięciu (z histerezą - drżenie spustu nie daje
  podwójnego kliknięcia) i tylko samo: R2 razem z innym przyciskiem (typowo w grze) nie przełącza. **Po połączeniu pada
  master tryb włącza się sam** (`auto_on_master`); podwójne R2 go wyłącza i zostaje wyłączony do następnego połączenia
  mastera. Restart receivera z okna zachowuje stan trybu. Stary `console.json` z PS / mute zmienia się sam na R2.
  **W grze tryb się nie przełącza:** podwójne R2 działa tylko, gdy na pierwszym planie jest program z listy
  `allowed_apps` (pulpit, Steam / Big Picture, launchery - lista do edycji w Ustawieniach); w grze podwójne R2 jest
  po prostu ignorowane (bez mignięcia - to zwykła rozgrywka), a włączenie po połączeniu mastera czeka, aż gra zejdzie
  z pierwszego planu.

  | | Ekran (`SetDisplayConfig`, awaryjnie `DisplaySwitch.exe`) | Dźwięk | Powiadomienie |
  |---|---|---|---|
  | ON | tylko TV (`/external`), na TV 2560×1440 i skalowanie 200 % (`tv_width`, `tv_height`, `tv_scale`) | `audio_tv` | „Tryb konsoli włączony” |
  | OFF | oba ekrany (`/extend`) | `audio_pc` | „Tryb konsoli wyłączony” |
  | brak pakietów z pada przez `timeout_s` | jak OFF | jak OFF | jak OFF |
  | wyłączenie / uśpienie PC (akcja mastera, Start, Big Picture) | jak OFF, przed wyłączeniem | jak OFF | brak |
  | start receivera (autostart przy logowaniu) | `startup_mode`: `extend` (oba ekrany) albo `internal` | `audio_pc` | brak |

  Przy starcie domyślnie oba ekrany są aktywne, więc nie zostajesz bez obrazu. Zwykłe zamknięcie receivera przy
  włączonym trybie konsoli wraca do extend, tak samo wyłączenie Windows (Windows zapamiętuje układ ekranów - bez tego
  po starcie obraz, także ekran logowania, byłby tylko na TV). Błąd polecenia ekranu, dźwięku albo powiadomienia trafia do logu i nie
  przerywa działania.
- **Minimalizacja gry z pada** (tylko w trybie konsoli): podwójne kliknięcie touchpada (pady bez touchpada - Xbox
  i inne: podwójne Share / View) minimalizuje grę na pierwszym planie i pokazuje zamiast niej wybrany ekran
  (`minimize_target`: domyślnie okno receivera, pulpit albo Steam Big Picture); to samo podwójne kliknięcie ponownie
  wraca do gry. Działa jak Alt+Tab, ale do znanego okna: cel przejmuje pierwszy plan, gra w pełnym ekranie (exclusive)
  minimalizuje się sama po utracie fokusu, każda inna jest minimalizowana wprost. W trybie myszy touchpada podwójne
  kliknięcie zostaje podwójnym kliknięciem myszy. Domyślnie tylko pad master (Ustawienia → Master → "Minimalizacja
  gry"); jeśli gra wysypuje się po utracie fokusu, uruchom ją w oknie bez ramki.
- **Pad master** (np. gdy grają dzieci): wybrane funkcje działają tylko na jednym padzie - tryb konsoli, akcje
  systemowe, długie PS, PS w grze / Steam, zrzut ekranu, zmiana profilu, mysz, czułość. Inny pad dostaje czerwone
  mignięcie lightbara. Master jest przypisany do pada (MAC), nie do slotu. Szybka zmiana: korona na karcie pada albo
  **PS + R3 przytrzymane 3 s** na padzie, gdy master nie jest podłączony (złoty błysk; można wyłączyć; przy
  podłączonym masterze inny pad mruga na czerwono, więc dzieci go nie przejmą). **Touchpad jako mysz idzie za masterem:**
  touchpad mastera steruje kursorem, pozostałe pady mają dotyk DS4 (każdy pad dalej przełącza się PS + klik
  touchpada); gdy mastera nie ma albo nie jest podłączony - wg `mouse_pads`. Akcje systemowe mastera:

  | Domyślnie | Akcja |
  |---|---|
  | PS + Options | pauza gry (Esc) |
  | PS + △ (przytrzymaj ~1 s) | zamknij grę (nie zamyka pulpitu ani Steama) |
  | do ustawienia | uśpij komputer, wyłącz komputer (10 s na `shutdown /a`) |
  | PS + □ | zamień graczy P1 ↔ P2, gdy połączone są dokładnie dwa pady; ponowne naciśnięcie przywraca |

  Przycisk z kombinacji (i samo PS) nie trafia do gry. Do akcji nie można użyć przycisków skrótów PS (Share, D-pad)
  ani R3. Gdy master nie jest podłączony: każdy może (domyślnie) albo nikt.
  Zamiana zmienia tylko to, który pad steruje którym wirtualnym - nic nie jest przepinane, więc gra zachowuje przypisanie
  graczy. Rumble, lightbar i efekty spustów idą za graczem. Kończy się sama, gdy pad się połączy lub rozłączy.
- **Ustawienia** (ikona w zasobniku → Ustawienia, albo przycisk w oknie), zakładki w kolumnie po lewej:
  - **Tryb konsoli:** przycisk pada wybierasz naciśnięciem go na padzie, czasy to pola liczbowe, urządzenia audio to
    listy aktywnych wyjść Windows, „Przetestuj” włącza tryb na 10 s z wartościami z okna. Zmiana trybu konsoli zapisuje
    `console.json` i restartuje receiver (niezapisane zmiany profilu remapowania przepadają);
  - **Mysz:** czułość i stabilizacja kliknięcia touchpada;
  - **Master:** pad master, co wolno tylko jemu, przyciski akcji. Mysz i master działają od razu, bez restartu
    (`settings.json`);
  - **Lightbar:** kolor per pad / domyślny, tryb, miganie, próg niskiej baterii (od razu). Lista padów jest na samej górze zakładki z checkboxem **Ustawienia domyślne**: włączony = edytujesz to, co dostają pady bez własnego ustawienia, wyłączony = edytujesz wybrany pad (pierwsza zmiana robi kopię domyślnych; przycisk obok listy kasuje własne ustawienie pada);
  - **Haptyka i głośnik:** haptyka gry i głośnik pada per pad (ten sam pasek wyboru pada na górze) - włączenie, siła / głośność, korektor głośnika, test (siła, głośność i korektor od razu, włączenie po ponownym połączeniu pada);
  - **Wake-on-LAN:** włączenie, przycisk do pary z PS, czas przytrzymania, MAC i broadcast (puste = automatycznie);
  - **Pady:** które karty padów pokazuje okno - dynamicznie (tylko podłączone) albo stała liczba slotów (1-4, działa
    od razu; same sloty ustawia `pads` w `receiver.toml`, domyślnie 4) - oraz HIDMaestro (pobieranie,
    własna DLL, .NET 10, co działa teraz i dlaczego nie), rodzaj pada w grze i stała kolejność graczy;
  - **Okno:** ekran, na którym pojawia się okno (zawsze na środku; gdy ekranu nie ma - na dostępnym), okno na cały ekran, okno o wybranej
    rozdzielczości albo pełny ekran (też F11 i przycisk w menu bocznym), język: polski / English (zmiana po restarcie). Po przełączeniu ekranów
    (tryb konsoli, rozdzielczość / skalowanie TV) okno wraca na środek i mieści się na ekranie (zmniejszone na TV,
    na monitorze wraca do swojego rozmiaru). Połączenie pada wyciąga okno na wierzch - ale nie w trakcie gry (ta sama
    lista programów co w Trybie konsoli);
  - **Kopie:** kopie `settings.json`, `console.json` i `remap.json` zrobione przy aktualizacji (5 ostatnich, w
    `receiver/backups/`) albo ręcznie. „Przywróć” (dwa kliknięcia) najpierw zapisuje kopię bieżących plików - więc
    też da się to cofnąć - a potem uruchamia receiver od nowa;
  - **Bezpieczeństwo:** co poprawić (brak klucza HMAC, DSU dostępne z sieci, folder receivera albo Pythona
    zapisywalny bez uprawnień administratora), **Kopiuj nowy klucz** (losowy klucz do schowka) i **Zabezpiecz
    folder** ([BEZPIECZENSTWO.pl.md](BEZPIECZENSTWO.pl.md)).
- **Lightbar** (Ustawienia → Lightbar), osobno dla każdego pada (MAC) albo domyślnie dla wszystkich:
  - **gra ma pierwszeństwo tylko w grze** - poza grą (pulpit, Steam / Big Picture, launchery - ta sama lista programów
    co w Trybie konsoli) zawsze świeci własny kolor, nawet gdy Steam ustawi swój; w grze kolor gry zastępuje własny.
    Opcja **„Gra może zmienić kolor”** wyłączona = zawsze kolor z ustawień. Pierwszy kolor z PC trafia do dziennika;
  - tryb **stały kolor** (wybór koloru; pusty = `idle_lightbar`) albo **kolor wg baterii** (czerwony przy progu → żółty →
    zielony od 80 %);
  - **miganie na czerwono przy niskiej baterii** - także w grze (nad kolorem gry), nie przy ładowaniu; przy czerwonym
    kolorze bazowym miga czerwony / zgaszony;
  - potwierdzenia skrótów (złoty błysk mastera, profil, mysz) zawsze na wierzchu;
  - **próg niskiej baterii** jest wspólny z ostrzeżeniem na karcie pada i powiadomieniem (`low_batt` z toml to tylko
    wartość startowa).
- **Intensywność** (Ustawienia → Haptyka i głośnik, per pad albo domyślnie): moc silników samego pada, jak w ustawieniach PS5 -
  **intensywność wibracji** (rumble i haptyka gry) i **intensywność efektów spustów** (efekty z profilu i z gry), od 100 % do
  12,5 % w 8 krokach albo wyłączone. Te wartości oraz siła haptyki, głośność głośnika i wibracja z gry na spustach to ustawienia
  główne: zakładka **Rumble** profilu pada lub gry może dać każdej z nich „własną wartość”, która działa, gdy ten profil jest
  w użyciu (profil gry najpierw dziedziczy z profilu pada). Po wyjściu z gry wracają wartości główne.
- **Haptyka gry (HD haptics)** (Ustawienia → Haptyka), opcja do włączenia, osobno dla każdego pada (MAC) albo domyślnie;
  wymaga wirtualnego DualSense i nadajnika v13+:
  - gra sterująca cewkami DualSense oddaje przebieg jako dźwięk na kanałach 3-4 urządzenia audio USB. Po włączeniu wirtualny
    pad powstaje z profilu `dualsense-composite` HIDMaestro (ma takie urządzenie); receiver filtruje przebieg do 3 kHz / 8 bit
    i wysyła go do nadajnika, który gra go na padzie przez Bluetooth. Paczki idą w tempie zegara audio; w ciszy nic nie
    jest wysyłane (strumień kończy znacznik końca po ok. 150 ms);
  - **Siła** 0-200 % (od razu), **Test haptyki** wysyła krótki ton 160 Hz do wybranego pada;
  - pierwsze użycie instaluje sterownik jądra (usbip-win2, dołączony do HIDMaestro), a Windows dodaje urządzenie dźwiękowe
    „Wireless Controller”. Domyślne wyjście dźwięku zostaje: gdy Windows przełączy się na nie, wraca poprzednie (tryb
    konsoli go nie pokazuje). Włączenie i wyłączenie działa po ponownym połączeniu pada; gdy pada composite nie da się
    utworzyć, pad działa jak dotąd, a dziennik zdarzeń podaje powód (bez nowej próby przez 10 minut albo do zmiany ustawienia);
  - nadajnik musi ogłaszać haptykę (v13+, zaktualizuj go z okna); „Haptyka” jest też funkcją tylko dla mastera.
- **Głośnik pada** (Ustawienia → Haptyka i głośnik), opcja do włączenia, osobno dla każdego pada (MAC) albo
  domyślnie; wymaga wirtualnego DualSense, nadajnika v14+ i libopus na nadajniku (`libopus0` / `opus`):
  - dźwięk gry z wyjścia „Wireless Controller” (kanały 1-2) jest miksowany do mono i przepróbkowywany 48 → 45 kHz (pad gra
    każdą ramkę przez okres raportu 10,667 ms, więc dźwięk zachowuje wysokość i tempo); nadajnik koduje go Opusem
    i gra na głośniku pada przez Bluetooth, na wspólnym zegarze z haptyką. W ciszy nic nie jest wysyłane
    (strumień kończy znacznik końca po ok. 150 ms, potem głośność pada spada do 0);
  - **Głośność** 0-200 % (od razu), **Test głośnika** gra krótki jingiel (melodia z kilku nut, ok. 1,3 s) na wybranym padzie, a gdy się nie da, podaje
    powód (stary nadajnik, pad nie jest masterem, ustawienie wyłączone);
  - **Korektor (equalizer)** z pięcioma pasmami (półki 100 Hz i 8 kHz, piki 300 Hz, 1 kHz i 3 kHz), po -12 .. +12 dB, oraz presety Płaski /
    Głos / Bas (ruch suwaka przełącza listę na Własny). Kształtuje dźwięk mono przed miękkim obcinaniem, działa od razu i zapisuje się
    w `settings.json` jak głośność: jedno ustawienie domyślne dla wszystkich padów albo własne dla pada (MAC). Płaski nic nie kosztuje;
    pięć aktywnych pasm to kilka procent jednego rdzenia PC. **Test głośnika** gra jingiel z korektorem pokazanym w oknie;
  - używa tego samego pada composite i urządzenia audio co haptyka, więc obowiązują te same uwagi (sterownik, domyślne
    wyjście, działa po ponownym połączeniu pada). Bez libopus nadajnik nie ogłasza głośnika, a haptyka działa jak dotąd;
  - „Głośnik” jest funkcją tylko dla mastera. Gniazdo słuchawkowe i mikrofon nie są obsługiwane.
- **Przycisk mute i diody** (bez ustawień, zawsze włączone; nadajnik v15+):
  - **przycisk mute** pada trafia na PC jako przycisk mute wirtualnego DualSense (wirtualny DS4 ani pad Xbox 360 nie mają takiego
    przycisku). Sterownik jądra nie zgłasza tego przycisku jako zdarzenia wejścia, tylko przełącza własny stan „wyciszony” i pokazuje
    go na diodzie pada (`*:micmute` w sysfs). Nadajnik obserwuje tę diodę i każdą jej zmianę zamienia na krótkie naciśnięcie (ok.
    80 ms). Nie da się go przemapować i nie bierze udziału w skrótach. Bez diody z jądra (starsze jądro) nadajnik zapisuje w logu
    „mute button not available” i nic więcej się nie zmienia;
  - **dioda mute** i **diody gracza** (pięć diod pod lightbarem) wykonują to, co gra lub program ustawi na wirtualnym DualSense
    (np. czat głosowy zapalający diodę mute); idą do pada tym samym raportem HID co wibracje i są ponawiane co 5 s. Dopóki żaden
    program ich nie ustawi, zostaje sterownik jądra: dioda mute nadal podąża za własnym przełączeniem pada, diody gracza pokazują
    numer ze sterownika. Jądro przełącza też własny stan mute przy każdym naciśnięciu, więc program, który chce pokazać na diodzie
    coś innego, ustawia ją po tym, jak naciśnięcie do niego dotrze;
  - **mikrofon** pada nie jest obsługiwany (jego dźwięk nie jest wysyłany na PC).
- **Wake-on-LAN z pada** (Ustawienia → Wake-on-LAN): gdy komputer nie odpowiada (wyłączony / uśpiony), **PS + Options
  przytrzymane ~1 s** (przycisk i czas do wyboru) - nadajnik wysyła magic packet. Przy działającym komputerze ta sama
  kombinacja idzie do receivera jak zwykle (np. pauza mastera), więc nic nie koliduje; samo długie PS się nie nadaje
  (tak włącza się pada). Pad potwierdza białym błyskiem i wibracją, błąd (np. nieznany MAC) - czerwonym.
  - MAC komputera: wpisany w oknie albo **automatycznie** - nadajnik odczytuje go z tablicy ARP nadajnika, póki komputer
    działa, i zapamiętuje; adres broadcast: wpisany albo broadcast sieci do PC + `255.255.255.255`; pakiet idzie też
    prosto na IP komputera. Okno pokazuje, czego nadajnik użyje.
  - Ustawienia trafiają do nadajnika (co 5 s i przy zmianie) i są zapisywane na nadajniku w `sender/wol.json` - przy
    wyłączonym komputerze nie ma ich skąd wziąć.
  - Komputer musi mieć włączony Wake-on-LAN w BIOS / UEFI i we właściwościach karty sieciowej (Zarządzanie energią:
    „Zezwalaj temu urządzeniu na wznawianie”, „Tylko magic packet”); najlepiej po kablu - przez Wi-Fi zwykle nie działa.
- **Wyłączanie pada** z PC albo samo po bezczynności (domyślnie 15 min).
- **Opóźnienie pad → gra** (średnia, „zwykle ≤” = 95. percentyl, max; pasek = średnie odcinków) mierzone dla każdej zmiany stanu pada
  (przycisk, gałka, ruch), od chwili, gdy jądro nadajnika dostało raport z pada, do oddania raportu wirtualnemu DS4. Nadajnik zna zegar PC z odpowiedzi na ping
  (jak NTP, pomiar o najmniejszym RTT), więc sieć jest mierzona w jedną stronę, nie jako połowa pingu. Odcinki:
  **Bluetooth** - opóźnienie radia ponad najlepszy przypadek z 2 s (znaczniki czasu pada; stała część ~1-2 ms jest
  niemierzalna), **nadajnik** - jądro → wysłanie, **sieć**, **PC** - odbiór → wirtualny pad. Dopóki zegar nadajnika nie jest
  zsynchronizowany, karta pokazuje sam ping.
  **Przycisk → gra** to ten sam pomiar tylko dla zmian przycisków, D-pada i spustów (przejście przez próg wciśnięcia,
  bez gałek i żyroskopu): ostatnie 100 naciśnięć / puszczeń bez limitu czasu (naciśnięcia są rzadkie - 5 s dałoby
  kilka próbek), kasowane przy zmianie pada w slocie albo ikoną ↻ na karcie.
- **Wibracja:** jednocześnie przez sterownik (evdev FF) i bezpośrednio raportem HID przez `/dev/hidrawN`
  (nadajnik jako root), z flagami zależnymi od firmware pada, kolor lightbara w tym samym raporcie; ustawienie `rumble` w `sender.toml`. Karta pada
  pokazuje „wibracja: sterownik + HID” albo powód jej braku (brak uprawnień / brak w jądrze / nie znaleziono pada /
  stary nadajnik). Przycisk wibracji na karcie pada sprawdza, czy wibracja dochodzi do pada.
- **Stała kolejność graczy:** nadajnik pamięta, który pad (MAC) był w którym slocie (`slots.json`), a receiver podłącza
  wirtualne pady w kolejności slotów. Gdy pad 2 połączy się pierwszy, czeka na pad 1 (domyślnie 1 s, Ustawienia → Pady): pady włączone razem powstają
  po kolei bez dodatkowego urządzenia, więc Steam Input nie widzi niczego nietypowego. Dopiero gdy pad 1 jest spóźniony,
  slot 1 dostaje **pad zastępczy** (neutralny wirtualny pad), który pad 1 potem przejmuje bez ponownego podłączania, a
  znika on razem z ostatnim padem z wyższego slotu. Tryb „czekaj” (Ustawienia → Pady → Sposób) czeka do 6 s i nigdy nie
  tworzy zastępczego, ale pad 2 może wtedy zostać graczem 1. Wyłączenie:
  Ustawienia → Pady → „Stała kolejność graczy”. HIDMaestro tworzy też pady ze stałą tożsamością slotu (te same
  ścieżki urządzeń po każdym podłączeniu).
- **Ustawienia nadajnika z okna:** Ustawienia → Nadajnik zmienia ustawienia z `sender.toml` (limit padów, martwe strefy,
  częstotliwość pakietów, panel dotykowy, wibracje, bufory haptyki i głośnika, Opus, opóźnienia systemu) z opisem każdego.
  Nadajnik stosuje zmianę od razu, bez restartu, zapisuje ją w `remote_cfg.json` (`sender.toml` nigdy nie jest zapisywany)
  i mówi, czy działa od razu, od następnego strumienia dźwięku, czy po ponownym połączeniu pada. Wybór jest też w
  `settings.json` odbiornika (`sender`) i wysyłany ponownie, gdy nadajnik wraca online. Wymaga klucza HMAC i protokołu v3;
  adresu, portu, klucza, ścieżek plików i adaptera Bluetooth nie da się tu zmienić. „Z pliku konfiguracji” cofa zmianę.
- **Niskie opóźnienia:**
  - przyciski wysyłane natychmiast, z powtórkami na wypadek zgubionego pakietu,
  - gałki, ruch i dotyk bez opóźnienia do 1000 Hz (szybsze serie raportów zlewane, ostatni stan zawsze dochodzi),
  - na PC raport wirtualnego pada idzie od razu z wątku, który odebrał pakiet (bez przekazywania do innego wątku),
  - priorytety wątków i procesów, timer 1 ms na Windows,
  - nadajnik (jako root): procesor bez głębokiego uśpienia (PM QoS), proces na najszybszych rdzeniach i z planistą
    czasu rzeczywistego - wybudzenie procesora z uśpienia (na telefonach ze Snapdragonem 845 do ~6.5 ms) nie
    opóźnia pada ani pingu.

## Zrzuty ekranu

| | |
|---|---|
| ![Główne okno](img/main.png) | ![Efekt spustu R2](img/remap_trigger.png) |
| Karty padów (bateria, opóźnienie pad → gra), klik w część pada = remap | R2: efekt adaptacyjnego spustu (klik) |
| ![Widok Test](img/test_view.png) | ![Bluetooth nadajnika](img/bt_drawer.png) |
| Widok Test: wejścia na żywo, żyroskop, dryf gałek z propozycją strefy martwej | Bluetooth nadajnika: skan, parowanie, łączenie z PC |
| ![Diagnostyka](img/diagnostics.png) | ![Ustawienia: tryb konsoli](img/settings_console.png) |
| Diagnostyka: łącze sieciowe i Bluetooth każdego pada | Ustawienia → Tryb konsoli |
| ![Ustawienia: pad master](img/settings_master.png) | ![Self-test pada](img/selftest.png) |
| Ustawienia → Master | Widok Test: self-test pada (jeden przycisk, raport do skopiowania) |
| ![Ustawienia: pady](img/settings_pads.png) | |
| Ustawienia → Pady: HIDMaestro, podłączone teraz wirtualne pady, rodzaj pada w grze | |

Zrzuty są w wersji angielskiej, z danymi-atrapą: `python3 tools/screenshots.py` (patrz [ROZWOJ.pl.md](ROZWOJ.pl.md)).
