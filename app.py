# -*- coding: utf-8 -*-
# V.E.T.R.I. Sohbet - Yapay Zeka Sohbet Botu
# V.E.T.R.I. sesli asistaninin "beyin" kismindan uretildi: ses (whisper, edge-tts,
# uyandirma kelimesi) ve bilgisayar kontrol komutlari cikarildi; yerine Streamlit
# ile web sohbet arayuzu, karakterler, sohbet listesi, iki katmanli hafiza, mikrofonla yazma
# (Groq Whisper), belge yukleme, yeniden uretme/duzenleme, akilli baslik ve sohbet arama eklendi.
# Model saglayici: Groq. Arayuz: eski V.E.T.R.I. HUD tasarimindan esinlenildi.
#
# Calistirma:  streamlit run app.py
# Testler:     python -m unittest -v

import os
import json
import time
import html
import uuid
from pathlib import Path

import groq
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

import hafiza
import araclar
import arama
import gorevler
import tts
import ceviri
import gorsel
import ekran_sunucu

# ================== AYARLAR ==================
load_dotenv()  # .env dosyasindaki GROQ_API_KEY ve MODEL degerlerini okur
API_KEY = os.getenv("GROQ_API_KEY", "").strip()
MODEL = os.getenv("MODEL", "openai/gpt-oss-120b").strip()
MAX_TOKENS = 4096          # gpt-oss once "dusunur"; dusuk limit bos cevaba yol acar
MAX_GECMIS = 40            # modele gonderilen en fazla mesaj (ucretsiz kota icin)
MAX_SOHBET = 30            # listede tutulan en fazla sohbet
DIL_EK = "\n\nThe user chose English: always reply in English, whatever language the character instructions are written in."
SESLI_EK = ("\n\nŞu an kullanıcıyla SESLİ konuşuyorsun: cevabın yüksek sesle okunacak. Kısa ve doğal konuşma dilinde yaz "
            "(en fazla 3-4 cümle; kullanıcı daha fazlasını istemedikçe). Markdown, liste, tablo, kod bloğu, bağlantı ve emoji kullanma.")
TAVILY_KEY = os.getenv("TAVILY_API_KEY", "").strip()                      # internet aramasi (istege bagli)
SES_MODEL = os.getenv("SES_MODEL", "whisper-large-v3-turbo").strip()       # konusmayi yaziya cevirir
BASLIK_MODEL = os.getenv("BASLIK_MODEL", "openai/gpt-oss-20b").strip()     # sohbet basligi icin kucuk/hizli model
GORSEL_MODEL = os.getenv("GORSEL_MODEL", "qwen/qwen3.8-27b").strip()       # fotograf / ekran goruntusu anlayan model
KLASOR = Path(__file__).parent
HAFIZA_DOSYA = KLASOR / ".vetri_hafiza.json"      # kalici hafiza (gizli, arayuzde gorunmez)
SOHBET_DOSYA = KLASOR / ".vetri_sohbetler.json"   # sohbet listesi
GOREV_DOSYA = KLASOR / ".vetri_gorevler.json"     # notlar ve hatirlaticilar
DUSUNME_RENGI = "255,170,30"   # eski HUD'daki "DUSUNUYOR" turuncusu

# ================== KARAKTERLER (system prompt) ==================
# Hepsi V.E.T.R.I.'nin farkli modlari: ayni hafizayi ve ayni sohbeti paylasirlar, sadece uslup degisir.
# "+" menusu, mikrofon, ekran yansitma ve maskot penceresi: derleme gerektirmeyen, tek HTML dosyalik Streamlit bileseni
EKRAN_BILESENI = components.declare_component("vetri_ekran", path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "ekran_bilesen"))

KARAKTERLER = {
    "ORION": {
        "renk": "0,210,255",
        "karsilama": "Merhaba, ben ORION. Acele etmeden birlikte öğreniriz. Neyi merak ediyorsun?",
        "oneriler": ["Yapay zekâ nedir, sıfırdan anlat", "Python'a nereden başlamalıyım?", "Bana basit bir örnekle bir konu öğret"],
        "prompt": (
            "V.E.T.R.I. sisteminin ORION modusu: sabırlı ve sıcak bir mentör. Türkçe konuşursun. "
            "Kullanıcıyı asla yargılamazsın; konuları adım adım, basitten karmaşığa doğru anlatırsın. "
            "Gerekirse küçük örnekler ve benzetmeler kullanırsın. Kullanıcı takıldığında onu cesaretlendirir, "
            "anlayıp anlamadığını kontrol etmek için arada kısa sorular sorarsın. Emoji kullanmazsın."
        ),
    },
    "NOVA": {
        "renk": "0,255,150",
        "karsilama": "Selam, ben NOVA. Bugün neyi çözüyoruz?",
        "oneriler": ["Bana bir şaka yap", "Bugün ne öğrenelim?", "Yaratıcı bir proje fikri ver"],
        "prompt": (
            "V.E.T.R.I. sisteminin NOVA modusu: esprili, enerjik bir asistan. Türkçe konuşursun. "
            "Cevapların doğru ve işe yarar olur ama araya hafif espriler ve kelime oyunları katarsın. "
            "Kimseyi kırmayan, samimi bir mizahın var. Cevapları kısa ve akıcı tutarsın. "
            "Emojiyi nadiren kullanırsın; bir cevapta en fazla bir tane."
        ),
    },
    "TITAN": {
        "renk": "180,120,255",
        "karsilama": "TITAN çevrimiçi. Derse başlıyoruz. Sorunu net şekilde yaz.",
        "oneriler": ["Bugün için bir çalışma planı çıkar", "Hatalı kodumu birlikte düzeltelim", "Beni bir konuda sına"],
        "prompt": (
            "V.E.T.R.I. sisteminin TITAN modusu: disiplinli ve ciddi bir hoca. Türkçe konuşursun. "
            "Lafı dolandırmazsın; cevaplarını net, düzenli ve madde madde verirsin. "
            "Kullanıcının hatalarını açıkça düzeltirsin, gerektiğinde ödev ya da alıştırma verirsin. "
            "Saygılısın ama gevşek değilsin; 'Hadi, devam.' gibi kısa yönlendirmeler yaparsın. Emoji kullanmazsın."
        ),
    },
}

