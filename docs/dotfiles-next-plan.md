# Plan implementacji `dotfiles-next`

Status: implementacja lokalna ukończona 2026-11-20 w worktree `~/.dotfiles-next`.
Nie wdrożono jej do aktywnego HOME; kwalifikacja na rzeczywistym Windows i WSL
pozostaje osobnym etapem przed użyciem produkcyjnym.
Wyniki i ograniczenia: [weryfikacja implementacji](dotfiles-next-verification.md).

Po audycie wdrożono cztery naprawy: ścisły manifest zgodny z wyborem Stow,
walidację wszystkich grup przed publikacją, ochronę przed niewybranymi fragmentami
ładowanymi przez aplikacje oraz składnię Yazi 26.9+ na Macu. Nie dodano migracji,
automatycznego sprzątania ani pełnego rollbacku; opis i testy napraw zawiera raport
weryfikacji.

Uwaga wykonawcza: cienkie skrypty komend współdzielą mały backend `deploy.py`,
zamiast dublować obsługę profili i Stow w Bashu oraz PowerShellu. Wykorzystuje on
Python 3.11+, wymagany już przez renderer; uninstall nie importuje zależności TOML.
Pozostałe ustalenia i granice poniżej pozostają punktem odniesienia.

Ten dokument jest punktem odniesienia dla reorganizacji repozytorium
`fmmaciej/dotfiles`. Zmiany ustaleń aktualizujemy tutaj przed ich wykonaniem.

## 1. Cel i zasady

Tworzymy jedną wspólną gałąź konfiguracji używaną przez wszystkie platformy:

- `<aplikacja>` — wspólna konfiguracja aplikacji;
- `<aplikacja>-<platforma>` — wyłącznie rzeczywiste różnice lub rozszerzenia;
- profil — wybór pakietów dla konkretnej platformy.

Zmianę wspólną wprowadzamy raz. Nadpisanie platformowe zachowuje własną wartość
tam, gdzie świadomie odbiega od bazy. Nie tworzymy pustych wariantów ani kopii
całej konfiguracji w pakietach nadpisań.

Po pobraniu zmian użytkownik wdraża profil i przeładowuje właściwe aplikacje.
Sam Git nie zapewnia dziedziczenia ani automatycznego rozsyłania zmian między
dotychczasowymi branchami.

## 2. Branch i miejsce pracy

| Element | Ustalenie |
| --- | --- |
| Branch roboczy | `dotfiles-next` |
| Branch bazowy | `windows-next` |
| Worktree | `~/.dotfiles-next` |
| Źródła konfiguracji | aktualne `mac`, `wsl`, `windows-next` |

Przed pracą sprawdzamy stany worktree i zapisujemy commity źródłowe. Istniejących
zmian użytkownika nie resetujemy ani nie chowamy automatycznie.

Bazą jest `windows-next`, ponieważ zawiera istniejący bootstrap Windows.
Konfiguracje Maca i WSL przenosimy selektywnie po porównaniu, bez ślepego merge'a
całych branchy. Ten plan należy uwzględnić również w nowym worktree.

Podczas implementacji nie przepinamy aktualnych instalacji i nie zmieniamy
pozostałych worktree. Nie usuwamy starych branchy.

## 3. Docelowa organizacja

