"""LimitNotch UI and logic test.

Does not touch the real durum.json: uses test_output/durum.json via LIMIT_CUBUGU_DOSYA.
Does not call the real Codex/Claude: queries are replaced with fake functions.
Verifies the top-center Dynamic Island notch, the expanded horizontal capsule, the detail card
below it, dual-monitor switching, that automatic refresh is off and the single/bulk Refresh
buttons, then closes itself.
Run:  py -3 test_ui.py
"""
import importlib
import importlib.util
import math
import os
import subprocess
import sys
import time
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

BURASI = os.path.dirname(os.path.abspath(__file__))
CIKTI = os.path.join(BURASI, "test_output")
os.makedirs(CIKTI, exist_ok=True)
os.environ["LIMIT_CUBUGU_DOSYA"] = os.path.join(CIKTI, "durum.json")
os.environ["LIMIT_CUBUGU_BASLANGIC_SN"] = "0.25"
os.environ["LIMIT_CUBUGU_OTOMATIK"] = "0"
os.environ["LIMIT_CUBUGU_KURULUM"] = "0"
os.environ["LIMITNOTCH_DIL"] = "tr"
sys.path.insert(0, BURASI)

import state_store as ortak  # noqa: E402

# Under discover, state_store is already loaded with the real file path: reload with the test path.
importlib.reload(ortak)
if os.path.abspath(ortak.DURUM_DOSYASI) != os.path.join(CIKTI, "durum.json"):
    raise RuntimeError("test gerçek durum.json'a yazacaktı, durduruldu: " + ortak.DURUM_DOSYASI)

import i18n  # noqa: E402
import quota_refresher  # noqa: E402

spec = importlib.util.spec_from_file_location("limitnotch", os.path.join(BURASI, "limitnotch.pyw"))
lc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lc)

hatalar = []


def kontrol(kosul, ad):
    print(("TAMAM " if kosul else "HATA  ") + ad)
    if not kosul:
        hatalar.append(ad)


# ---------------------------------------------------------- logic tests
simdi = time.time()
kontrol(lc.durum_rengi(78) == lc.YESIL and lc.durum_rengi(35) == lc.AMBER
        and lc.durum_rengi(10) == lc.KIRMIZI and lc.durum_rengi(None) == lc.GRI, "renk eşikleri")
b = {"bes_saat": {"kalan": 12, "resets_at": simdi - 5}}
kontrol(ortak.pencere_durumu(b, "bes_saat", simdi) == (None, simdi - 5, False),
        "hiç okunma zamanı olmayan (bayat) bölümde süresi dolan pencere bilinmiyor")
b["guncellendi"] = simdi - 60
kontrol(ortak.pencere_durumu(b, "bes_saat", simdi) == (100.0, simdi - 5, True), "güncel bölümde süresi dolan pencere %100 (yenilendi)")
b["guncellendi"] = simdi - ortak.BAYAT_SN - 1
kontrol(ortak.pencere_durumu(b, "bes_saat", simdi) == (None, simdi - 5, False), "bayat bölümde yalan %100 yok")
b["bes_saat"]["resets_at"] = simdi + 60
kontrol(ortak.pencere_durumu(b, "bes_saat", simdi) == (12.0, simdi + 60, False), "bayat ama reset gelecekte: son değer")
kontrol(not ortak.bayat_mi({"guncellendi": simdi - ortak.BAYAT_SN}, simdi)
        and ortak.bayat_mi({"guncellendi": simdi - ortak.BAYAT_SN - 1}, simdi)
        and ortak.bayat_mi({}, simdi) and ortak.bayat_mi(None, simdi), "bayat_mi sınırı 15 dk")

# #4 minor and medium logic guards
kontrol(ortak.sayi(float("nan")) is None and ortak.sayi(float("inf")) is None
        and ortak.sayi(float("-inf")) is None and ortak.sayi("NaN") is None, "state_store.sayi NaN/Inf koruması")
kontrol(ortak.zaman_cevir(float("nan")) is None and ortak.zaman_cevir(float("inf")) is None
        and ortak.zaman_cevir("inf") is None, "state_store.zaman_cevir NaN/Inf koruması")
kontrol(lc.geometri_metni(136, 22, -1028, -50) == "136x22+-1028+-50", "negatif koordinat geometry biçimi (Tk sol-üst eksen)")
kontrol(lc.geometri_metni(136, 22, 1212, 0) == "136x22+1212+0", "pozitif koordinat geometry biçimi")

# Antigravity source label (model group)
kontrol(lc.antigravity_etiketi("Otomatik (yenilendi)", {
    "bes_saat": {"kalan": 80, "grup": "Gemini"},
    "haftalik": {"kalan": 70, "grup": "Gemini"},
}) == "Otomatik (yenilendi) · Gemini", "antigravity_etiketi: iki grup aynı")
kontrol(lc.antigravity_etiketi("Otomatik (yenilendi)", {
    "bes_saat": {"kalan": 80, "grup": "Gemini"},
    "haftalik": {"kalan": 70, "grup": "Claude/GPT"},
}) == "Otomatik (yenilendi) · 5s Gemini / hf Claude/GPT", "antigravity_etiketi: iki grup farklı")
kontrol(lc.antigravity_etiketi("Otomatik (yenilendi)", {
    "bes_saat": {"kalan": 80, "grup": "Gemini"},
    "haftalik": {"kalan": 70},
}) == "Otomatik (yenilendi) · 5s Gemini / hf ?", "antigravity_etiketi: bir grup eksik")
kontrol(lc.antigravity_etiketi("Otomatik (yenilendi)", {
    "bes_saat": {"kalan": 80},
    "haftalik": {"kalan": 70},
}) == "Otomatik (yenilendi)", "antigravity_etiketi: grup alanı yok")
kontrol(lc.antigravity_etiketi("Otomatik (yenilendi)", None) == "Otomatik (yenilendi)",
        "antigravity_etiketi: bolum None")

# Writing to a relative path (empty directory guard)
eski_cwd = os.getcwd()
try:
    os.chdir(CIKTI)
    goreli_ok = ortak.yaz({"surum": 1, "test": True}, yol="goreli_test.json")
    kontrol(goreli_ok and os.path.exists(os.path.join(CIKTI, "goreli_test.json")), "göreli yolda os.makedirs koruması")
    # Test output is kept; per project rule, files are not deleted.
finally:
    os.chdir(eski_cwd)

# ---------------------------------------------------------- quota_refresher (Codex parsing)
# + fake query
GERCEK_CEVAP = {  # Real format captured with `py -3 quota_refresher.py codex` (codex-cli 0.166.0)
    "accountId": "x", "ordinaryUsageAllowed": True, "rateLimitResetCredits": None, "rateLimitUpsell": None,
    "rateLimits": {"primary": {"usedPercent": 37, "windowDurationMins": 300, "resetsAt": 1795624205},
                   "secondary": {"usedPercent": 31, "windowDurationMins": 10080, "resetsAt": 1796133053}},
    "rateLimitsByLimitId": None,
}
a = quota_refresher.codex_ayristir(GERCEK_CEVAP)
kontrol(a["bes_saat"] == {"kalan": 63.0, "resets_at": 1795624205.0}
        and a["haftalik"] == {"kalan": 69.0, "resets_at": 1796133053.0}, "Codex gerçek cevap biçimi ayrıştırılır")
a = quota_refresher.codex_ayristir({"rate_limits": {"primary": {"used_percent": 120, "resets_at": "1795624205"},
                                               "secondary": {"used_percent": 10}}})
kontrol(a["bes_saat"]["kalan"] == 0.0 and a["haftalik"]["kalan"] == 90.0 and a["haftalik"]["resets_at"] is None,
        "Codex snake_case alanlar + kalan = max(0, 100 - kullanılan)")
try:
    quota_refresher.codex_ayristir({"rateLimits": {"primary": None}})
    kontrol(False, "boş Codex cevabı reddedilir")
except quota_refresher.CodexHatasi:
    kontrol(True, "boş Codex cevabı reddedilir")


def sahte_codex_basarili():
    time.sleep(0.3)  # keep the "Yenileniyor..." state visible
    return GERCEK_CEVAP


def sahte_codex_hatali():
    raise quota_refresher.CodexHatasi("zaman aşımı (9 sn)")


def gercek_codex_yasak():
    raise AssertionError("test sırasında gerçek codex çağrılmamalı")


_GERCEK_SORGULAR = (quota_refresher.codex_sorgula, quota_refresher.claude_sorgula, quota_refresher.antigravity_sorgula)
quota_refresher.codex_sorgula = gercek_codex_yasak


def sahte_claude_basarili():
    time.sleep(0.3)
    return "Current session: 56% used\nCurrent week (all models): 9% used\n"


def gercek_claude_yasak():
    raise AssertionError("test sırasında gerçek claude çağrılmamalı")


quota_refresher.claude_sorgula = gercek_claude_yasak


def sahte_antigravity_basarili():
    return {"groups": [{"displayName": "Gemini", "buckets": [
        {"window": "5h", "remainingFraction": 0.88, "resetTime": time.time() + 3600},
        {"window": "weekly", "remainingFraction": 0.7, "resetTime": time.time() + 3 * 86400}]}]}


def gercek_antigravity_yasak():
    raise AssertionError("test sırasında gerçek Antigravity çağrılmamalı")


quota_refresher.antigravity_sorgula = gercek_antigravity_yasak

# ---------------------------------------------------------- sample data
veri = ortak.bos_durum()
veri["codex"] = {"kaynak": "elle", "guncellendi": simdi - 180,
                 "bes_saat": {"kalan": 35, "resets_at": simdi + 3 * 3600 + 20 * 60},
                 "haftalik": {"kalan": 62, "resets_at": simdi + 4 * 86400}}
veri["antigravity"] = {"kaynak": "elle", "guncellendi": simdi - 7200,
                       "bes_saat": {"kalan": 12, "resets_at": simdi - 60},
                       "haftalik": {"kalan": 14, "resets_at": simdi + 2 * 86400}}
veri["claude"] = {"kaynak": "otomatik", "guncellendi": simdi,
                  "bes_saat": {"kalan": 78, "resets_at": simdi + 8040},
                  "haftalik": {"kalan": 91, "resets_at": simdi + 300000}}
ortak.yaz(veri)

# ---------------------------------------------------------- UI test
try:
    from PIL import ImageGrab  # noqa: E402
except ImportError:
    ImageGrab = None

lc.dpi_farkindaligi()
kok = lc.tk.Tk()
uyg = lc.LimitCubugu(kok, baslangic_sn=0.25)
imlec = [(10, 500)]
kok.winfo_pointerxy = lambda: imlec[0]  # simulate the real mouse


def alan(w):
    w.update()
    return (w.winfo_rootx(), w.winfo_rooty(), w.winfo_rootx() + w.winfo_width(), w.winfo_rooty() + w.winfo_height())


