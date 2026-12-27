"""quota_refresher.py antigravity unit tests (fake JSON/hub files; no network and no real home directory)."""
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

os.environ["LIMITNOTCH_DIL"] = "tr"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quota_refresher as y  # noqa: E402
import state_store as ortak  # noqa: E402

OZET = {"response": {"groups": [
    {"displayName": "Gemini Models", "buckets": [
        {"bucketId": "gemini-weekly", "window": "weekly", "remainingFraction": 0.67,
         "resetTime": "2026-12-02T12:08:36Z"},
        {"bucketId": "gemini-5h", "window": "5h", "remainingFraction": 0.40,
         "resetTime": "2026-11-25T23:15:10Z"}]},
    {"displayName": "Claude and GPT models", "buckets": [
        {"bucketId": "3p-weekly", "window": "weekly", "remainingFraction": 1},
        {"bucketId": "3p-5h", "window": "5h", "remainingFraction": 1}]}]}}

DURUM = {"userStatus": {"cascadeModelConfigData": {"clientModelConfigs": [
    {"label": "Gemini 4 Neon (High)",
     "quotaInfo": {"remainingFraction": 0.40, "resetTime": "2026-11-25T23:15:10Z"}},
    {"label": "Claude Sonnet 5.5 (High)",
     "quotaInfo": {"remainingFraction": 1, "resetTime": "2026-11-26T01:29:02Z"}}]}}}


class TestAyristir(unittest.TestCase):
    def test_ozet_ana_grup_gemini_diger_gruplar_ayri(self):
        a = y.antigravity_ayristir(OZET)
        self.assertEqual(a["bes_saat"]["kalan"], 40.0)
        self.assertEqual(a["bes_saat"]["grup"], "Gemini")
        self.assertEqual(a["haftalik"]["kalan"], 67.0)
        self.assertEqual(a["haftalik"]["grup"], "Gemini")
        self.assertAlmostEqual(a["haftalik"]["resets_at"],
                               ortak.zaman_cevir("2026-12-02T12:08:36Z"))
        self.assertEqual(a["etiketler"], {"bes_saat": "5 Saatlik · Gemini (Neon)",
                                          "haftalik": "Haftalık · Gemini (Neon)"})
        self.assertEqual(a["diger_gruplar"],
                         {"Claude/GPT": {"bes_saat": 100.0, "haftalik": 100.0}})

    def test_claude_grubu_daha_azsa_bile_gemini_ana_kalir(self):
        v = json.loads(json.dumps(OZET))
        v["response"]["groups"][1]["buckets"][0]["remainingFraction"] = 0.2
        a = y.antigravity_ayristir(v)
        self.assertEqual(a["haftalik"]["grup"], "Gemini")
        self.assertEqual(a["haftalik"]["kalan"], 67.0)
        self.assertEqual(a["diger_gruplar"]["Claude/GPT"]["haftalik"], 20.0)

    def test_yalniz_claude_gpt_eski_davranis_etiket_yok(self):
        v = {"response": {"groups": [OZET["response"]["groups"][1]]}}
        a = y.antigravity_ayristir(v)
        self.assertEqual(a["bes_saat"]["grup"], "Claude/GPT")
        self.assertEqual(a["bes_saat"]["kalan"], 100.0)
        self.assertEqual(a["etiketler"], {})
        self.assertEqual(a["diger_gruplar"], {})

    def test_ana_grup_pencerede_yoksa_en_az_grup(self):
        v = json.loads(json.dumps(OZET))
        v["response"]["groups"][0]["buckets"] = [v["response"]["groups"][0]["buckets"][1]]  # 5h only
        v["response"]["groups"][1]["buckets"][0]["remainingFraction"] = 0.2
        a = y.antigravity_ayristir(v)
        self.assertEqual(a["bes_saat"]["grup"], "Gemini")
        self.assertEqual(a["haftalik"]["grup"], "Claude/GPT")
        self.assertEqual(a["haftalik"]["kalan"], 20.0)
        self.assertEqual(set(a["etiketler"]), {"bes_saat"})
        self.assertIsNone(a["diger_gruplar"]["Claude/GPT"].get("yok"))

    def test_user_status_yedegi_yalniz_bes_saat(self):
        a = y.antigravity_ayristir(DURUM)
        self.assertEqual(set(a), {"bes_saat", "etiketler", "diger_gruplar"})
        self.assertEqual(a["bes_saat"]["kalan"], 40.0)
        self.assertEqual(a["bes_saat"]["grup"], "Gemini")
        self.assertEqual(set(a["etiketler"]), {"bes_saat"})
        self.assertEqual(a["diger_gruplar"], {"Claude/GPT": {"bes_saat": 100.0, "haftalik": None}})

    def test_bos_ve_gecersiz(self):
        for v in ({}, [], None, {"response": {"groups": []}}):
            with self.assertRaises(y.AntigravityHatasi):
                y.antigravity_ayristir(v)