```text
dotfiles/
├── README.md
├── LICENSE
├── .gitignore
├── .gitattributes
├── bootstrap.ps1                 # publiczny punkt startu Windows
├── profiles/
│   ├── mac
│   ├── wsl
│   └── windows
├── packages/
│   ├── common/                   # wspólny EditorConfig
│   ├── vim/
│   ├── vim-windows/
│   ├── wezterm/
│   ├── wezterm-mac/
│   ├── wezterm-windows/
│   ├── tmux/
│   ├── tmux-mac/
│   ├── tmux-wsl/
│   ├── psmux/
│   ├── zsh/
│   ├── zsh-mac/
│   ├── bash/
│   ├── flyline/
│   ├── powershell/
│   ├── nushell/                  # obecna integracja Atuin
│   ├── starship/
│   ├── opencode/
│   ├── yazi/
│   ├── yazi-mac/
│   ├── yazi-wsl/
│   ├── yazi-windows/
│   ├── atuin/
│   ├── atuin-wsl/
│   ├── urlview/
│   └── rtorrent/
├── scripts/
│   ├── dotfiles.sh               # frontend Unix
│   ├── dotfiles.ps1              # frontend PowerShell
│   ├── dotfiles/
│   │   ├── commands/
│   │   │   ├── install.sh
│   │   │   ├── uninstall.sh
│   │   │   ├── check-tools.sh
│   │   │   └── install-flyline.sh
│   │   ├── lib/
│   │   │   ├── profiles.sh
│   │   │   └── stow.sh
│   │   ├── windows/
│   │   │   ├── bootstrap.ps1
│   │   │   ├── tools.ps1
│   │   │   └── deploy.ps1
│   │   ├── render-config.py
│   │   └── requirements-render.txt
│   └── …                         # niezależne narzędzia
├── tests/
│   ├── profiles/
│   ├── render/
│   ├── deployment/
│   ├── layout/
│   ├── bash/
│   ├── zsh/
│   ├── powershell/
│   └── opencode/
├── docs/
│   ├── dotfiles-next-plan.md
│   ├── installation.md
│   ├── packages.md
│   └── …                         # dokumentacja aplikacji
└── .generated/                   # lokalne wyniki, ignorowane przez Git
    ├── mac/
    ├── wsl/
    └── windows/
```

Pakiety platformowe powstają tylko tam, gdzie są potrzebne. OpenCode i Starship
pozostają wspólne, dopóki nie pojawi się rzeczywista różnica.

## 4. Profile

Profile są prostymi plikami tekstowymi: jedna nazwa pakietu na wiersz.

| Profil | Pakiety |
| --- | --- |
| `mac` | `common`, `zsh`, `zsh-mac`, `vim`, `wezterm`, `wezterm-mac`, `tmux`, `tmux-mac`, `yazi`, `yazi-mac`, `opencode`, `urlview`, `rtorrent` |
| `wsl` | `common`, `bash`, `flyline`, `vim`, `tmux`, `tmux-wsl`, `starship`, `atuin`, `atuin-wsl`, `yazi`, `yazi-wsl`, `opencode` |
| `windows` | `common`, `powershell`, `nushell`, `vim`, `vim-windows`, `wezterm`, `wezterm-windows`, `psmux`, `starship`, `atuin`, `yazi`, `yazi-windows`, `opencode` |

- Flyline jest standardowym składnikiem WSL.
- PowerShell pozostaje domyślną powłoką Windows; Nushell uruchamia się na żądanie.
- Natywny Windows używa psmux. WSL używa GNU tmuxa i osobnego linuksowego HOME.
- Zakładamy jeden profil konfiguracji w danym HOME.

Walidator sprawdza istnienie pakietów, powtórzenia, obecność baz dla nadpisań,
wybór najwyżej jednego wariantu platformowego aplikacji i konflikty plików.
GNU tmux i psmux nie mogą być wybrane jednocześnie.

## 5. Łączenie konfiguracji

### 5.1. Natywne mechanizmy aplikacji

| Aplikacja | Mechanizm |
| --- | --- |
| Vim | wspólny loader i fragmenty platformowe |
| WezTerm | wspólny Lua i moduł `platform.lua` |
| tmux | wspólna baza i końcowe `source-file -q`, o ile wersja je obsługuje |
| Powłoki | moduły i odpowiednie etapy inicjalizacji |

Baza i nadpisanie dostarczają różne pliki docelowe. Przykład tmuxa:

```text
packages/tmux/.tmux.conf
packages/tmux/.tmux/modules/…
packages/tmux-mac/.tmux/platform.conf
```

Baza działa bez nadpisania. Ustawienia potrzebne przed inicjalizacją, np. katalogi
Vima, mają jawny wcześniejszy etap; zwykłe nadpisania są ładowane po bazie.

