import json, os, tempfile, unittest
import gorevler


class GorevTesti(unittest.TestCase):
    def setUp(self):
        self.yol = os.path.join(tempfile.mkdtemp(), "g.json")

    def test_not_ve_hatirlatici(self):
        l = []
        self.assertIsNone(gorevler.ekle(l, "  ", 5))
        n = gorevler.ekle(l, "süt al", 0, simdi=100)
        h = gorevler.ekle(l, "toplantı", 10, simdi=100)
        self.assertIsNone(n["vakit"]); self.assertEqual(h["vakit"], 700)
        self.assertEqual(gorevler.vadesi_gelenler(l, 699), [])
        self.assertEqual([g["metin"] for g in gorevler.vadesi_gelenler(l, 700)], ["toplantı"])
        self.assertEqual(gorevler.vadesi_gelenler(l, 9999), [])   # iki kez haber verilmez

    def test_sil(self):
        l = []; a = gorevler.ekle(l, "a"); gorevler.ekle(l, "b"); gorevler.sil(l, a["id"])
        self.assertEqual([g["metin"] for g in l], ["b"])

    def test_kaydet_yukle(self):
        l = []; gorevler.ekle(l, "x", 3)
        self.assertTrue(gorevler.kaydet(self.yol, l))
        self.assertEqual(gorevler.yukle(self.yol), l)
        self.assertFalse(os.path.exists(self.yol + ".tmp"))

    def test_bozuk_dosya_yedeklenir(self):
        open(self.yol, "w").write("{bozuk")
        self.assertEqual(gorevler.yukle(self.yol), [])
        self.assertTrue(os.path.exists(self.yol + ".bozuk"))

    def test_dosya_yok(self):
        self.assertEqual(gorevler.yukle(self.yol), [])

    def test_atomik_yazma_hatasi(self):
        self.assertFalse(gorevler.atomik_yaz("/yok/klasor/x.json", {}))


class CozTesti(unittest.TestCase):
    def test_goreli(self):
        self.assertEqual(gorevler.hatirlatma_coz("10 dakika sonra su içmemi hatırlat"), ("su içmemi", 10))
        self.assertEqual(gorevler.hatirlatma_coz("Bana 2 saat sonra toplantıyı hatırlat")[1], 120)
        self.assertEqual(gorevler.hatirlatma_coz("yarım saat sonra ara beni hatırlat")[1], 30)

    def test_saat(self):
        import time
        simdi = time.mktime((2026, 12, 5, 10, 0, 0, 0, 0, -1))
        self.assertEqual(round(gorevler.hatirlatma_coz("saat 15:30'da ödevi hatırlat", simdi)[1]), 330)
        self.assertEqual(round(gorevler.hatirlatma_coz("saat 9'da kalkmayı hatırlat", simdi)[1]), 23 * 60)

    def test_hatirlatma_degil(self):
        self.assertIsNone(gorevler.hatirlatma_coz("10 dakika sonra ne olur?"))
        self.assertIsNone(gorevler.hatirlatma_coz("beni hatırlat"))
        self.assertIsNone(gorevler.hatirlatma_coz("saat 25:00'te hatırlat"))


if __name__ == "__main__":
    unittest.main()
