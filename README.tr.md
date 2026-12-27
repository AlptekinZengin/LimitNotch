# LimitNotch (eski adıyla Limit Çubuğu)

*[English README](README.md)*

![LimitNotch kapak görseli](docs/banner.png)

Birden fazla yapay zekâ kodlama aracının kalan kullanım kotalarını, uygulamalarını açmadan gösteren; ekranın üst ortasında (Dinamik Ada biçiminde) her zaman üstte duran hafif bir Windows çentiği.

![LimitNotch tanıtım](docs/demo.gif)

## Kurulum

### Tek `.exe` ile (Önerilen)
1. **Releases** sayfasından `LimitNotch.exe` dosyasını indirip çift tıklayın.
2. Windows SmartScreen *"Windows kişisel bilgisayarınızı korudu"* uyarısı gösterirse **Ek bilgi** → **Yine de çalıştır**'a tıklayın (bu sürümdeki ikili dosya imzasızdır).

### Kaynak Koddan (Python 3.10+)
```powershell
git clone https://github.com/AlptekinZengin/LimitNotch.git
cd LimitNotch
py -3 -m pip install -r requirements.txt
pyw -3 limitnotch.pyw
```
Konsol penceresi olmadan başlatmak için `launch.vbs` veya `launch.cmd` dosyalarını da kullanabilirsiniz. Windows oturumu açıldığında başlaması için `LimitNotch.exe` (veya `launch.vbs`) kısayolunu `shell:startup` klasörüne ekleyin.

## Kullanım

- **Çentik:** Seçili monitörün üst ortasında (~168×24 px) durur; etkin araçlar arasında 5 saniyede bir sırayla geçer, araca göre renk/yazı geçişi yapar ve etkin noktayı vurgular.
  - Her nokta bir aracın kalan **5 saatlik** kotasını gösterir.
  - Alttaki vurgu çizgisi, gösterilen aracın kalan **haftalık** kotasını gösterir.
  - Yazılan sayı bu ikisinden düşük olanıdır.
  - Bir araç %15'in altına düşerse veya %0'a inerse (sıfırlanmaya geri sayım gösterilir) çentik o araca kilitlenir.
  - Açmak için fareyle üzerine gelin (~180 ms) veya tıklayın.
- **Global kısayol (`Alt + X`):** Herhangi bir uygulamadayken paneli açar/kapatır.
- **Açık panel:** Her araç için iç içe iki ilerleme halkası gösterir (dış = 5 saatlik/birincil, iç = haftalık/ikincil).
  Renkler: yeşil `>= %50` · amber `%20–49` · kırmızı `< %20` · gri `veri yok`.
- **Detay kartı:** Araç simgesinin üzerine gelince kesin yüzdeleri, ilerleme çubuklarını, canlı geri sayımı, sıfırlanma tarihini ve durum notlarını gösterir; karttaki **Yenile** yalnız o aracı yeniden okur.
- **Sağ tık menüsü:** Çentikte veya panelde sağ tıklayarak sıralı geçişi açıp kapatabilir (**Çentikte sırayla göster**), etkin araçları seçebilir (**Araçları seç…**) veya arayüz dilini değiştirebilirsiniz (**Dil / Language → Türkçe / English**). Varsayılan dil, Windows görüntüleme dilinizdir.
- **Sabit / Ekran / Çıkış:** Paneli açık sabitleyin, sonraki monitöre taşıyın veya uygulamadan çıkın.

## Desteklenen Araçlar

