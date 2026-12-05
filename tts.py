# -*- coding: utf-8 -*-
# Dogal Turkce ses (Microsoft Edge sesleri, `edge-tts` paketi). Metin internetteki ses servisine gider,
# MP3 doner. Paket ya da internet yoksa ValueError atar; tarayici bu durumda kendi sesine duser.
# Streamlit'ten bagimsizdir; test_tts.py ile test edilir.

import asyncio

try:
    import edge_tts
except ImportError:   # paket kurulu degil: ozellik kapali, uygulama calismaya devam eder
    edge_tts = None

# karakter -> (ses, temel hiz farki, temel perde farki Hz)
PROFILLER = {
    "ORION": ("tr-TR-AhmetNeural", 0.0, 0),
    "NOVA": ("tr-TR-EmelNeural", 0.05, 4),
    "TITAN": ("tr-TR-AhmetNeural", -0.08, -18),
}
PROFILLER_EN = {
    "ORION": ("en-US-GuyNeural", 0.0, 0),
    "NOVA": ("en-US-JennyNeural", 0.05, 4),
    "TITAN": ("en-GB-RyanNeural", -0.08, -18),
}
DIL = "tr"   # "tr" ya da "en"; uygulama her calistirmada ayarlar (tek kullanicili yerel sunucu)
VARSAYILAN = "ORION"
MAX_METIN = 700


def profil(karakter, hiz=1.0):
    """(ses, rate, pitch) dondurur; rate/pitch edge-tts bicimindedir ('+5%', '-18Hz')."""
    ad = next((k for k in PROFILLER if k in str(karakter or "").upper()), VARSAYILAN)
    ses, temel_hiz, perde = (PROFILLER_EN if DIL == "en" else PROFILLER)[ad]
    try:
        hiz = min(1.4, max(0.7, float(hiz)))
    except (TypeError, ValueError):
        hiz = 1.0
    fark = int(round(((1 + temel_hiz) * hiz - 1) * 100))
    return ses, f"{max(-50, min(100, fark)):+d}%", f"{perde:+d}Hz"


def sentezle(metin, karakter="ORION", hiz=1.0, zaman_asimi=20):
    """Metni MP3 baytlarina cevirir. Beklenen hatalarda okunur mesajli ValueError."""
    if edge_tts is None:
        raise ValueError("Doğal ses için `pip install edge-tts` gerekli.")
    metin = (metin or "").strip()[:MAX_METIN]
    if not metin:
        raise ValueError("Okunacak metin yok.")
    ses, rate, pitch = profil(karakter, hiz)

    async def al():
        parcalar = []
        async for p in edge_tts.Communicate(metin, ses, rate=rate, pitch=pitch).stream():
            if p.get("type") == "audio":
                parcalar.append(p["data"])
        return b"".join(parcalar)

    try:
        veri = asyncio.run(asyncio.wait_for(al(), zaman_asimi))
    except asyncio.TimeoutError:
        raise ValueError("Ses servisi zaman aşımına uğradı.")
    except Exception as e:
        raise ValueError(f"Ses üretilemedi (internet gerekli): {e}")
    if not veri:
        raise ValueError("Ses servisi boş yanıt verdi.")
    return veri