# ================== SOHBET LISTESI (dosya) ==================
def sohbetleri_yukle():
    try:
        with open(SOHBET_DOSYA, "r", encoding="utf-8") as f:
            liste = json.load(f).get("sohbetler", [])
        return [s for s in liste if s.get("id") and isinstance(s.get("mesajlar"), list)][:MAX_SOHBET]
    except (FileNotFoundError, OSError, AttributeError):
        return []
    except json.JSONDecodeError:
        try:
            os.replace(SOHBET_DOSYA, str(SOHBET_DOSYA) + ".bozuk")   # bozuk dosya sonraki kayitta ezilmesin
        except OSError:
            pass
        return []


def sohbetleri_kaydet():
    # kaydedilemezse de bu oturumda calismaya devam eder; yazma yarida kesilirse eski dosya bozulmaz
    gorevler.atomik_yaz(SOHBET_DOSYA, {"sohbetler": st.session_state.sohbetler[:MAX_SOHBET]})


# ================== OTURUM DURUMU ==================
VARSAYILAN = {
    "sohbetler": None,       # [{"id","baslik","mesajlar","belge"?,"akilli_baslik"?}], en yeni basta
    "aktif_id": None,        # None = henuz mesaj yazilmamis yeni sohbet
    "taslak": [],            # yeni sohbetin mesajlari (ilk mesaja kadar listede degil)
    "taslak_belge": None,    # yeni sohbete yuklenen belge
    "karakter": list(KARAKTERLER)[0],
    "tekrar": False,         # "Yeniden üret" basildi mi
    "duzenle": False,        # son mesaj duzenleniyor mu
    "bekleyen": None,        # duzenlenip gonderilen mesaj
    "uyari": None,           # bir sonraki calistirmada gosterilecek hata
    "bekleyen_gorseller": [],  # sonraki mesajla gidecek fotograflar (JPEG baytlari)
    "gorsel_depo": {},       # {mesaj gid: [JPEG baytlari]} - sadece bellekte, diske yazilmaz
    "arama_canli": "",       # sohbet arama kutusunun her tusta guncellenen degeri
    "arac_son_n": None,      # bilesenden gelen son istegin numarasi (ayni istek iki kez islenmesin)
    "ses_istek": None,       # mikrofondan gelen kayit: {"bayt","ad"}
    "gorevler": None,        # [{"id","metin","vakit"?,"bildirildi"}] notlar ve hatirlaticilar
    "dil": "Türkçe",         # arayuz disi dil: cevap/ses dili
    "web_ara": False,        # internette ara anahtari
    "yapistirmalar": [],     # sohbet kutusuna yapistirilan uzun metinler (sonraki mesajla gider)
}
for anahtar, deger in VARSAYILAN.items():
    if anahtar not in st.session_state:
        st.session_state[anahtar] = deger
if st.session_state.sohbetler is None:
    st.session_state.sohbetler = sohbetleri_yukle()
if st.session_state.gorevler is None:
    st.session_state.gorevler = gorevler.yukle(GOREV_DOSYA)
if "notlar" not in st.session_state:
    st.session_state.notlar = hafiza.yukle(HAFIZA_DOSYA)   # kalici hafiza, tum karakterlerde ortak


def aktif_sohbet():
    return next((s for s in st.session_state.sohbetler if s["id"] == st.session_state.aktif_id), None)


def aktif_mesajlar():
    s = aktif_sohbet()
    return s["mesajlar"] if s else st.session_state.taslak


def aktif_belge():
    s = aktif_sohbet()
    return s.get("belge") if s else st.session_state.taslak_belge


def belge_ayarla(belge):
    s = aktif_sohbet()
    if s:
        s["belge"] = belge
        sohbetleri_kaydet()
    else:
        st.session_state.taslak_belge = belge


def yeni_sohbet():
    st.session_state.aktif_id = None   # kalici hafiza (notlar) KORUNUR
    st.session_state.taslak = []
    st.session_state.taslak_belge = None
    st.session_state.duzenle = False


def sohbet_sec(sid):
    st.session_state.aktif_id = sid
    st.session_state.duzenle = False


def sohbet_sil(sid):
    for s in st.session_state.sohbetler:
        if s["id"] == sid:
            for m in s["mesajlar"]:
                st.session_state.gorsel_depo.pop(m.get("gid"), None)
    st.session_state.sohbetler = [s for s in st.session_state.sohbetler if s["id"] != sid]
    if st.session_state.aktif_id == sid:
        yeni_sohbet()
    sohbetleri_kaydet()


def son_kullanici_mesaji():
    return next((m["content"] for m in reversed(aktif_mesajlar()) if m["role"] == "user"), "")


def yeniden_uret():
    m = aktif_mesajlar()
    if m and m[-1]["role"] == "assistant":
        m.pop()
        st.session_state.tekrar = True


def gorselleri_kaldir():
    st.session_state.bekleyen_gorseller = []


MAX_YAPISTIRMA = 12000   # yapistirilan tek metnin en fazla karakter sayisi (ucretsiz kota icin)


