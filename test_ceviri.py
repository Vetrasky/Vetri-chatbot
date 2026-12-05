import re, unittest
import ceviri


class CeviriTesti(unittest.TestCase):
    def test_paket(self):
        p = ceviri.paket()
        self.assertGreater(len(p["m"]), 250)
        self.assertEqual(p["m"]["Ayarlar"], "Settings")

    def test_regexler_gecerli_ve_calisir(self):
        for a, b in ceviri.REGEX:
            re.compile(a)
        def cevir(t):
            for a, b in ceviri.REGEX:
                if re.match(a, t):
                    return re.sub(a, re.sub(r"\$(\d)", r"\\\1", b), t)
        self.assertEqual(cevir("3 sohbet · 4 mesajın · 5 cevap"), "3 chats · 4 messages from you · 5 answers")
        self.assertEqual(cevir("TITAN · HAZIR"), "TITAN · READY")
        self.assertEqual(cevir("a.pdf okunamadı."), "a.pdf could not be read.")

    def test_bos_ceviri_yok(self):
        for k, v in ceviri.SOZLUK.items():
            self.assertTrue(k.strip() and v.strip(), k)

    def test_uygulama_yazilari_sozlukte(self):
        import ast
        agac = ast.parse(open("app.py", encoding="utf-8").read())
        gizli = {"Karakter", "Ara", "✕", "✎", "📌", "↻"}   # gizli etiketler / simgeler
        eksik = []
        for n in ast.walk(agac):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in (
                    "button", "toggle", "text_input", "caption", "selectbox", "number_input", "text_area", "expander"):
                degerler = [a.value for a in n.args[:1] if isinstance(a, ast.Constant)]
                degerler += [k.value.value for k in n.keywords if k.arg in ("help", "placeholder") and isinstance(k.value, ast.Constant)]
                eksik += [d for d in degerler if isinstance(d, str) and d not in gizli and d not in ceviri.SOZLUK]
        self.assertEqual(eksik, [])


if __name__ == "__main__":
    unittest.main()