class TestYenile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.yol = os.path.join(self.tmp.name, "durum.json")

    def test_basari_yazar(self):
        ortak.guncelle("antigravity", {"haftalik": {"kalan": 81.0, "resets_at": 5}}, self.yol)
        ok, _ = y.yenile_antigravity(self.yol, sorgu=lambda: OZET)
        self.assertTrue(ok)
        b = ortak.oku(self.yol)["antigravity"]
        self.assertEqual(b["kaynak"], y.ANTIGRAVITY_KAYNAK)
        self.assertEqual(b["bes_saat"]["kalan"], 40.0)
        self.assertEqual(b["haftalik"]["kalan"], 67.0)

    def test_haftalik_yoksa_eskisi_kalir(self):
        ortak.guncelle("antigravity", {"haftalik": {"kalan": 81.0, "resets_at": 5}}, self.yol)
        ok, mesaj = y.yenile_antigravity(self.yol, sorgu=lambda: DURUM)
        self.assertTrue(ok)
        self.assertIn("haftalık alınamadı", mesaj)
        b = ortak.oku(self.yol)["antigravity"]
        self.assertEqual(b["haftalik"]["kalan"], 81.0)
        self.assertEqual(b["bes_saat"]["kalan"], 40.0)

    def test_baglanti_hatasi_false_ve_veri_korunur(self):
        ortak.guncelle("antigravity", {"bes_saat": {"kalan": 55.0, "resets_at": 5}}, self.yol)

        def bozuk():
            raise y.AntigravityHatasi("ConnectionRefusedError")
        ok, mesaj = y.yenile_antigravity(self.yol, sorgu=bozuk)
        self.assertFalse(ok)
        self.assertIn("mevcut veri korundu", mesaj)
        self.assertEqual(ortak.oku(self.yol)["antigravity"]["bes_saat"]["kalan"], 55.0)

    def test_kapali_hatasi_mesaji_birebir(self):
        ortak.guncelle("antigravity", {"bes_saat": {"kalan": 55.0, "resets_at": 5}}, self.yol)

        def kapali():
            raise y.AntigravityHatasi("Antigravity kapalı (çalışan dil sunucusu yok)")
        ok, mesaj = y.yenile_antigravity(self.yol, sorgu=kapali)
        self.assertFalse(ok)
        self.assertEqual(mesaj, "Antigravity kapalı · açılınca kendiliğinden okunur")
        self.assertEqual(ortak.oku(self.yol)["antigravity"]["bes_saat"]["kalan"], 55.0)

    def test_eski_diger_gruplar_ve_etiketler_tamamen_degisir(self):
        ortak.guncelle("antigravity", {"diger_gruplar": {"Eski": {"bes_saat": 1.0}},
                                       "etiketler": {"haftalik": "eski"}}, self.yol)
        ok, _ = y.yenile_antigravity(self.yol, sorgu=lambda: OZET)
        self.assertTrue(ok)
        b = ortak.oku(self.yol)["antigravity"]
        self.assertEqual(set(b["diger_gruplar"]), {"Claude/GPT"})
        self.assertEqual(b["etiketler"]["haftalik"], "Haftalık · Gemini (Neon)")

    def test_beklenmeyen_hata_false(self):
        ok, _ = y.yenile_antigravity(self.yol, sorgu=lambda: 1 / 0)
        self.assertFalse(ok)


AGY_CIKTI = {"status": "SUCCESS", "command": {"name": "usage", "data": {"groups": [
    {"name": "Gemini Models", "buckets": [
        {"id": "gemini-weekly", "window": "weekly", "remaining_fraction": 0.93,
         "reset_time": "2027-01-03T06:31:55Z"},
        {"id": "gemini-5h", "window": "5h", "remaining_fraction": 0.89,
         "reset_time": "2026-12-27T21:53:58Z"}]},
    {"name": "Claude and GPT models", "buckets": [
        {"id": "3p-weekly", "window": "weekly", "remaining_fraction": 1},
        {"id": "3p-5h", "window": "5h", "remaining_fraction": 1}]}]}}}


