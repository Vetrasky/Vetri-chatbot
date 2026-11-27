# -*- coding: utf-8 -*-
# V.E.T.R.I. kalici hafiza modulu.
# Streamlit'ten bagimsizdir; bu sayede test_hafiza.py ile tek basina test edilebilir.
#
# Iki katmanli hafiza:
#  1) Kisa sureli: bir sohbetin mesajlari (app.py tutar).
#  2) Kalici: sadece ONEMLI bilgiler (bu modul) - tum karakterler ortak kullanir.
# Model onemli bir bilgi gorunce cevabinin sonuna [[HATIRLA: ...]] etiketi ekler; program bu etiketi
# ekrandan silip bilgiyi gizli dosyaya yazar (eski V.E.T.R.I.'deki HATIRLA| komutunun karsiligi).

import re
import json

MAX_NOT = 50          # dosyada tutulacak en fazla not
MAX_YENI_NOT = 3      # bir cevapta en fazla kac not eklenebilir

KURAL = """

HAFIZA KURALLARI:
- Bu sohbetin önceki mesajları sana geçmiş olarak verilir; oradan hatırla. "Hatırlayamam" deme.
- Aşağıda "KULLANICI HAKKINDA BİLDİKLERİN" varsa bunlar önceki sohbetlerden kalan kalıcı bilgilerdir; doğal şekilde kullan.
- Kalıcı hafızaya SADECE kullanıcının kendisi hakkında, aylar sonra da doğru olacak ÖNEMLİ bilgileri kaydet:
  adı, yaşı, okulu/sınıfı/mesleği, yaşadığı şehir, uzun vadeli hedefi, kalıcı ilgi alanı veya tercihi, önemli bir kişi/tarih.
  Kaydetmek için cevabının EN SONUNA ayrı satırda yaz: [[HATIRLA: Kullanıcı ...]]
- Mesajların ÇOĞUNDA hiçbir şey kaydetme. Şunları ASLA kaydetme: selamlaşma (merhaba, selam, günaydın),
  teşekkür, "nasılsın", sorduğu soru, sohbetin konusu, senden istediği şey, o anki ruh hali, geçici planlar.
- Emin değilsen KAYDETME.
- Zaten bildiğin bilgiyi tekrar kaydetme. Bir bilgi değiştiyse önce [[UNUT: eski bilgi]] sonra [[HATIRLA: yeni bilgi]] yaz.
- Kullanıcı bir şeyi unutmanı isterse [[UNUT: o bilgi]] yaz.
- Bu etiketler kullanıcıya gösterilmez; etiketlerden ve hafıza sisteminden hiç bahsetme.
Örnekler:
"Merhaba" → etiket YOK
"Python'da liste nasıl sıralanır?" → etiket YOK
"Bugün çok yorgunum" → etiket YOK
"Teşekkürler, sağ ol" → etiket YOK
"Adım Ali, 11. sınıftayım" → [[HATIRLA: Kullanıcının adı Ali]] ve [[HATIRLA: Kullanıcı 11. sınıf öğrencisi]]
"Yazılım mühendisi olmak istiyorum" → [[HATIRLA: Kullanıcı yazılım mühendisi olmak istiyor]]"""

ETIKET = re.compile(r"\[\[?\s*(HATIRLA|UNUT)\s*:\s*([^\]\n]+?)\s*\]?\]", re.IGNORECASE)
ETIKET_BASI = re.compile(r"\[\[?\s*(HATIRLA|UNUT)", re.IGNORECASE)

# Model kurala uymasa bile gereksiz notlari program tarafinda da eleriz
GEREKSIZ = ("merhaba", "selam", "günaydın", "iyi akşam", "iyi gece", "teşekkür", "sağ ol", "nasılsın",
            "hal hatır", "dedi", "sordu", "soru sor", "istedi", "yardım ist", "konuş", "sohbet", "bugün", "şu an")


def onemli_mi(bilgi):
    """Not kullanici hakkinda mi, makul uzunlukta mi, gecici/bos bir sey mi?"""
    b = bilgi.lower().strip()
    if "kullanıcı" not in b and "kullanici" not in b:
        return False
    icerik = re.sub(r"kullan[ıi]c[ıi]\w*", "", b).strip(" .,:;-")   # "Kullanıcı" kelimesi disinda bir sey olmali
    return len(icerik) >= 4 and len(b) <= 120 and not any(k in b for k in GEREKSIZ)


def yukle(yol):
    """Notlari dosyadan okur; dosya yoksa/bozuksa bos liste. Eski gereksiz notlar da elenir."""
    try:
        with open(yol, "r", encoding="utf-8") as f:
            notlar = json.load(f).get("notlar", [])
        return [str(n) for n in notlar if onemli_mi(str(n))][-MAX_NOT:]
    except (FileNotFoundError, json.JSONDecodeError, OSError, AttributeError):
        return []


def kaydet(yol, notlar):
    try:
        with open(yol, "w", encoding="utf-8") as f:
            json.dump({"notlar": notlar}, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


def sistem_ekle(notlar):
    """System prompt'a eklenecek hafiza metni."""
    metin = KURAL
    if notlar:
        metin += "\n\nKULLANICI HAKKINDA BİLDİKLERİN:\n" + "\n".join(f"- {n}" for n in notlar)
    return metin


def etiketleri_isle(metin, notlar):
    """Cevaptaki [[HATIRLA]] / [[UNUT]] etiketlerini `notlar` listesine uygular (listeyi yerinde degistirir).
    Dondurur: (ekranda gosterilecek temiz metin, eklenen notlar, silinen notlar)."""
    eklenen, silinen = [], []
    for tur, bilgi in ETIKET.findall(metin):
        bilgi = bilgi.strip().rstrip(".")
        if not bilgi:
            continue
        if tur.upper() == "UNUT":
            kalan = [n for n in notlar if bilgi.lower() not in n.lower() and n.lower() not in bilgi.lower()]
            silinen += [n for n in notlar if n not in kalan]
            notlar[:] = kalan
        elif (len(eklenen) < MAX_YENI_NOT and onemli_mi(bilgi)
              and bilgi.lower() not in (n.lower() for n in notlar)):
            notlar.append(bilgi)
            eklenen.append(bilgi)
    del notlar[:-MAX_NOT]
    return ETIKET.sub("", metin).strip(), eklenen, silinen


def gorunen_metin(akan_metin):
    """Cevap kelime kelime gelirken etiketin yarim hali bile ekranda gorunmesin."""
    metin = ETIKET_BASI.split(akan_metin, maxsplit=1)[0]
    return metin.rstrip().rstrip("[").rstrip()
