"""Tests for warm_process and the warm path in quota_refresher; real claude/codex are not called (fake processes)."""
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import warm_process as h  # noqa: E402
import quota_refresher as y  # noqa: E402

KOK = os.path.dirname(os.path.abspath(__file__))

# The mode line is the "kip" field of the request; for the codex method, the SAHTE_KIP env variable.
SAHTE = r'''
import json, os, sys, time
kip_ortam = os.environ.get("SAHTE_KIP", "")

def yaz(m):
    print(json.dumps(m), flush=True)

for satir in sys.stdin:
    m = json.loads(satir)
    if "method" in m:  # codex protokolü
        if "id" not in m:
            continue
        if m["method"] == "initialize":
            yaz({"id": m["id"], "result": {}})
            continue
        if kip_ortam == "hata":
            yaz({"id": m["id"], "error": {"message": "olmadı"}})
            continue
        yaz({"method": "bildirim"})
        yaz({"id": m["id"], "result": {"rateLimits": {"primary": {
            "usedPercent": m["id"], "windowDurationMins": 300}}, "pid": os.getpid()}})
        continue
    kip = m.get("kip", "")
    if m.get("type") == "user":
        yaz({"type": "system"})
        yaz({"type": "result", "is_error": kip_ortam == "hata",
             "result": "Current session: 10% used" if kip_ortam != "satirsiz" else "Estimated cost"})
        continue
    if kip == "sus":
        continue
    if kip == "yavas":
        time.sleep(0.3)
    yaz({"id": m["id"], "no": m["no"], "pid": os.getpid()})
    if kip == "artik":  # sonraki soruya karışmaması gereken fazladan satır
        yaz({"id": m["id"] + 1, "no": "eski", "pid": os.getpid()})
    if kip == "olur":
        break
'''


def sor(hazir, komut, no, kip="", sure=5.0):
    def islem(o):
        i = o.yeni_id()
        o.gonder({"id": i, "no": no, "kip": kip})
        return o.cevap(lambda m: m.get("id") == i)
    return hazir.sor(komut, islem, sure)


def bekle(kosul, sure=5.0):
    bitis = time.time() + sure
    while time.time() < bitis:
        if kosul():
            return True
        time.sleep(0.05)
    return False


class Temel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.betik = os.path.join(self.tmp.name, "sahte.py")
        with open(self.betik, "w", encoding="utf-8") as f:
            f.write(SAHTE)
        self.komut = [sys.executable, "-X", "utf8", self.betik]
        h._KAPANDI = False
        self.addCleanup(self.temizle)

    def temizle(self):
        h.hepsini_kapat()
        h._KAPANDI = False


