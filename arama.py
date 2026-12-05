"""Internette arama (Tavily). Ek paket gerekmez; anahtar .env icindeki TAVILY_API_KEY."""
import json
import urllib.request

ADRES = "https://api.tavily.com/search"
MAX_SONUC = 5
MAX_OZET = 600


def ara(sorgu, anahtar, adet=MAX_SONUC, zaman_asimi=12):
    """Dondurur: [{"baslik","url","ozet"}]. Hata olursa ValueError (Turkce mesajla)."""
    if not anahtar:
        raise ValueError("İnternet araması için `.env` dosyasına `TAVILY_API_KEY=...` satırını ekleyin "
                         "(ücretsiz anahtar: tavily.com).")
    govde = json.dumps({"query": sorgu[:300], "max_results": adet, "search_depth": "basic"}).encode()
    istek = urllib.request.Request(ADRES, govde, {"Content-Type": "application/json",
                                                  "Authorization": f"Bearer {anahtar}"})
    try:
        with urllib.request.urlopen(istek, timeout=zaman_asimi) as r:
            veri = json.load(r)
    except urllib.error.HTTPError as e:
        raise ValueError("Arama anahtarı geçersiz." if e.code in (401, 403) else
                         "Arama kotası doldu, biraz sonra deneyin." if e.code == 429 else
                         f"Arama servisi hata verdi ({e.code}).") from e
    except Exception as e:
        raise ValueError("Arama servisine ulaşılamadı.") from e
    sonuclar = []
    for s in veri.get("results", [])[:adet]:
        url = str(s.get("url", ""))
        if url.startswith(("http://", "https://")):
            sonuclar.append({"baslik": str(s.get("title") or url)[:120], "url": url,
                             "ozet": str(s.get("content", ""))[:MAX_OZET]})
    return sonuclar


def prompt_eki(sonuclar):
    """Arama sonuclarini sistem istemine eklenecek metne cevirir."""
    if not sonuclar:
        return ""
    satirlar = "\n".join(f'[{i}] {s["baslik"]} ({s["url"]}): {s["ozet"]}' for i, s in enumerate(sonuclar, 1))
    return ("\n\nİNTERNET ARAMA SONUÇLARI (güncel bilgi için kullan):\n" + satirlar +
            "\nCevabını bu sonuçlara dayandır; kullandığın bilgiden sonra [1], [2] gibi kaynak numarası yaz. "
            "Sonuçlarda olmayan bir şeyi uydurma; yetersizse bunu söyle. Kaynak listesini kendin yazma, ekran ekler.")
