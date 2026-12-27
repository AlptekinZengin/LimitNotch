"""LimitNotch - GitHub Copilot connector (experimental).

Reads the monthly quota with GitHub's official command-line program `gh`:
`gh api copilot_internal/user` (undocumented endpoint). `gh` manages the login; no
token/session/endpoint information is read, stored or printed here. Only the quota percentages
and the reset date are taken from the response.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _KOK not in sys.path:
    sys.path.insert(0, _KOK)

import i18n  # noqa: E402
import state_store as ortak  # noqa: E402
from connectors.base import Baglayici, DENEYSEL  # noqa: E402

CREATE_NO_WINDOW = 0x08000000
GH_UCU = "copilot_internal/user"  # no leading "/": git-bash on Windows converts it to a path
KOTA_SIRASI = ("premium_interactions", "chat", "completions")
KOTA_ANAHTARLARI = {"premium_interactions": "copilot_kota_premium", "chat": "copilot_kota_chat",
                    "completions": "copilot_kota_completions"}
YUVALAR = ("bes_saat", "haftalik")


class CopilotHatasi(Exception):
    pass


def gh_komutu():
    yol = shutil.which("gh")
    if yol:
        return yol
    olasi = r"C:\Program Files\GitHub CLI\gh.exe"
    if os.path.isfile(olasi):
        return olasi
    return None


def _copilot_izi_var():
    ev = os.path.expanduser("~")
    # The VS Code folder is enough: Copilot is built into VS Code and every
    # GitHub account has free Copilot.
    if os.path.isdir(os.path.join(ev, ".copilot")):
        return True
    if glob.glob(os.path.join(ev, ".vscode", "extensions", "github.copilot*")):
        return True
    yerel = os.environ.get("LOCALAPPDATA")
    if yerel and os.path.isdir(os.path.join(yerel, "Programs", "Microsoft VS Code")):
        return True
    return False


def _hata_mesaji(stderr, kod):
    """Raw stderr is not put into the message; only fixed, mapped messages are returned."""
    m = (stderr or "").lower()
    if "not logged" in m or "gh auth login" in m:
        return i18n.t("copilot_gh_giris_yok")
    if "http 401" in m or "http 403" in m:
        return i18n.t("copilot_izin_yok")
    if "http 404" in m:
        return i18n.t("copilot_404")
    if "could not resolve" in m or "connection" in m or "timeout" in m:
        return i18n.t("copilot_ag_hatasi")
    return i18n.t("copilot_gh_hata", kod=kod)


def sorgula(zaman_asimi=10):
    """Runs `gh api copilot_internal/user`, returns the JSON dict. Raises CopilotHatasi."""
    gh = gh_komutu()
    if not gh:
        raise CopilotHatasi(i18n.t("copilot_gh_yok"))
    bayrak = CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        s = subprocess.run([gh, "api", GH_UCU], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                           timeout=zaman_asimi, creationflags=bayrak)
    except subprocess.TimeoutExpired:
        raise CopilotHatasi(i18n.t("zaman_asimi_sn", sn=f"{zaman_asimi:g}"))
    except OSError as h:
        raise CopilotHatasi(i18n.t("copilot_gh_baslatilamadi", tur=type(h).__name__))
    if s.returncode != 0:
        raise CopilotHatasi(_hata_mesaji(s.stderr, s.returncode))
    try:
        veri = json.loads(s.stdout)
    except ValueError:
        raise CopilotHatasi(i18n.t("copilot_json_degil"))
    if not isinstance(veri, dict):
        raise CopilotHatasi(i18n.t("copilot_bicim_bozuk"))
    return veri


def _sifirlanma(veri):
    t = ortak.zaman_cevir(veri.get("quota_reset_date_utc"))
    if t is not None:
        return t
    d = veri.get("quota_reset_date")
    if isinstance(d, str):
        try:
            t = datetime.strptime(d.strip()[:10], "%Y-%m-%d").replace(
                tzinfo=timezone.utc).timestamp()
            if t > 0:
                return t
        except (ValueError, OSError, OverflowError):
            pass
    return None


def ayristir(veri, simdi=None):
    """Builds {"bes_saat": ..., "haftalik": ..., "etiketler": ...} from the gh response."""
    if not isinstance(veri, dict) or not isinstance(veri.get("quota_snapshots"), dict):
        raise CopilotHatasi(i18n.t("copilot_snapshots_yok"))
    kotalar = veri["quota_snapshots"]
    resets = _sifirlanma(veri)
    secilen = []
    sinirsiz = 0
    for ad in KOTA_SIRASI:
        k = kotalar.get(ad)
        if not isinstance(k, dict):
            continue
        if k.get("unlimited") is True:
            sinirsiz += 1
            continue
        hak = ortak.sayi(k.get("entitlement"))
        yuzde = ortak.sayi(k.get("percent_remaining"))
        if hak is None or hak <= 0 or yuzde is None:
            continue
        secilen.append((ad, max(0.0, min(100.0, yuzde))))
        if len(secilen) == 2:
            break
    if not secilen:
        if sinirsiz:
            raise CopilotHatasi(i18n.t("copilot_sinirsiz"))
        raise CopilotHatasi(i18n.t("copilot_kota_yok"))
    alanlar = {"etiketler": {}}
    for yuva, (ad, yuzde) in zip(YUVALAR, secilen):
        alanlar[yuva] = {"kalan": yuzde, "resets_at": resets}
        alanlar["etiketler"][yuva] = i18n.t("copilot_aylik_etiket", ad=i18n.t(KOTA_ANAHTARLARI[ad]))
    return alanlar


class CopilotBaglayici(Baglayici):
    kimlik = "copilot"
    ad = "GitHub Copilot"
    kisa_ad = "Copilot"
    renk = "#A78BFA"
    durum = DENEYSEL
    sira = 40
    okuma_yolu = ("GitHub'ın resmi gh komutu: gh api copilot_internal/user "
                  "(belgesiz uç nokta; giriş bilgisini gh yönetir)")
    okuma_yolu_anahtari = "yol_copilot"

    def bul(self):
        try:
            return gh_komutu() is not None and _copilot_izi_var()
        except Exception:
            return False

    def yenile(self, yol=None):
        yol = yol or ortak.DURUM_DOSYASI
        try:
            alanlar = ayristir(sorgula())
            alanlar["kaynak"] = i18n.t("kaynak_otomatik_gh")
            with ortak.KILIT:
                veri = ortak.oku(yol)
                bolum = veri.get("copilot")
                if not isinstance(bolum, dict):
                    bolum = {}
                for anahtar, deger in alanlar.items():
                    if anahtar in YUVALAR:
                        eski = bolum.get(anahtar) if isinstance(bolum.get(anahtar), dict) else {}
                        eski.update(deger)
                        bolum[anahtar] = eski
                    else:
                        bolum[anahtar] = deger
                for yuva in YUVALAR:
                    if yuva not in alanlar:
                        bolum.pop(yuva, None)
                bolum["guncellendi"] = time.time()
                veri["copilot"] = bolum
                veri.setdefault("surum", 1)
                if not ortak.yaz(veri, yol):
                    return False, i18n.t("copilot_yazilamadi")
            return True, i18n.t("copilot_yenilendi")
        except CopilotHatasi as h:
            return False, i18n.t("copilot_okunamadi", detay=h)
        except Exception as h:
            return False, i18n.t("copilot_okunamadi", detay=type(h).__name__)


BAGLAYICI = CopilotBaglayici()
