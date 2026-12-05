# -*- coding: utf-8 -*-
# Yardimci fonksiyon testleri.  Calistirma:  python -m unittest -v
import io
import unittest

import araclar


class BelgeTesti(unittest.TestCase):
    def test_txt_okunur(self):
        metin, kesildi = araclar.belge_metni("not.txt", "Merhaba\n\n\n\nDünya".encode("utf-8"))
        self.assertEqual(metin, "Merhaba\n\nDünya")
        self.assertFalse(kesildi)

    def test_eski_turkce_kodlama(self):
        metin, _ = araclar.belge_metni("eski.txt", "Öğrenci şube".encode("cp1254"))
        self.assertEqual(metin, "Öğrenci şube")

    def test_uzun_belge_kesilir(self):
        metin, kesildi = araclar.belge_metni("uzun.md", ("a" * (araclar.MAX_SAKLA + 500)).encode())
        self.assertEqual(len(metin), araclar.MAX_SAKLA)
        self.assertTrue(kesildi)

    def test_bos_ve_desteklenmeyen_dosya(self):
        with self.assertRaises(ValueError):
            araclar.belge_metni("bos.txt", b"   \n  ")
        with self.assertRaises(ValueError):
            araclar.belge_metni("resim.png", b"\x89PNG")

    def test_bozuk_pdf(self):
        with self.assertRaises(ValueError):
            araclar.belge_metni("bozuk.pdf", b"bu bir pdf degil")

    def test_pdf_okunur(self):
        try:
            from reportlab.pdfgen import canvas
        except ImportError:
            self.skipTest("reportlab kurulu degil")
        tampon = io.BytesIO()
        c = canvas.Canvas(tampon)
        c.drawString(72, 750, "Fotosentez bitkilerin besin uretmesidir.")
        c.save()
        metin, _ = araclar.belge_metni("ders.pdf", tampon.getvalue())
        self.assertIn("Fotosentez", metin)


class BaslikTesti(unittest.TestCase):
    def test_temizleme(self):
        self.assertEqual(araclar.baslik_temizle('"Python Liste Sıralama."'), "Python Liste Sıralama")
        self.assertEqual(araclar.baslik_temizle("Başlık: **Fotosentez**\nAçıklama..."), "Fotosentez")
        self.assertEqual(araclar.baslik_temizle("", "yedek"), "yedek")
        self.assertEqual(araclar.baslik_temizle("  \n ", "yedek"), "yedek")
        self.assertTrue(araclar.baslik_temizle("x" * 60).endswith("…"))

    def test_kisa_baslik(self):
        self.assertEqual(araclar.kisa_baslik("Merhaba   dünya"), "Merhaba dünya")
        self.assertEqual(len(araclar.kisa_baslik("a" * 50)), 33)


class AramaTesti(unittest.TestCase):
    SOHBET = {"baslik": "Python Liste Sıralama",
              "mesajlar": [{"role": "user", "content": "İzmir'de hava nasıl?"}]}

    def test_baslikta_bulur(self):
        self.assertTrue(araclar.sohbet_eslesir(self.SOHBET, "python"))
        self.assertTrue(araclar.sohbet_eslesir(self.SOHBET, "SIRALAMA"))   # Turkce I/ı

    def test_mesajda_bulur(self):
        self.assertTrue(araclar.sohbet_eslesir(self.SOHBET, "izmir"))       # Turkce İ/i

    def test_bulamaz_ve_bos_sorgu(self):
        self.assertFalse(araclar.sohbet_eslesir(self.SOHBET, "fizik"))
        self.assertTrue(araclar.sohbet_eslesir(self.SOHBET, "  "))


class IlgiliKisimTesti(unittest.TestCase):
    def test_kisa_belge_aynen(self):
        self.assertEqual(araclar.ilgili_kisim("kısa metin", "soru"), "kısa metin")

    def test_soruya_uygun_parca_secilir(self):
        par = [f"Bölüm {i}. " + ("dolgu " * 150) for i in range(40)]
        par[27] = "Bölüm 27. Fotosentez klorofil sayesinde güneş ışığını kimyasal enerjiye çevirir. " + "dolgu " * 100
        metin = "\n\n".join(par)
        sonuc = araclar.ilgili_kisim(metin, "Fotosentez nasıl çalışır?", butce=4000)
        self.assertLessEqual(len(sonuc), 4000 + 100)
        self.assertIn("klorofil", sonuc)
        self.assertTrue(sonuc.startswith("Bölüm 0."))


if __name__ == "__main__":
    unittest.main()
