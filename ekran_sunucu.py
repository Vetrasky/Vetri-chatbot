# -*- coding: utf-8 -*-
# Maskot penceresi icin kucuk yerel sunucu.
# Neden: kullanici baska sekmedeyken Streamlit sayfasi arka planda kalir ve tarayici sayfayi guncellemeyi
# durdurur; cevap ancak sekmeye donunce gorunur. Maskot sorusu bu yuzden Streamlit'i beklemeden dogrudan
# bu sunucuya gider (127.0.0.1, rastgele port, gizli anahtar), cevap hemen maskota doner. Konusma ayrica
# BEKLEYEN listesine yazilir; kullanici sohbet sekmesine donunce uygulama bunlari sohbete ekler.
# Streamlit'ten bagimsizdir; test_ekran.py ile test edilir.

import hmac
import json
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import gorsel
import hafiza
import tts

DURUM = {   # uygulama her calistiginda gunceller
    "api_key": "", "model": "", "prompt": "", "karakter": "", "notlar": [], "hafiza_dosya": None,
    "istemci": None,       # Groq istemcisi donduren fonksiyon
    "hata_mesaji": None,   # (hata, model) -> Turkce mesaj
}
KILIT = threading.Lock()
BEKLEYEN = []   # [{"soru","resim"(jpeg bayt),"cevap","karakter"}]
GECMIS = []     # maskot konusmasinin son metin turlari (model baglami icin)
MAX_GECMIS = 6
MAX_ISTEK = 12_000_000
MAX_TOKEN = 1500
IZINLI_KAYNAK = re.compile(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$")


def cevapla(soru, resim_url):
    """Soru + ekran karesi (data URL) -> cevap metni. Beklenen hatalarda okunur mesajli ValueError."""
    d = dict(DURUM)
    if not d["api_key"] or not d["istemci"]:
        raise ValueError("API anahtarı bulunamadı. `.env` dosyasına GROQ_API_KEY ekleyin.")
    jpeg = gorsel.veri_urlden(resim_url)
    soru = (soru or "").strip()[:1000] or "Ekranımda ne var? Kısaca açıkla."
    sistem = d["prompt"] + hafiza.sistem_ekle(d["notlar"]) + gorsel.GORSEL_KURALI + gorsel.KISA_KURAL
    with KILIT:
        gecmis = list(GECMIS)
    paket = [{"role": "system", "content": sistem}] + gecmis
    paket.append({"role": "user", "content": gorsel.icerik(soru, [jpeg])})
    try:
        yanit = d["istemci"]().chat.completions.create(model=d["model"], max_tokens=MAX_TOKEN, messages=paket)
        ham = yanit.choices[0].message.content or ""
    except Exception as e:
        cevirici = d["hata_mesaji"]
        raise ValueError(cevirici(e, d["model"]) if cevirici else f"Beklenmeyen bir hata oluştu: {e}")
    metin = gorsel.gorunur_metin(ham).strip()
    with KILIT:
        metin, eklenen, silinen = hafiza.etiketleri_isle(metin, d["notlar"])
        if (eklenen or silinen) and d["hafiza_dosya"]:
            hafiza.kaydet(d["hafiza_dosya"], d["notlar"])
        metin = metin or "Tamam."
        GECMIS.extend([{"role": "user", "content": soru + "\n[Ekran görüntüsü eklenmişti]"},
                       {"role": "assistant", "content": metin}])
        del GECMIS[:-MAX_GECMIS]
        BEKLEYEN.append({"soru": soru, "resim": jpeg, "cevap": metin, "karakter": d["karakter"]})
    return metin


def bekleyenleri_al():
    """Sohbete henuz eklenmemis maskot konusmalarini dondurur ve listeyi bosaltir."""
    with KILIT:
        kayitlar = list(BEKLEYEN)
        BEKLEYEN.clear()
    return kayitlar


class Sunucu:
    def __init__(self, isleyici, ses_isleyici=None):
        self.isleyici = isleyici
        self.ses_isleyici = ses_isleyici   # (metin, karakter, hiz) -> mp3 bayt
        self.token = secrets.token_urlsafe(16)
        self.port = None
        self.httpd = None

    def baslat(self):
        ana = self

        class Isleyici(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass   # konsolu kirletmesin

            def _basliklar(self, kod, uzunluk=0, tur="application/json; charset=utf-8"):
                kaynak = self.headers.get("Origin", "")
                self.send_response(kod)
                if IZINLI_KAYNAK.match(kaynak):
                    self.send_header("Access-Control-Allow-Origin", kaynak)
                    self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Vetri-Token")
                self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("Content-Type", tur)
                self.send_header("Content-Length", str(uzunluk))
                self.end_headers()

            def _yanit(self, kod, veri):
                govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
                self._basliklar(kod, len(govde))
                self.wfile.write(govde)

            def _ses(self, istek):
                try:
                    mp3 = ana.ses_isleyici(str(istek.get("metin", "")), str(istek.get("karakter", "")), istek.get("hiz", 1.0))
                except ValueError as e:   # paket/internet yok: istemci tarayici sesine duser
                    return self._yanit(503, {"hata": str(e)})
                self._basliklar(200, len(mp3), "audio/mpeg")
                self.wfile.write(mp3)

            def do_OPTIONS(self):
                self._basliklar(204)

            def do_POST(self):
                kaynak = self.headers.get("Origin", "")
                if kaynak and not IZINLI_KAYNAK.match(kaynak):
                    return self._yanit(403, {"hata": "İzin verilmeyen kaynak."})
                if not hmac.compare_digest(self.headers.get("X-Vetri-Token", ""), ana.token):
                    return self._yanit(403, {"hata": "Yetkisiz istek. Sayfayı yenileyip tekrar deneyin."})
                if self.path not in ("/sor", "/ses") or (self.path == "/ses" and not ana.ses_isleyici):
                    return self._yanit(404, {"hata": "Bulunamadı."})
                try:
                    uzunluk = int(self.headers.get("Content-Length", "0"))
                    if not 0 < uzunluk <= MAX_ISTEK:
                        return self._yanit(413, {"hata": "İstek çok büyük."})
                    istek = json.loads(self.rfile.read(uzunluk).decode("utf-8"))
                    if self.path == "/ses":
                        return self._ses(istek)
                    metin = ana.isleyici(str(istek.get("soru", "")), istek.get("resim"))
                    self._yanit(200, {"metin": metin})
                except ValueError as e:   # beklenen, okunur hatalar (json hatasi da ValueError'dur)
                    self._yanit(200, {"hata": str(e)})
                except Exception as e:
                    self._yanit(500, {"hata": f"Beklenmeyen hata: {e}"})

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Isleyici)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return self

    def durdur(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()


_SUNUCU = None
_SUNUCU_KILIDI = threading.Lock()


def sunucu_al():
    """Tum Streamlit yeniden calistirmalarinda tek sunucu kullanilir (modul bellekte kalir)."""
    global _SUNUCU
    with _SUNUCU_KILIDI:
        if _SUNUCU is None:
            _SUNUCU = Sunucu(cevapla, tts.sentezle).baslat()
        return _SUNUCU
