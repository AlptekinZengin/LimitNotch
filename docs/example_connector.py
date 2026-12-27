"""Example LimitNotch connector template.

Copy this file into `connectors/<tool>.py`, customize it, then register `<tool>`
in `connectors/__init__.py` (`_BILINEN`) and `LimitNotch.spec` (`hiddenimports`).
"""
import os
import shutil
import sys
import time

_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _KOK not in sys.path:
    sys.path.insert(0, _KOK)

import state_store as ortak  # noqa: E402
from connectors.base import Baglayici, KARARLI  # noqa: E402  # or DENEYSEL


class OrnekBaglayici(Baglayici):
    kimlik = "ornek"
    ad = "Example Tool"
    kisa_ad = "EX"
    renk = "#60A5FA"
    durum = KARARLI  # KARARLI or DENEYSEL
    sira = 90
    okuma_yolu = "Aracın kendi yerel komutu (giriş bilgisine dokunulmaz)"

    def bul(self):
        """Fast local check (no subprocesses, no network)."""
        try:
            return shutil.which("example-cli") is not None
        except Exception:
            return False

    def yenile(self, yol=None):
        """Read limits via the tool's own CLI and write atomically."""
        yol = yol or ortak.DURUM_DOSYASI
        try:
            # 1) Run the tool CLI or read local state (never read credentials/cookies).
            alanlar = {
                "kaynak": "Auto (refreshed)",
                "bes_saat": {"kalan": 80.0, "resets_at": time.time() + 3600},
                "haftalik": {"kalan": 92.0, "resets_at": time.time() + 86400 * 3},
            }
            # 2) Write under ortak.KILIT; preserve existing data on failure.
            with ortak.KILIT:
                if not ortak.guncelle(self.kimlik, alanlar, yol):
                    return False, "Example: failed to write durum.json"
            return True, "Example limits refreshed"
        except Exception as h:
            return False, f"Example read failed ({type(h).__name__})"


BAGLAYICI = OrnekBaglayici()