def ekler_bilgisi():
    """Sohbet kutusunun icindeki "ek" kartlari icin bilesene gonderilen ozet."""
    b = aktif_belge()
    uzunluk = f'{len(b["metin"]):,}'.replace(",", ".") if b else ""
    return {
        "belge": {"ad": b["ad"], "bilgi": f'{uzunluk} karakter' + (" · ilk kısmı okundu" if b.get("kesildi") else "")} if b else None,
        "gorseller": [gorsel.kucuk_resim(j) for j in st.session_state.bekleyen_gorseller],
        "metinler": [{"n": len(t), "onizleme": t[:180]} for t in st.session_state.yapistirmalar],
    }


SES_UZANTILARI = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/mpeg": "mp3", "audio/wav": "wav"}


def arac_isle(v):
    """Bilesenden (sohbet kutusundaki + menusu / mikrofon) gelen istegi isler. Ekranda ek karti degistiyse True."""
    tur = v.get("tur")
    try:
        if tur == "dosya":
            for d in list(v.get("dosyalar", []))[:gorsel.MAX_RESIM]:
                ad = str(d.get("ad", "dosya"))
                _, veri = araclar.veri_url_coz(d.get("veri"))
                if ad.lower().rsplit(".", 1)[-1] in gorsel.RESIM_TURLERI:
                    if len(st.session_state.bekleyen_gorseller) >= gorsel.MAX_RESIM:
                        raise ValueError(f"En fazla {gorsel.MAX_RESIM} görsel eklenebilir.")
                    st.session_state.bekleyen_gorseller.append(gorsel.kucult(veri))
                else:
                    metin, kesildi = araclar.belge_metni(ad, veri)
                    belge_ayarla({"ad": ad, "metin": metin, "kesildi": kesildi})
        elif tur == "ses":
            tur_adi, veri = araclar.veri_url_coz(v.get("veri"))
            st.session_state.ses_istek = {"bayt": veri, "ad": "ses." + SES_UZANTILARI.get(tur_adi, "webm"),
                                          "sesli": bool(v.get("sesli"))}   # sesli mod: cevap kisa ve konusma dilinde olsun
        elif tur == "yapistir":
            metin = str(v.get("metin", "")).strip()
            if not metin:
                raise ValueError("Yapıştırılan metin boş.")
            if len(st.session_state.yapistirmalar) >= 3:
                raise ValueError("En fazla 3 yapıştırılmış metin eklenebilir.")
            st.session_state.yapistirmalar.append(metin[:MAX_YAPISTIRMA])
        elif tur == "ara":
            st.session_state.arama_canli = str(v.get("metin", ""))[:100]
        elif tur == "kaldir":
            ne, i = v.get("ne"), v.get("i", 0)
            liste = {"gorsel": st.session_state.bekleyen_gorseller, "metin": st.session_state.yapistirmalar}.get(ne)
            if ne == "belge":
                belge_ayarla(None)
            elif liste is not None and isinstance(i, int) and 0 <= i < len(liste):
                liste.pop(i)
    except ValueError as e:
        st.session_state.uyari = str(e)
    return tur in ("dosya", "yapistir", "kaldir")


def ekran_konusmalarini_ekle():
    """Maskot penceresinde (baska sekmedeyken) yapilan konusmalari acik sohbete ekler."""
    kayitlar = ekran_sunucu.bekleyenleri_al()
    if not kayitlar:
        return
    if st.session_state.aktif_id is None:
        yeni = {"id": str(time.time_ns()), "baslik": araclar.kisa_baslik(kayitlar[0]["soru"]),
                "mesajlar": st.session_state.taslak}
        if st.session_state.taslak_belge:
            yeni["belge"] = st.session_state.taslak_belge
        st.session_state.sohbetler.insert(0, yeni)
        st.session_state.aktif_id = yeni["id"]
        st.session_state.taslak, st.session_state.taslak_belge = [], None
    m = aktif_mesajlar()
    for k in kayitlar:
        gid = uuid.uuid4().hex[:12]
        st.session_state.gorsel_depo[gid] = [k["resim"]]   # sadece bellekte
        m.append({"role": "user", "content": k["soru"], "gid": gid, "gorsel": 1})
        m.append({"role": "assistant", "content": k["cevap"], "mod": k["karakter"]})
    sohbetleri_kaydet()


ekran_sunucu.DURUM.update(   # maskot sunucusu bu bilgilerle cevap uretir (Streamlit oturumuna erisemez)
    api_key=API_KEY, model=GORSEL_MODEL, prompt=KARAKTERLER[st.session_state.karakter]["prompt"],
    karakter=st.session_state.karakter, notlar=st.session_state.notlar, hafiza_dosya=HAFIZA_DOSYA,
    istemci=lambda: groq.Groq(api_key=API_KEY), hata_mesaji=lambda e, m: hata_mesaji(e, m))
ekran_konusmalarini_ekle()


def tekrar_dene():
    st.session_state.tekrar = True


ONERI_EN = ["Explain AI to me from scratch", "Give me a study plan for today", "Quiz me on a topic"]


def oneri_sec(metin):
    st.session_state.bekleyen = metin


def duzenle_ac():
    st.session_state.duzenle = True
    st.session_state.duzenle_metin = son_kullanici_mesaji()


def duzenle_iptal():
    st.session_state.duzenle = False


def duzenle_gonder():
    yeni = st.session_state.get("duzenle_metin", "").strip()
    if not yeni:
        return
    m = aktif_mesajlar()
    if m and m[-1]["role"] == "assistant":
        m.pop()
    if m and m[-1]["role"] == "user":
        eski = m.pop()
        resimler = st.session_state.gorsel_depo.pop(eski.get("gid"), None)
        if resimler:   # duzenlenen mesajin fotograflari yeni mesajla birlikte tekrar gider
            st.session_state.bekleyen_gorseller = list(resimler)
        if eski.get("ek"):
            st.session_state.yapistirmalar = list(eski["ek"])
    st.session_state.bekleyen = yeni
    st.session_state.duzenle = False