def foto(ad, *pencereler, pay=12):
    if ImageGrab is None:
        return
    kok.update()
    time.sleep(0.12)
    kok.update()
    a = [alan(w) for w in pencereler]
    kutu = (min(x[0] for x in a) - pay, min(x[1] for x in a) - pay,
            max(x[2] for x in a) + pay, max(x[3] for x in a) + pay)
    try:
        ImageGrab.grab(bbox=kutu, all_screens=True).save(os.path.join(CIKTI, ad))
        print("       görüntü:", ad)
    except OSError as h:
        print("       (ekran görüntüsü alınamadı:", h, "- atlandı)")


def bekle(sn):
    son = time.time() + sn
    while time.time() < son:
        kok.update()
        time.sleep(0.01)


def kontrast(a, b):
    def parlaklik(renk):
        kanallar = [int(renk[i:i+2], 16) / 255 for i in (1, 3, 5)]
        lineer = [v / 12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4 for v in kanallar]
        return sum(v * k for v, k in zip(lineer, (0.2126, 0.7152, 0.0722)))
    x, y = sorted((parlaklik(a), parlaklik(b)))
    return (y+0.05) / (x+0.05)


def metinler_sigiyor(c, g, y):
    for oge in c.find_all():
        if c.type(oge) != "text":
            continue
        x1, y1, x2, y2 = c.bbox(oge)
        if not (0 <= x1 < x2 <= g and 0 <= y1 < y2 <= y):
            print("       taşan metin:", c.itemcget(oge, "text"), (x1, y1, x2, y2))
            return False
    return True