| Araç | Durum | Kota nasıl okunur |
|---|---|---|
| **Claude Code** | Kararlı | `claude -p /usage --output-format json` (resmi CLI; kimlik dosyalarına dokunulmaz), hazır süreçten sorulur |
| **Codex** | Kararlı | Yerel `codex app-server` sürecine JSON-RPC (`account/rateLimits/read`), hazır süreç olarak açık tutulur |
| **Antigravity** | Deneysel | Yerel arka plan hizmetine loopback RPC (`hub_*.json` + `RetrieveUserQuotaSummary`). Masaüstü uygulaması kapalıysa `agy usage --json` çalıştırılır (resmi CLI, token harcamaz). O da başarısız olursa LimitNotch uygulamayı gizli bir Windows masaüstünde, ayrı bir profille açar, kotayı okuyup kapatır (~7 sn, en çok 10 dakikada bir; devre dışı bırakmak için `LIMIT_CUBUGU_AGY_GIZLI=0`). |
| **GitHub Copilot** | Deneysel | Resmi GitHub CLI: `gh api copilot_internal/user` (belgelenmemiş uç nokta; aylık kota) |

> **Cursor neden desteklenmiyor?**
> Cursor kişisel hesapları kullanım bilgisini yalnız tarayıcı oturum çereziyle veriyor; bu, Cursor'ın kullanım şartlarına ve LimitNotch'un gizlilik kurallarına aykırı. LimitNotch'ta elle veri girişi yoktur.

### İsteğe bağlı: Claude Code `statusLine` (Python kullananlar için)
LimitNotch'u kaynak koddan çalıştırıyorsanız `~/.claude/settings.json` dosyasına şunu ekleyerek Claude Code durum satırı güncellemelerini `~/.limit-cubugu/durum.json` dosyasına da yansıtabilirsiniz:
```json
"statusLine": {
  "type": "command",
  "command": "py -3 \"<KLASÖR>\\claude_statusline.py\""
}
```
Betiğin adı `claude_limit_yakala.py` iken `claude_statusline.py` oldu. Ayarlarınız hâlâ eski adı gösteriyorsa güncellemeniz gerekir.

## Mimari

| Modül | Sorumluluk |
|---|---|
| `limitnotch.pyw` | Giriş noktası ve tkinter arayüzü: çentik, açık panel, detay kartı, girdi işleme, tek örnek denetimi. |
| `rendering_engine.py` | Çentik, panel, kart ve bildirim balonunu 3× supersampling ile çizen Pillow motoru. |
| `quota_refresher.py` | Yenilemeyi aracın bağlayıcısına yönlendirir; Claude, Codex ve Antigravity okuyucularını içerir. |
| `state_store.py` | `durum.json` dosyasını okur ve yazar (kilitli güncelleme, atomik değiştirme), bayat veriyi saptar. |
| `refresh_scheduler.py` | Her aracın yenileme zamanını belirler: 2 dk aralık, pilde 5 dk, hatadan sonra artan bekleme, sıfırlanmadan sonra erken okuma. |
| `warm_process.py` | Yardımcı alt süreçleri açık tutar, stdin/stdout üzerinden satır başına bir JSON ile konuşur, onları Windows Job Object'e bağlar. |
| `antigravity_headless.py` | Uygulama kapalıyken Antigravity kotasını gizli bir Windows masaüstünde okur. |
| `claude_statusline.py` | Claude Code `statusLine` komutu: `rate_limits` verisini durum dosyasına kaydeder ve tek satırlık durum çıktısı basar. |
| `tool_selection.py` | Hangi araçların gösterileceğini saklar ve belirler. |
| `first_run_setup.py` | İlk açılışta bulunan araçların seçildiği pencere. |
| `i18n.py` | Türkçe ve İngilizce arayüz metinleri ile dil algılama. |
| `privacy_scan.py` | Yayın öncesi depo dosyalarını kişisel veri ve gizli anahtar için tarar. |
| `connectors/base.py` | Bağlayıcı sözleşmesinin temel sınıfı `Baglayici`. |
| `connectors/__init__.py` | Otomatik keşif yapan bağlayıcı kayıt defteri. |
| `connectors/claude.py` | Claude Code bağlayıcısı. |
| `connectors/codex.py` | Codex bağlayıcısı. |
| `connectors/antigravity.py` | Antigravity bağlayıcısı. |
| `connectors/copilot.py` | GitHub Copilot bağlayıcısı (`gh api`). |
| `docs/example_connector.py` | Yeni bağlayıcı şablonu. |
| `docs/generate_screenshots.py` | Simge, logo, ekran görüntüleri, tanıtım GIF'i ve kapak görselini sentetik veriyle üretir. |
| `build.ps1` | PyInstaller ile `dist\LimitNotch.exe` dosyasını derler. |
| `launch.vbs` | Konsol penceresi açmayan başlatıcı. |
| `launch.cmd` | `pyw` sürecini başlatıp kapanan toplu iş dosyası. |

