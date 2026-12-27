"""LimitNotch - keeps the process to be queried open in the background (tool-agnostic).

The process starts on the first query and then stays open; one JSON object per line is exchanged
over stdin/stdout. On any error the process is closed; switching to the fallback path is the
caller's job. There is no caching: the reply is taken only from lines received after that query.

Child processes are placed in a Windows Job Object: they die even if LimitNotch is force-killed.
"""
import atexit
import json
import os
import queue
import subprocess
import threading
import time

OMUR_SN = 60 * 60       # a process lives no longer than this (update / login change / memory)
HATA_SINIRI = 3         # if the fallback path rescues this many times in a row...
ARA_SN = 30 * 60        # ...the warm path is not tried for this long
KAPANIS_BEKLEME = 0.4   # seconds; for a voluntary exit after stdin is closed
CREATE_NO_WINDOW = 0x08000000


class SurecHatasi(Exception):
    pass


_ACIKLAR = set()                  # live _Oturum instances
_ACIKLAR_KILIDI = threading.Lock()
_KAPANDI = False


def _job_kur(surec):
    """Assigns the process to its own Job Object; returns the handle. None on failure (carry on)."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class Temel(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64),
                        ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t),
                        ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t),
                        ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class Genis(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", Temel),
                        ("IoInfo", ctypes.c_uint64 * 6),
                        ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k32 = _k32()
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None
        bilgi = Genis()
        bilgi.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if (k32.SetInformationJobObject(job, 9, ctypes.byref(bilgi), ctypes.sizeof(bilgi))
                and k32.AssignProcessToJobObject(job, int(surec._handle))):
            return job
        k32.CloseHandle(job)
    except Exception:
        pass
    return None


def _k32():
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = ctypes.c_void_p
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    k32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p,
                                            ctypes.c_uint32]
    k32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    k32.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    return k32


class _Oturum:
    """One open process: line reader, counter and the deadline of the current query."""

    def __init__(self, komut, anahtar, baslangic_ani, env, cwd):
        self.anahtar = anahtar
        self.baslangic_ani = baslangic_ani
        self.bitis = 0.0
        self.sira = 0
        self.satirlar = queue.Queue()
        with _ACIKLAR_KILIDI:  # avoid racing with shutdown: once shut down, the process is never started
            if _KAPANDI:
                raise SurecHatasi("kapanıyor")
            try:
                self.surec = subprocess.Popen(
                    komut, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    env=env, cwd=cwd, creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0)
            except OSError as h:
                raise SurecHatasi(f"başlatılamadı: {h}")
            self.job = _job_kur(self.surec)
            _ACIKLAR.add(self)
        threading.Thread(target=self._okuyucu, daemon=True).start()

    def _okuyucu(self):
        try:
            for satir in iter(self.surec.stdout.readline, b""):
                self.satirlar.put(satir)
            self.surec.stdout.close()
        except Exception:
            pass
        self.satirlar.put(None)

    def bosalt(self):
        """Discards lines left over from earlier queries."""
        while True:
            try:
                satir = self.satirlar.get_nowait()
            except queue.Empty:
                return
            if satir is None:
                raise SurecHatasi("süreç kapandı")

    def yeni_id(self):
        self.sira += 1
        return self.sira

    def gonder(self, mesaj):
        self.surec.stdin.write((json.dumps(mesaj) + "\n").encode("utf-8"))
        self.surec.stdin.flush()

    def cevap(self, uygun):
        """First JSON line for which uygun(mesaj) is True; SurecHatasi on timeout or process exit."""
        while True:
            kalan = self.bitis - time.monotonic()
            if kalan <= 0:
                raise SurecHatasi("zaman aşımı")
            try:
                satir = self.satirlar.get(timeout=kalan)
            except queue.Empty:
                raise SurecHatasi("zaman aşımı")
            if satir is None:
                raise SurecHatasi("süreç kapandı")
            try:
                m = json.loads(satir.decode("utf-8", "replace"))
            except ValueError:
                continue
            if isinstance(m, dict) and uygun(m):
                return m


def _kapat_hepsi(oturumlar):
    """Closes processes with their trees; the wait timeout is shared by all of them."""
    for o in oturumlar:
        try:
            o.surec.stdin.close()
        except Exception:
            pass
    bitis = time.monotonic() + KAPANIS_BEKLEME
    for o in oturumlar:
        try:
            o.surec.wait(timeout=max(0.0, bitis - time.monotonic()))
        except Exception:
            pass
    for o in oturumlar:
        with _ACIKLAR_KILIDI:
            job, o.job = o.job, None
            _ACIKLAR.discard(o)
        try:
            if job:  # grandchildren die too
                k32 = _k32()
                k32.TerminateJobObject(job, 1)
                k32.CloseHandle(job)
            elif os.name == "nt" and o.surec.poll() is None:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(o.surec.pid)], capture_output=True,
                               creationflags=CREATE_NO_WINDOW, timeout=0.5)
        except Exception:
            pass
        try:
            if o.surec.poll() is None:
                o.surec.kill()
            o.surec.wait(timeout=0.3)
        except Exception:
            pass


def hepsini_kapat():
    """On application exit: closes the open processes; no new ones are started afterwards.

    Does not wait for the tool locks; a query in flight returns with a "process closed" error."""
    global _KAPANDI
    with _ACIKLAR_KILIDI:
        _KAPANDI = True
        oturumlar = list(_ACIKLAR)
    _kapat_hepsi(oturumlar)


def kapandi():
    return _KAPANDI


atexit.register(hepsini_kapat)


class HazirSurec:
    """The process kept open for one tool. One query at a time."""

    def __init__(self, tanitim=None, omur=OMUR_SN, saat=time.monotonic):
        self.tanitim = tanitim  # called once when the process starts: tanitim(oturum)
        self.omur = omur
        self.saat = saat
        self._kilit = threading.Lock()
        self._oturum = None
        self._hata_sayisi = 0
        self._ara_bitis = None

    @property
    def pid(self):
        o = self._oturum
        return o.surec.pid if o else None

    def sor(self, komut, islem, zaman_asimi, env=None, cwd=None):
        """Returns the result of islem(oturum). Any error closes the process and is re-raised."""
        with self._kilit:
            try:
                try:
                    degisim = os.path.getmtime(komut[0])
                except OSError:
                    degisim = None
                anahtar = (tuple(komut), degisim)
                o = self._oturum
                if o and (o.anahtar != anahtar or self.saat() - o.baslangic_ani >= self.omur):
                    self._birak()
                    o = None
                if o and o.surec.poll() is not None:
                    raise SurecHatasi("süreç ölmüş")
                yeni = o is None
                if yeni:
                    o = self._oturum = _Oturum(komut, anahtar, self.saat(), env, cwd)
                o.bitis = time.monotonic() + zaman_asimi
                if yeni and self.tanitim:
                    self.tanitim(o)
                o.bosalt()
                return islem(o)
            except BaseException:
                self._birak()
                raise

    def _birak(self):
        o, self._oturum = self._oturum, None
        if o:
            _kapat_hepsi([o])

    def kapat(self):
        with self._kilit:
            self._birak()

    # ---- back off after consecutive failures
    def denenebilir(self):
        if self._ara_bitis is None:
            return True
        if self.saat() < self._ara_bitis:
            return False
        self._ara_bitis = None
        return True

    def basarili(self):
        self._hata_sayisi = 0

    def yedek_kurtardi(self):
        """The warm path failed and the one-shot path succeeded."""
        self._hata_sayisi += 1
        if self._hata_sayisi >= HATA_SINIRI:
            self._hata_sayisi = 0
            self._ara_bitis = self.saat() + ARA_SN