def adimlar():
    # 0) First-launch visibility: starts expanded for 0.25 s, then must collapse to the notch
    kontrol(uyg.acik, "ilk açılışta görünür (açık) başlar")
    bekle(0.55)
    kontrol(not uyg.acik, "açılış süresi dolunca çentiğe daralır")

    # 1) Collapsed notch: at the top center of the selected (primary) monitor
    k = alan(kok)
    sol, ust, sag, alt = uyg._ekran_alani()
    print("       aktif monitör:", uyg.secili_monitor["kisa_ad"], "ekran:", (sol, ust, sag, alt), "çentik:", k)
    beklenen_x = sol + (sag - sol - uyg.centik_g) // 2
    kontrol(k[2] - k[0] == uyg.centik_g and k[3] - k[1] == uyg.centik_y, "çentik boyutları doğru")
    kontrol(k[0] == beklenen_x and k[1] == ust, "çentik seçili monitörün en üst ortasında (y = top)")
    kontrol(156 <= uyg.centik_g / uyg.olcek <= 172 and 22 <= uyg.centik_y / uyg.olcek <= 26,
            "okunur çentik boyutu ~168x24")
    kontrol(metinler_sigiyor(uyg.tuval, uyg.centik_g, uyg.centik_y), "kapalı çentikte mini özet taşmaz")
    kontrol(float(kok.attributes("-alpha")) >= 0.94, "opaklık >= 0.94")
    foto("1_centik.png", kok, pay=24)

    # 2) #4 Medium 1: Early click on the collapsed notch -> opens only the panel,
    #    no detail card stays stuck
    uyg._panel_tik(SimpleNamespace(x=int(uyg.centik_g // 2), y=int(uyg.centik_y // 2)))
    bekle(0.05)
    kontrol(uyg.acik and uyg.kart_arac is None and not uyg.kart.winfo_viewable(),
            "kapalı çentiğe erken tıklama paneli açar, kartı takılı bırakmaz")
    bekle(0.95)
    kontrol(not uyg.acik and uyg.kart_arac is None, "erken tıklamayla açılan panel dışarıdayken kapanır")

    # 3) A brief touch must not open it; it must open after ~180 ms
    k = alan(kok)
    imlec[0] = ((k[0] + k[2]) // 2, (k[1] + k[3]) // 2)
    bekle(0.08)
    kontrol(not uyg.acik, "80 ms üzerinde kalınca açılmaz")
    bekle(0.20)
    kontrol(uyg.acik, "~180 ms sonra yatay kapsül açılır")
    bekle(0.20)  # The 160 ms expansion completes after the opening delay.
    p = alan(kok)
    kontrol(p[1] == ust and p[0] == sol + (sag - sol - uyg.panel_g) // 2, "açık kapsül üst ortada")

    # 4) Hover over the Codex icon -> the card opens centered right below the icon
    cx, cy = uyg._simge_merkez(1)
    imlec[0] = (int(p[0] + cx), int(p[1] + cy))
    bekle(0.18)
    kontrol(uyg.kart_arac == "codex" and uyg.kart.winfo_viewable(), "Codex üzerinde detay kartı açılır")
    kr = alan(uyg.kart)
    kontrol(kr[1] >= p[3], "detay kartı panelin hemen altında açılır")
    foto("2_panel_codex.png", kok, uyg.kart)

    # 5) Switch to the Antigravity card
    cx, cy = uyg._simge_merkez(2)
    imlec[0] = (int(p[0] + cx), int(p[1] + cy))
    bekle(0.18)
    kontrol(uyg.kart_arac == "antigravity", "Antigravity kartına geçer")
    foto("3_panel_antigravity.png", kok, uyg.kart)

    # 7) Dual-monitor switching (direct if real multiple monitors exist; with a single monitor,
    #    a negative-X test with a fake 2nd monitor)
    monitorler = lc.monitorleri_listele(kok)
    orijinal_listele = lc.monitorleri_listele
    if len(monitorler) < 2:
        sahte = [
            monitorler[0],
            {"ad": "\\\\.\\DISPLAY_TEST", "kisa_ad": "DISPLAY_TEST", "birincil": False,
             "ekran": (-1920, 0, 0, 1080), "calisma": (-1920, 0, 0, 1040)},
        ]
        lc.monitorleri_listele = lambda _kok=None: list(sahte)
    try:
        onceki_ad = uyg.secili_monitor["kisa_ad"]
        yeni_ad = uyg.ekran_degistir()
        bekle(0.1)
        kontrol(yeni_ad != onceki_ad, f"ekran değiştirme sıradaki monitöre geçer ({onceki_ad} -> {yeni_ad})")
        kontrol(ortak.oku().get("monitor") == yeni_ad, "seçili monitör durum.json'a kaydedilir")
        p2 = alan(kok)
        s2, u2, sg2, _ = uyg._ekran_alani()
        kontrol(p2[0] == s2 + (sg2 - s2 - uyg.panel_g) // 2 and p2[1] == u2,
                "yeni monitörde üst ortada konumlanır (negatif X dahil)")
        # Return to the primary monitor
        uyg.ekran_degistir()
        bekle(0.1)
    finally:
        lc.monitorleri_listele = orijinal_listele

    # 8) Collapses to the notch ~500 ms after the cursor leaves
    p = alan(kok)
    imlec[0] = ((p[0] + p[2]) // 2, (p[1] + p[3]) // 2)
    bekle(0.08)
    imlec[0] = (10, 500)
    bekle(0.25)
    kontrol(uyg.acik, "500 ms dolmadan kapanmaz")
    bekle(0.50)
    kontrol(not uyg.acik and not uyg.kart.winfo_viewable(), "dışarıda ~500 ms sonra çentiğe döner")

    # 9) Pin
    uyg.ac(); uyg.sabit = True
    bekle(0.75)
    kontrol(uyg.acik, "sabitliyken açık kalır")
    uyg.sabit = False

    # 10) Automatic refresh off: an external change to durum.json is not read on its own
    ortak.guncelle("antigravity", {"kaynak": "elle", "bes_saat": {"kalan": 88, "resets_at": time.time() + 3600}})
    ortak.guncelle("claude", {"kaynak": "otomatik", "bes_saat": {"kalan": 44}})
    bekle(2.5)
    kontrol(uyg._arac_ozeti("antigravity", time.time())[0][0] != 88
            and uyg._arac_ozeti("claude", time.time())[0][0] == 78,
            "otomatik durum.json taraması yok (2.5 sn sonra eski değer)")
    kontrol(not uyg.yenileniyor and not uyg.yenileme_notu, "kendiliğinden hiçbir yenileme başlamaz")

    # 11) Bulk Refresh button (panel): three tools at once, in the background
    quota_refresher.codex_sorgula = sahte_codex_basarili
    quota_refresher.claude_sorgula = sahte_claude_basarili
    quota_refresher.antigravity_sorgula = sahte_antigravity_basarili
    uyg.ac(); uyg.sabit = True
    bekle(0.22)
    (yx, yy) = uyg._dugme_konumlari()[0]
    uyg._panel_tik(SimpleNamespace(x=int(yx), y=int(yy)))
    kontrol(uyg.yenileniyor == set(uyg.araclar), "panel Yenile üç aracı birden yenilemeye başlar")
    img_y1 = uyg._son_panel_img.tobytes() if uyg._son_panel_img else b""
    kontrol(bool(img_y1) and uyg._son_panel_img.size == (uyg.panel_g, uyg.panel_y),
            "panelde 3× 'Yenileniyor...' karesi çizilir")
    bekle(0.05)
    img_y2 = uyg._son_panel_img.tobytes() if uyg._son_panel_img else b""
    kontrol(bool(img_y2) and img_y1 != img_y2,
            "yenilemede mavi tarama ve dönen simge piksel düzeyinde canlı akar")
    foto("4_panel_yenileniyor.png", kok)
    son = time.time() + 3
    while uyg.yenileniyor and time.time() < son:
        bekle(0.05)
    img_y_son = uyg._son_panel_img.tobytes() if uyg._son_panel_img else b""
    kontrol(not uyg.yenileniyor and img_y_son != img_y2, "toplu yenileme biter, durum şeridi kalkar")
    bekle(0.05)
    kontrol(uyg._son_panel_img.tobytes() == img_y_son,
            "yenileme bitince tarama ve dönüş sonlanır")
    kontrol(uyg._arac_ozeti("antigravity", time.time())[0][0] == 88
            and uyg._arac_ozeti("claude", time.time())[0][0] == 44, "Yenile sonrası Claude canlı (mock /usage), Antigravity canlı (mock sunucu) okunur")
    c = ortak.oku()["codex"]
    kontrol(c["kaynak"] == "Otomatik (yenilendi)" and c["bes_saat"]["kalan"] == 63.0
            and c["haftalik"]["kalan"] == 69.0 and c["haftalik"]["resets_at"] == 1796133053.0,
            "mock Codex başarısı durum.json'a 'Otomatik (yenilendi)' olarak yazılır")
    kontrol(uyg.yenileme_notu["codex"][1] == lc.YESIL
            and uyg.yenileme_notu["antigravity"][0] == "Antigravity limitleri yenilendi",
            "araç başına yenileme notları")

    # 12) Single Refresh on the detail card: only that tool (mock Codex error -> data is preserved)
    quota_refresher.codex_sorgula = sahte_codex_hatali
    onceki = ortak.oku()["codex"]
    uyg.kart_goster("codex")
    bekle(0.05)
    ya = uyg._yenile_alan
    uyg._kart_tik(SimpleNamespace(x=int((ya[0] + ya[2]) / 2), y=int((ya[1] + ya[3]) / 2)))
    kontrol(uyg.yenileniyor == {"codex"}, "kart Yenile yalnız o aracı yeniler")
    son = time.time() + 3
    while uyg.yenileniyor and time.time() < son:
        bekle(0.05)
    notu, renk = uyg.yenileme_notu["codex"]
    kontrol(notu.startswith("Codex okunamadı, mevcut veri korundu") and renk == lc.AMBER,
            "Codex hatasında kartta sade uyarı")
    kontrol(ortak.oku()["codex"] == onceki, "Codex hatasında mevcut veri silinmez/bozulmaz")
    foto("5_kart_codex_hata.png", kok, uyg.kart)

    # 13) Claude live read error (mock): short warning, durum.json is not corrupted
    def sahte_claude_hatali():
        raise quota_refresher.ClaudeHatasi("zaman aşımı (25 sn)")
    quota_refresher.claude_sorgula = sahte_claude_hatali
    veri2 = ortak.oku(); veri2.pop("claude", None); ortak.yaz(veri2)
    uyg.yenile(["claude"])
    son = time.time() + 3
    while uyg.yenileniyor and time.time() < son:
        bekle(0.05)
    kontrol(uyg.yenileme_notu["claude"][0].startswith("Claude okunamadı, mevcut veri korundu")
            and uyg.yenileme_notu["claude"][1] == lc.AMBER and "claude" not in ortak.oku(),
            "Claude canlı okuma hatasında kısa uyarı, veri bozulmaz")
    quota_refresher.claude_sorgula = gercek_claude_yasak

    # 14) Visual/animation regressions: real Tk geometry, alpha and 3× Pillow frames.
    imlec[0] = (10, 500)
    uyg.kapat()
    bekle(0.22)
    nefes1 = uyg._son_centik_img.tobytes() if uyg._son_centik_img else b""
    bekle(0.35)
    nefes2 = uyg._son_centik_img.tobytes() if uyg._son_centik_img else b""
    kontrol(bool(nefes1) and nefes1 != nefes2, "kapalı çentik vurgusu yavaşça nefes alır")
    kontrol(all(kontrast(r, lc.ARKA) >= 4.5 and kontrast(r, lc.IZ) >= 4.5
                for r in (lc.YAZI, lc.SOLUK, lc.ALT_YAZI, lc.YESIL, lc.AMBER, lc.KIRMIZI)),
            "tüm metin renkleri koyu yüzeylerde yüksek kontrastlı")
    uyg.ac()
    bekle(0.05)
    ara = alan(kok)
    kontrol(uyg.centik_g < ara[2]-ara[0] < uyg.panel_g and uyg._ada_bas is not None,
            "ada 160 ms geçişte ara genişliklerden geçer")
    kontrol(abs((ara[0]+ara[2]) / 2 - (sol+sag) / 2) <= 1, "ada geçişte de ortadan genişler")
    bekle(0.18)
    kontrol(uyg._ada_bas is None and kok.winfo_width() == uyg.panel_g, "ada açılması tam hedefte biter")
    kontrol(uyg._son_panel_img.size == (uyg.panel_g, uyg.panel_y)
            and all(k in uyg._panel_hitboxes for k in ("claude", "codex", "antigravity", "yenile", "sabit", "ekran", "cikis")),
            "3× panel görseli ve tüm etkileşim kutuları eksiksiz")
    uyg.kart_goster("codex")
    bekle(0.04)
    kart_ara = uyg._son_kart_img.tobytes() if uyg._son_kart_img else b""
    kontrol(0 < float(uyg.kart.attributes("-alpha")) < lc.OPAKLIK
            and uyg.kart.winfo_rooty() <= uyg._kart_hedef[1], "kart 130 ms içinde opaklaşır ve aşağı süzülür")
    kontrol(0 < uyg._dolum < 1 and bool(kart_ara), "iki ilerleme çubuğu ara dolumla açılır")
    bekle(0.22)
    kart_son = uyg._son_kart_img.tobytes() if uyg._son_kart_img else b""
    kontrol(uyg._dolum == 1 and uyg._dolum_bas is None and uyg._kart_bas is None
            and abs(float(uyg.kart.attributes("-alpha"))-lc.OPAKLIK) < 0.01
            and kart_ara != kart_son,
            "kart ve çubuklar hedeflerine tamamlanır")
    for arac in uyg.araclar:
        uyg.kart_goster(arac)
        bekle(0.22)
        kontrol(uyg._son_kart_img.size == (uyg.kart_g, uyg.kart_y)
                and "yenile" in uyg._kart_hitboxes
                and "yapistir" not in uyg._kart_hitboxes
                and "duzenle" not in uyg._kart_hitboxes,
                f"{arac} 3× kartı ve yalnız yenile düğme kutusu tam boyutunda")
    p = alan(kok)
    panel_once = uyg._son_panel_img.tobytes()
    cx, cy = uyg._simge_merkez(1)
    imlec[0] = (int(p[0]+cx), int(p[1]+cy))
    bekle(0.24)
    kontrol(uyg._hover_arac == "codex" and uyg._son_panel_img.tobytes() != panel_once,
            "hover edilen araç marka rengiyle vurgulanır")
    uyg.kart_goster("claude")
    bekle(0.03)
    uyg.kart_gizle()
    imlec[0] = (10, 500)
    bekle(0.22)
    kontrol(uyg.kart_arac is None and not uyg.kart.winfo_viewable()
            and uyg._kart_bas is None and uyg._dolum_bas is None,
            "erken gizlenen kartın animasyonları iptal olur, kart geri belirmez")
    uyg.kapat()
    bekle(0.05)
    kontrol(uyg.centik_g < kok.winfo_width() < uyg.panel_g, "kapanırken ada yumuşakça daralır")
    uyg.ac()  # An in-progress collapse can be safely reversed.
    bekle(0.22)
    kontrol(uyg.acik and kok.winfo_width() == uyg.panel_g, "hızlı aç/kapat geçişi son hedefte biter")

    # 15) Live mini summary on the notch (v5 #4)
    t_test = time.time()
    eski_durum = dict(uyg.durum)
    uyg.durum = {"surum": 1}
    kontrol(uyg._centik_ozeti(t_test) == ("LİMİT", lc.VURGU), "veri yokken çentik özeti 'LİMİT'")
    uyg.durum = {
        "surum": 1,
        "claude": {"guncellendi": t_test, "haftalik": {"kalan": 78, "resets_at": t_test + 3600}},
        "codex": {"guncellendi": t_test, "haftalik": {"kalan": 63, "resets_at": t_test + 3600}},
    }
    kontrol(uyg._centik_ozeti(t_test) == ("Codex %63", lc.YESIL), "çentik en düşük kalan aracı gösterir (Codex %63)")
    uyg.durum["claude"] = {"guncellendi": t_test, "haftalik": {"kalan": 0, "resets_at": t_test + 370}}
    kontrol(uyg._centik_ozeti(t_test) == ("Claude 6dk", lc.KIRMIZI),
            "limiti dolan araç çentikte kırmızı geri sayımla gösterilir (Claude 6dk)")
    uyg.kapat()
    bekle(0.22)
    kontrol(metinler_sigiyor(uyg.tuval, uyg.centik_g, uyg.centik_y), "çentik mini özeti (Claude 6dk) taşmaz")

    # 16) Notification on refresh + low-quota warning (v5 #1)
    uyg.bildirim_gizle()
    uyg.durum = {
        "surum": 1,
        "claude": {"guncellendi": t_test, "bes_saat": {"kalan": 25.0, "resets_at": t_test - 2}},
        "codex": {"guncellendi": t_test, "bes_saat": {"kalan": 12.0, "resets_at": t_test + 3600}},
    }
    uyg._onceki_durum = {
        ("claude", "bes_saat"): (25.0, t_test - 2, False),
        ("claude", "haftalik"): (None, None, False),
        ("codex", "bes_saat"): (12.0, t_test + 3600, False),
        ("codex", "haftalik"): (None, None, False),
        ("antigravity", "bes_saat"): (None, None, False),
        ("antigravity", "haftalik"): (None, None, False),
    }
    uyg._bildirim_kontrol(t_test)
    bekle(0.05)
    kontrol(uyg._parlama_bitis > t_test and uyg.bildirim.winfo_viewable()
            and f"{lc.arac_bilgi('claude')['ad']} yenilendi" in uyg._bildirim_metin
            and uyg._bildirim_renk == lc.YESIL,
            "süre dolunca yeşil çentik parlaması + yenilendi bildirimi çıkar")

    uyg.bildirim_gizle()
    uyg._az_uyarildi.clear()
    uyg._bildirim_kontrol(t_test, az_kontrol_araclar=["codex"])
    bekle(0.05)
    kontrol(uyg.bildirim.winfo_viewable() and "Codex limiti azaldı (%12)" in uyg._bildirim_metin
            and uyg._bildirim_renk == lc.AMBER, "kalan <=%15 için amber uyarı şeridi çıkar")
    uyg.bildirim_gizle()
    uyg._bildirim_kontrol(t_test, az_kontrol_araclar=["codex"])
    kontrol(not uyg.bildirim.winfo_viewable(), "aynı düşük limit durumu tekrar tekrar uyarmaz")
    uyg.durum = eski_durum

    # 17) Global keyboard shortcut Alt + X (v5 #3)
    uyg.sabit = False
    uyg.kapat()
    bekle(0.22)
    basili = set()
    uyg._kisayol_aktif = True
    uyg._kisayol_onceki = False
    uyg._tus_basili_fn = lambda vk: vk in basili
    # Ctrl+Alt+X must not open it
    basili.update({0x11, 0x12, 0x58})
    uyg._kisayol_kontrol()
    kontrol(not uyg.acik, "Ctrl+Alt+X paneli yanlışlıkla açmaz")
    basili.clear()
    uyg._kisayol_kontrol()
    # Alt+X must open it; holding it down must not close it again
    basili.update({0x12, 0x58})
    uyg._kisayol_kontrol()
    kontrol(uyg.acik, "Alt+X kapalı paneli açar")
    uyg._kisayol_kontrol()
    kontrol(uyg.acik, "Alt+X basılı tutulunca panel titreşmez")
    # Releasing and pressing again must close it
    basili.clear()
    uyg._kisayol_kontrol()
    basili.update({0x12, 0x58})
    uyg._kisayol_kontrol()
    kontrol(not uyg.acik, "Alt+X açık paneli kapatır")
    basili.clear()
    uyg._kisayol_kontrol()

    # 18) No manual input: the card has only the Refresh hitbox and the app has no editing/pasting
    uyg.ac(); uyg.sabit = True
    bekle(0.22)
    uyg.kart_goster("claude")
    bekle(0.22)
    kontrol("yenile" in uyg._kart_hitboxes
            and "yapistir" not in uyg._kart_hitboxes
            and "duzenle" not in uyg._kart_hitboxes,
            "açılan kartta yalnız 'yenile' hitbox'ı var, 'yapistir' ve 'duzenle' yok")
    kontrol(not hasattr(uyg, "panodan_yapistir") and not hasattr(uyg, "duzenle_ac"),
            "uygulamada panodan_yapistir ve duzenle_ac öznitelikleri yok")
    kontrol(metinler_sigiyor(uyg.kart_tuval, uyg.kart_g, uyg.kart_y), "tek düğmeli kartta metinler taşmaz")

    # 19) Automatic background refresh wiring
    eski_otomatik_acik = uyg.otomatik_acik
    eski_otomatik_bas = uyg._otomatik_baslangic
    eski_otomatik = uyg.otomatik
    eski_yenile = uyg.yenile
    eski_yenileniyor = set(uyg.yenileniyor)
    cagrilan = []
    try:
        kontrol(eski_otomatik.son_deneme("antigravity") is not None
                and eski_otomatik.hata_sayisi("antigravity") == 0
                and eski_otomatik.hata_sayisi("codex") >= 1,
                "yenile ve sonuç alımı OtomatikPlan kayıtlarını günceller")

        uyg.yenile = lambda araclar=None: (cagrilan.append(list(araclar or [])), True)[1]
        uyg.otomatik = SimpleNamespace(vadesi_gelenler=lambda araclar, resetler=None: ["codex"])
        uyg.yenileniyor.clear()

        # (a) With the env var at "0", _otomatik_kontrol starts nothing
        uyg._otomatik_baslangic = time.time() - 61
        uyg._otomatik_kontrol()
        kontrol((not eski_otomatik_acik) and not cagrilan,
                "LIMIT_CUBUGU_OTOMATIK=0 iken _otomatik_kontrol hiçbir şey başlatmaz")

        # (b) With otomatik_acik=True, the startup wait elapsed and a tool due, refresh is called for
        #     that tool only
        uyg.otomatik_acik = True
        uyg._otomatik_baslangic = time.time() - 61
        uyg._otomatik_kontrol()
        kontrol(cagrilan == [["codex"]],
                "otomatik açık ve başlangıç beklemesi dolunca yalnız vadeli araç için yenile çağrılır")

        # With several tools due, only the first one is started
        cagrilan.clear()
        uyg.otomatik = SimpleNamespace(vadesi_gelenler=lambda araclar, resetler=None: ["claude", "codex"])
        uyg._otomatik_kontrol()
        kontrol(cagrilan == [["claude"]],
                "birden fazla vadeli araç varken yalnız ilk araç başlatılır")

        # (c) A running (hung) tool does not block the others, and is not restarted itself
        cagrilan.clear()
        uyg.yenileniyor.add("claude")
        uyg._otomatik_kontrol()
        kontrol(cagrilan == [["codex"]], "bir araç yenilenirken _otomatik_kontrol sıradaki boştaki aracı başlatır")
        uyg.yenileniyor.clear()

        # (d) Starts nothing before 3 s have elapsed
        cagrilan.clear()
        uyg._otomatik_baslangic = time.time() - 1
        uyg._otomatik_kontrol()
        kontrol(not cagrilan, "başlangıçtan 3 sn dolmadan _otomatik_kontrol hiçbir şey başlatmaz")

        # (e) When the panel opens, tools whose last attempt is older than 15 s are refreshed immediately;
        #     never while automatic refresh is off
        son = {"claude": time.time() - 16, "codex": time.time() - 5, "antigravity": None}
        uyg.otomatik = SimpleNamespace(son_deneme=son.get)
        uyg.yenileniyor.clear()
        cagrilan.clear()
        uyg.kapat()
        uyg.ac()
        kontrol(cagrilan == [["claude", "antigravity"]], "panel açılınca eskiyen araçlar hemen yenilenir")
        uyg.otomatik_acik = False
        cagrilan.clear()
        uyg.kapat()
        uyg.ac()
        kontrol(not cagrilan, "otomatik kapalıyken panel açılışı yenileme başlatmaz")

        # (f) When the mouse reaches the bar, the read starts before the panel opens; no repeat while it
        #     stays there
        uyg._fare_ustunde = False
        uyg._fare_izle(True)
        kontrol(not cagrilan, "otomatik kapalıyken farenin gelmesi yenileme başlatmaz")
        uyg.otomatik_acik = True
        uyg._fare_izle(False)
        kontrol(not cagrilan, "fare çubukta değilken yenileme başlamaz")
        uyg._fare_izle(True)
        uyg._fare_izle(True)
        kontrol(cagrilan == [["claude", "antigravity"]], "fare gelince eskiyen araçlar bir kez yenilenir")
        uyg._fare_izle(False)
        son.update(claude=time.time(), antigravity=time.time())
        uyg._fare_izle(True)
        kontrol(len(cagrilan) == 1, "15 sn içinde yeniden gelince okuma tekrarlanmaz")

        # (g) Real polling step: when the mouse reaches the notch, the read starts while the panel
        #     is still closed
        uyg.kapat()
        bekle(0.3)
        son.update(claude=None, antigravity=time.time(), codex=time.time())
        uyg._fare_ustunde = False
        cagrilan.clear()
        x1, y1, x2, y2 = uyg._alan(uyg.kok)
        uyg.kok.winfo_pointerxy = lambda: ((x1 + x2) // 2, (y1 + y2) // 2)
        try:
            uyg._yokla_adim()
            kontrol(cagrilan == [["claude"]] and not uyg.acik,
                    "fare çentiğe gelince okuma panel açılmadan başlar")
        finally:
            del uyg.kok.winfo_pointerxy
            uyg.uzerinde_bas = None
        uyg.otomatik_acik = False
        uyg._fare_ustunde = False
        uyg.kapat()
        bekle(0.22)
        uyg.ac()
        bekle(0.22)
    finally:
        uyg.otomatik_acik = eski_otomatik_acik
        uyg._otomatik_baslangic = eski_otomatik_bas
        uyg.otomatik = eski_otomatik
        uyg.yenile = eski_yenile
        uyg.yenileniyor.clear()
        uyg.yenileniyor.update(eski_yenileniyor)

    # 20) Dynamic tool selection and live change
    kontrol(uyg.araclar == ["claude", "codex", "antigravity"],
            "eski-kullanıcı verisinde başlangıç araçları ['claude', 'codex', 'antigravity']")
    eski_panel_g = uyg.panel_g
    degisti_2 = uyg.araclari_degistir(["claude", "codex"])
    bekle(0.05)
    ozet_2 = uyg._centik_ozeti(time.time())
    kontrol(degisti_2 and uyg.panel_g == eski_panel_g - uyg.simge_adim
            and "antigravity" not in uyg._panel_hitboxes
            and "claude" in uyg._panel_hitboxes and "codex" in uyg._panel_hitboxes
            and isinstance(ozet_2, tuple) and len(ozet_2) == 2,
            "araclari_degistir 2 araca inince panel_g bir simge_adim küçülür, antigravity hitbox'ı kalkar")

    degisti_4 = uyg.araclari_degistir(["claude", "codex", "antigravity", "gemini"])
    bekle(0.05)
    ozet_4 = uyg._centik_ozeti(time.time())
    kontrol(degisti_4 and uyg.panel_g == eski_panel_g + uyg.simge_adim
            and "gemini" in uyg._panel_hitboxes
            and isinstance(ozet_4, tuple) and len(ozet_4) == 2,
            "kayıt dışı araç (gemini) eklenince panel_g büyür, gemini hitbox'ı ve çentik özeti hatasız çalışır")

    eski_sec = lc.first_run_setup.sec
    eski_kaydet = lc.tool_selection.secimi_kaydet
    eski_bildirim = uyg.bildirim_goster
    eski_yenile_20 = uyg.yenile
    sag_yenile_cagrilari = []
    try:
        lc.first_run_setup.sec = lambda ana=None, baglayicilar_listesi=None, onceki=None: ["codex"]
        uyg.yenile = lambda araclar=None: (sag_yenile_cagrilari.append(list(araclar) if araclar is not None else None), True)[1]
        uyg._sag_tik(None)
        bekle(0.05)
        kontrol(uyg.araclar == ["codex"]
                and ortak.oku().get("araclar") == ["codex"]
                and not sag_yenile_cagrilari,
                "_sag_tik seçimi uygular, durum.json'a yazar ve mevcut araç için yenile çağırmaz")

        lc.first_run_setup.sec = lambda ana=None, baglayicilar_listesi=None, onceki=None: None
        uyg._sag_tik(None)
        bekle(0.05)
        kontrol(uyg.araclar == ["codex"], "_sag_tik vazgeçilince (None) araç listesi değişmez")

        sec_cagri = [0]
        sec_aninda_acik = []

        def sahte_sec_yeniden(ana=None, baglayicilar_listesi=None, onceki=None):
            sec_cagri[0] += 1
            sec_aninda_acik.append(uyg._secim_acik)
            uyg._sag_tik(None)
            return None

        lc.first_run_setup.sec = sahte_sec_yeniden
        uyg._sag_tik(None)
        bekle(0.05)
        kontrol(sec_cagri[0] == 1 and sec_aninda_acik == [True] and not uyg._secim_acik,
                "_sag_tik yeniden girişi engeller, sec çağrısında _secim_acik True ve dönüşte False")

        yakalanan_bildirimler = []
        lc.first_run_setup.sec = lambda ana=None, baglayicilar_listesi=None, onceki=None: ["claude", "codex"]
        lc.tool_selection.secimi_kaydet = lambda kimlikler: False
        uyg.bildirim_goster = lambda metin, renk=lc.YESIL, sure_sn=4.0: yakalanan_bildirimler.append((metin, renk, sure_sn))
        uyg._sag_tik(None)
        bekle(0.05)
        kontrol(len(yakalanan_bildirimler) == 1
                and "kaydedilemedi" in yakalanan_bildirimler[0][0].lower()
                and yakalanan_bildirimler[0][1] == lc.AMBER
                and uyg.araclar == ["claude", "codex"],
                "_sag_tik kaydetme başarısız olunca amber bildirim gösterir ve canlı listeyi yine günceller")
    finally:
        lc.first_run_setup.sec = eski_sec
        lc.tool_selection.secimi_kaydet = eski_kaydet
        uyg.bildirim_goster = eski_bildirim
        uyg.yenile = eski_yenile_20
        uyg.araclari_degistir(["claude", "codex", "antigravity"])
        bekle(0.05)

    # 21) Copilot source label ("Otomatik (gh)") and custom window titles
    onceki_araclar_21 = list(uyg.araclar)
    orijinal_kart_gorseli = lc.gm.kart_gorseli
    yakalanan_kart = []

    def sahte_kart_gorseli(*args, **kwargs):
        yakalanan_kart.append((args, kwargs))
        return orijinal_kart_gorseli(*args, **kwargs)

    try:
        ortak.guncelle(
            "copilot",
            {
                "kaynak": "Otomatik (gh)",
                "bes_saat": {"kalan": 99.7, "resets_at": time.time() + 5 * 86400},
                "etiketler": {"bes_saat": "Sohbet · aylık"},
            },
        )
        uyg.durum = ortak.oku()
        uyg.araclari_degistir(onceki_araclar_21 + ["copilot"])
        bekle(0.05)
        lc.gm.kart_gorseli = sahte_kart_gorseli
        uyg._kart_ciz("copilot")
        kontrol(len(yakalanan_kart) >= 1, "Copilot kartı çiziminde kart_gorseli çağrılır")
        if yakalanan_kart:
            k_args, k_kwargs = yakalanan_kart[-1]
            k_etiket = k_args[4]
            kontrol(
                isinstance(k_etiket, tuple)
                and k_etiket[0].startswith("Otomatik (gh)")
                and k_etiket[1] == lc.YESIL,
                "Copilot 'Otomatik (gh)' kaynağı yeşil otomatik etiketiyle gösterilir",
            )
            kontrol(
                k_kwargs.get("bes_baslik") == "Sohbet · aylık"
                and k_kwargs.get("hft_baslik") == "Başka limit yok",
                "Copilot kartında özel bes_baslik ve eksik haftalık için 'Başka limit yok' kullanılır",
            )
    finally:
        lc.gm.kart_gorseli = orijinal_kart_gorseli
        temiz_durum = ortak.oku()
        temiz_durum.pop("copilot", None)
        ortak.yaz(temiz_durum)
        uyg.durum = ortak.oku()
        uyg.araclari_degistir(onceki_araclar_21)
        bekle(0.05)

    # 22) Parallel refresh: a slow tool does not block a fast one
    eski_yenile_fn = uyg.yenile_fn

    def sahte_paralel_yenile(kimlik):
        if kimlik == "yavas":
            time.sleep(1.5)
            return (True, "ok")
        if kimlik == "hizli":
            return (True, "ok")
        return (False, "beklenmeyen")

    try:
        uyg.yenile_fn = sahte_paralel_yenile
        uyg.yenile(["yavas", "hizli"])
        bas = time.time()
        while "hizli" in uyg.yenileniyor and time.time() < bas + 0.5:
            bekle(0.05)
        kontrol("hizli" not in uyg.yenileniyor and "yavas" in uyg.yenileniyor,
                "paralel yenilemede hızlı araç 0.5 sn içinde biter, yavaş hâlâ yenileniyor olur")
        while ("hizli" in uyg.yenileniyor or "yavas" in uyg.yenileniyor) and time.time() < bas + 2.5:
            bekle(0.05)
        kontrol("hizli" not in uyg.yenileniyor and "yavas" not in uyg.yenileniyor,
                "paralel yenilemede 2.5 sn içinde iki araç da biter")
    finally:
        uyg.yenile_fn = eski_yenile_fn

    # 23) Antigravity live process watching (_antigravity_izle) and the diger_gruplar line on the card
    eski_ag_otomatik = uyg.otomatik_acik
    eski_ag_yenile = uyg.yenile
    eski_ag_yenileniyor = set(uyg.yenileniyor)
    eski_ag_araclar = list(uyg.araclar)
    eski_ag_pid = uyg._ag_son_pid
    eski_ag_kontrol = uyg._ag_son_kontrol
    eski_ag_okuma = uyg._ag_son_okuma
    eski_pid_fn_var = hasattr(quota_refresher, "antigravity_canli_pid")
    eski_pid_fn = getattr(quota_refresher, "antigravity_canli_pid", None)
    eski_ag_durum = dict(uyg.durum)
    eski_ag_notlar = dict(uyg.yenileme_notu)
    eski_ag_kart_gorseli = lc.gm.kart_gorseli
    try:
        ag_cagrilan = []
        pid_deger = [1234]
        pid_cagri = [0]

        def sahte_ag_pid():
            pid_cagri[0] += 1
            return pid_deger[0]

        quota_refresher.antigravity_canli_pid = sahte_ag_pid
        uyg.yenile = lambda araclar=None: (ag_cagrilan.append(list(araclar or [])), True)[1]
        uyg.yenileniyor.clear()
        uyg.otomatik_acik = True
        uyg._ag_son_pid = None
        uyg._ag_son_kontrol = 0.0
        uyg._ag_son_okuma = 0.0

        t = 10000.0
        uyg._antigravity_izle(simdi=t)
        kontrol(ag_cagrilan == [["antigravity"]],
                "_antigravity_izle yeni pid (1234) görünce yenile(['antigravity']) çağırır")

        onceki_cagri_sayisi = pid_cagri[0]
        ag_cagrilan.clear()
        uyg._antigravity_izle(simdi=t + 2)
        kontrol(not ag_cagrilan and pid_cagri[0] == onceki_cagri_sayisi,
                "_antigravity_izle 5 sn dolmadan (t+2) kontrol etmez")

        ag_cagrilan.clear()
        uyg._antigravity_izle(simdi=t + 10)
        kontrol(not ag_cagrilan and pid_cagri[0] == onceki_cagri_sayisi + 1,
                "_antigravity_izle aynı pid ile t+10'da yeniden yenile çağırmaz")

        ag_cagrilan.clear()
        uyg._antigravity_izle(simdi=t + 70)
        kontrol(ag_cagrilan == [["antigravity"]],
                "_antigravity_izle aynı pid ile 60 sn dolunca (t+70) yenile çağırır")

        ag_cagrilan.clear()
        pid_deger[0] = 5678
        uyg._antigravity_izle(simdi=t + 76)
        kontrol(ag_cagrilan == [["antigravity"]],
                "_antigravity_izle pid 5678'e değişince hemen yenile çağırır")

        ag_cagrilan.clear()
        pid_deger[0] = None
        uyg._antigravity_izle(simdi=t + 82)
        kontrol(not ag_cagrilan and uyg._ag_son_pid is None,
                "_antigravity_izle pid None iken yenile çağırmaz")

        ag_cagrilan.clear()
        pid_deger[0] = 9999
        uyg.otomatik_acik = False
        uyg._antigravity_izle(simdi=t + 150)
        kontrol(not ag_cagrilan,
                "_antigravity_izle otomatik kapalıyken hiç yenile çağırmaz")

        ag_cagrilan.clear()
        uyg.otomatik_acik = True
        uyg.araclar = [a for a in eski_ag_araclar if a != "antigravity"]
        uyg._antigravity_izle(simdi=t + 220)
        kontrol(not ag_cagrilan,
                "_antigravity_izle 'antigravity' listede değilken yenile çağırmaz")
        uyg.araclar = list(eski_ag_araclar)

        yakalanan_ag_kart = []

        def sahte_ag_kart_gorseli(*args, **kwargs):
            yakalanan_ag_kart.append((args, kwargs))
            return eski_ag_kart_gorseli(*args, **kwargs)

        ag_bolum = dict(uyg.durum.get("antigravity") or {})
        ag_bolum["diger_gruplar"] = {"Claude/GPT": {"bes_saat": 13.6, "haftalik": 56.8}}
        uyg.durum = dict(uyg.durum)
        uyg.durum["antigravity"] = ag_bolum
        uyg.yenileme_notu.pop("antigravity", None)
        lc.gm.kart_gorseli = sahte_ag_kart_gorseli
        uyg._kart_ciz("antigravity")
        kontrol(
            bool(yakalanan_ag_kart)
            and "Claude/GPT: 5 saatlik %14 · haftalık %57" in yakalanan_ag_kart[-1][1].get("not_metni", "")
            and yakalanan_ag_kart[-1][1].get("not_renk") == lc.SOLUK,
            "Antigravity kartında yenileme notu boşken diger_gruplar SOLUK not satırında gösterilir",
        )

        uyg.yenileme_notu["antigravity"] = ("Yenileniyor...", lc.SOLUK)
        uyg._kart_ciz("antigravity")
        kontrol(
            yakalanan_ag_kart[-1][1].get("not_metni") == "Yenileniyor...",
            "Antigravity kartında yenileme notu varsa diger_gruplar yerine öncelikli kalır",
        )
    finally:
        lc.gm.kart_gorseli = eski_ag_kart_gorseli
        if eski_pid_fn_var:
            quota_refresher.antigravity_canli_pid = eski_pid_fn
        elif hasattr(quota_refresher, "antigravity_canli_pid"):
            delattr(quota_refresher, "antigravity_canli_pid")
        uyg.otomatik_acik = eski_ag_otomatik
        uyg.yenile = eski_ag_yenile
        uyg.yenileniyor.clear()
        uyg.yenileniyor.update(eski_ag_yenileniyor)
        uyg.araclar = eski_ag_araclar
        uyg._ag_son_pid = eski_ag_pid
        uyg._ag_son_kontrol = eski_ag_kontrol
        uyg._ag_son_okuma = eski_ag_okuma
        uyg.durum = eski_ag_durum
        uyg.yenileme_notu = eski_ag_notlar

    # 24) Notch 5 s rotation, per-tool color transition, critical lock and right-click setting
    eski_d_durum = dict(uyg.durum)
    eski_d_araclar = list(uyg.araclar)
    eski_d_disk = ortak.oku()
    eski_d_centik_gorseli = lc.gm.centik_gorseli
    try:
        t24 = time.time()
        uyg.araclari_degistir(["claude", "codex", "antigravity"])
        uyg.sabit = False
        uyg.kapat()
        bekle(0.22)

        # (a) 5 s rotation + per-tool status color + wrap-around
        uyg.durum = {
            "surum": 1,
            "claude": {"guncellendi": t24, "haftalik": {"kalan": 82, "resets_at": t24 + 3600}},
            "codex": {"guncellendi": t24, "haftalik": {"kalan": 31, "resets_at": t24 + 3600}},
            "antigravity": {"guncellendi": t24, "haftalik": {"kalan": 94, "resets_at": t24 + 3600}},
        }
        uyg._centik_dongu_sifirla()
        kontrol(uyg._centik_durumu(t24, saat=100.0) == ("Claude %82", lc.YESIL, 0),
                "çentik döngüsü t=0 sn'de Claude %82 (yeşil, nokta 0)")
        kontrol(uyg._centik_durumu(t24, saat=104.9) == ("Claude %82", lc.YESIL, 0),
                "çentik döngüsü 5 sn dolmadan araç değiştirmez")
        kontrol(uyg._centik_durumu(t24, saat=105.0) == ("Codex %31", lc.AMBER, 1),
                "çentik döngüsü t=5 sn'de Codex %31 (amber, nokta 1)")
        kontrol(uyg._centik_durumu(t24, saat=110.0) == ("AGY %94", lc.YESIL, 2),
                "çentik döngüsü t=10 sn'de AGY %94 (yeşil, nokta 2)")
        kontrol(uyg._centik_durumu(t24, saat=115.0) == ("Claude %82", lc.YESIL, 0),
                "çentik döngüsü t=15 sn'de başa sarar (Claude %82)")

        # 17% (>=15 threshold, <20 red): does not enter the critical lock; turns red when its turn comes
        uyg.durum["codex"] = {"guncellendi": t24, "haftalik": {"kalan": 17, "resets_at": t24 + 3600}}
        uyg._centik_dongu_sifirla()
        kontrol(uyg._centik_durumu(t24, saat=120.0) == ("Claude %82", lc.YESIL, 0)
                and uyg._centik_durumu(t24, saat=125.0) == ("Codex %17", lc.KIRMIZI, 1)
                and uyg._centik_durumu(t24, saat=130.0) == ("AGY %94", lc.YESIL, 2),
                "%15-%19 arası araç kilitlemez, sırası gelince kırmızı vurgulanır")

        # (b) Skipping a tool with no data, single data point, zero data
        uyg.durum = {
            "surum": 1,
            "claude": {"guncellendi": t24, "haftalik": {"kalan": 82, "resets_at": t24 + 3600}},
            "antigravity": {"guncellendi": t24, "haftalik": {"kalan": 94, "resets_at": t24 + 3600}},
        }
        uyg._centik_dongu_sifirla()
        kontrol(uyg._centik_durumu(t24, saat=200.0) == ("Claude %82", lc.YESIL, 0)
                and uyg._centik_durumu(t24, saat=205.0) == ("AGY %94", lc.YESIL, 2)
                and uyg._centik_durumu(t24, saat=210.0) == ("Claude %82", lc.YESIL, 0),
                "verisi olmayan Codex atlanır, aktif_nokta gerçek dizinde (0 -> 2 -> 0) kalır")

        uyg.durum = {
            "surum": 1,
            "codex": {"guncellendi": t24, "haftalik": {"kalan": 42, "resets_at": t24 + 3600}},
        }
        uyg._centik_dongu_sifirla()
        kontrol(uyg._centik_gecis_durumu(t24, saat=220.0) == ("Codex %42", lc.AMBER, 1, None, 1.0)
                and uyg._centik_gecis_durumu(t24, saat=225.1) == ("Codex %42", lc.AMBER, 1, None, 1.0),
                "tek araçta veri varken geçişsiz sabit gösterilir")

        uyg.durum = {"surum": 1}
        uyg._centik_dongu_sifirla()
        kontrol(uyg._centik_durumu(t24, saat=240.0) == (i18n.t("centik_bos"), lc.VURGU, None)
                and uyg._centik_gecis_durumu(t24, saat=240.0) == (i18n.t("centik_bos"), lc.VURGU, None, None, 1.0),
                "hiç veri yokken centik_bos, VURGU ve aktif_nokta=None döner")

        # (c) Critical lock: 0% exhausted (reset in the future), <15%, priority order and resuming after
        #     the critical state ends
        uyg.durum = {
            "surum": 1,
            "claude": {"guncellendi": t24, "haftalik": {"kalan": 0, "resets_at": t24 + 370}},
            "codex": {"guncellendi": t24, "haftalik": {"kalan": 31, "resets_at": t24 + 3600}},
            "antigravity": {"guncellendi": t24, "haftalik": {"kalan": 94, "resets_at": t24 + 3600}},
        }
        uyg._centik_dongu_sifirla()
        kontrol(uyg._centik_durumu(t24, saat=300.0) == ("Claude 6dk", lc.KIRMIZI, 0)
                and uyg._centik_durumu(t24, saat=306.0) == ("Claude 6dk", lc.KIRMIZI, 0),
                "0% dolmuş araç çentiği kırmızı geri sayıma kilitler (döngü durur)")

        uyg.durum["codex"] = {"guncellendi": t24, "haftalik": {"kalan": 0, "resets_at": t24 + 190}}
        kontrol(uyg._centik_durumu(t24, saat=310.0) == ("Codex 3dk", lc.KIRMIZI, 1),
                "iki dolmuş araçta daha kısa resetli olan önceliklidir")

        uyg.durum = {
            "surum": 1,
            "claude": {"guncellendi": t24, "haftalik": {"kalan": 82, "resets_at": t24 + 3600}},
            "codex": {"guncellendi": t24, "haftalik": {"kalan": 12, "resets_at": t24 + 3600}},
            "antigravity": {"guncellendi": t24, "haftalik": {"kalan": 94, "resets_at": t24 + 3600}},
        }
        uyg._centik_dongu_sifirla()
        kontrol(uyg._centik_durumu(t24, saat=320.0) == ("Codex %12", lc.KIRMIZI, 1)
                and uyg._centik_durumu(t24, saat=326.0) == ("Codex %12", lc.KIRMIZI, 1),
                "%15 altı kritik araç çentiği kırmızıya kilitler")

        uyg.durum["codex"] = {"guncellendi": t24, "haftalik": {"kalan": 65, "resets_at": t24 + 3600}}
        kontrol(uyg._centik_durumu(t24, saat=330.0) == ("Claude %82", lc.YESIL, 0)
                and uyg._centik_durumu(t24, saat=335.0) == ("Codex %65", lc.YESIL, 1)
                and uyg._centik_durumu(t24, saat=340.0) == ("AGY %94", lc.YESIL, 2),
                "kritik durum geçince 5 sn sırayla döngü yeniden başlar")

        # (d) Smooth 0.35 s transition interpolation (gecis_t, onceki_metin, color blend) and the
        #     centik_gorseli contract
        uyg.durum = {
            "surum": 1,
            "claude": {"guncellendi": t24, "haftalik": {"kalan": 82, "resets_at": t24 + 3600}},
            "codex": {"guncellendi": t24, "haftalik": {"kalan": 31, "resets_at": t24 + 3600}},
            "antigravity": {"guncellendi": t24, "haftalik": {"kalan": 94, "resets_at": t24 + 3600}},
        }
        uyg._centik_dongu_sifirla()
        g0 = uyg._centik_gecis_durumu(t24, saat=400.0)
        g_ara = uyg._centik_gecis_durumu(t24, saat=405.15)
        beklenen_t = lc.ease_out(0.15 / lc.CENTIK_GECIS_SN)
        beklenen_renk = lc.renk_karistir(lc.YESIL, lc.AMBER, beklenen_t)
        g_son = uyg._centik_gecis_durumu(t24, saat=405.40)
        kontrol(g0 == ("Claude %82", lc.YESIL, 0, None, 1.0)
                and g_ara[0] == "Codex %31"
                and g_ara[1] == beklenen_renk
                and g_ara[1] not in (lc.YESIL, lc.AMBER)
                and g_ara[2] == 1
                and g_ara[3] == "Claude %82"
                and 0.0 < g_ara[4] < 1.0
                and abs(g_ara[4] - beklenen_t) < 1e-6
                and g_son == ("Codex %31", lc.AMBER, 1, None, 1.0),
                "0.35 sn geçişte gecis_t (0..1), onceki_metin ve yeşil->amber renk karışımı doğru hesaplanır")

        yakalanan_cizim = []

        def sahte_centik_gorseli(*args, **kwargs):
            yakalanan_cizim.append((args, kwargs))
            return eski_d_centik_gorseli(*args, **kwargs)

        lc.gm.centik_gorseli = sahte_centik_gorseli
        uyg._centik_dongu_sifirla()
        uyg._parlama_bitis = 0.0
        uyg._centik_ciz(simdi=t24, saat=500.0)
        uyg._centik_ciz(simdi=t24, saat=505.15)
        uyg._centik_ciz(simdi=t24, saat=505.40)
        kontrol(len(yakalanan_cizim) >= 3
                and yakalanan_cizim[-3][1].get("aktif_nokta") == 0
                and yakalanan_cizim[-3][1].get("onceki_metin") is None
                and yakalanan_cizim[-3][1].get("gecis_t") == 1.0
                and yakalanan_cizim[-2][1].get("aktif_nokta") == 1
                and yakalanan_cizim[-2][1].get("onceki_metin") == "Claude %82"
                and 0.0 < yakalanan_cizim[-2][1].get("gecis_t", 0.0) < 1.0
                and yakalanan_cizim[-2][1].get("vurgu_renk") == beklenen_renk
                and yakalanan_cizim[-1][1].get("aktif_nokta") == 1
                and yakalanan_cizim[-1][1].get("onceki_metin") is None
                and yakalanan_cizim[-1][1].get("gecis_t") == 1.0
                and yakalanan_cizim[-1][1].get("vurgu_renk") == lc.AMBER,
                "_centik_ciz aktif_nokta, onceki_metin, gecis_t ve karışık vurgu_renk ile centik_gorseli çağırır")

        # (e) centik_dongu setting (off/on), persistence, defensive bool conversion and TR/EN language keys
        uyg.durum["centik_dongu"] = 0
        kontrol(not uyg._centik_dongu_acik(), "centik_dongu bool olmayan değerde (0) savunmacı False olur")
        uyg.durum["centik_dongu"] = 1
        kontrol(uyg._centik_dongu_acik(), "centik_dongu bool olmayan değerde (1) savunmacı True olur")

        uyg.centik_dongu_ayarla(False)
        kontrol(uyg.durum.get("centik_dongu") is False
                and ortak.oku().get("centik_dongu") is False
                and uyg._centik_durumu(t24, saat=600.0) == ("Codex %31", lc.AMBER, 1)
                and uyg._centik_durumu(t24, saat=605.0) == ("Codex %31", lc.AMBER, 1)
                and uyg._centik_durumu(t24, saat=610.0) == ("Codex %31", lc.AMBER, 1),
                "centik_dongu=False durum.json'a kaydedilir ve klasik en düşük araç moduna döner")

        uyg.centik_dongu_ayarla(True)
        kontrol(uyg.durum.get("centik_dongu") is True
                and ortak.oku().get("centik_dongu") is True
                and uyg._centik_durumu(t24, saat=700.0) == ("Claude %82", lc.YESIL, 0)
                and uyg._centik_durumu(t24, saat=705.0) == ("Codex %31", lc.AMBER, 1),
                "centik_dongu=True durum.json'a kaydedilir ve 5 sn döngü tekrar açılır")

        kontrol(i18n.METINLER["tr"].get("menu_centik_dongu") == "Çentikte sırayla göster"
                and i18n.METINLER["en"].get("menu_centik_dongu") == "Cycle tools in notch",
                "i18n.py TR ve EN menu_centik_dongu anahtarları eksiksiz")
    finally:
        lc.gm.centik_gorseli = eski_d_centik_gorseli
        ortak.yaz(eski_d_disk)
        uyg.durum = eski_d_durum
        uyg.araclari_degistir(eski_d_araclar)
        uyg._centik_dongu_sifirla()
        bekle(0.05)

    # 25) Notch color separation: dots show the 5-hour quota, the bottom line (vurgu_renk)
    #     the weekly one
    eski_r_durum = dict(uyg.durum)
    eski_r_araclar = list(uyg.araclar)
    eski_r_parlama = uyg._parlama_bitis
    eski_r_centik_gorseli = lc.gm.centik_gorseli
    try:
        t25 = time.time()
        uyg.araclari_degistir(["claude", "codex", "antigravity"])
        uyg.sabit = False
        uyg.kapat()
        bekle(0.22)
        uyg._parlama_bitis = 0.0

        yakalanan_r = []

        def sahte_centik_gorseli_r(*args, **kwargs):
            yakalanan_r.append((args, kwargs))
            return eski_r_centik_gorseli(*args, **kwargs)

        lc.gm.centik_gorseli = sahte_centik_gorseli_r

        # (a) 5-hour low (10%) + weekly high (80%) -> critical lock, dot KIRMIZI, bottom line YESIL
        uyg.durum = {
            "surum": 1,
            "claude": {
                "guncellendi": t25, "haftalik": {"kalan": 80, "resets_at": t25 + 3600},
                "bes_saat": {"kalan": 10, "resets_at": t25 + 86400},
            },
            "codex": {
                "guncellendi": t25, "haftalik": {"kalan": 70, "resets_at": t25 + 3600},
                "bes_saat": {"kalan": 75, "resets_at": t25 + 86400},
            },
            "antigravity": {
                "guncellendi": t25, "haftalik": {"kalan": 90, "resets_at": t25 + 3600},
                "bes_saat": {"kalan": 95, "resets_at": t25 + 86400},
            },
        }
        uyg._centik_dongu_sifirla()
        yakalanan_r.clear()
        uyg._centik_ciz(simdi=t25, saat=800.0)
        uyg._centik_ciz(simdi=t25, saat=806.0)
        r_args, r_kwargs = yakalanan_r[-1]
        kontrol(
            uyg._centik_durumu(t25, saat=806.0) == ("Claude %10", lc.YESIL, 0)
            and r_args[2] == [lc.KIRMIZI, lc.YESIL, lc.YESIL]
            and r_args[3] == "Claude %10"
            and r_kwargs.get("vurgu_renk") == lc.YESIL
            and r_kwargs.get("aktif_nokta") == 0,
            "5 saatlik %10 + haftalık %80: kritik kilitte nokta KIRMIZI, alt çizgi YESIL",
        )

        # (b) weekly low (10%) + 5-hour high (80%) -> critical lock, dot YESIL, bottom line KIRMIZI
        uyg.durum["claude"] = {
            "guncellendi": t25, "haftalik": {"kalan": 10, "resets_at": t25 + 3600},
            "bes_saat": {"kalan": 80, "resets_at": t25 + 86400},
        }
        uyg._centik_dongu_sifirla()
        yakalanan_r.clear()
        uyg._centik_ciz(simdi=t25, saat=820.0)
        r_args, r_kwargs = yakalanan_r[-1]
        kontrol(
            uyg._centik_durumu(t25, saat=826.0) == ("Claude %10", lc.KIRMIZI, 0)
            and r_args[2] == [lc.YESIL, lc.YESIL, lc.YESIL]
            and r_args[3] == "Claude %10"
            and r_kwargs.get("vurgu_renk") == lc.KIRMIZI
            and r_kwargs.get("aktif_nokta") == 0,
            "haftalık %10 + 5 saatlik %80: kritik kilitte nokta YESIL, alt çizgi KIRMIZI",
        )

        # (c) Multi-tool 5 s rotation: dots show each tool's 5-hour color, the bottom line rotates/blends
        #     the weekly color
        uyg.durum = {
            "surum": 1,
            "claude": {
                "guncellendi": t25, "haftalik": {"kalan": 82, "resets_at": t25 + 3600},    # YESIL
                "bes_saat": {"kalan": 30, "resets_at": t25 + 86400},   # AMBER
            },
            "codex": {
                "guncellendi": t25, "haftalik": {"kalan": 35, "resets_at": t25 + 3600},    # AMBER
                "bes_saat": {"kalan": 85, "resets_at": t25 + 86400},   # YESIL
            },
            "antigravity": {
                "guncellendi": t25, "haftalik": {"kalan": 18, "resets_at": t25 + 3600},    # KIRMIZI (>=15, no critical lock)
                "bes_saat": {"kalan": 17, "resets_at": t25 + 86400},   # KIRMIZI
            },
        }
        uyg._centik_dongu_sifirla()
        yakalanan_r.clear()
        uyg._centik_ciz(simdi=t25, saat=900.0)
        uyg._centik_ciz(simdi=t25, saat=905.15)
        uyg._centik_ciz(simdi=t25, saat=905.40)
        uyg._centik_ciz(simdi=t25, saat=910.40)
        beklenen_noktalar = [lc.AMBER, lc.YESIL, lc.KIRMIZI]
        beklenen_ara_t = lc.ease_out(0.15 / lc.CENTIK_GECIS_SN)
        beklenen_ara_renk = lc.renk_karistir(lc.YESIL, lc.AMBER, beklenen_ara_t)
        kontrol(
            len(yakalanan_r) == 4
            and all(c[0][2] == beklenen_noktalar for c in yakalanan_r)
            and yakalanan_r[0][1].get("vurgu_renk") == lc.YESIL
            and yakalanan_r[0][1].get("aktif_nokta") == 0
            and yakalanan_r[1][1].get("vurgu_renk") == beklenen_ara_renk
            and yakalanan_r[1][1].get("aktif_nokta") == 1
            and yakalanan_r[2][1].get("vurgu_renk") == lc.AMBER
            and yakalanan_r[2][1].get("aktif_nokta") == 1
            and yakalanan_r[3][1].get("vurgu_renk") == lc.KIRMIZI
            and yakalanan_r[3][1].get("aktif_nokta") == 2,
            "çoklu araç 5 sn döngüsünde noktalar 5 saatlik, alt çizgi haftalık renkler arasında geçer",
        )

        # (d) Missing 5-hour (None) + haftalik=80 -> dot GRI, bottom line YESIL
        uyg.durum = {
            "surum": 1,
            "claude": {"guncellendi": t25, "haftalik": {"kalan": 80, "resets_at": t25 + 3600}},
        }
        uyg._centik_dongu_sifirla()
        yakalanan_r.clear()
        uyg._centik_ciz(simdi=t25, saat=950.0)
        r_args, r_kwargs = yakalanan_r[-1]
        kontrol(
            r_args[2] == [lc.GRI, lc.GRI, lc.GRI]
            and r_kwargs.get("vurgu_renk") == lc.YESIL
            and r_args[3] == "Claude %80",
            "eksik 5 saatlik + haftalik=80: nokta GRI, alt çizgi YESIL",
        )

        # (e) Missing haftalik (None) + bes_saat=80 -> dot YESIL, bottom line GRI
        uyg.durum = {
            "surum": 1,
            "claude": {"guncellendi": t25, "bes_saat": {"kalan": 80, "resets_at": t25 + 86400}},
        }
        uyg._centik_dongu_sifirla()
        yakalanan_r.clear()
        uyg._centik_ciz(simdi=t25, saat=960.0)
        r_args, r_kwargs = yakalanan_r[-1]
        kontrol(
            r_args[2] == [lc.YESIL, lc.GRI, lc.GRI]
            and r_kwargs.get("vurgu_renk") == lc.GRI
            and r_args[3] == "Claude %80",
            "eksik haftalik + bes_saat=80: nokta YESIL, alt çizgi GRI",
        )

        # (f) Exhausted 5-hour (0%, reset in the future) + haftalik=60 -> critical lock, dot KIRMIZI,
        #     bottom line YESIL
        uyg.durum = {
            "surum": 1,
            "claude": {
                "guncellendi": t25, "haftalik": {"kalan": 60, "resets_at": t25 + 3600},
                "bes_saat": {"kalan": 0, "resets_at": t25 + 370},
            },
            "codex": {
                "guncellendi": t25, "haftalik": {"kalan": 75, "resets_at": t25 + 3600},
                "bes_saat": {"kalan": 80, "resets_at": t25 + 86400},
            },
        }
        uyg._centik_dongu_sifirla()
        yakalanan_r.clear()
        uyg._centik_ciz(simdi=t25, saat=970.0)
        r_args, r_kwargs = yakalanan_r[-1]
        kontrol(
            uyg._centik_durumu(t25, saat=976.0) == ("Claude 6dk", lc.YESIL, 0)
            and r_args[2] == [lc.KIRMIZI, lc.YESIL, lc.GRI]
            and r_args[3] == "Claude 6dk"
            and r_kwargs.get("vurgu_renk") == lc.YESIL
            and r_kwargs.get("aktif_nokta") == 0,
            "dolmuş 5 saatlik + haftalik=60: kritik kilitte nokta KIRMIZI, alt çizgi YESIL",
        )

        # (g) Exhausted haftalik (0%, reset in the future) + bes_saat=60 -> critical lock, dot YESIL,
        #     bottom line KIRMIZI
        uyg.durum = {
            "surum": 1,
            "claude": {
                "guncellendi": t25, "haftalik": {"kalan": 0, "resets_at": t25 + 370},
                "bes_saat": {"kalan": 60, "resets_at": t25 + 86400},
            },
            "codex": {
                "guncellendi": t25, "haftalik": {"kalan": 75, "resets_at": t25 + 3600},
                "bes_saat": {"kalan": 80, "resets_at": t25 + 86400},
            },
        }
        uyg._centik_dongu_sifirla()
        yakalanan_r.clear()
        uyg._centik_ciz(simdi=t25, saat=980.0)
        r_args, r_kwargs = yakalanan_r[-1]
        kontrol(
            uyg._centik_durumu(t25, saat=986.0) == ("Claude 6dk", lc.KIRMIZI, 0)
            and r_args[2] == [lc.YESIL, lc.YESIL, lc.GRI]
            and r_args[3] == "Claude 6dk"
            and r_kwargs.get("vurgu_renk") == lc.KIRMIZI
            and r_kwargs.get("aktif_nokta") == 0,
            "dolmuş haftalik + bes_saat=60: kritik kilitte nokta YESIL, alt çizgi KIRMIZI",
        )

        # (h) The refresh flash (parliyor) forces the bottom line to YESIL; empty data gives
        #     VURGU + GRI dots
        uyg._parlama_bitis = t25 + 3.0
        yakalanan_r.clear()
        uyg._centik_ciz(simdi=t25, saat=990.0)
        r_args, r_kwargs = yakalanan_r[-1]
        kontrol(
            r_kwargs.get("vurgu_renk") == lc.YESIL
            and r_args[2] == [lc.YESIL, lc.YESIL, lc.GRI],
            "parlama (parliyor) aktifken alt çizgi YESIL olur, noktalar 5 saatlik rengini korur",
        )

        uyg._parlama_bitis = 0.0
        uyg.durum = {"surum": 1}
        uyg._centik_dongu_sifirla()
        yakalanan_r.clear()
        uyg._centik_ciz(simdi=t25, saat=1000.0)
        r_args, r_kwargs = yakalanan_r[-1]
        kontrol(
            r_args[2] == [lc.GRI, lc.GRI, lc.GRI]
            and r_args[3] == i18n.t("centik_bos")
            and r_kwargs.get("vurgu_renk") == lc.VURGU
            and r_kwargs.get("aktif_nokta") is None,
            "veri yokken alt çizgi VURGU ve tüm noktalar GRI olur",
        )
    finally:
        lc.gm.centik_gorseli = eski_r_centik_gorseli
        uyg._parlama_bitis = eski_r_parlama
        uyg.durum = eski_r_durum
        uyg.araclari_degistir(eski_r_araclar)
        uyg._centik_dongu_sifirla()
        bekle(0.05)

    # 26) Stale and "giriş gerekli" tools do not hide the truth
    eski_b_durum = dict(uyg.durum)
    eski_b_araclar = list(uyg.araclar)
    eski_b_notlar = dict(uyg.yenileme_notu)
    eski_b_hata = getattr(quota_refresher, "son_hata_turu", None)
    eski_b_panel = lc.gm.panel_gorseli
    eski_b_kart = lc.gm.kart_gorseli
    try:
        uyg.araclari_degistir(["claude", "codex", "antigravity"])
        t26 = time.time()
        hata_turu = {}
        quota_refresher.son_hata_turu = hata_turu.get
        iki_gun = t26 - 2 * 86400 - 60
        uyg.durum = {
            "surum": 1,
            "claude": {"kaynak": "otomatik", "guncellendi": iki_gun,
                       "bes_saat": {"kalan": 41, "resets_at": t26 + 3600}},
            "codex": {"kaynak": "Otomatik (agy)", "guncellendi": t26,
                      "bes_saat": {"kalan": 70, "resets_at": t26 + 3600}},
            "antigravity": {"kaynak": "Otomatik (agy)", "guncellendi": iki_gun,
                            "bes_saat": {"kalan": 5, "resets_at": t26 - 60}},
        }
        uyg.yenileme_notu = {}
        yakalanan = {}
        lc.gm.panel_gorseli = lambda *a, **k: (yakalanan.update(panel=a[2]), eski_b_panel(*a, **k))[1]
        lc.gm.kart_gorseli = lambda *a, **k: (yakalanan.update(kart=(a, k)), eski_b_kart(*a, **k))[1]

        uyg._panel_ciz()
        p = yakalanan["panel"]
        kontrol(p["claude"].get("etiket") == "%41 · 2g" and p["claude"].get("bayat"), "bayat değer yaşıyla yazılır")
        kontrol(p["antigravity"].get("etiket") == "? · 2g" and p["antigravity"]["bes_kalan"] is None,
                "bayat ve reseti geçmiş araç '?' gösterir, 100 değil")
        kontrol("etiket" not in p["codex"] and "bayat" not in p["codex"], "güncel araçta ek alan yok")

        uyg._kart_ciz("antigravity")
        a, k = yakalanan["kart"]
        kontrol(a[5].get("deger_metni") == i18n.t("kalan_bilinmiyor")
                and a[5].get("alt_metin") == i18n.t("reset_gecti_okunamadi")
                and a[6][0] is None and not isinstance(a[6], dict),
                "kartta bilinmeyen pencere açıkça yazılır, hiç okunmamış pencere 'veri yok' kalır")
        kontrol(a[4][0].startswith("Otomatik (agy)") and a[4][1] == lc.AMBER, "bayat kaynak etiketi amber")
        uyg._kart_ciz("codex")
        kontrol(yakalanan["kart"][0][4][1] == lc.YESIL, "güncel 'Otomatik (agy)' kaynağı yeşil")

        ozet = uyg._centik_arac_ozeti("antigravity", t26)
        kontrol(ozet["metin"] == i18n.t("centik_eski", ad="AGY") and ozet["renk"] == lc.GRI and not ozet["kritik"],
                "bayat araç çentiği kilitlemez, gri '?' gösterir")
        kontrol(uyg._arac_bes_saat_rengi("claude", t26) == lc.GRI and uyg._en_kotu(t26) == 70,
                "bayat aracın noktası gri, en kötü hesabına girmez")

        uyg.bildirim_gizle()
        uyg._onceki_durum = {("antigravity", "bes_saat"): (5.0, t26 - 60, False),
                             ("claude", "bes_saat"): (41.0, t26 + 3600, False)}
        uyg._az_uyarildi.clear()
        uyg._bildirim_kontrol(t26, az_kontrol_araclar=["antigravity", "claude"])
        kontrol(not uyg.bildirim.winfo_viewable(), "bayat araç bildirim üretmez")

        hata_turu["claude"] = "giris"
        uyg._panel_ciz()
        p = yakalanan["panel"]
        kontrol(p["claude"]["etiket"] == i18n.t("panel_giris") and p["claude"]["etiket_renk"] == lc.AMBER,
                "giriş gereken araçta panel etiketi amber 'Giriş'")
        ozet = uyg._centik_arac_ozeti("claude", t26)
        kontrol(ozet["metin"] == i18n.t("centik_giris", ad="Claude") and ozet["renk"] == lc.AMBER
                and not ozet["kritik"], "giriş gereken araç çentikte amber")
        uyg._kart_ciz("claude")
        a, k = yakalanan["kart"]
        kontrol(k["not_metni"] == i18n.t("claude_giris_gerekli") and k["not_renk"] == lc.AMBER,
                "claude kartında giriş notu")

        del quota_refresher.son_hata_turu
        kontrol(not lc.giris_gerekli("claude"), "son_hata_turu yoksa None sayılır")
    finally:
        lc.gm.panel_gorseli = eski_b_panel
        lc.gm.kart_gorseli = eski_b_kart
        if eski_b_hata is not None:
            quota_refresher.son_hata_turu = eski_b_hata
        elif hasattr(quota_refresher, "son_hata_turu"):
            del quota_refresher.son_hata_turu
        uyg.durum = eski_b_durum
        uyg.yenileme_notu = eski_b_notlar
        uyg.araclari_degistir(eski_b_araclar)
        bekle(0.05)

    # Real second process -> isolated Windows event -> running Tk panel.
    with patch.dict(os.environ, {"LIMIT_CUBUGU_ORNEK_ADI": "LimitCubuguArayuzTest_" + uuid.uuid4().hex}):
        try:
            kontrol(lc.tek_ornek(), "arayüz testi izole tek örnek sahibi")
            imlec[0] = (-100000, -100000)
            uyg.sabit = False
            uyg.kapat()
            bekle(0.25)
            kok.withdraw()
            for tekrar in range(2):
                sonuc = subprocess.run([sys.executable, os.path.join(BURASI, "limitnotch.pyw")],
                                       timeout=15, capture_output=True)
                kontrol(sonuc.returncode == 0, "ikinci başlatma temizce çıkar")
                bekle(0.30)
                kontrol(uyg.acik and kok.winfo_viewable(), "ikinci başlatma mevcut paneli açar/görünür tutar")
                kontrol(bool(kok.attributes("-topmost")), "sinyalle açılan panel en üstte")
                kontrol(alan(kok)[2] - alan(kok)[0] == uyg.panel_g, "sinyal sonrası tam panel boyutu")
            bekle(0.65)
            kontrol(uyg.acik, "sinyal sonrası imleç dışarıdayken panel hemen kapanmaz")
        finally:
            lc.tek_ornek_temizle()
    # taskbar: all top-level windows have TOOLWINDOW and no APPWINDOW (also after show/focus)
    if sys.platform == "win32":
        import ctypes
        u32 = ctypes.windll.user32
        u32.GetParent.argtypes = [ctypes.c_void_p]
        u32.GetParent.restype = ctypes.c_void_p
        u32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u32.GetWindowLongW.restype = ctypes.c_long
        u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]

        def exstil(w):
            h = u32.GetParent(ctypes.c_void_p(w.winfo_id())) or w.winfo_id()
            return u32.GetWindowLongW(h, -20) & 0xFFFFFFFF

        def gizli(w):
            st = exstil(w)
            return bool(st & 0x80) and not (st & 0x40000)

        pencereler = {"kök": kok, "kart": uyg.kart, "bildirim": uyg.bildirim}
        for ad, w in pencereler.items():
            kontrol(gizli(w), f"görev çubuğu: {ad} penceresi TOOLWINDOW (APPWINDOW yok) - başlangıç")
        uyg.kart.deiconify(); uyg.bildirim.deiconify(); kok.deiconify()
        bekle(0.2)
        for ad, w in pencereler.items():
            kontrol(gizli(w), f"görev çubuğu: {ad} withdraw/deiconify sonrası stil korunur")
        for w in pencereler.values():
            try:
                u32.SetForegroundWindow(u32.GetParent(ctypes.c_void_p(w.winfo_id())) or w.winfo_id())
            except Exception:
                pass
            w.focus_force()
            bekle(0.1)
        kok.event_generate("<Button-1>", x=5, y=5)
        bekle(0.2)
        for ad, w in pencereler.items():
            kontrol(gizli(w), f"görev çubuğu: {ad} odak/tıklama sonrası stil korunur")
        uyg.kart.withdraw(); uyg.bildirim.withdraw()
    kontrol(lc.gorev_cubugundan_gizle.__doc__ is not None, "gorev_cubugundan_gizle tanımlı (Windows dışı no-op)")
    uyg.sabit = False
    kok.destroy()


def guvenli_adimlar():
    try:
        adimlar()
    except Exception as h:
        import traceback
        traceback.print_exc()
        hatalar.append(f"istisna: {h}")
        kok.destroy()


kok.after(120, guvenli_adimlar)
kok.mainloop()
# discover runs other tests in the same process too: restore the real query functions
quota_refresher.codex_sorgula, quota_refresher.claude_sorgula, quota_refresher.antigravity_sorgula = _GERCEK_SORGULAR
print()
print("SONUÇ:", "BAŞARILI" if not hatalar else f"{len(hatalar)} HATA: {hatalar}")
if hatalar:  # do not exit on success: unittest discover must be able to import the module
    sys.exit(1)


class TestArayuzKontrolleri(unittest.TestCase):
    def test_arayuz_adimlari_basarili(self):
        self.assertEqual(hatalar, [])
