# -*- coding: utf-8 -*-
# Yardimci fonksiyonlar: belge okuma, sohbet basligi temizleme, sohbet arama.
# Streamlit'ten bagimsizdir; test_araclar.py ile test edilir.

import base64
import io
import re

MAX_BELGE = 8000      # modele gonderilecek belge metni siniri (ucretsiz Groq kotasi icin)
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
    if len(metin) > MAX_BELGE:
        return metin[:MAX_BELGE], True
    return metin, False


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