class SurecTestleri(Temel):
    def setUp(self):
        super().setUp()
        self.an = 0.0
        self.hazir = h.HazirSurec(saat=lambda: self.an)

    def test_ikinci_okuma_ayni_surecten(self):
        a, b = sor(self.hazir, self.komut, 1), sor(self.hazir, self.komut, 2)
        self.assertEqual((a["no"], b["no"]), (1, 2))
        self.assertEqual(a["pid"], b["pid"])

    def test_olen_surec_hata_verir_sonraki_yenisini_acar(self):
        a = sor(self.hazir, self.komut, 1, "olur")
        self.assertTrue(bekle(lambda: self.hazir._oturum.surec.poll() is not None))
        with self.assertRaises(h.SurecHatasi):
            sor(self.hazir, self.komut, 2)
        self.assertNotEqual(sor(self.hazir, self.komut, 3)["pid"], a["pid"])

    def test_zaman_asimi_sureci_kapatir(self):
        pid = sor(self.hazir, self.komut, 1)["pid"]
        surec = self.hazir._oturum.surec
        with self.assertRaises(h.SurecHatasi):
            sor(self.hazir, self.komut, 2, "sus", sure=0.3)
        self.assertIsNone(self.hazir.pid)
        self.assertIsNotNone(surec.poll())
        c = sor(self.hazir, self.komut, 3)
        self.assertEqual(c["no"], 3)
        self.assertNotEqual(c["pid"], pid)

    def test_eski_satir_sonraki_soruya_karismaz(self):
        sor(self.hazir, self.komut, 1, "artik")
        time.sleep(0.3)
        self.assertEqual(sor(self.hazir, self.komut, 2)["no"], 2)

    def test_60_dakikada_yenilenir(self):
        a = sor(self.hazir, self.komut, 1)["pid"]
        self.an = h.OMUR_SN - 1
        self.assertEqual(sor(self.hazir, self.komut, 2)["pid"], a)
        self.an = h.OMUR_SN
        self.assertNotEqual(sor(self.hazir, self.komut, 3)["pid"], a)

    def test_komut_degisince_yenilenir(self):
        a = sor(self.hazir, self.komut, 1)["pid"]
        self.assertNotEqual(sor(self.hazir, self.komut + ["ek"], 2)["pid"], a)

    def test_dosya_zamani_degisince_yenilenir(self):
        a = sor(self.hazir, self.komut, 1)["pid"]
        with mock.patch.object(h.os.path, "getmtime", return_value=1.0):
            self.assertNotEqual(sor(self.hazir, self.komut, 2)["pid"], a)

    def test_uc_hata_sonra_30_dk_ara(self):
        for _ in range(h.HATA_SINIRI - 1):
            self.hazir.yedek_kurtardi()
        self.assertTrue(self.hazir.denenebilir())
        self.hazir.yedek_kurtardi()
        self.assertFalse(self.hazir.denenebilir())
        self.an = h.ARA_SN - 1
        self.assertFalse(self.hazir.denenebilir())
        self.an = h.ARA_SN
        self.assertTrue(self.hazir.denenebilir())

    def test_hepsini_kapat_surec_birakmaz_yenisi_acilmaz(self):
        diger = h.HazirSurec()
        sor(self.hazir, self.komut, 1)
        sor(diger, self.komut, 1)
        surecler = [self.hazir._oturum.surec, diger._oturum.surec]
        bas = time.time()
        h.hepsini_kapat()
        self.assertLess(time.time() - bas, 1.5)
        self.assertTrue(all(s.poll() is not None for s in surecler))
        self.assertFalse(h._ACIKLAR)
        for hazir in (self.hazir, h.HazirSurec()):
            with self.assertRaises(h.SurecHatasi):
                sor(hazir, self.komut, 2)
        self.assertFalse(h._ACIKLAR)

    def test_es_zamanli_iki_istek_sirayla(self):
        sonuc, sira = {}, []

        def tek(no):
            def islem(o):
                sira.append(("bas", no))
                i = o.yeni_id()
                o.gonder({"id": i, "no": no, "kip": "yavas"})
                m = o.cevap(lambda m: m.get("id") == i)
                sira.append(("son", no))
                return m
            sonuc[no] = self.hazir.sor(self.komut, islem, 5.0)

        isler = [threading.Thread(target=tek, args=(n,)) for n in (1, 2)]
        for t in isler:
            t.start()
        for t in isler:
            t.join(10)
        self.assertEqual((sonuc[1]["no"], sonuc[2]["no"]), (1, 2))
        self.assertEqual(sonuc[1]["pid"], sonuc[2]["pid"])
        self.assertEqual([d for d, _ in sira], ["bas", "son", "bas", "son"])

    @unittest.skipUnless(os.name == "nt", "Windows Job Object")
    def test_ebeveyn_zorla_olunce_cocuk_olur(self):
        ana = (
            "import sys, time\n"
            f"sys.path.insert(0, {KOK!r})\n"
            "import warm_process as h\n"
            "o = h._Oturum([sys.executable, '-c', 'import time; time.sleep(60)'], None, 0, None, None)\n"
            "print(o.surec.pid, bool(o.job), flush=True)\n"
            "time.sleep(60)\n")
        p = subprocess.Popen([sys.executable, "-c", ana], stdout=subprocess.PIPE)
        try:
            pid, job = p.stdout.readline().split()
            self.assertEqual(job, b"True")
            self.assertTrue(y.surec_calisiyor_mu(int(pid)))
        finally:
            p.kill()
            p.wait(5)
            p.stdout.close()
        self.assertTrue(bekle(lambda: y.surec_calisiyor_mu(int(pid)) is False))


