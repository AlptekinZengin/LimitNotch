# Contributing to LimitNotch

Thanks for wanting to add a connector or improve LimitNotch!

## Adding a new AI tool connector

Each supported tool is implemented as a single module under `connectors/` (e.g. `connectors/mytool.py`). The registry discovers modules in that folder automatically. Start from the template in [docs/example_connector.py](docs/example_connector.py).

### 1. Contract

Export a module-level `BAGLAYICI` instance of a `connectors.base.Baglayici` subclass:

- `kimlik`: ASCII lowercase key used in the state file `durum.json` (e.g. `"mytool"`)
- `ad`: Display name shown in setup and detail cards (e.g. `"MyTool"`)
- `kisa_ad`: Short label for the notch (e.g. `"MT"`)
- `renk`: Brand color as `"#RRGGBB"`
- `durum`: `KARARLI` (stable: official CLI/RPC) or `DENEYSEL` (experimental: undocumented local/CLI endpoint; may break on updates)
- `sira`: Sort order integer (smaller appears first)
- `okuma_yolu` / `okuma_yolu_anahtari`: One-line description of the quota source, or its `i18n.py` translation key (shown in the setup UI and README)
- `bul() -> bool`: Fast check for a local installation. **No subprocesses, no network requests, never raises.**
- `yenile(yol=None) -> (bool, str)`: Reads quotas, writes them to `yol or ortak.DURUM_DOSYASI` under `ortak.KILIT` using an atomic replace, and returns `(success, short_message)`. On failure, **do not modify existing data** and **never raise**.

### 2. Strict Rules (Non-Negotiable)

- **No credentials, tokens, or cookies:** Never read auth/credential files, browser cookies, or session tokens. Never make direct HTTP calls to external APIs. Only invoke the tool's own official CLI/local server or read non-secret local state files it writes.
- **Respect Terms of Service:** Do not add connectors that rely on ToS-prohibited scraping or cookie extraction (e.g., Cursor personal accounts).
- **No manual input:** LimitNotch has no manual paste/edit mode. If a tool cannot be read automatically, do not add it.
- **Single-EXE registration:** Also add your module name to `_BILINEN` in `connectors/__init__.py` and to `hiddenimports` in `LimitNotch.spec`.
- **Tests:** Add unit tests (`test_<tool>.py`) with mocked subprocesses/files and temporary paths. Do not touch `%USERPROFILE%\.limit-cubugu\durum.json`.

### 3. Running tests

```powershell
py -3 -m unittest discover -p "test_*.py"
py -3 privacy_scan.py
```

---

# LimitNotch'a Katkı Rehberi (Türkçe)

Desteklenen her araç `connectors/` klasöründe tek bir modüldür (ör. `connectors/mytool.py`); kayıt defteri bu klasördeki modülleri otomatik keşfeder. Başlangıç noktası olarak [docs/example_connector.py](docs/example_connector.py) şablonunu kullanın.

### 1. Bağlayıcı sözleşmesi

Modül düzeyinde, `connectors.base.Baglayici` alt sınıfından bir `BAGLAYICI` nesnesi dışa aktarılır:

- `kimlik`: `durum.json` durum dosyasındaki anahtar (küçük harf ASCII)
- `ad` / `kisa_ad`: Kurulum penceresi ve kartta görünen ad / çentikteki kısa etiket
- `renk`: `#RRGGBB` biçiminde marka rengi
- `durum`: `KARARLI` (resmi CLI/RPC) veya `DENEYSEL` (belgelenmemiş yerel/CLI uç noktası; güncellemeyle bozulabilir)
- `sira`: Gösterim sırası (küçük olan önce)
- `okuma_yolu` / `okuma_yolu_anahtari`: Kota kaynağının tek satırlık açıklaması veya `i18n.py` çeviri anahtarı
- `bul() -> bool`: Araç yerelde kurulu mu? Hızlı olmalı; **alt süreç açmaz, ağ isteği atmaz, istisna fırlatmaz.**
- `yenile(yol=None) -> (bool, str)`: Kotaları okur, `ortak.KILIT` altında `yol or ortak.DURUM_DOSYASI` dosyasına atomik değiştirmeyle yazar ve `(başarı, kısa_mesaj)` döndürür. Hata durumunda **mevcut veriyi değiştirmez** ve **istisna fırlatmaz**.

### 2. Değişmez Kurallar

- **Kimlik bilgisi, token, çerez yok:** Kimlik doğrulama dosyaları, tarayıcı çerezleri ve oturum tokenları okunmaz; dış API'lere doğrudan HTTP isteği atılmaz. Yalnız aracın kendi resmi CLI'ı veya yerel sunucusu çağrılır ya da yazdığı gizli olmayan yerel durum dosyaları okunur.
- **Kullanım şartlarına uyun:** Şartların yasakladığı kazıma veya çerez çıkarma yöntemlerine dayanan bağlayıcı eklenmez (ör. Cursor kişisel hesapları).
- **Elle giriş yok:** Otomatik okunamayan araç eklenmez.
- **Tek `.exe` kaydı:** Modül adını `connectors/__init__.py` içindeki `_BILINEN` listesine ve `LimitNotch.spec` içindeki `hiddenimports` listesine de ekleyin.
- **Testler:** Sahte (mock) alt süreç/dosya ve geçici yollarla birim testi (`test_<arac>.py`) ekleyin. `%USERPROFILE%\.limit-cubugu\durum.json` dosyasına dokunmayın.

### 3. Testleri çalıştırma

```powershell
py -3 -m unittest discover -p "test_*.py"
py -3 privacy_scan.py
```