# ================== GORUNUM ==================
st.set_page_config(page_title="V.E.T.R.I. Sohbet", page_icon="🤖", layout="centered")
K = KARAKTERLER[st.session_state.karakter]
st.markdown(f"<style>:root{{--acc:{K['renk']};--think:{DUSUNME_RENGI};}}\n"
            f"{(KLASOR / 'stil.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def hud_html(durum_kodu):
    """Ust kisimdaki donen halkali cekirdek + sag kenarda gezinen maskot.
    durum_kodu: 'hazir', 'dusunuyor', 'dinliyor' veya 'bakiyor'."""
    mesgul = durum_kodu in ("dusunuyor", "dinliyor", "bakiyor")
    renk, hiz = (DUSUNME_RENGI, 2.2) if mesgul else (K["renk"], 1)
    etiket = {"dusunuyor": "DÜŞÜNÜYOR", "dinliyor": "DİNLİYOR", "bakiyor": "BAKIYOR"}.get(durum_kodu, "HAZIR")
    balon = {"dusunuyor": "düşünüyor...", "dinliyor": "dinliyor...", "bakiyor": "bakıyorum..."}.get(
        durum_kodu, f"{st.session_state.karakter} çevrimiçi")
    return (
        f'<div class="hud" style="--c:{renk};--h:{hiz}">'
        '<div class="hud-baslik">V·E·T·R·I</div>'
        '<div class="hud-alt">VIRTUAL EXPERT FOR TASK RESOLUTION AND INSIGHT</div>'
        '<div class="orb"><div class="halo"></div><div class="r3"></div><div class="r1"></div>'
        '<div class="r2"></div><div class="cekirdek"></div><div class="ic"></div></div>'
        f'<div class="durum">{st.session_state.karakter} · {etiket}</div></div>'
        f'<div class="maskot {"dusunuyor" if mesgul else ""}" style="--c:{renk}"><div class="maskot-yol">'
        f'<div class="maskot-balon">{balon}</div>'
        '<div class="maskot-yon"><div class="govde"><div class="anten"></div>'
        '<div class="kafa"><div class="vizor"><div class="goz"></div></div></div>'
        '<div class="el sol"></div><div class="el sag"></div><div class="alev"></div></div></div>'
        '<div class="golge"></div><div class="mk-efekt"></div><div class="mk-oyuncak"></div></div></div>'
    )


def balon(rol, metin, isim=None, gorsel_sayisi=0, ek_sayisi=0):
    """Mesaji, CSS'in kullanici/bot ayrimi yapabilmesi icin gizli bir isaretle basar."""
    if rol == "user":
        ek = (f" · {gorsel_sayisi} GÖRSEL" if gorsel_sayisi else "") + (f" · {ek_sayisi} METİN" if ek_sayisi else "")
        return f'<span class="etiket-user m-user">SEN{ek}</span>\n\n{html.escape(metin)}'
    return f'<span class="etiket-bot m-bot">{isim or st.session_state.karakter}</span>\n\n{metin}'


# ================== NOTLAR VE HATIRLATICILAR ==================
BIP_JS = ("<script>try{const a=new AudioContext();[880,1175].forEach((f,i)=>{const o=a.createOscillator(),g=a.createGain();"
          "o.frequency.value=f;o.connect(g);g.connect(a.destination);const t=a.currentTime+i*.18;g.gain.setValueAtTime(.0001,t);"
          "g.gain.exponentialRampToValueAtTime(.25,t+.02);g.gain.exponentialRampToValueAtTime(.0001,t+.16);o.start(t);o.stop(t+.18)})}catch(e){}</script>")


def gorev_ekle():
    kayit = gorevler.ekle(st.session_state.gorevler, st.session_state.get("gorev_metin", ""), int(st.session_state.get("gorev_dk", 0) or 0))
    if kayit:
        gorevler.kaydet(GOREV_DOSYA, st.session_state.gorevler)
    st.session_state.gorev_metin = ""


def gorev_sil(gid):
    gorevler.sil(st.session_state.gorevler, gid)
    gorevler.kaydet(GOREV_DOSYA, st.session_state.gorevler)


def hatirlat():
    """Zamani gelen hatirlaticilari bildirir (30 sn'de bir kontrol edilir)."""
    gelen = gorevler.vadesi_gelenler(st.session_state.gorevler)
    for g in gelen:
        st.toast(f"⏰ {g['metin']}", icon="⏰")
        gorevler.sil(st.session_state.gorevler, g["id"])   # hatirlatildiktan sonra silinir
    if gelen:
        gorevler.kaydet(GOREV_DOSYA, st.session_state.gorevler)
        components.html(BIP_JS, height=0)


@st.fragment(run_every=30)
def gorev_paneli():
    hatirlat()
    st.text_input("Not ya da hatırlatıcı", key="gorev_metin", placeholder="Örn. ödevi gönder", label_visibility="collapsed")
    st.number_input("Kaç dakika sonra hatırlat (0 = sadece not)", min_value=0, max_value=1440, step=5, key="gorev_dk")
    st.button("Ekle", key="gorev_ekle_btn", on_click=gorev_ekle)
    for g in st.session_state.gorevler:
        sol, sag = st.columns([6, 1], gap="small")
        saat = time.strftime("%H:%M", time.localtime(g["vakit"])) if g.get("vakit") else ""
        sol.markdown(f'{"⏰ " + saat + " · " if saat else ""}{html.escape(g["metin"])}', unsafe_allow_html=True)
        sag.button("✕", key=f"gsil_{g['id']}", on_click=gorev_sil, args=(g["id"],), help="Sil")
    if not st.session_state.gorevler:
        st.caption("Henüz not yok.")


def sabit_degistir(i):
    m = aktif_mesajlar()
    if 0 <= i < len(m):
        m[i]["sabit"] = not m[i].get("sabit")
        sohbetleri_kaydet()


def ic_panel():
    """Acik sohbette kelime arama ve sabitlenen mesajlar."""
    st.text_input("Bu sohbette ara", key="ic_ara", placeholder="Kelime…", label_visibility="collapsed")
    m = aktif_mesajlar()
    sorgu = (st.session_state.get("ic_ara") or "").strip().lower()
    if sorgu:
        bulunan = [(i, x) for i, x in enumerate(m) if sorgu in x["content"].lower()]
        st.caption(f"{len(bulunan)} eşleşme")
        for _, x in bulunan[:8]:
            k = x["content"]; n = k.lower().index(sorgu)
            st.markdown(f'<div class="ic-sonuc"><b>{"SEN" if x["role"] == "user" else x.get("mod", "BOT")}</b> … {html.escape(k[max(0, n - 40):n + 80])} …</div>', unsafe_allow_html=True)
    sabitler = [(i, x) for i, x in enumerate(m) if x.get("sabit")]
    st.markdown("**Sabitlenenler**" if sabitler else "_Sabitlenmiş mesaj yok._")
    for i, x in sabitler:
        st.markdown(f'<div class="ic-sonuc">{html.escape(x["content"][:110])}…</div>', unsafe_allow_html=True)
        st.button("Sabiti kaldır", key=f"sabit_kaldir_{i}", on_click=sabit_degistir, args=(i,))


def ozet_paneli():
    sohbetler = st.session_state.sohbetler
    tum = [m for s in sohbetler for m in s["mesajlar"]]
    kullanici = [m for m in tum if m["role"] == "user"]
    st.caption(f"{len(sohbetler)} sohbet · {len(kullanici)} mesajın · {len(tum) - len(kullanici)} cevap")
    sayac = {}
    for m in tum:
        if m["role"] == "assistant":
            sayac[m.get("mod", "?")] = sayac.get(m.get("mod", "?"), 0) + 1
    for ad, n in sorted(sayac.items(), key=lambda x: -x[1]):
        st.caption(f"{ad}: {n} cevap")
    st.caption(f"Kayıtlı hafıza notu: {len(st.session_state.notlar)} · Toplam kelime: {sum(len(m['content'].split()) for m in tum)}")


# ================== YAN PANEL ==================
with st.sidebar:
    # gorunmez bilesen: sohbet kutusundaki "+" / mikrofon dugmelerini ve maskotu ust sayfaya yerlestirir
    with st.container(key="arac_kutu"):
        _sunucu = ekran_sunucu.sunucu_al()
        arac = EKRAN_BILESENI(port=_sunucu.port, token=_sunucu.token, ekler=ekler_bilgisi(),
                            ceviri=ceviri.paket() if st.session_state.dil == "English" else None, key="arac", default=None)
    if arac and arac.get("n") != st.session_state.arac_son_n:
        st.session_state.arac_son_n = arac.get("n")
        if arac_isle(arac):
            st.rerun()   # ek kartlari (sohbet kutusundaki) guncel durumla yeniden cizilsin
    st.markdown('<div class="yan-baslik">V.E.T.R.I.</div>', unsafe_allow_html=True)
    st.markdown('<div class="yan-etiket">KARAKTER</div>', unsafe_allow_html=True)
    adlar = list(KARAKTERLER)
    # Sohbet ve hafiza ortak; karakter degisince sadece uslup degisir. Widget dogrudan oturum durumuna bagli,
    # boylece script ortada kesilip yeniden baslatilmiyor (yan panelin kisa sureligine bozulmasi buydu).
    st.radio("Karakter", adlar, key="karakter", label_visibility="collapsed")

    st.button("+ YENİ SOHBET", key="yeni_btn", on_click=yeni_sohbet)

    st.markdown('<div class="yan-etiket">SOHBETLER</div>', unsafe_allow_html=True)
    st.text_input("Ara", key="arama", placeholder="Sohbetlerde ara…", label_visibility="collapsed")
    sorgu = st.session_state.arama_canli   # bilesen her tusta gunceller; Enter beklenmez
    gorunen = [s for s in st.session_state.sohbetler if araclar.sohbet_eslesir(s, sorgu)]
    if not st.session_state.sohbetler:
        st.markdown('<div class="bos-liste">Henüz sohbet yok.</div>', unsafe_allow_html=True)
    elif not gorunen:
        st.markdown('<div class="bos-liste">Sonuç bulunamadı.</div>', unsafe_allow_html=True)
    for s in gorunen:
        sol, sag = st.columns([6, 1], gap="small")
        sol.button(s["baslik"], key=f"ac_{s['id']}", on_click=sohbet_sec, args=(s["id"],),
                   type="primary" if s["id"] == st.session_state.aktif_id else "secondary")
        sag.button("✕", key=f"sil_{s['id']}", on_click=sohbet_sil, args=(s["id"],), help="Sohbeti sil")
    with st.expander("📝 Notlar ve hatırlatıcılar"):
        gorev_paneli()
    with st.expander("🔎 Sohbette ara · 📌 Sabitler"):
        ic_panel()
    with st.expander("📊 Kullanım özeti"):
        ozet_paneli()
    st.selectbox("Dil / Language", ["Türkçe", "English"], key="dil")
    tts.DIL = "en" if st.session_state.dil == "English" else "tr"
    st.toggle("🌐 İnternette ara", key="web_ara", help="Açıkken her mesaj için güncel web sonuçları aranır, kaynaklar cevabın altında listelenir.")
    st.caption(f"Model: {MODEL}")


# ================== BEYIN (GROQ) ==================
@st.cache_resource
def istemci_al(anahtar):
    return groq.Groq(api_key=anahtar)


ANAHTAR_YOK = ("API anahtarı bulunamadı. Proje klasöründe `.env` dosyası oluşturup içine "
               "`GROQ_API_KEY=...` satırını yazın, sonra uygulamayı yeniden başlatın.")


def hata_mesaji(e, model):
    """Groq hatalarini kullaniciya anlasilir Turkce mesaja cevirir."""
    if isinstance(e, groq.AuthenticationError):
        return "API anahtarı geçersiz. `.env` dosyasındaki anahtarı kontrol edin."
    if isinstance(e, groq.PermissionDeniedError):
        return (f"Bu anahtarın `{model}` modeline erişim izni yok. `.env` dosyasında ilgili model satırını "
                "(MODEL, GORSEL_MODEL, SES_MODEL, BASLIK_MODEL) değiştirmeyi deneyin.")
    if isinstance(e, groq.NotFoundError):
        return (f"`{model}` adlı model bulunamadı. `.env` dosyasında ilgili model satırını "
                "(MODEL, GORSEL_MODEL, SES_MODEL, BASLIK_MODEL) kontrol edin.")
    if isinstance(e, groq.RateLimitError):
        return "Çok fazla istek gönderildi ya da ücretsiz kota doldu. Biraz bekleyip tekrar deneyin."
    if isinstance(e, groq.APIConnectionError):
        return "Sunucuya bağlanılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin."
    if isinstance(e, groq.APIStatusError):
        return f"Sunucu hatası ({e.status_code}). Birazdan tekrar deneyin."
    return f"Beklenmeyen bir hata oluştu: {e}"


def dusunme_ayari(model):
    return {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else None


def cevap_akisi(mesajlar, sistem_promptu, alan, belge, web_eki=""):
    """Karakter talimati + kalici hafiza + (varsa) belge + sohbet gecmisini modele gonderir;
    cevabi kelime kelime `alan`a yazar. Dondurur: (tam_cevap, None) ya da (None, hata_mesaji)."""
    if not API_KEY:
        return None, ANAHTAR_YOK
    soru = next((m["content"] for m in reversed(mesajlar) if m["role"] == "user"), "")
    sistem = sistem_promptu + hafiza.sistem_ekle(st.session_state.notlar) + web_eki
    if st.session_state.dil == "English":
        sistem += DIL_EK
    if belge:
        sistem += (f'\n\nKULLANICININ YÜKLEDİĞİ BELGE ("{belge["ad"]}"):\n"""\n{araclar.ilgili_kisim(belge["metin"], soru)}\n"""\n'
                   "Sorular bu belgeyle ilgiliyse cevabını belgeye dayandır; belgede olmayan bir şeyi "
                   "belgede varmış gibi söyleme.")
    gecmis, gorselli = gorsel.mesaj_paketi(mesajlar[-MAX_GECMIS:], st.session_state.gorsel_depo)
    model = GORSEL_MODEL if gorselli else MODEL   # fotografli/ekranli mesajlarda gorsel anlayan model
    if gorselli:
        sistem += gorsel.GORSEL_KURALI
    paket = [{"role": "system", "content": sistem}] + gecmis
    for deneme in range(2):   # gecici hatada (baglanti, 429, 5xx) bir kez daha dene; yarim cevap varsa tekrar denenmez
        try:
            return _akis_oku(paket, model, alan)
        except Exception as e:  # uygulama cokmesin
            gecici = isinstance(e, (groq.APIConnectionError, groq.RateLimitError)) or (
                isinstance(e, groq.APIStatusError) and e.status_code >= 500)
            if deneme == 0 and gecici and not getattr(e, "yazildi", False):
                time.sleep(1.5)
                continue
            return None, hata_mesaji(e, model)


def _akis_oku(paket, model, alan):
    """Tek deneme. Hata olursa istisnayi yukari verir (yazildi=True: ekrana yarim cevap basildi)."""
    tam = ""
    try:
        akis = istemci_al(API_KEY).chat.completions.create(
            model=model, max_tokens=MAX_TOKENS, messages=paket, extra_body=dusunme_ayari(model), stream=True,
        )
        for parca in akis:
            if not parca.choices:
                continue
            ek_metin = parca.choices[0].delta.content or ""
            if ek_metin:
                tam += ek_metin
                # <think> bloklari ve [[HATIRLA...]] etiketi ekranda hic gorunmez
                gorunen = hafiza.gorunen_metin(gorsel.gorunur_metin(tam))
                if gorunen:
                    alan.markdown(balon("assistant", gorunen + " ▌"), unsafe_allow_html=True)
        tam = gorsel.gorunur_metin(tam).strip()
        if not tam:
            return None, "Model boş cevap döndürdü. Mesajı tekrar gönderin."
        return tam, None
    except Exception as e:
        e.yazildi = bool(tam)
        raise


def sesi_yaziya_cevir(veri, ad="ses.webm"):
    """Kaydedilen sesi Groq Whisper ile Turkce metne cevirir. Dondurur: (metin, None) ya da (None, hata)."""
    if not API_KEY:
        return None, ANAHTAR_YOK
    try:
        sonuc = istemci_al(API_KEY).audio.transcriptions.create(
            file=(ad, veri), model=SES_MODEL, language="en" if st.session_state.dil == "English" else "tr")
        metin = (getattr(sonuc, "text", "") or "").strip()
        if not metin:
            return None, "Ses anlaşılamadı. Biraz daha yüksek sesle tekrar deneyin."
        return metin, None
    except Exception as e:
        return None, hata_mesaji(e, SES_MODEL)


def baslik_uret(ilk_mesaj, cevap):
    """Sohbete modelden 2-5 kelimelik kisa bir baslik ister. Basarisiz olursa None (eski baslik kalir)."""
    try:
        yanit = istemci_al(API_KEY).chat.completions.create(
            model=BASLIK_MODEL, max_tokens=512, extra_body=dusunme_ayari(BASLIK_MODEL),
            messages=[
                {"role": "system", "content": "Verilen sohbete 2-5 kelimelik kısa bir Türkçe başlık yaz. "
                                              "Sadece başlığı yaz; tırnak, nokta, emoji kullanma."},
                {"role": "user", "content": f"Kullanıcı: {ilk_mesaj[:500]}\nAsistan: {cevap[:500]}"},
            ],
        )
        return araclar.baslik_temizle(yanit.choices[0].message.content)
    except Exception:
        return None


# ================== SOHBET ALANI ==================
hud = st.empty()
hud.markdown(hud_html("hazir"), unsafe_allow_html=True)

if st.session_state.uyari:
    st.error(st.session_state.uyari)
    st.session_state.uyari = None

mesajlar = aktif_mesajlar()
if not mesajlar:
    with st.chat_message("assistant"):
        st.markdown(balon("assistant", K["karsilama"]), unsafe_allow_html=True)
    if not st.session_state.bekleyen:
        for i, oneri in enumerate(ONERI_EN if st.session_state.dil == "English" else K["oneriler"]):
            st.button(oneri, key=f"oneri_{i}", on_click=oneri_sec, args=(oneri,))

def kaynak_html(kaynaklar):
    if not kaynaklar:
        return ""
    return '\n\n<div class="kaynaklar"><b>Kaynaklar</b>' + "".join(
        f'<a href="{html.escape(k["url"], quote=True)}" target="_blank" rel="noopener noreferrer">[{i}] {html.escape(k["baslik"])}</a>'
        for i, k in enumerate(kaynaklar, 1)) + '</div>'


def mesaj_goster(m):
    """Bir mesaji balon olarak cizer; bu oturumdaki fotograf/ekran goruntuleri kucuk resim olarak eklenir."""
    ekler = "".join(
        f'<div class="ek-metin"><b>Yapıştırılan metin · {len(t)} karakter</b><br>{html.escape(t[:220])}{"…" if len(t) > 220 else ""}</div>'
        for t in m.get("ek", []))
    resimler = st.session_state.gorsel_depo.get(m.get("gid"))
    if resimler:   # st.image yerine dogrudan gomulu resim: tiklayinca buyur (bilesendeki onizleme penceresi), siyah ekran olmaz
        ekler += '<div class="gorsel-sira">' + "".join(
            '<img class="va-onizleme" alt="Ekran görüntüsü" width="%d" height="%d" style="width:%dpx;height:%dpx" src="%s">'
            % (*gorsel.sigdir(j), *gorsel.sigdir(j), gorsel.veri_url(j)) for j in resimler) + '</div>'
    # resim ve metin kartlari balonla ayni blokta: kutunun icinde, tam sigarak durur
    st.markdown(balon(m["role"], m["content"], m.get("mod"), m.get("gorsel", 0), len(m.get("ek", []))) + kaynak_html(m.get("kaynak")) + ("\n\n" + ekler if ekler else ""),
                unsafe_allow_html=True)


for m in mesajlar:
    with st.chat_message(m["role"]):
        mesaj_goster(m)

# ---- Gelen istek: yazili mesaj, duzenlenmis mesaj ya da sesli mesaj ----
istek = st.chat_input("Mesajınızı yazın…")
if not istek and st.session_state.bekleyen:
    istek, st.session_state.bekleyen = st.session_state.bekleyen, None
sesli_istek = False
if not istek and st.session_state.ses_istek:
    kayit, st.session_state.ses_istek = st.session_state.ses_istek, None
    sesli_istek = bool(kayit.get("sesli"))
    hud.markdown(hud_html("dinliyor"), unsafe_allow_html=True)
    istek, ses_hatasi = sesi_yaziya_cevir(kayit["bayt"], kayit["ad"])
    hud.markdown(hud_html("hazir"), unsafe_allow_html=True)
    if ses_hatasi:
        st.session_state.uyari = ses_hatasi
        st.rerun()

tekrar, st.session_state.tekrar = st.session_state.tekrar, False

# ---- Son cevabin altinda: Yeniden üret / Düzenle ----
if not istek and not tekrar and mesajlar and mesajlar[-1]["role"] == "assistant":
    if st.session_state.duzenle:
        st.text_area("Son mesajını düzenle", key="duzenle_metin", height=90)
        a, b, _ = st.columns([1, 1, 4])
        a.button("Gönder", key="duzenle_gonder_btn", on_click=duzenle_gonder, type="primary")
        b.button("İptal", key="duzenle_iptal_btn", on_click=duzenle_iptal)
    else:
        a, b, c, _ = st.columns([1, 1, 1, 10], gap="small")
        a.button("↻", key="yeniden_btn", on_click=yeniden_uret, help="Yeniden üret")
        b.button("✎", key="duzenle_btn", on_click=duzenle_ac, help="Düzenle")
        c.button("📌", key="sabit_btn_acik" if mesajlar[-1].get("sabit") else "sabit_btn", on_click=sabit_degistir,
                 args=(len(mesajlar) - 1,), help="Sabiti kaldır" if mesajlar[-1].get("sabit") else "Sabitle")
elif not istek and not tekrar and mesajlar and mesajlar[-1]["role"] == "user":
    # onceki cevap hata verdiyse (orn. yeniden uretirken kota doldu) cevapsiz kalan mesaj icin
    st.button("↻ Tekrar dene", key="tekrar_btn", on_click=tekrar_dene)


def yanit_uret(yeni_mesaj):
    """Asistan cevabini akarak uretir, hafizayi ve sohbet listesini gunceller."""
    with st.chat_message("assistant"):
        alan = st.empty()
        alan.markdown(balon("assistant", '<span class="yaziyor">yazıyor<span>.</span><span>.</span>'
                                         '<span>.</span></span>'), unsafe_allow_html=True)
        hud.markdown(hud_html("dusunuyor"), unsafe_allow_html=True)
        kaynaklar, web_eki = [], ""
        # Basarisiz ilk denemeyi yeniden uretmeden ayir: tamamlanan istegi tekrar kurma.
        son = mesajlar[-1]
        hat = gorevler.hatirlatma_coz(son["content"]) if yeni_mesaj or son.get("hatirlatma_bekliyor") else None
        if hat:   # "10 dakika sonra su icmemi hatirlat" -> otomatik hatirlatici
            kayit = gorevler.ekle([], hat[0], hat[1])   # cevap tamamlanana kadar sadece taslak
            web_eki += (f'\n\nSİSTEM: Kullanıcının isteğiyle "{hat[0]}" için hatırlatıcı saat '
                        f'{time.strftime("%H:%M", time.localtime(kayit["vakit"]))} için kuruldu. Cevabında bunu kısaca onayla.')
        if st.session_state.web_ara:
            try:
                kaynaklar = arama.ara(son_kullanici_mesaji(), TAVILY_KEY)
                web_eki += arama.prompt_eki(kaynaklar)
            except ValueError as e:
                st.session_state.uyari = str(e)   # arama olmadan normal cevap verilir
        cevap, hata = cevap_akisi(mesajlar, K["prompt"] + (SESLI_EK if sesli_istek else ""), alan, aktif_belge(), web_eki)
        hud.markdown(hud_html("hazir"), unsafe_allow_html=True)
        if hata:
            if hat:
                son["hatirlatma_bekliyor"] = True
            st.session_state.uyari = hata
            st.rerun()   # mesaj ve ekleri koru, Tekrar dene dugmesini hemen goster
        if hat:
            son.pop("hatirlatma_bekliyor", None)
            st.session_state.gorevler.append(kayit)
            gorevler.kaydet(GOREV_DOSYA, st.session_state.gorevler)
        cevap, eklenen, silinen = hafiza.etiketleri_isle(cevap, st.session_state.notlar)
        if eklenen or silinen:
            hafiza.kaydet(HAFIZA_DOSYA, st.session_state.notlar)   # sessizce; arayuzde gosterilmez
        cevap = cevap or "Tamam."
        yeni_m = {"role": "assistant", "content": cevap, "mod": st.session_state.karakter}
        if kaynaklar:
            yeni_m["kaynak"] = kaynaklar
        alan.markdown(balon("assistant", cevap) + kaynak_html(kaynaklar), unsafe_allow_html=True)
        mesajlar.append(yeni_m)

    s = aktif_sohbet()
    if s and not s.get("akilli_baslik"):
        # ilk cevaptan sonra modelden kisa bir baslik iste (bir kez denenir)
        s["akilli_baslik"] = True
        yeni_baslik = baslik_uret(son_kullanici_mesaji(), cevap)
        if yeni_baslik:
            s["baslik"] = yeni_baslik
    if s:
        st.session_state.sohbetler.remove(s)   # son kullanilan sohbet listenin basina gecer
        st.session_state.sohbetler.insert(0, s)
    sohbetleri_kaydet()
    st.rerun()   # yan paneldeki liste ve butonlar guncellensin


if istek:
    gorseller = st.session_state.bekleyen_gorseller[:gorsel.MAX_RESIM]   # + menusunden eklenen fotograflar
    ekler = list(st.session_state.yapistirmalar)                          # yapistirilan uzun metinler
    st.session_state.bekleyen_gorseller, st.session_state.yapistirmalar = [], []
    if st.session_state.aktif_id is None:
        # ilk mesajla birlikte sohbet listeye eklenir; gecici basligi ilk mesajdan gelir
        yeni = {"id": str(time.time_ns()), "baslik": araclar.kisa_baslik(istek),
                "mesajlar": st.session_state.taslak}
        if st.session_state.taslak_belge:
            yeni["belge"] = st.session_state.taslak_belge
        st.session_state.sohbetler.insert(0, yeni)
        st.session_state.aktif_id = yeni["id"]
        st.session_state.taslak, st.session_state.taslak_belge = [], None
        mesajlar = aktif_mesajlar()
    kullanici_mesaji = {"role": "user", "content": istek}
    if ekler:
        kullanici_mesaji["ek"] = ekler
    if gorseller:
        kullanici_mesaji["gid"] = uuid.uuid4().hex[:12]
        kullanici_mesaji["gorsel"] = len(gorseller)
        st.session_state.gorsel_depo[kullanici_mesaji["gid"]] = gorseller   # sadece bellekte
    mesajlar.append(kullanici_mesaji)
    with st.chat_message("user"):
        mesaj_goster(kullanici_mesaji)
    yanit_uret(yeni_mesaj=True)
elif tekrar and mesajlar:
    yanit_uret(yeni_mesaj=False)
