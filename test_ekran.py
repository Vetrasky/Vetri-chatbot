# -*- coding: utf-8 -*-
# Maskot sunucusu ve ilgili yardimcilarin testleri.  Calistirma:  python -m unittest -v
import base64
import io
import json
import unittest
import urllib.error
import urllib.request

from PIL import Image

import araclar
import ekran_sunucu


def kare_url(boyut=(300, 200)):
    tampon = io.BytesIO()
    Image.new("RGB", boyut, (20, 120, 220)).save(tampon, format="PNG")
    return "data:image/png;base64," + base64.b64encode(tampon.getvalue()).decode()


class SahteIstemci:
    """Groq istemcisinin chat.completions.create cagrisini taklit eder."""
    def __init__(self, cevap, hata=None):
        self.cevap, self.hata, self.cagrilar = cevap, hata, []
        self.chat = self
        self.completions = self

    def create(self, **k):
        self.cagrilar.append(k)
        if self.hata:
            raise self.hata

        class _O:
            pass
        m, c, y = _O(), _O(), _O()
        m.content = self.cevap
        c.message = m
        y.choices = [c]
        return y


def ayarla(istemci, notlar=None, hata_mesaji=None):
    ekran_sunucu.BEKLEYEN.clear()
    ekran_sunucu.GECMIS.clear()
    ekran_sunucu.DURUM.update(api_key="x", model="gorsel-model", prompt="Sen ORION'sun.", karakter="ORION",
                              notlar=notlar if notlar is not None else [], hafiza_dosya=None,
                              istemci=lambda: istemci, hata_mesaji=hata_mesaji)


class CevaplaTesti(unittest.TestCase):
    def test_gorselli_istek_gider_ve_konusma_kaydedilir(self):
        ist = SahteIstemci("<think>hmm</think>Mavi bir kare var.")
        ayarla(ist)
        self.assertEqual(ekran_sunucu.cevapla("Ne var?", kare_url()), "Mavi bir kare var.")
        c = ist.cagrilar[0]
        self.assertEqual(c["model"], "gorsel-model")
        self.assertIn("4-5 cümle", c["messages"][0]["content"])
        self.assertTrue(c["messages"][-1]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        kayit = ekran_sunucu.bekleyenleri_al()
        self.assertEqual(len(kayit), 1)
        self.assertEqual((kayit[0]["soru"], kayit[0]["cevap"], kayit[0]["karakter"]), ("Ne var?", "Mavi bir kare var.", "ORION"))
        self.assertEqual(ekran_sunucu.bekleyenleri_al(), [])   # liste bosaldi

    def test_ikinci_soruya_onceki_konusma_baglam_olur(self):
        ist = SahteIstemci("Tamam.")
        ayarla(ist)
        ekran_sunucu.cevapla("birinci", kare_url())
        ekran_sunucu.cevapla("ikinci", kare_url())
        roller = [m["role"] for m in ist.cagrilar[1]["messages"]]
        self.assertEqual(roller, ["system", "user", "assistant", "user"])

    def test_hafiza_etiketi_gizlenir_ve_islenir(self):
        notlar = []
        ayarla(SahteIstemci("Güzel.\n[[HATIRLA: Kullanıcı 12. sınıf öğrencisi]]"), notlar)
        self.assertEqual(ekran_sunucu.cevapla("x", kare_url()), "Güzel.")
        self.assertEqual(notlar, ["Kullanıcı 12. sınıf öğrencisi"])

    def test_api_hatasi_okunur_mesaja_cevrilir(self):
        ayarla(SahteIstemci("", hata=RuntimeError("kota")), hata_mesaji=lambda e, m: f"HATA {e} {m}")
        with self.assertRaises(ValueError) as e:
            ekran_sunucu.cevapla("x", kare_url())
        self.assertEqual(str(e.exception), "HATA kota gorsel-model")
        self.assertEqual(ekran_sunucu.BEKLEYEN, [])   # hatali konusma sohbete eklenmez

    def test_anahtar_yoksa_anlasilir_hata(self):
        ayarla(SahteIstemci("x"))
        ekran_sunucu.DURUM["api_key"] = ""
        with self.assertRaises(ValueError):
            ekran_sunucu.cevapla("x", kare_url())

    def test_bozuk_kare_reddedilir(self):
        ayarla(SahteIstemci("x"))
        with self.assertRaises(ValueError):
            ekran_sunucu.cevapla("x", "bozuk")


class SunucuTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sunucu = ekran_sunucu.Sunucu(lambda soru, resim: f"cevap:{soru}").baslat()

    @classmethod
    def tearDownClass(cls):
        cls.sunucu.durdur()

    def istek(self, veri, token=None, kaynak="http://localhost:8501", yol="/sor"):
        r = urllib.request.Request(f"http://127.0.0.1:{self.sunucu.port}{yol}", data=json.dumps(veri).encode(),
                                   method="POST", headers={"Content-Type": "application/json",
                                                           "X-Vetri-Token": token or self.sunucu.token, "Origin": kaynak})
        try:
            with urllib.request.urlopen(r) as y:
                return y.status, json.loads(y.read()), y.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read()), e.headers

    def test_dogru_token_cevap_alir(self):
        kod, veri, basliklar = self.istek({"soru": "merhaba", "resim": "x"})
        self.assertEqual((kod, veri), (200, {"metin": "cevap:merhaba"}))
        self.assertEqual(basliklar["Access-Control-Allow-Origin"], "http://localhost:8501")

    def test_yanlis_token_reddedilir(self):
        self.assertEqual(self.istek({"soru": "x"}, token="yanlis")[0], 403)

    def test_yabanci_site_reddedilir(self):
        self.assertEqual(self.istek({"soru": "x"}, kaynak="https://kotu-site.example")[0], 403)

    def test_yanlis_yol(self):
        self.assertEqual(self.istek({"soru": "x"}, yol="/baska")[0], 404)

    def test_preflight(self):
        r = urllib.request.Request(f"http://127.0.0.1:{self.sunucu.port}/sor", method="OPTIONS",
                                   headers={"Origin": "http://localhost:8501"})
        with urllib.request.urlopen(r) as y:
            self.assertEqual(y.status, 204)
            self.assertIn("X-Vetri-Token", y.headers["Access-Control-Allow-Headers"])

    def test_beklenen_hata_okunur_mesaj_olur(self):
        def hatali(soru, resim):
            raise ValueError("Kota doldu.")
        s = ekran_sunucu.Sunucu(hatali).baslat()
        try:
            r = urllib.request.Request(f"http://127.0.0.1:{s.port}/sor", data=b'{"soru":"x"}', method="POST",
                                       headers={"X-Vetri-Token": s.token})
            with urllib.request.urlopen(r) as y:
                self.assertEqual(json.loads(y.read()), {"hata": "Kota doldu."})
        finally:
            s.durdur()


class VeriUrlTesti(unittest.TestCase):
    def test_cozme(self):
        tur, veri = araclar.veri_url_coz("data:audio/webm;codecs=opus;base64," + base64.b64encode(b"abc").decode())
        self.assertEqual((tur, veri), ("audio/webm", b"abc"))

    def test_gecersiz(self):
        for kotu in (None, "", "abc", "data:text/plain", 5):
            with self.subTest(kotu=kotu):
                with self.assertRaises(ValueError):
                    araclar.veri_url_coz(kotu)


if __name__ == "__main__":
    unittest.main()
