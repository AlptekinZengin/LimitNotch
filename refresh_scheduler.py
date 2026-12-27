"""Pure logic layer of the automatic background refresh (independent of the UI)."""
import sys
import threading
import time


def pilde_mi():
    """True if Windows is not on AC power (on battery); False on error or outside Windows."""
    try:
        if sys.platform != "win32":
            return False
        import ctypes
        from ctypes import wintypes

        class SYSTEM_POWER_STATUS(ctypes.Structure):
            _fields_ = [("ACLineStatus", wintypes.BYTE),
                        ("BatteryFlag", wintypes.BYTE),
                        ("BatteryLifePercent", wintypes.BYTE),
                        ("SystemStatusFlag", wintypes.BYTE),
                        ("BatteryLifeTime", wintypes.DWORD),
                        ("BatteryFullLifeTime", wintypes.DWORD)]

        durum = SYSTEM_POWER_STATUS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(durum)):
            return False
        return durum.ACLineStatus == 0
    except Exception:
        return False


class OtomatikPlan:
    """Computes which tool is to be refreshed and when; thread-safe."""

    def __init__(self, aralik_sn=120, pil_aralik_sn=300,
                 geri_cekilme_sn=(120, 300, 600), zaman=None, pilde_mi=None):
        self._aralik = aralik_sn
        self._pil_aralik = pil_aralik_sn
        self._geri = tuple(geri_cekilme_sn)
        self._zaman = zaman or time.time
        self._pilde = pilde_mi if pilde_mi is not None else globals()["pilde_mi"]
        self._kilit = threading.Lock()
        self._son = {}
        self._hata = {}
        self._suren = set()
        self._baslama = {}  # start time of the attempt in flight
        self._deneme_bas = {}  # start time of the last finished attempt

    def _simdi(self, simdi):
        return self._zaman() if simdi is None else simdi

    def _aralik_hesapla(self, arac, pilde):
        temel = self._pil_aralik if pilde else self._aralik
        hata = self._hata.get(arac, 0)
        if hata > 0 and self._geri:
            temel = max(temel, self._geri[min(hata - 1, len(self._geri) - 1)])
        return temel

    def _reset_gecti(self, arac, resetler, t):
        """True if a reset time passed at least 5 s ago and no attempt has started since then."""
        son = self._deneme_bas.get(arac)
        return any(r is not None and t - r >= 5 and (son is None or son < r)
                   for r in (resetler or {}).get(arac, ()))

    def vadesi_gelenler(self, araclar, simdi=None, resetler=None):
        """Returns the tools that are due, in input order.

        resetler: arac -> list of reset epochs (optional).
        """
        t = self._simdi(simdi)
        try:
            pilde = bool(self._pilde())
        except Exception:
            pilde = False
        with self._kilit:
            sonuc = []
            for arac in araclar:
                if arac in self._suren:
                    continue
                son = self._son.get(arac)
                if (son is None or t - son >= self._aralik_hesapla(arac, pilde)
                        or self._reset_gecti(arac, resetler, t)):
                    sonuc.append(arac)
            return sonuc

    def basladi(self, arac, simdi=None):
        """A refresh has started; the tool is not considered due again until it finishes."""
        t = self._simdi(simdi)
        with self._kilit:
            self._suren.add(arac)
            self._baslama[arac] = t

    def sonuc_bildir(self, arac, basarili, simdi=None):
        """Records the refresh result; updates the error counter."""
        t = self._simdi(simdi)
        with self._kilit:
            self._suren.discard(arac)
            self._hata[arac] = 0 if basarili else self._hata.get(arac, 0) + 1
            self._son[arac] = t
            self._deneme_bas[arac] = self._baslama.pop(arac, t)

    def hata_sayisi(self, arac):
        """Number of consecutive errors."""
        with self._kilit:
            return self._hata.get(arac, 0)

    def son_deneme(self, arac):
        """Time of the last attempt (None if there was none)."""
        with self._kilit:
            return self._son.get(arac)
