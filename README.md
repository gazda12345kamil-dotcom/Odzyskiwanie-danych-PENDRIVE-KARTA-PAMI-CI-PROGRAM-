# 🔥 Phoenix DataRescue

**Zaawansowane narzędzie do odzyskiwania danych z dysków fizycznych**

Profesjonalna aplikacja desktopowa napisana w Pythonie z interfejsem PyQt6. Odzyskuje usunięte pliki JPG i PDF bezpośrednio z surowych danych dysku fizycznego, wykorzystując technikę **File Carving**.

---

## ✨ Funkcje

- 🔍 **File Carving** — odzyskiwanie plików JPG i PDF na podstawie sygnatur binarnych
- 🚀 **Tryby skanowania** — wybór między **Turbo** (szybkość) a **Dokładnym** (oszczędność RAM)
- 💻 **Nowoczesny interfejs** — ciemny motyw z efektami glassmorphism i animacjami
- 📀 **Automatyczne wykrywanie dysków** — lista dysków fizycznych Windows (WMI)
- ⚡ **Wielowątkowość** — skanowanie w tle, GUI pozostaje w pełni responsywne
- 📊 **Postęp w czasie rzeczywistym** — pasek postępu, licznik plików, czas, przeskanowane MB/GB
- 🛡️ **Tryb tylko do odczytu** — dysk otwierany wyłącznie w trybie `rb`, zero ryzyka nadpisania danych

---

## 📸 Wygląd

Aplikacja posiada ciemny, nowoczesny interfejs z kartami w stylu glassmorphism:

| Element | Opis |
|---|---|
| Lista dysków | Automatycznie wykryte dyski fizyczne z modelem i rozmiarem |
| Tryb Skanowania | Przełącznik między trybem Turbo a Dokładnym |
| Pasek postępu | Gradient kolorów + duży wyświetlacz procentowy |
| Dziennik zdarzeń | Monospacowy log w czasie rzeczywistym |

---

## 🚀 Instalacja i uruchomienie

### Wymagania

- **Python 3.10+**
- **Windows 10/11**
- **Uprawnienia Administratora** (wymagane do odczytu dysków fizycznych)

### 1. Klonowanie repozytorium

```bash
git clone https://github.com/twoj-nick/phoenix-datarescue.git
cd phoenix-datarescue
```

### 2. Instalacja zależności

```bash
pip install -r requirements.txt
```

### 3. Uruchomienie

> ⚠️ **WAŻNE:** Aplikacja wymaga **uprawnień Administratora** do odczytu dysków fizycznych.

1. Uruchom **PowerShell** jako Administrator
2. Przejdź do folderu projektu:
3. Wykonaj komendę:

```powershell
py main.py
```

---

## 📖 Jak to działa?

### Tryby Skanowania

Aplikacja oferuje dwa tryby pracy, zależnie od dostępnej pamięci RAM i wymaganej szybkości:

| Tryb | Bufor odczytu | Zużycie RAM | Prędkość | Zastosowanie |
|---|---|---|---|---|
| **Turbo 🚀** | **16 MB** | Wyższe | Bardzo wysoka | Nowoczesne PC, duże dyski (1TB+) |
| **Dokładny 🐢** | **64 KB** | Minimalne | Standardowa | Starsze komputery, mała ilość RAM |

File Carving przeszukuje surowe dane dysku (sektor po sektorze) w poszukiwaniu nagłówków plików (JPG/PDF).

### Obsługiwane formaty

| Format | Nagłówek (hex) | Stopka | Maks. rozmiar |
|---|---|---|---|
| **JPG** | `FF D8 FF` | `FF D9` | 20 MB |
| **PDF** | `%PDF` | `%%EOF` | 100 MB |

---

## 🛡️ Bezpieczeństwo

- Dysk fizyczny otwierany **wyłącznie w trybie odczytu** (`rb`)
- Aplikacja **nie modyfikuje** żadnych danych na dysku źródłowym
- Odczyt jest wyrównany do sektorów (512 bajtów) zgodnie z wymaganiami Windows API

---

## 🗂️ Struktura projektu

```
phoenix-datarescue/
├── main.py            # Punkt wejścia
├── gui.py             # Interfejs GUI (PyQt6)
├── worker.py          # Silnik File Carving (QThread)
├── disk_utils.py      # Wykrywanie dysków (WMI)
└── README.md          # Dokumentacja
```

---

## ⚖️ Licencja

Ten projekt jest udostępniany na licencji MIT. Używaj na własną odpowiedzialność.
