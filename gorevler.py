"""Notlar ve hatirlaticilar (yerel dosya) + dayanikli dosya yazma."""
import json
import os
import time
import uuid


def atomik_yaz(yol, nesne):
    """Once gecici dosyaya yazar, sonra yerine koyar: yazma yarida kesilse eski dosya bozulmaz."""
    gecici = f"{yol}.tmp"
    try:
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(nesne, f, ensure_ascii=False, indent=2)
        os.replace(gecici, yol)
        return True
    except OSError:
        return False


def yukle(yol):
    try:
        with open(yol, "r", encoding="utf-8") as f:
            return [g for g in json.load(f).get("gorevler", []) if g.get("id") and g.get("metin")]
    except (FileNotFoundError, OSError, AttributeError, TypeError):
        return []
    except json.JSONDecodeError:
        try:
            os.replace(yol, f"{yol}.bozuk")   # bozuk dosya uzerine yazilip kaybolmasin
        except OSError:
            pass
        return []


def kaydet(yol, liste):
    return atomik_yaz(yol, {"gorevler": liste})


def ekle(liste, metin, dakika=0, simdi=None):
    """Not (dakika=0) ya da hatirlatici ekler. Dondurur: eklenen kayit ya da None (bos metin)."""
    metin = (metin or "").strip()[:200]
    if not metin:
        return None
    simdi = time.time() if simdi is None else simdi
    kayit = {"id": uuid.uuid4().hex[:10], "metin": metin, "vakit": simdi + dakika * 60 if dakika > 0 else None, "bildirildi": False}
    liste.append(kayit)
    return kayit


def sil(liste, gid):
    liste[:] = [g for g in liste if g["id"] != gid]


def vadesi_gelenler(liste, simdi=None):
    """Zamani gelen ve henuz haber verilmemis hatirlaticilari dondurur, 'bildirildi' olarak isaretler."""
    simdi = time.time() if simdi is None else simdi
    gelen = [g for g in liste if g.get("vakit") and not g.get("bildirildi") and g["vakit"] <= simdi]
    for g in gelen:
        g["bildirildi"] = True
    return gelen


_SAYILAR = {"yarım": 0.5, "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "on": 10, "onbeş": 15, "yirmi": 20, "otuz": 30}
_GORELI = (r"(?P<sayi>\d+(?:[.,]\d+)?|yarım|bir|iki|üç|dört|beş|onbeş|on|yirmi|otuz)\s*"
           r"(?P<birim>dakika|dk|saat|sa)\w*\s+sonra")
_SAAT = r"saat\s*(?P<s>\d{1,2})(?:[:.](?P<d>\d{2}))?\s*(?:da|de|ta|te)?\b|\b(?P<s2>\d{1,2})[:.](?P<d2>\d{2})\s*(?:da|de|ta|te)?\b"


def hatirlatma_coz(metin, simdi=None):
    """'10 dakika sonra su içmemi hatırlat' gibi bir cümleden (konu, dakika) çıkarır; hatırlatma değilse None."""
    import re
    kucuk = (metin or "").replace("İ", "i").replace("I", "ı").lower()
    if "hatırlat" not in kucuk and "hatirlat" not in kucuk:
        return None
    simdi = time.time() if simdi is None else simdi
    dakika, ifade = None, None
    m = re.search(_GORELI, kucuk)
    if m:
        ham = m.group("sayi")
        sayi = _SAYILAR.get(ham) if ham in _SAYILAR else float(ham.replace(",", "."))
        dakika = sayi * (60 if m.group("birim") in ("saat", "sa") else 1)
        ifade = m.group(0)
    else:
        m = re.search(_SAAT, kucuk)
        if m:
            sa = int(m.group("s") or m.group("s2")); dk = int(m.group("d") or m.group("d2") or 0)
            if sa > 23 or dk > 59:
                return None
            yerel = time.localtime(simdi)
            hedef = time.mktime((yerel.tm_year, yerel.tm_mon, yerel.tm_mday, sa, dk, 0, 0, 0, -1))
            if hedef <= simdi:
                hedef += 86400   # saat bugun gectiyse yarin
            dakika = (hedef - simdi) / 60
            ifade = m.group(0)
    if not dakika or dakika <= 0:
        return None
    konu = kucuk.replace(ifade, " ")
    konu = re.sub(r"\b(bana|lütfen|şunu|bunu|hatırlat\w*|hatirlat\w*|diye|de|da|ki)\b", " ", konu)
    konu = re.sub(r"\s+", " ", konu).strip(" ,.;:!?-")
    return (konu or "Hatırlatma")[:200], dakika
