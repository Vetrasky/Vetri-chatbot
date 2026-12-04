# -*- coding: utf-8 -*-
# Gorsel yardimcilarinin testleri.  Calistirma:  python -m unittest -v
import io
import random
import unittest

from PIL import Image

import gorsel


def resim_baytlari(boyut=(100, 80), mod="RGB", bicim="PNG", renk=(200, 30, 30)):
    img = Image.new(mod, boyut, renk)
    tampon = io.BytesIO()
    img.save(tampon, format=bicim)
    return tampon.getvalue()


class KucultTesti(unittest.TestCase):
    def test_buyuk_resim_kucultulur(self):
        jpeg = gorsel.kucult(resim_baytlari((4000, 3000)))
        img = Image.open(io.BytesIO(jpeg))
        self.assertEqual(img.format, "JPEG")
        self.assertLessEqual(max(img.size), gorsel.MAX_KENAR)

    def test_kucuk_resim_buyutulmez(self):
        img = Image.open(io.BytesIO(gorsel.kucult(resim_baytlari((100, 80)))))
        self.assertEqual(img.size, (100, 80))

    def test_saydam_png_jpeg_olur(self):
        veri = resim_baytlari((50, 50), mod="RGBA", renk=(0, 0, 0, 0))
        img = Image.open(io.BytesIO(gorsel.kucult(veri)))
        self.assertEqual(img.mode, "RGB")
        self.assertGreater(img.getpixel((5, 5))[0], 240)   # saydam alan beyaz oldu

    def test_gurultulu_resim_boyut_sinirinin_altinda(self):
        rnd = random.Random(1)
        img = Image.frombytes("RGB", (1600, 1200), bytes(rnd.randrange(256) for _ in range(1600 * 1200 * 3)))
        tampon = io.BytesIO()
        img.save(tampon, format="PNG")
        self.assertLessEqual(len(gorsel.kucult(tampon.getvalue())), gorsel.MAX_BAYT)

    def test_resim_olmayan_dosya(self):
        with self.assertRaises(ValueError):
            gorsel.kucult(b"bu resim degil")


class MesajTesti(unittest.TestCase):
    def test_icerik_resimsiz_duz_metin(self):
        self.assertEqual(gorsel.icerik("merhaba", []), "merhaba")

    def test_icerik_resimli(self):
        parcalar = gorsel.icerik("bu ne?", [b"abc", b"def"])
        self.assertEqual(parcalar[0], {"type": "text", "text": "bu ne?"})
        self.assertTrue(parcalar[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(len(parcalar), 3)

    def test_en_fazla_uc_resim(self):
        self.assertEqual(len(gorsel.icerik("x", [b"1"] * 5)), 1 + gorsel.MAX_RESIM)

    def test_paket_sadece_son_resimli_mesaji_gonderir(self):
        mesajlar = [
            {"role": "user", "content": "ilk", "gid": "a", "gorsel": 1},
            {"role": "assistant", "content": "c1"},
            {"role": "user", "content": "ikinci", "gid": "b", "gorsel": 1},
            {"role": "assistant", "content": "c2"},
            {"role": "user", "content": "ucuncu"},
        ]
        paket, var = gorsel.mesaj_paketi(mesajlar, {"a": [b"1"], "b": [b"2"]})
        self.assertTrue(var)
        self.assertIn("görsel eklenmişti", paket[0]["content"])   # eski resim metne dondu
        self.assertIsInstance(paket[2]["content"], list)           # son resim gonderildi
        self.assertEqual(paket[4]["content"], "ucuncu")

    def test_resim_cok_gerideyse_gonderilmez(self):
        mesajlar = [{"role": "user", "content": "foto", "gid": "a", "gorsel": 1}]
        for i in range(gorsel.SON_MESAJ_PENCERESI):
            mesajlar.append({"role": "assistant" if i % 2 == 0 else "user", "content": f"m{i}"})
        paket, var = gorsel.mesaj_paketi(mesajlar, {"a": [b"1"]})
        self.assertFalse(var)
        self.assertIsInstance(paket[0]["content"], str)

    def test_depoda_olmayan_resim_notla_gecer(self):
        """Uygulama yeniden acildiktan sonra resim baytlari yoktur; mesaj yine de bozulmaz."""
        paket, var = gorsel.mesaj_paketi([{"role": "user", "content": "bak", "gid": "x", "gorsel": 1}], {})
        self.assertFalse(var)
        self.assertEqual(paket[0]["content"], "bak\n[Bu mesajda görsel eklenmişti]")


class EkMetinTesti(unittest.TestCase):
    def test_yapistirilan_metin_mesaja_eklenir(self):
        paket, _ = gorsel.mesaj_paketi([{"role": "user", "content": "özetle", "ek": ["uzun metin A", "uzun metin B"]}], {})
        self.assertIn("özetle", paket[0]["content"])
        self.assertIn("[Yapıştırılan metin 1]\nuzun metin A", paket[0]["content"])
        self.assertIn("[Yapıştırılan metin 2]\nuzun metin B", paket[0]["content"])

    def test_ekli_olmayan_mesaj_degismez(self):
        paket, _ = gorsel.mesaj_paketi([{"role": "user", "content": "merhaba"}], {})
        self.assertEqual(paket[0]["content"], "merhaba")

    def test_kucuk_onizleme(self):
        url = gorsel.kucuk_resim(gorsel.kucult(resim_baytlari((800, 600))))
        self.assertTrue(url.startswith("data:image/jpeg;base64,"))
        import base64
        img = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
        self.assertLessEqual(max(img.size), 96)


class DusunceTesti(unittest.TestCase):
    def test_tamamlanmis_blok_silinir(self):
        self.assertEqual(gorsel.gorunur_metin("<think>hmm\nbir bakalim</think>\n\nMerhaba!"), "Merhaba!")
        self.assertEqual(gorsel.gorunur_metin("Normal cevap"), "Normal cevap")

    def test_akis_sirasinda_acik_blok_gorunmez(self):
        self.assertEqual(gorsel.gorunur_metin("<think>dusunuyor"), "")
        self.assertEqual(gorsel.gorunur_metin("<think>x</think>Merhaba"), "Merhaba")
        self.assertEqual(gorsel.gorunur_metin("Merhaba dunya"), "Merhaba dunya")


class EkranKaresiTesti(unittest.TestCase):
    def test_tarayicidan_gelen_kare_jpeg_olur(self):
        import base64
        url = "data:image/png;base64," + base64.b64encode(resim_baytlari((2560, 1440))).decode()
        img = Image.open(io.BytesIO(gorsel.veri_urlden(url)))
        self.assertEqual(img.format, "JPEG")
        self.assertLessEqual(max(img.size), gorsel.MAX_KENAR)

    def test_gecersiz_kare_reddedilir(self):
        for kotu in (None, "", "merhaba", "data:text/plain;base64,AAAA", "data:image/jpeg;base64,AAAA", 42):
            with self.subTest(kotu=kotu):
                with self.assertRaises(ValueError):
                    gorsel.veri_urlden(kotu)


if __name__ == "__main__":
    unittest.main()
