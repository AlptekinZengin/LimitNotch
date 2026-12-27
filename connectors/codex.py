"""LimitNotch - Codex connector.

Reads Codex's 5-hour and weekly usage limits through the tool's own local server
(`codex app-server` rate limit query), by calling the existing `quota_refresher` module.
Login data and credential files are not touched.
"""
import os
import sys

_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _KOK not in sys.path:
    sys.path.insert(0, _KOK)

import i18n  # noqa: E402
import quota_refresher  # noqa: E402
from connectors.base import Baglayici, KARARLI  # noqa: E402


class CodexBaglayici(Baglayici):
    kimlik = "codex"
    ad = "Codex"
    kisa_ad = "Codex"
    renk = "#10B981"
    durum = KARARLI
    sira = 20
    okuma_yolu = "Codex'in kendi sunucusu: codex app-server, rate limit sorgusu (giriş bilgisine dokunulmaz)"
    okuma_yolu_anahtari = "yol_codex"

    def bul(self):
        try:
            return quota_refresher.codex_komutu() is not None
        except Exception:
            return False

    def yenile(self, yol=None):
        try:
            return quota_refresher.yenile_codex(yol)
        except Exception as h:
            return False, i18n.t("codex_okunamadi_kisa", detay=type(h).__name__)


BAGLAYICI = CodexBaglayici()
