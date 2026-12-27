"""LimitNotch - connector contract.

Each AI tool is a single file in the `connectors/` folder. The file exposes, at module level,
an object derived from this class under the name `BAGLAYICI`:

    from connectors.base import Baglayici, KARARLI

    class ClaudeBaglayici(Baglayici):
        kimlik = "claude"
        ...
    BAGLAYICI = ClaudeBaglayici()

Rules (for every connector):
- The tool's password / login key file is not read; browser cookies are not touched.
- No direct requests to the internet. Only the tool's own program is run, a file the tool wrote
  to this computer is read, or a port the tool opened on this computer only (localhost) is
  queried.
- `bul()` is fast: no subprocess, no network, no exceptions.
- `yenile()` does not raise; on failure it leaves the existing data in durum.json untouched.

Uses only the standard library.
"""

KARARLI = "kararli"   # read through an official interface or the tool's own program
DENEYSEL = "deneysel"  # undocumented path; may break when the tool is updated
DURUMLAR = (KARARLI, DENEYSEL)


class Baglayici:
    """Base class of all connectors. Subclasses fill in the class attributes."""

    kimlik = ""          # durum.json key, lowercase ascii, e.g. "claude"
    ad = ""              # display name, e.g. "Claude Code"
    kisa_ad = ""         # short name for tight space in the notch, e.g. "AGY"; if empty, the name is used
    renk = "#888888"     # color used in the card and the dot (#RRGGBB)
    durum = KARARLI      # KARARLI or DENEYSEL
    okuma_yolu = ""      # one line, Turkish: where the limit is read from (shown in the README and the panel)
    okuma_yolu_anahtari = ""  # translation key in i18n.py (optional)
    sira = 100           # display order; lower comes first

    def bul(self):
        """Does the tool appear to be installed on this computer? -> bool. Fast, no network/subprocess."""
        return False

    def yenile(self, yol=None):
        """Reads the limits live and writes them to durum.json -> (basarili: bool, kisa_mesaj: str).

        yol: path of durum.json (None means the default). Never raises.
        """
        try:
            import i18n
            return False, i18n.t("hata_yenileme_tanimsiz", ad=self.ad or self.kimlik)
        except Exception:
            return False, f"{self.ad or self.kimlik}: yenileme tanımlı değil"

    def gorunen_okuma_yolu(self):
        """Returns the read-path description in the active language."""
        if self.okuma_yolu_anahtari:
            try:
                import i18n
                return i18n.t(self.okuma_yolu_anahtari)
            except Exception:
                pass
        return self.okuma_yolu

    def gorunen_kisa_ad(self):
        return self.kisa_ad or self.ad or self.kimlik

    def __repr__(self):
        return f"<Baglayici {self.kimlik} ({self.durum})>"