class TestAgy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.yol = os.path.join(self.tmp.name, "durum.json")
        ortak.guncelle("antigravity", {"bes_saat": {"kalan": 55.0, "resets_at": 5}}, self.yol)

    def _surec(self, stdout):
        return mock.Mock(stdout=io.BytesIO(stdout), wait=mock.Mock(return_value=0))

    def test_cevirme(self):
        a = y.antigravity_ayristir(y.agy_cevir(AGY_CIKTI))
        self.assertEqual(a["bes_saat"]["kalan"], 89.0)
        self.assertEqual(a["haftalik"]["kalan"], 93.0)
        self.assertEqual(a["haftalik"]["resets_at"], ortak.zaman_cevir("2027-01-03T06:31:55Z"))
        self.assertEqual(a["diger_gruplar"], {"Claude/GPT": {"bes_saat": 100.0, "haftalik": 100.0}})

    def test_oran_yok_reset_varsa_limit_bitmistir(self):
        veri = json.loads(json.dumps(AGY_CIKTI))
        for b in veri["command"]["data"]["groups"][0]["buckets"]:
            if b["window"] == "5h":
                del b["remaining_fraction"]
        a = y.antigravity_ayristir(y.agy_cevir(veri))
        self.assertEqual((a["bes_saat"]["kalan"], a["bes_saat"]["grup"]), (0.0, "Gemini"))

    def test_sorgula_penceresiz_calistirir(self):
        s = self._surec(json.dumps(AGY_CIKTI).encode())
        with mock.patch.object(y.subprocess, "Popen", return_value=s) as r:
            y.agy_sorgula(komut="agy.exe")
        arg, kw = r.call_args
        self.assertEqual(arg[0], ["agy.exe", "usage", "--json"])
        self.assertEqual(kw["stdin"], subprocess.DEVNULL)
        self.assertEqual(kw["cwd"], tempfile.gettempdir())
        if os.name == "nt":
            self.assertEqual(kw["creationflags"], y.CREATE_NO_WINDOW)

    def test_yok_bozuk_zaman_asimi(self):
        with mock.patch.object(y, "agy_komutu", return_value=None):
            with self.assertRaises(y.AntigravityHatasi):
                y.agy_sorgula()
        for yan in (self._surec(b""), self._surec(b"bozuk"), self._surec(b'{"status":"ERROR"}'),
                    self._surec(b'{"status":"SUCCESS"}'), self._surec(b"[]"), OSError()):
            with mock.patch.object(y.subprocess, "Popen", side_effect=[yan]):
                with self.assertRaises(y.AntigravityHatasi):
                    y.agy_sorgula(komut="agy.exe")

    def _gercek_surec(self, kod):
        """Starts a small python process in place of agy; returns (patch, started processes)."""
        asil, acilan = subprocess.Popen, []

        def ac(arg, **kw):
            acilan.append(asil([sys.executable, "-c", kod], **kw))
            return acilan[-1]
        return mock.patch.object(y.subprocess, "Popen", side_effect=ac), acilan

    def test_json_gelince_surecin_kapanmasi_beklenmez(self):
        kod = ("import sys,time\nsys.stdout.write(%r + chr(10)); sys.stdout.flush()\ntime.sleep(3)"
               % json.dumps(AGY_CIKTI))
        yama, acilan = self._gercek_surec(kod)
        with yama:
            veri = y.agy_sorgula(komut="agy.exe")
        self.assertIsNone(acilan[0].poll())  # the process was still running when the response arrived
        self.assertEqual(veri, y.agy_cevir(AGY_CIKTI))
        self.assertEqual(acilan[0].wait(timeout=10), 0)  # it exited on its own, without being killed

    def test_cok_satirli_json_tamamlaninca_okunur(self):
        yama, acilan = self._gercek_surec("print(%r)" % json.dumps(AGY_CIKTI, indent=2))
        with yama:
            self.assertEqual(y.agy_sorgula(komut="agy.exe"), y.agy_cevir(AGY_CIKTI))
        acilan[0].wait(timeout=10)

    def test_cevap_yoksa_surec_kapatilir(self):
        yama, acilan = self._gercek_surec("import time; time.sleep(30)")
        with yama, self.assertRaises(y.AntigravityHatasi):
            y.agy_sorgula(zaman_asimi=0.3, komut="agy.exe")
        self.assertIsNotNone(acilan[0].poll())

    def test_kapali_kapi_bekletmez_acik_kapi_okunur(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            kapali = s.getsockname()[1]
        bas = time.monotonic()
        with self.assertRaises(OSError):
            y._antigravity_rpc(kapali, "x", "RetrieveUserQuotaSummary", 4.0)
        self.assertLess(time.monotonic() - bas, 1.0)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()
            self.assertTrue(y._kapi_acik_mi(s.getsockname()[1]))

    def test_komut_yolu_localappdata_yedegi(self):
        aday = os.path.join(self.tmp.name, "agy", "bin", "agy.exe")
        os.makedirs(os.path.dirname(aday))
        open(aday, "w").close()
        with mock.patch.object(y.shutil, "which", return_value=None), \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": self.tmp.name}):
            self.assertEqual(y.agy_komutu(), aday)

    def _sira(self, hub, agy, gizli):
        """Records the hub -> agy -> gizli call order without starting a real process."""
        import antigravity_headless
        cagrilar = []

        def sahte(ad, sonuc):
            def fn(*a, **kw):
                cagrilar.append(ad)
                if isinstance(sonuc, Exception):
                    raise sonuc
                return sonuc
            return fn
        hub_fn = sahte("hub", hub)
        # _HUB_SORGUSU is bound to the same fake too: the code should treat it as the "real hub path"
        with mock.patch.object(y, "antigravity_sorgula", hub_fn), \
                mock.patch.object(y, "_HUB_SORGUSU", hub_fn), \
                mock.patch.object(y, "agy_sorgula", sahte("agy", agy)), \
                mock.patch.object(antigravity_headless, "gizli_oku", sahte("gizli", gizli)):
            sonuc = y.yenile_antigravity(self.yol)
        return cagrilar, sonuc

    def test_hub_basarili_agy_cagrilmaz(self):
        cagrilar, (ok, mesaj) = self._sira(OZET, y.agy_cevir(AGY_CIKTI), None)
        self.assertEqual((cagrilar, ok, mesaj), (["hub"], True, y.i18n.t("agy_yenilendi")))

    def test_hub_olmazsa_agy(self):
        kapali = y.AntigravityHatasi(y.i18n.t("agy_kapali_hata"))
        for hata in (kapali, y.AntigravityHatasi("ConnectionRefusedError")):
            cagrilar, (ok, mesaj) = self._sira(hata, y.agy_cevir(AGY_CIKTI), None)
            self.assertEqual((cagrilar, ok, mesaj),
                             (["hub", "agy"], True, y.i18n.t("agy_cli_yenilendi")))
            self.assertIsNone(y.son_hata_turu("antigravity"))
        b = ortak.oku(self.yol)["antigravity"]
        self.assertEqual(b["kaynak"], y.i18n.t("kaynak_otomatik_cli"))
        self.assertEqual(b["bes_saat"]["kalan"], 89.0)

    def test_kapali_ve_agy_olmazsa_gizli_veri_korunur(self):
        onceki = ortak.oku(self.yol)
        kapali = y.AntigravityHatasi(y.i18n.t("agy_kapali_hata"))
        cagrilar, (ok, mesaj) = self._sira(kapali, y.AntigravityHatasi("x"), None)
        self.assertEqual((cagrilar, ok, mesaj),
                         (["hub", "agy", "gizli"], False, y.i18n.t("agy_kapali_not")))
        self.assertEqual(y.son_hata_turu("antigravity"), "diger")
        self.assertEqual(ortak.oku(self.yol), onceki)

    def test_kapali_degilse_gizli_denenmez(self):
        onceki = ortak.oku(self.yol)
        cagrilar, (ok, mesaj) = self._sira(y.AntigravityHatasi("ConnectionRefusedError"),
                                           y.AntigravityHatasi("x"), None)
        self.assertEqual((cagrilar, ok), (["hub", "agy"], False))
        self.assertIn("ConnectionRefusedError", mesaj)
        self.assertEqual(ortak.oku(self.yol), onceki)

    def test_sorgu_verilmisse_agy_baslatilmaz(self):
        def kapali():
            raise y.AntigravityHatasi(y.i18n.t("agy_kapali_hata"))
        with mock.patch.object(y.subprocess, "run") as r:
            ok, _ = y.yenile_antigravity(self.yol, sorgu=kapali)
        self.assertFalse(ok)
        r.assert_not_called()


class TestSorgula(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _hub(self, ad, port, mtime):
        yol = os.path.join(self.tmp.name, ad)
        with open(yol, "w") as f:
            json.dump({"httpPort": port, "csrfToken": "sahte"}, f)
        os.utime(yol, (mtime, mtime))
        return yol

    def test_hub_sirasi_en_yeni_once(self):
        self._hub("hub_1.json", 1, 100)
        self._hub("hub_2.json", 2, 300)
        self._hub("hub_3.json", 3, 200)
        sira = [os.path.basename(f) for f in y.antigravity_hub_dosyalari(
            os.path.join(self.tmp.name, "hub_*.json"))]
        self.assertEqual(sira, ["hub_2.json", "hub_3.json", "hub_1.json"])

    def test_olu_hub_atlanir_canli_kullanilir(self):
        d = [self._hub("hub_a.json", 11, 300), self._hub("hub_b.json", 22, 200),
             self._hub("hub_c.json", 33, 100)]
        denenen = []

        def rpc(port, csrf, yontem, zaman):
            denenen.append(port)
            if port != 22:
                raise ConnectionRefusedError()
            return OZET
        self.assertEqual(y.antigravity_sorgula(hub_dosyalari=d, rpc=rpc), OZET)
        self.assertEqual(denenen, [11, 22])

    def test_ozet_olmazsa_user_status(self):
        d = [self._hub("hub_a.json", 11, 300)]

        def rpc(port, csrf, yontem, zaman):
            if yontem == "RetrieveUserQuotaSummary":
                raise ValueError("bozuk")
            return DURUM
        self.assertEqual(y.antigravity_sorgula(hub_dosyalari=d, rpc=rpc), DURUM)

    def test_hepsi_olu_hata(self):
        d = [self._hub("hub_a.json", 11, 300), self._hub("hub_b.json", 22, 200)]

        def rpc(*a):
            raise ConnectionRefusedError()
        with self.assertRaises(y.AntigravityHatasi):
            y.antigravity_sorgula(hub_dosyalari=d, rpc=rpc)

    def test_hub_yoksa_hata(self):
        with self.assertRaises(y.AntigravityHatasi):
            y.antigravity_sorgula(hub_dosyalari=[], rpc=lambda *a: OZET)


class TestSurecKontrol(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _hub(self, ad, port, mtime, pid=None):
        yol = os.path.join(self.tmp.name, ad)
        veri = {"httpPort": port, "csrfToken": "sahte"}
        if pid is not None:
            veri["pid"] = pid
        with open(yol, "w") as f:
            json.dump(veri, f)
        os.utime(yol, (mtime, mtime))
        return yol

    def test_olu_pidler_atlanir_yalniz_canli_denenir(self):
        d = [self._hub(f"hub_{i}.json", 100 + i, 500 - i, pid=1000 + i) for i in range(5)]
        d.append(self._hub("hub_canli.json", 777, 10, pid=9))
        denenen = []

        def rpc(port, csrf, yontem, zaman):
            denenen.append(port)
            return OZET
        self.assertEqual(y.antigravity_sorgula(hub_dosyalari=d, rpc=rpc,
                                               surec_kontrol=lambda pid: pid == 9), OZET)
        self.assertEqual(denenen, [777])

    def test_hepsi_olu_hemen_hata_rpc_cagrilmaz(self):
        d = [self._hub(f"hub_{i}.json", 100 + i, 500 - i, pid=1000 + i) for i in range(6)]
        cagri = []
        b = time.time()
        with self.assertRaises(y.AntigravityHatasi) as c:
            y.antigravity_sorgula(hub_dosyalari=d, rpc=lambda *a: cagri.append(a),
                                  surec_kontrol=lambda pid: False)
        self.assertLess(time.time() - b, 0.5)
        self.assertEqual(cagri, [])
        self.assertIn("kapalı", str(c.exception))

    def test_pid_olmayan_hub_eskisi_gibi_denenir(self):
        d = [self._hub("hub_a.json", 11, 300)]
        denenen = []

        def rpc(port, csrf, yontem, zaman):
            denenen.append(port)
            return OZET
        self.assertEqual(y.antigravity_sorgula(hub_dosyalari=d, rpc=rpc,
                                               surec_kontrol=lambda pid: None), OZET)
        self.assertEqual(denenen, [11])

    def test_uc_canli_en_cok_ikisi_denenir(self):
        d = [self._hub(f"hub_{i}.json", 10 + i, 500 - i, pid=50 + i) for i in range(3)]
        denenen = []

        def rpc(port, csrf, yontem, zaman):
            denenen.append(port)
            raise ConnectionRefusedError()
        with self.assertRaises(y.AntigravityHatasi):
            y.antigravity_sorgula(hub_dosyalari=d, rpc=rpc, surec_kontrol=lambda pid: True)
        self.assertEqual(denenen, [10, 11])

    def _ad_ile(self, ad):
        eski = y.surec_adi
        y.surec_adi = lambda pid: ad
        self.addCleanup(setattr, y, "surec_adi", eski)
        y.surec_calisiyor_mu_eski = y.surec_calisiyor_mu
        y.surec_calisiyor_mu = lambda pid: True
        self.addCleanup(setattr, y, "surec_calisiyor_mu", y.surec_calisiyor_mu_eski)

    def test_canli_ama_cmd_exe_olu_sayilir_rpc_yok(self):
        self._ad_ile("cmd.exe")
        self.assertIs(y.antigravity_sureci_mi(3320), False)
        d = [self._hub("hub_x.json", 11, 300, pid=3320)]
        cagri = []
        with self.assertRaises(y.AntigravityHatasi):
            y.antigravity_sorgula(hub_dosyalari=d, rpc=lambda *a: cagri.append(a))
        self.assertEqual(cagri, [])
        self.assertIsNone(y.antigravity_canli_pid(d))

    def test_language_server_canli(self):
        self._ad_ile("language_server.exe")
        self.assertIs(y.antigravity_sureci_mi(3320), True)

    def test_ad_alinamazsa_canli(self):
        self._ad_ile(None)
        self.assertIs(y.antigravity_sureci_mi(3320), True)

    def test_antigravity_sureci_mi_gercek_python_false(self):
        self.assertIs(y.antigravity_sureci_mi(os.getpid()), False if os.name == "nt" else True)

    def test_surec_calisiyor_mu_gercek(self):
        self.assertIs(y.surec_calisiyor_mu(os.getpid()), True)
        self.assertIsNone(y.surec_calisiyor_mu(-1))
        self.assertIsNone(y.surec_calisiyor_mu(0))
        self.assertIsNone(y.surec_calisiyor_mu("12"))
        self.assertIn(y.surec_calisiyor_mu(4_000_000), (False, None))


class TestCanliPid(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _hub(self, ad, mtime, icerik):
        yol = os.path.join(self.tmp.name, ad)
        with open(yol, "w") as f:
            f.write(icerik if isinstance(icerik, str) else json.dumps(icerik))
        os.utime(yol, (mtime, mtime))
        return yol

    def test_olu_ve_canli_karisik_canlinin_pidi(self):
        d = [self._hub("hub_a.json", 300, {"pid": 11}), self._hub("hub_b.json", 200, {"pid": 22}),
             self._hub("hub_c.json", 100, {"pid": 33})]
        self.assertEqual(y.antigravity_canli_pid(d, lambda pid: pid == 22), 22)

    def test_hepsi_olu_none(self):
        d = [self._hub("hub_a.json", 300, {"pid": 11}), self._hub("hub_b.json", 200, {"pid": 22})]
        self.assertIsNone(y.antigravity_canli_pid(d, lambda pid: False))
        self.assertIsNone(y.antigravity_canli_pid([], lambda pid: True))

    def test_bozuk_json_atlanir(self):
        d = [self._hub("hub_a.json", 300, "{bozuk"), self._hub("hub_b.json", 200, {"pid": 5}),
             os.path.join(self.tmp.name, "yok.json")]
        self.assertEqual(y.antigravity_canli_pid(d, lambda pid: True), 5)

    def test_sorgu_istisnasi_yutulur(self):
        d = [self._hub("hub_a.json", 300, {"pid": 1}), self._hub("hub_b.json", 200, {"pid": 2})]

        def kontrol(pid):
            if pid == 1:
                raise RuntimeError("x")
            return True
        self.assertEqual(y.antigravity_canli_pid(d, kontrol), 2)


if __name__ == "__main__":
    unittest.main()