class YenileyiciTestleri(Temel):
    def setUp(self):
        super().setUp()
        self.yol = os.path.join(self.tmp.name, "durum.json")
        yamalar = [
            mock.patch.object(y, "_HAZIR_ACIK", True),
            mock.patch.object(y, "_HAZIR", {"codex": h.HazirSurec(y._codex_tanit),
                                            "claude": h.HazirSurec()}),
            mock.patch.object(y, "codex_adaylari", return_value=[self.komut]),
            mock.patch.object(y, "_claude_hazir_komutu", return_value=self.komut),
        ]
        for m in yamalar:
            m.start()
            self.addCleanup(m.stop)

    def kalan(self, arac):
        return y.ortak.oku(self.yol)[arac]["bes_saat"]["kalan"]

    def test_codex_ayni_surecten_ve_taze(self):
        self.assertTrue(y.yenile_codex(self.yol)[0])
        pid, ilk = y._HAZIR["codex"].pid, self.kalan("codex")
        self.assertTrue(y.yenile_codex(self.yol)[0])
        self.assertEqual(y._HAZIR["codex"].pid, pid)
        self.assertEqual(self.kalan("codex"), ilk - 1)  # the fake returns a new value on every request

    def test_claude_ayni_surecten(self):
        with mock.patch.object(y.subprocess, "Popen", wraps=subprocess.Popen) as popen:
            self.assertTrue(y.yenile_claude(self.yol)[0])
            self.assertTrue(y.yenile_claude(self.yol)[0])
        self.assertEqual(popen.call_count, 1)

    def test_olen_surecten_sonra_yedek_yol(self):
        self.assertTrue(y.yenile_codex(self.yol)[0])
        surec = y._HAZIR["codex"]._oturum.surec
        surec.kill()
        surec.wait(5)
        with mock.patch.object(y, "_codex_sorgula_tek", wraps=y._codex_sorgula_tek) as tek:
            self.assertTrue(y.yenile_codex(self.yol)[0])
        self.assertEqual(tek.call_count, 1)
        self.assertTrue(y.yenile_codex(self.yol)[0])
        self.assertNotEqual(y._HAZIR["codex"].pid, surec.pid)

    def test_uc_kurtarmadan_sonra_hazir_yol_denenmez(self):
        cevap = {"rateLimits": {"primary": {"usedPercent": 1, "windowDurationMins": 300}}}
        with mock.patch.dict(os.environ, {"SAHTE_KIP": "hata"}), \
                mock.patch.object(y, "_codex_sorgula_tek", return_value=cevap), \
                mock.patch.object(y, "_codex_hazir_sorgula", wraps=y._codex_hazir_sorgula) as hazir:
            for _ in range(5):
                self.assertTrue(y.yenile_codex(self.yol)[0])
        self.assertEqual(hazir.call_count, h.HATA_SINIRI)
        self.assertIsNone(y._HAZIR["codex"].pid)

    def test_claude_satirsiz_ve_hatali_cevapta_yedek_yol(self):
        sonuc = subprocess.CompletedProcess(
            [], 0, b'{"is_error": false, "result": "Current session: 40% used"}', b"")
        for kip in ("satirsiz", "hata"):
            with mock.patch.dict(os.environ, {"SAHTE_KIP": kip}), \
                    mock.patch.object(y, "claude_komutu", return_value="claude"), \
                    mock.patch.object(y.subprocess, "run", return_value=sonuc):
                self.assertTrue(y.yenile_claude(self.yol)[0], kip)
            self.assertEqual(self.kalan("claude"), 60.0)
            self.assertIsNone(y._HAZIR["claude"].pid)

    def test_kapaliyken_ve_yamaliyken_hazir_yol_yok(self):
        with mock.patch.object(y, "_yedekli") as yedekli:
            with mock.patch.object(y, "claude_sorgula", return_value="Current session: 1% used"):
                self.assertTrue(y.yenile_claude(self.yol)[0])
            self.assertTrue(y.yenile_codex(self.yol, sorgu=lambda: {"rateLimits": {
                "primary": {"usedPercent": 1}}})[0])
            with mock.patch.object(y, "_HAZIR_ACIK", False):
                self.assertTrue(y.yenile_codex(self.yol)[0])
        yedekli.assert_not_called()

    def test_ortam_degiskeni_kapatir(self):
        with mock.patch.dict(os.environ, {"LIMIT_CUBUGU_HAZIR": "0"}):
            y.hazir_ac()
        self.assertFalse(y._HAZIR_ACIK)


if __name__ == "__main__":
    unittest.main()
