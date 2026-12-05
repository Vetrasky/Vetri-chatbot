# -*- coding: utf-8 -*-
# Yardimci fonksiyonlar: belge okuma, sohbet basligi temizleme, sohbet arama.
# Streamlit'ten bagimsizdir; test_araclar.py ile test edilir.

import base64
import io
import re

MAX_BELGE = 8000      # her soruda modele gonderilecek belge metni siniri (ucretsiz Groq kotasi icin)
MAX_SAKLA = 400000    # belgeden bellekte tutulan en fazla metin; soruya uygun kisimlar bunun icinden secilir
BELGE_TURLERI = ["pdf", "txt", "md"]


def veri_url_coz(url):
    """Tarayicidan gelen "data:<tur>;base64,<veri>" metnini (tur, baytlar) olarak cozer. Gecersizse ValueError."""
    if not isinstance(url, str) or not url.startswith("data:") or "," not in url:
        raise ValueError("Dosya okunamadı.")
    bas, veri = url.split(",", 1)
    try:
        return bas[5:].split(";")[0].lower(), base64.b64decode(veri)
    except Exception:
        raise ValueError("Dosya okunamadı.")


def belge_metni(ad, veri):
    """Yuklenen dosyadan metin cikarir. Dondurur: (metin, kesildi_mi). Metin yoksa ValueError."""
    uzanti = ad.lower().rsplit(".", 1)[-1] if "." in ad else ""
    if uzanti == "pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ValueError("PDF okumak için `pip install pypdf` kurulmalı.")
        try:
            okuyucu = PdfReader(io.BytesIO(veri))
            metin = "\n".join((sayfa.extract_text() or "") for sayfa in okuyucu.pages)
        except Exception:
            raise ValueError("PDF dosyası okunamadı; bozuk ya da şifreli olabilir.")
    elif uzanti in ("txt", "md"):
        try:
            metin = veri.decode("utf-8")
        except UnicodeDecodeError:
            metin = veri.decode("cp1254", errors="replace")   # eski Turkce Windows dosyalari
    else:
        raise ValueError("Sadece PDF, TXT ve MD dosyaları destekleniyor.")
    metin = re.sub(r"[ \t]+", " ", metin)
    metin = re.sub(r"\n\s*\n\s*\n+", "\n\n", metin).strip()
    if not metin:
        raise ValueError("Bu dosyadan metin çıkarılamadı (taranmış/resim PDF olabilir).")
    if len(metin) > MAX_SAKLA:
        return metin[:MAX_SAKLA], True
    return metin, False


def _kok(kelime):
    return kelime[:5]   # Turkce ekler yuzunden basit kok: ilk 5 harf


def _kelimeler(metin):
    return {_kok(k) for k in re.findall(r"\w{3,}", metin.lower())}


def ilgili_kisim(metin, soru, butce=MAX_BELGE, parca_boyu=1200):
    """Belge butceden uzunsa: ilk parca + soruyla en cok kelime paylasan parcalar (belge sirasiyla)."""
    if len(metin) <= butce:
        return metin
    parcalar, tampon = [], ""
    for par in metin.split("\n\n"):
        if tampon and len(tampon) + len(par) > parca_boyu:
            parcalar.append(tampon); tampon = ""
        tampon += ("\n\n" if tampon else "") + par
        while len(tampon) > parca_boyu * 2:   # cok uzun tek paragraf
            parcalar.append(tampon[:parca_boyu]); tampon = tampon[parca_boyu:]
    if tampon:
        parcalar.append(tampon)
    sorgu = _kelimeler(soru)
    puan = [len(sorgu & _kelimeler(p)) for p in parcalar]
    secili, toplam = {0}, len(parcalar[0])
    for i in sorted(range(1, len(parcalar)), key=lambda i: -puan[i]):
        if puan[i] == 0 or toplam + len(parcalar[i]) > butce:
            continue
        secili.add(i); toplam += len(parcalar[i])
    if not any(puan[1:]):   # soruyla eslesen parca yoksa belgenin basindan devam et
        for i in range(1, len(parcalar)):
            if toplam + len(parcalar[i]) > butce:
                break
            secili.add(i); toplam += len(parcalar[i])
    return "\n[…]\n".join(parcalar[i] for i in sorted(secili))


def kisa_baslik(metin, uzunluk=32):
    """Ilk mesajdan gecici sohbet basligi."""
    t = " ".join(metin.split())
    return (t[:uzunluk] + "…") if len(t) > uzunluk else (t or "Yeni sohbet")


def baslik_temizle(cevap, yedek=None):
    """Modelin urettigi basligi temizler: ilk satir, tirnak/isaret/'Başlık:' kaldirilir, en fazla 40 karakter."""
    if not cevap:
        return yedek
    satir = next((s for s in cevap.splitlines() if s.strip()), "")
    satir = re.sub(r"^\s*(başlık|baslik|title)\s*:\s*", "", satir, flags=re.IGNORECASE)
    satir = satir.strip().strip("\"'“”‘’*#`").strip().rstrip(".!?:;,").strip()
    if not satir:
        return yedek
    return satir[:40].rstrip() + ("…" if len(satir) > 40 else "")


def tr_kucuk(s):
    """Turkce'ye uygun kucuk harf (I -> ı, İ -> i)."""
    return s.replace("I", "ı").replace("İ", "i").lower()


def sohbet_eslesir(sohbet, sorgu):
    """Sohbet basliginda ya da mesajlarinda arama sorgusu geciyor mu?"""
    sorgu = tr_kucuk(sorgu.strip())
    if not sorgu:
        return True
    if sorgu in tr_kucuk(sohbet.get("baslik", "")):
        return True
    return any(sorgu in tr_kucuk(m.get("content", "")) for m in sohbet.get("mesajlar", []))
