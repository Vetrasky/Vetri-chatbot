import io, json, unittest, urllib.error
from unittest import mock
import arama


def yanit(d):
    return io.BytesIO(json.dumps(d).encode())


class AramaTesti(unittest.TestCase):
    def test_anahtar_yok(self):
        with self.assertRaises(ValueError):
            arama.ara("x", "")

    def test_sonuclar_ve_url_suzme(self):
        d = {"results": [{"title": "A", "url": "https://a.com", "content": "z" * 900},
                         {"title": "B", "url": "javascript:alert(1)", "content": "q"}]}
        with mock.patch("urllib.request.urlopen", return_value=yanit(d)) as u:
            s = arama.ara("soru", "k")
        self.assertEqual(len(s), 1)
        self.assertEqual(s[0]["url"], "https://a.com")
        self.assertEqual(len(s[0]["ozet"]), arama.MAX_OZET)
        self.assertEqual(u.call_args[0][0].get_header("Authorization"), "Bearer k")

    def test_http_hatalari(self):
        for kod, parca in ((401, "geçersiz"), (429, "kota"), (500, "500")):
            e = urllib.error.HTTPError("u", kod, "m", {}, None)
            with mock.patch("urllib.request.urlopen", side_effect=e):
                with self.assertRaises(ValueError) as c:
                    arama.ara("x", "k")
            self.assertIn(parca, str(c.exception))

    def test_ag_hatasi(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError):
            with self.assertRaises(ValueError):
                arama.ara("x", "k")

    def test_prompt_eki(self):
        self.assertEqual(arama.prompt_eki([]), "")
        t = arama.prompt_eki([{"baslik": "A", "url": "https://a.com", "ozet": "o"}])
        self.assertIn("[1] A (https://a.com): o", t)


if __name__ == "__main__":
    unittest.main()
