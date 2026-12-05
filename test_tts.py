# -*- coding: utf-8 -*-
# Dogal ses (tts.py) ve sunucunun /ses yolunun testleri. edge-tts sahte bir modulle taklit edilir (internet gerekmez).
import json
import types
import unittest
import urllib.error
import urllib.request

import ekran_sunucu
import tts


def sahte_modul(parcalar=None, hata=None, bekle=0):
    gorulen = {}

    class Communicate:
        def __init__(self, metin, ses, rate="+0%", pitch="+0Hz"):
            gorulen.update(metin=metin, ses=ses, rate=rate, pitch=pitch)

        async def stream(self):
            import asyncio
            if bekle:
                await asyncio.sleep(bekle)
            if hata:
                raise hata
            for p in (parcalar if parcalar is not None else [b"ID3", b"mp3-veri"]):
                yield {"type": "audio", "data": p}
            yield {"type": "WordBoundary", "offset": 1}   # ses olmayan parca yoksayilmali

    return types.SimpleNamespace(Communicate=Communicate), gorulen


class ProfilTesti(unittest.TestCase):
    def test_ingilizce_ses(self):
        tts.DIL = "en"
        try:
            self.assertEqual(tts.profil("NOVA")[0], "en-US-JennyNeural")
        finally:
            tts.DIL = "tr"

    def test_karakter_sesleri(self):
        self.assertEqual(tts.profil("NOVA")[0], "tr-TR-EmelNeural")
        self.assertEqual(tts.profil("orion")[0], "tr-TR-AhmetNeural")
        self.assertEqual(tts.profil("TITAN"), ("tr-TR-AhmetNeural", "-8%", "-18Hz"))

    def test_bilinmeyen_karakter_varsayilana_duser(self):
        self.assertEqual(tts.profil("xyz")[0], "tr-TR-AhmetNeural")
        self.assertEqual(tts.profil(None)[0], "tr-TR-AhmetNeural")

    def test_hiz_carpani_ve_sinirlar(self):
        self.assertEqual(tts.profil("ORION", 1.2)[1], "+20%")
        self.assertEqual(tts.profil("ORION", 99)[1], "+40%")    # en fazla 1.4x
        self.assertEqual(tts.profil("ORION", "bozuk")[1], "+0%")


class SentezTesti(unittest.TestCase):
    def setUp(self):
        self.eski = tts.edge_tts

    def tearDown(self):
        tts.edge_tts = self.eski

    def test_sesi_birlestirir_ve_parametre_gecirir(self):
        tts.edge_tts, gorulen = sahte_modul()
        self.assertEqual(tts.sentezle("Merhaba", "NOVA", 1.0), b"ID3mp3-veri")
        self.assertEqual(gorulen["ses"], "tr-TR-EmelNeural")
        self.assertEqual(gorulen["metin"], "Merhaba")

    def test_uzun_metin_kesilir(self):
        tts.edge_tts, gorulen = sahte_modul()
        tts.sentezle("a" * 5000)
        self.assertEqual(len(gorulen["metin"]), tts.MAX_METIN)

    def test_bos_metin(self):
        tts.edge_tts, _ = sahte_modul()
        with self.assertRaises(ValueError):
            tts.sentezle("   ")

    def test_paket_yoksa_anlasilir_hata(self):
        tts.edge_tts = None
        with self.assertRaisesRegex(ValueError, "edge-tts"):
            tts.sentezle("Merhaba")

    def test_servis_hatasi_okunur_mesaj_olur(self):
        tts.edge_tts, _ = sahte_modul(hata=RuntimeError("baglanti yok"))
        with self.assertRaisesRegex(ValueError, "baglanti yok"):
            tts.sentezle("Merhaba")

    def test_zaman_asimi(self):
        tts.edge_tts, _ = sahte_modul(bekle=2)
        with self.assertRaisesRegex(ValueError, "zaman aşımı"):
            tts.sentezle("Merhaba", zaman_asimi=0.2)

    def test_bos_yanit(self):
        tts.edge_tts, _ = sahte_modul(parcalar=[])
        with self.assertRaisesRegex(ValueError, "boş"):
            tts.sentezle("Merhaba")


class SesYoluTesti(unittest.TestCase):
    def setUp(self):
        self.kaynak = []

        def ses(metin, karakter, hiz):
            self.kaynak.append((metin, karakter, hiz))
            if metin == "hata":
                raise ValueError("servis yok")
            return b"MP3BYTES"

        self.s = ekran_sunucu.Sunucu(lambda *a: "x", ses).baslat()

    def tearDown(self):
        self.s.durdur()

    def istek(self, veri, token=None, kaynak=None):
        basliklar = {"Content-Type": "application/json", "X-Vetri-Token": self.s.token if token is None else token}
        if kaynak:
            basliklar["Origin"] = kaynak
        r = urllib.request.Request(f"http://127.0.0.1:{self.s.port}/ses", data=json.dumps(veri).encode(), method="POST", headers=basliklar)
        try:
            with urllib.request.urlopen(r) as y:
                return y.status, y.headers, y.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_mp3_doner(self):
        kod, bas, govde = self.istek({"metin": "Selam", "karakter": "NOVA", "hiz": 1.1}, kaynak="http://localhost:8501")
        self.assertEqual((kod, govde), (200, b"MP3BYTES"))
        self.assertEqual(bas["Content-Type"], "audio/mpeg")
        self.assertEqual(bas["Access-Control-Allow-Origin"], "http://localhost:8501")
        self.assertEqual(self.kaynak, [("Selam", "NOVA", 1.1)])

    def test_yanlis_token_reddedilir(self):
        self.assertEqual(self.istek({"metin": "Selam"}, token="yanlis")[0], 403)
        self.assertEqual(self.kaynak, [])

    def test_yabanci_site_reddedilir(self):
        self.assertEqual(self.istek({"metin": "Selam"}, kaynak="http://kotu.example")[0], 403)

    def test_servis_hatasi_503(self):
        kod, _, govde = self.istek({"metin": "hata"})
        self.assertEqual(kod, 503)
        self.assertIn("servis yok", json.loads(govde)["hata"])

    def test_ses_isleyicisi_yoksa_404(self):
        s = ekran_sunucu.Sunucu(lambda *a: "x").baslat()
        try:
            r = urllib.request.Request(f"http://127.0.0.1:{s.port}/ses", data=b"{}", method="POST", headers={"X-Vetri-Token": s.token})
            with self.assertRaises(urllib.error.HTTPError) as c:
                urllib.request.urlopen(r)
            self.assertEqual(c.exception.code, 404)
        finally:
            s.durdur()


if __name__ == "__main__":
    unittest.main()
