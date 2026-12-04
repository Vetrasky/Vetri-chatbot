# -*- coding: utf-8 -*-
# Gorsel yardimcilari: fotograf kucultme, tarayicidan gelen ekran karesi, Groq vision mesaj formati,
# modelin "dusunce" bloklarini temizleme. Streamlit'ten bagimsizdir; test_gorsel.py ile test edilir.
# Ek paket gerekmez: Pillow, Streamlit ile birlikte zaten kurulur.

import base64
import io
import re

from PIL import Image, UnidentifiedImageError

RESIM_TURLERI = ["png", "jpg", "jpeg", "webp"]
MAX_RESIM = 3            # Groq vision: istek basina en fazla 3 resim
MAX_KENAR = 1280         # px; daha buyuk resimler kucultulur (hem hiz hem kota icin)
MAX_BAYT = 1_500_000     # kucultulmus tek resmin en fazla boyutu (base64 istek siniri icin guvenli pay)
SON_MESAJ_PENCERESI = 6  # resim, sadece son kac mesaj icinde kaldiysa modele tekrar gonderilir


def kucult(veri):
    """Resim baytlarini JPEG'e cevirir, MAX_KENAR'a kucultur, MAX_BAYT altina indirir. Gecersizse ValueError."""
    try:
        img = Image.open(io.BytesIO(veri))
        img.load()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ValueError("Bu dosya resim olarak açılamadı.")
    return _jpeg(img)


def _jpeg(img):
    if img.mode != "RGB":   # saydam PNG'leri beyaz zemine oturt
        zemin = Image.new("RGB", img.size, (255, 255, 255))
        kaynak = img.convert("RGBA")
        zemin.paste(kaynak, mask=kaynak.split()[-1])
        img = zemin
    kenar = MAX_KENAR
    while True:
        kopya = img.copy()
        kopya.thumbnail((kenar, kenar))
        for kalite in (82, 70, 55):
            tampon = io.BytesIO()
            kopya.save(tampon, format="JPEG", quality=kalite)
            if tampon.tell() <= MAX_BAYT:
                return tampon.getvalue()
        if kenar <= 320:
            return tampon.getvalue()
        kenar = int(kenar * 0.75)


def veri_urlden(url):
    """Tarayicidan gelen "data:image/...;base64,..." metnini kucultulmus JPEG baytlarina cevirir. Gecersizse ValueError."""
    if not isinstance(url, str) or not url.startswith("data:image/") or "," not in url:
        raise ValueError("Ekran görüntüsü okunamadı.")
    try:
        ham = base64.b64decode(url.split(",", 1)[1], validate=False)
    except Exception:
        raise ValueError("Ekran görüntüsü okunamadı.")
    return kucult(ham)


GORSEL_KURALI = ("\n\nKullanıcı bu mesajda ekran görüntüsü ya da fotoğraf gönderdi. Cevabını görselde gerçekten "
                 "gördüklerine dayandır; okuyamadığın ya da emin olmadığın şeyi uydurma, bunu söyle. Görselde "
                 "şifre, kart numarası, kimlik bilgisi gibi hassas bir şey görürsen tekrar yazma ve hafızaya kaydetme.")
KISA_KURAL = ("\n\nCevabın küçük bir pencerede okunacak: en fazla 4-5 cümle, gereksiz giriş ve başlık yok; "
              "gerekirse kısa maddeler kullan.")


def kucuk_resim(jpeg, kenar=96):
    """Sohbet kutusundaki onizleme icin kucuk JPEG data URL'i."""
    img = Image.open(io.BytesIO(jpeg))
    img.thumbnail((kenar, kenar))
    tampon = io.BytesIO()
    img.convert("RGB").save(tampon, format="JPEG", quality=70)
    return veri_url(tampon.getvalue())


def sigdir(jpeg, en=360, boy=240):
    """Resmi en x boy kutusuna oranini bozmadan sigdirir; (genislik, yukseklik) dondurur. Okunamazsa kutunun kendisi."""
    try:
        g, y = Image.open(io.BytesIO(jpeg)).size
    except Exception:
        return en, boy
    oran = min(en / g, boy / y, 1)
    return max(1, round(g * oran)), max(1, round(y * oran))


def veri_url(jpeg):
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")


def icerik(metin, jpegler):
    """Groq/OpenAI vision mesaj icerigi: metin + resimler. Resim yoksa duz metin dondurur."""
    if not jpegler:
        return metin
    parcalar = [{"type": "text", "text": metin}]
    parcalar += [{"type": "image_url", "image_url": {"url": veri_url(j)}} for j in jpegler[:MAX_RESIM]]
    return parcalar


def mesaj_paketi(mesajlar, depo):
    """Sohbet mesajlarini modele giden listeye cevirir.
    Resimler sadece SON resimli mesajdan eklenir (ve o mesaj son SON_MESAJ_PENCERESI mesaj icindeyse);
    eskiler "[görsel eklenmişti]" notuyla metne doner. Dondurur: (paket, resim_var_mi)."""
    sonuncu = None
    for i in range(len(mesajlar) - 1, -1, -1):
        m = mesajlar[i]
        if m["role"] == "user" and depo.get(m.get("gid")):
            sonuncu = i
            break
    if sonuncu is not None and len(mesajlar) - sonuncu > SON_MESAJ_PENCERESI:
        sonuncu = None
    paket = []
    for i, m in enumerate(mesajlar):
        metin = m["content"]
        if m["role"] == "user" and m.get("ek"):   # yapistirilan uzun metinler mesajin devami olarak gider
            metin += "".join(f"\n\n[Yapıştırılan metin {n}]\n{t}" for n, t in enumerate(m["ek"], 1))
        if m["role"] == "user" and m.get("gorsel"):
            if i == sonuncu:
                paket.append({"role": "user", "content": icerik(metin, depo[m["gid"]])})
                continue
            metin += "\n[Bu mesajda görsel eklenmişti]"
        paket.append({"role": m["role"], "content": metin})
    return paket, sonuncu is not None


_DUSUNCE = re.compile(r"<think>.*?</think>\s*", re.DOTALL | re.IGNORECASE)


def gorunur_metin(akan_metin):
    """Cevap akarken: tamamlanmis dusunce bloklari ve henuz kapanmamis blok ekranda gorunmez."""
    metin = _DUSUNCE.sub("", akan_metin)
    acik = re.search(r"<think>", metin, re.IGNORECASE)
    if acik:
        metin = metin[:acik.start()]
    return metin.lstrip()