### Veri akışı

bağlayıcı → `quota_refresher` → `state_store` → `limitnotch` arayüzü → `rendering_engine`

Arayüz her yenilemeyi ayrı bir iş parçacığında `quota_refresher` üzerinden başlatır; o da isteği aracın bağlayıcısına yönlendirir. Claude, Codex ve Antigravity bağlayıcıları `quota_refresher` içindeki okuyucuları çağırır; Copilot bağlayıcısı `gh` ile kendisi okur. Sonuçlar `state_store` aracılığıyla `durum.json` dosyasına yazılır, arayüz dosyayı yeniden okur ve `rendering_engine` yeni değerleri çizer.

## Performans

- Animasyon sırasında yalnız değişen bölgeler yeniden çizilir; sabit katmanlar önbellekte tutulur.
- Panel ve kartın arka plan çizimleri ayrı bir iş parçacığında yapılır.
- Codex ve Claude yardımcı süreçleri hazır tutulur.
- Fareyle çentiğin üzerine gelmek bir okuma tetikler.
- Tek bir Windows 10 bilgisayarında ölçülen değerler: boşta bir çekirdeğin yaklaşık %1,6'sı ve yaklaşık 58 MB bellek.

## Gizlilik ve Güvenlik

- **Kimlik bilgisi ve çerez yok:** LimitNotch kimlik doğrulama/token dosyalarını okumaz, tarayıcı çerezlerine dokunmaz ve kendi başına internete doğrudan istek atmaz.
- **Yalnız yerel:** Yalnızca her aracın resmi CLI'ını çalıştırır veya aracın kendi açtığı yerel loopback uç noktalarını sorgular.
- **Antigravity loopback anahtarı:** Yerel hizmetin portu ve CSRF anahtarı `hub_*.json` dosyasından okunur ve yalnız `127.0.0.1` adresine gönderilir; anahtar kayda geçirilmez, saklanmaz.
- **Veri konumu:** Önbelleğe alınan tüm kotalar ve tercihler yerel olarak `%USERPROFILE%\.limit-cubugu\durum.json` dosyasında tutulur.

## Sorun Giderme

- **Antigravity "kapalı" diyor:** Uygulama kapalıyken kota `agy usage` ile okunur; bu yüzden `agy` CLI kurulu ve oturum açılmış olmalıdır. Aksi halde Antigravity masaüstü uygulamasını açın.
- **Copilot görünmüyor:** GitHub CLI (`gh`) kurulu ve oturum açılmış (`gh auth login`) olmalıdır; ardından panelde sağ tık → **Araçları seç…** ile Copilot'u etkinleştirin.
- **İlk açılışta araç bulunamadı:** İlgili CLI'ın `PATH` üzerinde (veya standart konumunda) olduğunu doğrulayın ve **Araçları seç…** penceresini yeniden açın.

## Katkı ve Testler

Bağlayıcı kuralları için [CONTRIBUTING.md](CONTRIBUTING.md), şablon için [docs/example_connector.py](docs/example_connector.py) dosyasına bakın.

```powershell
py -3 -m unittest discover -p "test_*.py"
py -3 privacy_scan.py
```

## Lisans

[MIT](LICENSE)

*Not: LimitNotch resmi olmayan bir topluluk aracıdır. Claude, Codex, Antigravity, GitHub Copilot ve ilgili tüm ad ve markalar sahiplerine aittir.*
