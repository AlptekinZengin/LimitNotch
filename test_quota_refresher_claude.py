"""Unit tests for the quota_refresher.py Claude live read (real claude is not called; fake output is used)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from unittest import mock

os.environ["LIMITNOTCH_DIL"] = "tr"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import state_store as ortak  # noqa: E402
import quota_refresher as y  # noqa: E402

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Europe/Istanbul")
except Exception:  # without tzdata, timezone tests are skipped
    IST = None

# Real text captured with `claude -p /usage --output-format json` (Claude Code 2.1.332)
GERCEK_METIN = (
    "You are currently using your subscription to power your Claude Code usage\n\n"
    "Current session: 53% used · resets Nov 26, 12:09am (Europe/Istanbul)\n"
    "Current week (all models): 75% used · resets Nov 30, 10:59am (Europe/Istanbul)\n\n"
    "What's contributing to your usage?\nLast 24h · 617 requests · 27 sessions\n"
    "  63%  Start fresh when you switch tasks · run /clear\n"
)


GIRIS_METNI = (
    "Failed to authenticate: this login reached its time limit and cannot be renewed. Run "
    "`claude auth login` to sign in again, or use `claude setup-token` and set "
    "CLAUDE_CODE_OAUTH_TOKEN for unattended jobs"
)
MALIYET_METNI = "Total cost: $0.0000\nEstimated cost: $0.00\n"


def ist(*a):
    return datetime(*a, tzinfo=IST).timestamp()


@unittest.skipIf(IST is None, "zoneinfo/tzdata yok")
class TestClaudeAyristir(unittest.TestCase):
    def setUp(self):
        self.simdi = ist(2026, 11, 25, 20, 0)

    def test_gercek_cikti(self):
        a = y.claude_ayristir(GERCEK_METIN, self.simdi)
        self.assertEqual(a["bes_saat"], {"kalan": 47.0, "resets_at": ist(2026, 11, 26, 0, 9)})
        self.assertEqual(a["haftalik"], {"kalan": 25.0, "resets_at": ist(2026, 11, 30, 10, 59)})

    def test_yuzde_sinirlanir_ve_ondalik(self):
        a = y.claude_ayristir("Current session: 120% used\nCurrent week: 12.5% used", self.simdi)
        self.assertEqual(a["bes_saat"]["kalan"], 0.0)
        self.assertIsNone(a["bes_saat"]["resets_at"])
        self.assertEqual(a["haftalik"]["kalan"], 87.5)

    def test_yalniz_haftalik_sonnet_satiri_karismaz(self):
        metin = ("Current week (Sonnet only): 10% used · resets Nov 30, 10:59am (Europe/Istanbul)\n"
                 "Current week (all models): 40% used · resets Nov 30, 10:59am (Europe/Istanbul)\n")
        a = y.claude_ayristir(metin, self.simdi)
        self.assertEqual(a["haftalik"]["kalan"], 60.0)
        self.assertNotIn("bes_saat", a)

    def test_limit_satiri_yoksa_hata(self):
        with self.assertRaises(y.ClaudeHatasi):
            y.claude_ayristir("Please run /login", self.simdi)
        with self.assertRaises(y.ClaudeHatasi):
            y.claude_ayristir("", self.simdi)

    def test_reset_saat_bicimleri(self):
        s = self.simdi
        self.assertEqual(y.claude_reset_coz(" · resets 3pm (Europe/Istanbul)", s), ist(2026, 11, 26, 15, 0))
        self.assertEqual(y.claude_reset_coz(" · resets 9:30pm (Europe/Istanbul)", s), ist(2026, 11, 25, 21, 30))
        self.assertEqual(y.claude_reset_coz(" · resets 12am (Europe/Istanbul)", s), ist(2026, 11, 26, 0, 0))
        self.assertEqual(y.claude_reset_coz(" · resets Dec 1 at 12pm (Europe/Istanbul)", s), ist(2026, 12, 1, 12, 0))
        self.assertIsNone(y.claude_reset_coz(" · bilinmeyen", s))

    def test_yil_donumu(self):
        s = ist(2026, 12, 30, 12, 0)
        self.assertEqual(y.claude_reset_coz(" · resets Jan 2, 9am (Europe/Istanbul)", s), ist(2027, 1, 2, 9, 0))


class TestClaudeSorgula(unittest.TestCase):
    def _sonuc(self, stdout=b"", stderr=b"", kod=0):
        return subprocess.CompletedProcess([], kod, stdout, stderr)

    def test_json_result_doner_ve_pencere_acmaz(self):
        cikti = json.dumps({"type": "result", "is_error": False, "result": GERCEK_METIN}).encode("utf-8")
        with mock.patch.object(y.subprocess, "run", return_value=self._sonuc(cikti)) as r:
            self.assertEqual(y.claude_sorgula(komut="claude.exe"), GERCEK_METIN)
        arg, kw = r.call_args
        self.assertEqual(arg[0][:3], ["claude.exe", "-p", "/usage"])
        self.assertIn("--no-session-persistence", arg[0])
        self.assertEqual(kw["stdin"], subprocess.DEVNULL)
        if os.name == "nt":
            self.assertEqual(kw["creationflags"], y.CREATE_NO_WINDOW)

    def test_is_error(self):
        cikti = json.dumps({"is_error": True, "result": "Not logged in"}).encode()
        with mock.patch.object(y.subprocess, "run", return_value=self._sonuc(cikti)):
            with self.assertRaisesRegex(y.ClaudeHatasi, "Not logged in"):
                y.claude_sorgula(komut="claude.exe")

    def test_bayrak_tanimazsa_duz_komutla_tekrar(self):
        iyi = self._sonuc(json.dumps({"result": GERCEK_METIN}).encode())
        kotu = self._sonuc(stderr=b"error: unknown option '--safe-mode'", kod=1)
        with mock.patch.object(y.subprocess, "run", side_effect=[kotu, iyi]) as r:
            self.assertEqual(y.claude_sorgula(komut="claude.exe"), GERCEK_METIN)
        self.assertNotIn("--safe-mode", r.call_args_list[1][0][0])

    def test_zaman_asimi(self):
        with mock.patch.object(y.subprocess, "run", side_effect=subprocess.TimeoutExpired("c", 1)):
            with self.assertRaisesRegex(y.ClaudeHatasi, "zaman aşımı"):
                y.claude_sorgula(komut="claude.exe")

    def test_komut_yok(self):
        with mock.patch.object(y, "claude_komutu", return_value=None):
            with self.assertRaises(y.ClaudeHatasi):
                y.claude_sorgula()


def _cevap(veri, kod=0):
    return subprocess.CompletedProcess([], kod, json.dumps(veri, indent=None).encode("utf-8"), b"")


class TestClaudeGiris(unittest.TestCase):
    def test_gercek_giris_hatasi_cikis_kodu_1(self):
        s = _cevap({"is_error": True, "result": GIRIS_METNI}, kod=1)
        with mock.patch.object(y.subprocess, "run", return_value=s) as r:
            with self.assertRaises(y.ClaudeGirisHatasi):
                y.claude_sorgula(komut="claude.exe")
        self.assertEqual(r.call_count, 1)

    def test_baska_hata_giris_sayilmaz(self):
        s = _cevap({"is_error": True, "result": "API Error: 500 overloaded"}, kod=1)
        with mock.patch.object(y.subprocess, "run", return_value=s):
            with self.assertRaises(y.ClaudeHatasi) as c:
                y.claude_sorgula(komut="claude.exe")
        self.assertNotIsInstance(c.exception, y.ClaudeGirisHatasi)

    def test_auth_status_girissiz(self):
        durum = subprocess.CompletedProcess([], 1, b'{\n  "loggedIn": false\n}\n', b"")
        with mock.patch.object(y.subprocess, "run",
                               side_effect=[_cevap({"result": MALIYET_METNI}), durum]) as r:
            with self.assertRaises(y.ClaudeGirisHatasi):
                y.claude_sorgula(komut="claude.exe")
        arg, kw = r.call_args_list[1]
        self.assertEqual(arg[0], ["claude.exe", "auth", "status"])
        self.assertLessEqual(kw["timeout"], y.CLAUDE_ZAMAN_ASIMI)
        self.assertEqual(kw["stdin"], subprocess.DEVNULL)

    def test_auth_status_girisli_ya_da_bozuk_ise_metin_doner(self):
        for durum in (_cevap({"loggedIn": True}), subprocess.TimeoutExpired("c", 1),
                      subprocess.CompletedProcess([], 1, b"bozuk", b"")):
            with mock.patch.object(y.subprocess, "run",
                                   side_effect=[_cevap({"result": MALIYET_METNI}), durum]):
                self.assertEqual(y.claude_sorgula(komut="claude.exe"), MALIYET_METNI)

    def test_oturum_ortami_temizlenir(self):
        ortam = {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "a", "CLAUDE_AGENT_SDK_VERSION": "b",
                 "ANTHROPIC_BASE_URL": "c", "CLAUDE_CONFIG_DIR": "d", "PATH": "p"}
        with mock.patch.dict(os.environ, ortam, clear=True), \
                mock.patch.object(y.subprocess, "run",
                                  return_value=_cevap({"result": GERCEK_METIN})) as r:
            y.claude_sorgula(komut="claude.exe")
        self.assertEqual(r.call_args[1]["env"], {"CLAUDE_CONFIG_DIR": "d", "PATH": "p"})

    def test_claudecode_yoksa_ortama_dokunulmaz(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_BASE_URL": "c"}, clear=True):
            self.assertIsNone(y.claude_ortami())

    def test_yenile_giris_mesaji_tur_ve_veri_korunur(self):
        with tempfile.TemporaryDirectory() as tmp:
            yol = os.path.join(tmp, "durum.json")
            ortak.guncelle("claude", {"bes_saat": {"kalan": 78, "resets_at": 111.0}}, yol)
            onceki = ortak.oku(yol)

            def girissiz():
                raise y.ClaudeGirisHatasi("x")

            def baska():
                raise y.ClaudeHatasi("x")

            self.assertEqual(y.yenile_claude(yol, sorgu=girissiz),
                             (False, y.i18n.t("claude_giris_gerekli")))
            self.assertEqual(y.son_hata_turu("claude"), "giris")
            self.assertEqual(ortak.oku(yol), onceki)
            y.yenile_claude(yol, sorgu=baska)
            self.assertEqual(y.son_hata_turu("claude"), "diger")
            y.yenile_claude(yol, sorgu=lambda: GERCEK_METIN)
            self.assertIsNone(y.son_hata_turu("claude"))
        self.assertIsNone(y.son_hata_turu("hic_denenmedi"))


class TestYenileClaude(unittest.TestCase):
    def setUp(self):
        fd, self.yol = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        veri = ortak.bos_durum()
        veri["claude"] = {"kaynak": "otomatik", "bes_saat": {"kalan": 78, "resets_at": 111.0},
                          "haftalik": {"kalan": 91, "resets_at": 222.0}}
        veri["codex"] = {"kaynak": "elle", "bes_saat": {"kalan": 5}}
        ortak.yaz(veri, self.yol)

    def tearDown(self):
        os.remove(self.yol)

    def test_basarili_yazar(self):
        ok, mesaj = y.yenile_claude(self.yol, sorgu=lambda: GERCEK_METIN)
        self.assertTrue(ok, mesaj)
        veri = ortak.oku(self.yol)
        c = veri["claude"]
        self.assertEqual(c["kaynak"], y.CLAUDE_KAYNAK)
        self.assertEqual(c["bes_saat"]["kalan"], 47.0)
        self.assertEqual(c["haftalik"]["kalan"], 25.0)
        self.assertIsNotNone(c["bes_saat"]["resets_at"])
        self.assertEqual(veri["codex"]["bes_saat"]["kalan"], 5)  # does not touch other tools

    def test_hata_veriyi_korur(self):
        onceki = ortak.oku(self.yol)

        def hatali():
            raise y.ClaudeHatasi("zaman aşımı (25 sn)")

        ok, mesaj = y.yenile_claude(self.yol, sorgu=hatali)
        self.assertFalse(ok)
        self.assertIn("zaman aşımı", mesaj)
        self.assertEqual(ortak.oku(self.yol), onceki)

    def test_beklenmeyen_cikti_veriyi_korur(self):
        onceki = ortak.oku(self.yol)
        ok, _ = y.yenile_claude(self.yol, sorgu=lambda: None)
        self.assertFalse(ok)
        self.assertEqual(ortak.oku(self.yol), onceki)

    def test_yenile_kayit_tablosu_modul_fonksiyonunu_kullanir(self):
        with mock.patch.object(y, "claude_sorgula", return_value=GERCEK_METIN):
            self.assertEqual(y.yenile("claude", self.yol), (True, "Claude limitleri yenilendi"))


if __name__ == "__main__":
    unittest.main()
