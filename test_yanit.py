"""Yanıt hatası ve yeniden deneme: gerçek arayüz, geçici kayıtlar, sahte model."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import gorevler


class YanitTesti(unittest.TestCase):
    def setUp(self):
        klasor = tempfile.TemporaryDirectory()
        self.addCleanup(klasor.cleanup)
        yol = Path(klasor.name)
        kaynak = Path(__file__).parent
        for ad in ("app.py", "stil.css"):
            shutil.copy(kaynak / ad, yol)
        (yol / "ekran_bilesen").mkdir()
        self.dosya = yol / ".vetri_gorevler.json"
        self.enterContext(patch("dotenv.load_dotenv"))
        self.enterContext(patch.dict(os.environ, GROQ_API_KEY="yerel-" + yol.name))
        self.enterContext(patch("ekran_sunucu.DURUM", {}))
        self.enterContext(patch("ekran_sunucu.sunucu_al", return_value=SimpleNamespace(port=0, token="")))
        istemci = self.enterContext(patch("groq.Groq")).return_value
        self.uret = istemci.chat.completions.create
        self.uret.side_effect = RuntimeError("Kota doldu")
        self.app = AppTest.from_file(str(yol / "app.py"), default_timeout=40).run()
        self.assertFalse(self.app.exception)

    def test_hata_tekrar_ve_yeniden_uretme(self):
        metin = "10 dakika sonra ödevi hatırlat"
        app = self.app
        app.chat_input[0].set_value(metin).run()
        self.assertFalse(app.exception)
        self.assertTrue(app.error)
        self.assertEqual(app.session_state["gorevler"], [])
        self.assertFalse(self.dosya.exists())
        mesajlar = app.session_state["sohbetler"][0]["mesajlar"]
        self.assertEqual([m["content"] for m in mesajlar], [metin])

        app.button(key="tekrar_btn").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(self.dosya.exists())
        self.assertEqual(self.uret.call_count, 2)

        parca = SimpleNamespace(delta=SimpleNamespace(content="Tamam."))
        self.uret.side_effect = None
        self.uret.return_value = [SimpleNamespace(choices=[parca])]
        app.button(key="tekrar_btn").click().run()
        self.assertFalse(app.exception)
        kayitlar = gorevler.yukle(self.dosya)
        self.assertEqual(len(kayitlar), 1)
        self.assertEqual([m["role"] for m in mesajlar], ["user", "assistant"])

        app.button(key="yeniden_btn").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(gorevler.yukle(self.dosya), kayitlar)
        self.assertEqual(app.session_state["gorevler"], kayitlar)

    def test_arama_acikken_hatirlatma_ve_ek_korunur(self):
        kaynak = {"baslik": "Deneme", "url": "https://example.org", "ozet": "Sonuç"}
        app = self.app
        app.toggle(key="web_ara").set_value(True).run()
        app.session_state["yapistirmalar"] = ["Sınav programı"]
        with patch("arama.ara", return_value=[kaynak]):
            app.chat_input[0].set_value("10 dakika sonra su içmemi hatırlat").run()
            self.assertFalse(app.exception)
            app.button(key="tekrar_btn").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(self.uret.call_count, 2)
        for cagri in self.uret.call_args_list:
            paket = cagri.kwargs["messages"]
            self.assertIn("hatırlatıcı saat", paket[0]["content"])
            self.assertIn("https://example.org", paket[0]["content"])
            self.assertIn("Sınav programı", paket[-1]["content"])
        self.assertFalse(self.dosya.exists())
