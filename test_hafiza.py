# -*- coding: utf-8 -*-
# Hafiza modulunun testleri.  Calistirma:  python -m unittest -v
import os
import tempfile
import unittest

import hafiza


class OnemliMiTesti(unittest.TestCase):
    def test_onemli_bilgiler_kabul(self):
        for b in ["Kullanıcının adı Ali", "Kullanıcı 11. sınıf öğrencisi",
                  "Kullanıcı yazılım mühendisi olmak istiyor", "Kullanıcı İzmir'de yaşıyor"]:
            self.assertTrue(hafiza.onemli_mi(b), b)

    def test_gereksiz_bilgiler_red(self):
        for b in ["Kullanıcı merhaba dedi", "Kullanıcı Python sordu", "Kullanıcı teşekkür etti",
                  "Kullanıcı bugün yorgun", "Ali", "Kullanıcı", "Hava güzel"]:
            self.assertFalse(hafiza.onemli_mi(b), b)


class EtiketTesti(unittest.TestCase):
    def test_hatirla_eklenir_ve_ekrandan_silinir(self):
        notlar = []
        temiz, eklenen, _ = hafiza.etiketleri_isle(
            "Memnun oldum Ali!\n[[HATIRLA: Kullanıcının adı Ali]]\n[[HATIRLA: Kullanıcı 11. sınıf öğrencisi]]", notlar)
        self.assertEqual(temiz, "Memnun oldum Ali!")
        self.assertEqual(eklenen, ["Kullanıcının adı Ali", "Kullanıcı 11. sınıf öğrencisi"])
        self.assertEqual(notlar, eklenen)

    def test_selamlasma_kaydedilmez(self):
        notlar = []
        temiz, eklenen, _ = hafiza.etiketleri_isle("Selam!\n[[HATIRLA: Kullanıcı merhaba dedi]]", notlar)
        self.assertEqual(temiz, "Selam!")
        self.assertEqual(notlar, [])

    def test_ayni_bilgi_tekrar_eklenmez(self):
        notlar = ["Kullanıcının adı Ali"]
        hafiza.etiketleri_isle("Tamam [[HATIRLA: kullanıcının adı ali]]", notlar)
        self.assertEqual(len(notlar), 1)

    def test_unut_ve_guncelle(self):
        notlar = ["Kullanıcının adı Ali", "Kullanıcı 11. sınıf öğrencisi"]
        _, eklenen, silinen = hafiza.etiketleri_isle(
            "Peki.\n[[UNUT: Kullanıcının adı Ali]]\n[[HATIRLA: Kullanıcının adı Veli]]", notlar)
        self.assertEqual(silinen, ["Kullanıcının adı Ali"])
        self.assertEqual(eklenen, ["Kullanıcının adı Veli"])
        self.assertNotIn("Kullanıcının adı Ali", notlar)

    def test_bir_cevapta_en_fazla_uc_not(self):
        notlar = []
        metin = "x " + " ".join(f"[[HATIRLA: Kullanıcı bilgi numarası {i}]]" for i in range(6))
        hafiza.etiketleri_isle(metin, notlar)
        self.assertEqual(len(notlar), hafiza.MAX_YENI_NOT)

    def test_tek_koseli_parantez_de_yakalanir(self):
        notlar = []
        temiz, _, _ = hafiza.etiketleri_isle("Tamam [HATIRLA: Kullanıcı satranç oynamayı seviyor]", notlar)
        self.assertEqual(temiz, "Tamam")
        self.assertEqual(len(notlar), 1)


class AkisTesti(unittest.TestCase):
    def test_yarim_etiket_gorunmez(self):
        self.assertEqual(hafiza.gorunen_metin("Merhaba Ali!\n[[HATIRLA: Kullanıcının a"), "Merhaba Ali!")
        self.assertEqual(hafiza.gorunen_metin("Merhaba Ali!\n["), "Merhaba Ali!")
        self.assertEqual(hafiza.gorunen_metin("Normal cevap"), "Normal cevap")


class DosyaTesti(unittest.TestCase):
    def test_kaydet_ve_yukle(self):
        with tempfile.TemporaryDirectory() as d:
            yol = os.path.join(d, "h.json")
            self.assertTrue(hafiza.kaydet(yol, ["Kullanıcının adı Ali", "Kullanıcı merhaba dedi"]))
            self.assertEqual(hafiza.yukle(yol), ["Kullanıcının adı Ali"])   # gereksiz not yuklenirken elenir

    def test_dosya_yoksa_bos(self):
        self.assertEqual(hafiza.yukle("olmayan_dosya_12345.json"), [])

    def test_bozuk_dosya_bos(self):
        with tempfile.TemporaryDirectory() as d:
            yol = os.path.join(d, "h.json")
            with open(yol, "w", encoding="utf-8") as f:
                f.write("{bozuk")
            self.assertEqual(hafiza.yukle(yol), [])


if __name__ == "__main__":
    unittest.main()