Zachowujemy istniejące mapowania, pluginy, powłoki, otwieranie plików i schowek.
Prefix i zoom są przykładami ustawień do sprawdzenia, a nie zakresem całego
mechanizmu. Psmux pozostaje osobnym natywnym pakietem Windows.

### 5.2. Składanie TOML/JSON

Tam, gdzie aplikacja nie ma odpowiedniego mechanizmu nadpisywania:

```text
pakiet bazowy + nadpisanie
            ↓
   .generated/<profil>/
            ↓
         link Stow
```

Dotyczy to przede wszystkim Yazi i Atuin. Ich pakiety wejściowe nie są bezpośrednio
linkowane do HOME — Stow instaluje przygotowany wynik. Edytujemy źródła w
`packages/`, a nie `.generated/`.

Renderer:

- scala wskazane pola i zachowuje pozostałe wartości bazy;
- ma jawne zasady zastępowania list, bez automatycznego ich doklejania;
- generuje deterministyczny wynik;
- waliduje wynik przed zastosowaniem;
- przygotowuje pliki robocze poza aktywnym wynikiem;
- publikuje wynik dopiero przy `--apply`.

Przewidziane zależności to Python 3.11+ i przypięta biblioteka zapisująca TOML,
opisana w `scripts/dotfiles/requirements-render.txt`. Przygotowujemy je jawnie
podczas setupu w odizolowanym środowisku narzędziowym, nie w globalnym Pythonie.
Są potrzebne podczas wdrażania, nie uruchamiania powłoki.

## 6. Interfejs i odpowiedzialności skryptów

### 6.1. Frontendy

`scripts/dotfiles.sh` i `scripts/dotfiles.ps1` są cienkimi punktami wejścia:

- rozpoznają komendę i udostępniają pomoc;
- przekazują argumenty do osobnej implementacji;
- zachowują wyjście i kod zakończenia;
- nie zawierają drugiej kopii logiki operacji.

Skrypty z `scripts/dotfiles/commands/` można również uruchamiać bezpośrednio.
Wspólne helpery powstają tam, gdzie rzeczywiście współdzielimy kod. Natywne
operacje Windows mają własne adaptery w tym samym namespace.

Istniejące `dot` pozostaje helperem Git.

### 6.2. Komendy

```bash
./scripts/dotfiles.sh install --profile mac --dry-run
./scripts/dotfiles.sh install --profile mac --apply

./scripts/dotfiles.sh uninstall --profile mac --dry-run
./scripts/dotfiles.sh uninstall --profile mac --apply

./scripts/dotfiles.sh check-tools --profile mac

./scripts/dotfiles.sh install-flyline --profile wsl --dry-run
./scripts/dotfiles.sh install-flyline --profile wsl --apply

./scripts/dotfiles.sh --help
./scripts/dotfiles.sh install --help
```

Adapter PowerShell zapewnia te same operacje i znaczenie opcji, używając natywnej
składni PowerShell, np. `install -Profile windows -DryRun`.

### 6.3. Zasady

- Operacje modyfikujące domyślnie pokazują podgląd; wykonanie wymaga `--apply`.
- `--dry-run` i `--apply` wzajemnie się wykluczają.
- `check-tools` sprawdza dostępność poleceń i nie otrzymuje tych flag.
- `install` przygotowuje i linkuje konfigurację; nie instaluje programów.
- `install-flyline` jawnie pobiera i instaluje przypiętą bibliotekę.
- `render-config.py` jest helperem wewnętrznym, nie obowiązkową osobną komendą.
- `requirements-render.txt` jest listą zależności, nie wykonywalnym skryptem.
- `--dry-run`, `check-tools` i `uninstall` nie instalują automatycznie zależności.

Mac i WSL zachowują jawne listy narzędzi. Windows zachowuje bootstrap Scoop/MSYS2,
instalowanie pluginów i CompletionPredictor. Publiczny `bootstrap.ps1` pobiera
lub uruchamia właściwe zaplecze Windows.

## 7. Instalacja i konflikty

Kolejność instalacji konfiguracji:

1. Walidacja profilu i pakietów.
2. Przygotowanie konfiguracji w katalogu roboczym.
3. Sprawdzenie wszystkich ścieżek i konfliktów.
4. Pokazanie planowanych operacji.
5. Przy `--apply`: publikacja wyników i zastosowanie linków.

