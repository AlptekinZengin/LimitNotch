"""LimitNotch - Antigravity connector.

Reads Antigravity's 5-hour and weekly quota by calling the existing `quota_refresher` module,
through the local port the tool opens on this computer (`hub_*.json` +
`RetrieveUserQuotaSummary`), falling back to the `agy usage --json` command. Login data is not
touched.
"""
import os
import sys

_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _KOK not in sys.path:
    sys.path.insert(0, _KOK)

import i18n  # noqa: E402
import quota_refresher  # noqa: E402
from connectors.base import Baglayici, DENEYSEL  # noqa: E402


class AntigravityBaglayici(Baglayici):
    kimlik = "antigravity"
    ad = "Antigravity"
    kisa_ad = "AGY"
    renk = "#38BDF8"
    durum = DENEYSEL
    sira = 30
    okuma_yolu = (
        "Antigravity'nin bu bilgisayarda açtığı yerel kapı "
        "(hub_*.json + RetrieveUserQuotaSummary), olmazsa agy usage --json; "
        "belgesiz, güncellemeyle bozulabilir"
    )
    okuma_yolu_anahtari = "yol_antigravity"

    def bul(self):
        try:
            if bool(quota_refresher.antigravity_hub_dosyalari()):
                return True
            if quota_refresher.agy_komutu():
                return True
        except Exception:
            pass
        try:
            return os.path.isdir(
                os.path.join(os.path.expanduser("~"), ".gemini", "antigravity")
            )
        except Exception:
            return False

    def yenile(self, yol=None):
        try:
            return quota_refresher.yenile_antigravity(yol)
        except Exception as h:
            return False, i18n.t("agy_okunamadi_kisa", detay=type(h).__name__)


BAGLAYICI = AntigravityBaglayici()
