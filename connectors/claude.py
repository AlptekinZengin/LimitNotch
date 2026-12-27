"""LimitNotch - Claude Code connector.

Reads Claude Code's 5-hour and weekly usage limits through the tool's own local command
(`claude -p /usage`), by calling the existing `quota_refresher` module. Login data and
credential files are not touched.
"""
import os
import sys

_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _KOK not in sys.path:
    sys.path.insert(0, _KOK)

import i18n  # noqa: E402
import quota_refresher  # noqa: E402
from connectors.base import Baglayici, KARARLI  # noqa: E402


class ClaudeBaglayici(Baglayici):
    kimlik = "claude"
    ad = "Claude Code"
    kisa_ad = "Claude"
    renk = "#D97757"
    durum = KARARLI
    sira = 10
    okuma_yolu = "Claude Code'un kendi komutu: claude -p /usage (giriş bilgisine dokunulmaz)"
    okuma_yolu_anahtari = "yol_claude"

    def bul(self):
        try:
            return quota_refresher.claude_komutu() is not None
        except Exception:
            return False

    def yenile(self, yol=None):
        try:
            return quota_refresher.yenile_claude(yol)
        except Exception as h:
            return False, i18n.t("claude_okunamadi_kisa", detay=type(h).__name__)


BAGLAYICI = ClaudeBaglayici()
