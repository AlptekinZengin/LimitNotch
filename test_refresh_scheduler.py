"""refresh_scheduler.py unit tests (time and battery state are injected; no real waiting)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refresh_scheduler as o  # noqa: E402

A = ["claude", "codex", "antigravity"]


class Test(unittest.TestCase):
    def kur(self, pilde=False):
        self.t = [1000.0]
        self.pil = [pilde]
        return o.OtomatikPlan(zaman=lambda: self.t[0], pilde_mi=lambda: self.pil[0])

    def test_ilk_cagri_hepsi_vadeli(self):
        self.assertEqual(self.kur().vadesi_gelenler(A), A)

    def test_basari_sonrasi_120(self):
        p = self.kur()
        p.sonuc_bildir("claude", True, 1000)
        self.assertNotIn("claude", p.vadesi_gelenler(A, 1119))
        self.assertIn("claude", p.vadesi_gelenler(A, 1120))

    def test_pilde_300(self):
        p = self.kur(pilde=True)
        p.sonuc_bildir("claude", True, 1000)
        self.assertNotIn("claude", p.vadesi_gelenler(A, 1299))
        self.assertIn("claude", p.vadesi_gelenler(A, 1300))

    def test_geri_cekilme(self):
        for hata, aralik in [(1, 120), (2, 300), (3, 600), (5, 600)]:
            p = self.kur()
            for _ in range(hata):
                p.sonuc_bildir("codex", False, 1000)
            self.assertEqual(p.hata_sayisi("codex"), hata)
            self.assertNotIn("codex", p.vadesi_gelenler(A, 1000 + aralik - 1))
            self.assertIn("codex", p.vadesi_gelenler(A, 1000 + aralik))

    def test_pilde_geri_cekilme_pil_altina_inmez(self):
        p = self.kur(pilde=True)
        p.sonuc_bildir("codex", False, 1000)
        self.assertNotIn("codex", p.vadesi_gelenler(A, 1299))
        self.assertIn("codex", p.vadesi_gelenler(A, 1300))

    def test_basari_sayaci_sifirlar(self):
        p = self.kur()
        p.sonuc_bildir("claude", False, 1000)
        p.sonuc_bildir("claude", False, 1100)
        p.sonuc_bildir("claude", True, 1200)
        self.assertEqual(p.hata_sayisi("claude"), 0)
        self.assertEqual(p.son_deneme("claude"), 1200)
        self.assertIn("claude", p.vadesi_gelenler(A, 1320))

    def test_surerken_dondurulmez(self):
        p = self.kur()
        p.basladi("claude")
        self.assertEqual(p.vadesi_gelenler(A), ["codex", "antigravity"])
        p.sonuc_bildir("claude", True, 1000)
        self.assertNotIn("claude", p.vadesi_gelenler(A, 1100))

    def test_reset_gecince_hemen_vadeli(self):
        p = self.kur()
        p.sonuc_bildir("claude", True, 1000)
        r = {"claude": [1020]}
        self.assertNotIn("claude", p.vadesi_gelenler(A, 1024, resetler=r))
        self.assertIn("claude", p.vadesi_gelenler(A, 1025, resetler=r))

    def test_reset_sonrasi_tek_hizli_deneme(self):
        p = self.kur()
        p.sonuc_bildir("claude", True, 1000)
        r = {"claude": [1020]}
        p.basladi("claude", 1025)
        self.assertNotIn("claude", p.vadesi_gelenler(A, 1026, resetler=r))
        p.sonuc_bildir("claude", False, 1030)
        self.assertNotIn("claude", p.vadesi_gelenler(A, 1031, resetler=r))
        self.assertIn("claude", p.vadesi_gelenler(A, 1150, resetler=r))

    def test_reset_oncesi_baslayan_deneme_sayilmaz(self):
        p = self.kur()
        p.basladi("claude", 1000)
        p.sonuc_bildir("claude", True, 1030)
        self.assertIn("claude", p.vadesi_gelenler(A, 1031, resetler={"claude": [1020]}))

    def test_sira_korunur(self):
        p = self.kur()
        self.assertEqual(p.vadesi_gelenler(["antigravity", "claude"]), ["antigravity", "claude"])

    def test_son_deneme_yok(self):
        self.assertIsNone(self.kur().son_deneme("claude"))
        self.assertEqual(self.kur().hata_sayisi("claude"), 0)

    def test_pilde_mi_gercek(self):
        self.assertIsInstance(o.pilde_mi(), bool)


if __name__ == "__main__":
    unittest.main()