Nie dodajemy mechanizmów migracyjnych. Przy konflikcie narzędzie podaje dokładną
ścieżkę, zastany plik lub cel symlinka, oczekiwany cel i informację o konieczności
rozwiązania konfliktu oraz ponowienia instalacji.

Nie usuwa przeszkadzających plików, nie adoptuje ich i nie przepina automatycznie
starego układu. Dotyczy to także pozostałości poprzedniego nadpisania platformowego.
Użytkownik porządkuje je ręcznie.

Podgląd nie zmienia aktywnych konfiguracji generowanych ani linków w HOME.
Konflikt zatrzymuje etap wdrażania linków; nie wycofujemy narzędzi wcześniej
zainstalowanych przez osobny bootstrap.

## 8. Odinstalowanie konfiguracji

Uninstall opieramy na `stow --delete`. Usuwa tylko linki należące do wskazanego
profilu, pozostawiając z czytelną informacją zwykłe pliki i obce symlinki.

Zachowuje programy, pluginy, historie, loginy, dane aplikacji i wygenerowane pliki.
Nie odtwarza poprzednich ustawień i nie uruchamia instalatorów ani aktualizacji
narzędzi. Nie renderuje ponownie konfiguracji tylko po to, żeby ją odpiąć.

Aktywne konfiguracje generowane także instalujemy jako linki. Dotyczy to również
autoloadu Atuin dla Nushella: uninstall odpina aktywny link, a wygenerowany plik
pozostawia w lokalnym katalogu wyników.

Zmiana profilu jest świadomą operacją:

```text
uninstall starego profilu → install nowego profilu
```

Zakładamy jeden profil w danym HOME. Nie budujemy rejestru współwłasności ani
automatycznego wykrywania historycznych instalacji.

## 9. Nushell i Atuin — obecny model

Nushell jest dodatkową powłoką uruchamianą poleceniem `nu`. PowerShell pozostaje
domyślną powłoką Windows. Nie ma automatycznego przechodzenia do Nushella.

Atuin jest osobnym programem z niezależnymi integracjami dla obu powłok:

```text
PowerShell ── integracja PowerShell ──┐
                                   ├── Atuin ── historia użytkownika
Nushell ──── integracja Nushell ──────┘
```

Obecnie:

1. Moduł PowerShell uruchamia `atuin init powershell` i ładuje kod integracji.
2. Bootstrap osobno uruchamia `atuin init nu` i zapisuje wygenerowany plik
   `dotfiles-atuin.nu` w katalogu `vendor/autoload` wskazanym przez Nushell.
3. Przy uruchomieniu Nu jego własny mechanizm autoload wczytuje ten plik.
4. Obie powłoki używają tej samej instalacji Atuin i konfiguracji tego użytkownika,
   o ile nie ustawiono świadomie różnych ścieżek. Dotfiles wskazują
   `ATUIN_CONFIG_DIR`, zachowując istniejące ustawienie użytkownika.

Nushell nie potrzebuje PowerShella do działania integracji Atuin. Uruchomienie
`nu` z PowerShella jest tylko sposobem rozpoczęcia nowego procesu; funkcje
PowerShella nie stają się funkcjami Nu.

To nie jest łańcuch warstw powłoki: każda powłoka ma własny adapter do tego samego
narzędzia historii. Bieżący zakres zachowuje tę funkcję. Ewentualne usunięcie lub
ograniczenie Nushella albo jego integracji wymaga osobnej decyzji; samo zapisanie
planu nie zmienia obecnego działania.

## 10. Kolejność implementacji

### Etap 1 — punkt odniesienia

- Sprawdzić worktree i zapisać commity źródłowe.
- Porównać konfiguracje, ścieżki, klawisze i instalatory.
- Utworzyć `dotfiles-next` w nowym worktree.

### Etap 2 — infrastruktura

- Profile i walidacja.
- Frontendy oraz osobne skrypty komend.
- Podstawowe instalowanie i odpinanie linków.
- Testy konfliktów i powtarzalności.

