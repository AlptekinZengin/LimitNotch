"""tool_selection.py tests (fake connectors, temporary durum.json)."""
import os
import tempfile
import unittest
from unittest import mock

import connectors
import state_store as ortak
import tool_selection
from connectors import base


def _sahte(kimlik, sira, durum=base.KARARLI, bulunur=True, ad=None, kisa=""):
    class Sahte(base.Baglayici):
        pass

    s = Sahte()
    s.kimlik = kimlik
    s.ad = ad or kimlik.title()
    s.kisa_ad = kisa
    s.sira = sira
    s.durum = durum
    s.renk = "#112233"
    s.okuma_yolu = f"{kimlik} okuma yolu"
    s.bul = lambda: bulunur
    return s


class SecimTesti(unittest.TestCase):
    def setUp(self):
        self.a = _sahte("a", 1)
        self.b = _sahte("b", 2, durum=base.DENEYSEL)
        self.c = _sahte("c", 3, bulunur=False, kisa="CC")
        self.hepsi = [self.a, self.b, self.c]
        yamalar = [
            mock.patch.object(connectors, "hepsi", lambda: list(self.hepsi)),
            mock.patch.object(connectors, "kimlikler",
                              lambda: tuple(x.kimlik for x in self.hepsi)),
            mock.patch.object(connectors, "bulunanlar",
                              lambda: [x for x in self.hepsi if x.bul()]),
            mock.patch.object(connectors, "getir",
                              lambda k: next((x for x in self.hepsi if x.kimlik == k), None)),
        ]
        for y in yamalar:
            y.start()
            self.addCleanup(y.stop)
        self.klasor = tempfile.TemporaryDirectory()
        self.addCleanup(self.klasor.cleanup)
        self.yol = os.path.join(self.klasor.name, "durum.json")

    def test_kayitli_secim_filtrelenir_ve_kayit_sirasina_gore_doner(self):
        durum = {"araclar": ["c", "zzz", "a"]}
        self.assertEqual(tool_selection.kayitli_secim(durum), ["c", "zzz", "a"])
        self.assertEqual(tool_selection.etkin_kimlikler(durum), ["a", "c"])
        self.assertFalse(tool_selection.kurulum_gerekli(durum))

    def test_eski_kullanici_gecisi(self):
        durum = {"surum": 1, "b": {"kaynak": "otomatik"}, "a": {"guncellendi": 1}}
        self.assertEqual(tool_selection.etkin_kimlikler(durum), ["a", "b"])
        self.assertFalse(tool_selection.kurulum_gerekli(durum))

    def test_bos_durum_bulunan_kararlilar_ve_kurulum_gerekli(self):
        durum = {"surum": 1}
        self.assertEqual(tool_selection.etkin_kimlikler(durum), ["a"])
        self.assertTrue(tool_selection.kurulum_gerekli(durum))

    def test_hic_kararli_bulunmazsa_hepsi(self):
        self.a.bul = lambda: False
        self.assertEqual(tool_selection.etkin_kimlikler({}), ["a", "b", "c"])

    def test_secimi_kaydet_ve_oku(self):
        self.assertTrue(tool_selection.secimi_kaydet(["b", "a"], self.yol))
        durum = ortak.oku(self.yol)
        self.assertEqual(tool_selection.kayitli_secim(durum), ["b", "a"])
        self.assertEqual(tool_selection.etkin_kimlikler(durum), ["a", "b"])

    def test_bilgi_bilinen_ve_bilinmeyen(self):
        b = tool_selection.bilgi("c")
        self.assertEqual(b, {"ad": "C", "kisa_ad": "CC", "renk": "#112233",
                             "durum": base.KARARLI, "okuma_yolu": "c okuma yolu"})
        self.assertEqual(tool_selection.bilgi("b")["durum"], base.DENEYSEL)
        self.assertEqual(tool_selection.bilgi("yok"), {"ad": "yok", "kisa_ad": "yok", "renk": "#94A3B8",
                                              "durum": "kararli", "okuma_yolu": ""})

    def test_bozuk_degerler_istisna_firlatmaz(self):
        self.assertIsNone(tool_selection.kayitli_secim({"araclar": "x"}))
        self.assertEqual(tool_selection.kayitli_secim({"araclar": [1, "claude"]}), ["claude"])
        self.assertEqual(tool_selection.etkin_kimlikler({"araclar": "x"}), ["a"])
        self.assertEqual(tool_selection.etkin_kimlikler({"araclar": [1, "b"]}), ["b"])
        self.assertTrue(tool_selection.kurulum_gerekli({"araclar": None}))
        # a non-dict section does not count as an existing user: fallback path (detected stable = a),
        # "c" is not included
        self.assertEqual(tool_selection.etkin_kimlikler({"c": "dict degil"}), ["a"])
        self.assertTrue(tool_selection.kurulum_gerekli({"c": "dict degil"}))
        # if durum is not even a dict
        self.assertIsNone(tool_selection.kayitli_secim(None))
        self.assertIsInstance(tool_selection.etkin_kimlikler(None), list)
        self.assertFalse(tool_selection.kurulum_gerekli(None) is None)

    def test_bos_ya_da_taninmayan_secim_bos_liste_vermez(self):
        # The result must never be empty: the fallback path (detected stable = a) takes over.
        self.assertEqual(tool_selection.etkin_kimlikler({"araclar": []}), ["a"])
        self.assertEqual(tool_selection.etkin_kimlikler({"araclar": ["yok"]}), ["a"])

    def test_hepsi_istisna_atarsa_bos_doner(self):
        with mock.patch.object(connectors, "kimlikler", side_effect=RuntimeError("x")):
            self.assertEqual(tool_selection.etkin_kimlikler({}), [])


if __name__ == "__main__":
    unittest.main()
