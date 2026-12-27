"""LimitNotch - which tools are shown in the notch (selection).

The selection is stored in durum.json under the "araclar" key as a list of ids.
Standard library + state_store + connectors only; no tkinter.
No function raises.
"""
import connectors
import state_store as ortak
from connectors import base

AYAR_ANAHTARI = "araclar"

_YEDEK_BILGI = {"renk": "#94A3B8", "durum": base.KARARLI, "okuma_yolu": ""}


def kayitli_secim(durum):
    """The saved selection (list of str) or None."""
    try:
        deger = durum.get(AYAR_ANAHTARI)
        if isinstance(deger, list):
            return [k for k in deger if isinstance(k, str)]
    except Exception:
        pass
    return None


def _kayitli_kimlikler():
    try:
        return list(connectors.kimlikler())
    except Exception:
        return []


def _eski_kullanici(durum, tum):
    """Registered ids that have a section (dict) in the state, in registry order."""
    try:
        return [k for k in tum if isinstance(durum.get(k), dict)]
    except Exception:
        return []


def etkin_kimlikler(durum):
    """Ids to show in the notch, always in registry order."""
    try:
        tum = _kayitli_kimlikler()
        secim = kayitli_secim(durum)
        if secim is not None:
            eslesen = [k for k in tum if k in secim]
            if eslesen:
                return eslesen
        eski = _eski_kullanici(durum, tum)
        if eski:
            return eski
        try:
            kararli = {b.kimlik for b in connectors.bulunanlar()
                       if getattr(b, "durum", None) == base.KARARLI}
        except Exception:
            kararli = set()
        bulunan = [k for k in tum if k in kararli]
        return bulunan if bulunan else tum
    except Exception:
        return []


def kurulum_gerekli(durum):
    """True if there is no saved selection and no trace of an existing user."""
    try:
        if kayitli_secim(durum) is not None:
            return False
        return not _eski_kullanici(durum, _kayitli_kimlikler())
    except Exception:
        return False


def secimi_kaydet(kimlikler, yol=None):
    """Writes the selection to durum.json -> bool."""
    try:
        return ortak.ayar_guncelle({AYAR_ANAHTARI: list(kimlikler)}, yol or ortak.DURUM_DOSYASI)
    except Exception:
        return False


def bilgi(kimlik):
    """Display info for an id: ad, kisa_ad, renk, durum, okuma_yolu."""
    try:
        b = connectors.getir(kimlik)
        if b is not None:
            yol_metni = b.gorunen_okuma_yolu() if hasattr(b, "gorunen_okuma_yolu") else b.okuma_yolu
            return {"ad": b.ad or kimlik, "kisa_ad": b.gorunen_kisa_ad(), "renk": b.renk,
                    "durum": b.durum, "okuma_yolu": yol_metni}
    except Exception:
        pass
    return {"ad": kimlik, "kisa_ad": kimlik, **_YEDEK_BILGI}