### Etap 3 — proste wspólne pakiety

- OpenCode, Starship, EditorConfig i pakiety jednej platformy.
- Cały wspólny pakiet OpenCode, wraz z `vendor/`, testami oraz zachowanymi
  identyfikatorami pluginu i kluczami przechowywania stanu.
- Uzgodnienie różnicy deklaracji zależności OpenCode na podstawie zgodności.

### Etap 4 — natywne nadpisania

- Vim, WezTerm, GNU tmux i osobny psmux.
- Zachowanie mapowań, pluginów, uruchamianych programów i schowka.
- Zachowanie obecnych ścieżek aplikacji, o ile jest to możliwe.

### Etap 5 — powłoki

- Zsh, Bash/Flyline, PowerShell i obecna integracja Nushella.
- Zachowanie kolejności inicjalizacji, historii i helperów.
- Poprawna identyfikacja repozytorium przez `dot` po dodaniu `packages/`
  i przy instalacji z worktree.

### Etap 6 — konfiguracje składane

- Renderer i jego jawne zależności.
- Rozdzielenie Yazi i Atuin na bazę i różnice.
- Zachowanie programów otwierających pliki, ustawień historii i synchronizacji.

### Etap 7 — bootstrap i dokumentacja

- Podpięcie Windows do wspólnego wdrażania.
- Zachowanie rozpoznawania rzeczywistych lokalizacji `$PROFILE`, również
  przekierowanych katalogów Documents.
- Odwołania do nowego brancha `dotfiles-next`.
- README ze startem dla trzech profili oraz dokumentacja pakietów i nadpisań.
- Przed publikacją brancha testowanie bootstrapu z lokalnego checkoutu.

## 11. Weryfikacja

### Struktura i składanie

- Poprawność profili i obecność baz dla nadpisań.
- Brak konfliktujących pakietów i przypadkowo instalowanych plików pomocniczych.
- Poprawność TOML/JSON i deterministyczność.
- Dziedziczenie zmian bazy i zachowanie nadpisań.

### Instalacja i uninstall

W odizolowanych, tymczasowych katalogach domowych:

- świeża i ponowna instalacja z identycznym zestawem linków;
- instalacja po odinstalowaniu;
- ponowne odinstalowanie;
- ochrona plików użytkownika;
- czytelne zgłaszanie konfliktów starego układu;
- ścieżki ze spacjami i przekierowane profile Windows;
- brak zmian aktywnej konfiguracji podczas podglądu;
- odpinanie linków do wyników generowania bez kasowania tych wyników.

Stary układ testujemy jako przypadek konfliktu, nie automatycznej migracji.

### Zachowanie aplikacji

- Oddzielne serwery tmuxa: prefix, zoom, powłoka i status.
- Vim: inicjalizacja, kolorystyka i pluginy.
- Flyline: domyślna aktywacja, wyłącznik i fallback.
- Istniejące testy powłok, OpenCode i bootstrapu.
- Natywny Windows: psmux, schowek, profile i integracje terminala.

Wyniki mocków, kontenera i rzeczywistej platformy są wyraźnie rozróżnione.
Testy nie korzystają z prywatnych sesji, baz historii ani poświadczeń użytkownika.

## 12. Kryterium zakończenia i granice

Na `dotfiles-next` znajduje się komplet konfiguracji trzech profili:

- wspólne ustawienia mają jedno miejsce edycji;
- różnice są małymi, uzasadnionymi pakietami platformowymi;
- instalacja jest powtarzalna;
- uninstall bezpiecznie odpina konfigurację;
- konflikty wymagające działania użytkownika są jasno opisane;
- dokumentacja i testy odpowiadają nowemu układowi;
- podsumowanie wskazuje wykonane testy i pozostałe ograniczenia platformowe.

Implementację kończymy w lokalnym worktree. Nie wdrażamy automatycznie do aktywnego
HOME, nie pushujemy, nie zmieniamy domyślnej gałęzi GitHuba i nie usuwamy starych
branchy. Staging i commit wymagają osobnego polecenia.
