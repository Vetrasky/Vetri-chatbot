# V.E.T.R.I. Sohbet — Yapay Zekâ Sohbet Botu

Python, Groq API ve Streamlit ile yazılmış, tarayıcıda açılan ChatGPT benzeri bir sohbet botu.
Daha önce yazdığım sesli asistan **V.E.T.R.I.** (Virtual Expert for Task Resolution and Insight) temel alındı;
ses kısımları çıkarılıp web sohbet arayüzüne dönüştürüldü.

![Ekran görüntüsü](screenshot.png)

## Özellikler
- **HUD arayüz:** eski V.E.T.R.I. tasarımından gelen koyu tema, dönen halkalı parlayan çekirdek; cevap beklenirken turuncuya döner ("DÜŞÜNÜYOR").
- **Maskot:** ekranın sağ kenarındaki boşlukta gezinen küçük bir V.E.T.R.I. dronu; sohbetin üstüne gelmez, dar ekranlarda gizlenir. Model düşünürken durup "düşünüyor..." der. Sadece CSS animasyonu.
- **Sohbet alanı:** kullanıcı mesajları sağda, bot mesajları solda, farklı renkte balonlarda.
- **Kelime kelime cevap:** cevap ChatGPT gibi akarak gelir (streaming); öncesinde "yazıyor..." göstergesi.
- **Mesaj kutusu:** altta, Enter ile gönderim.
- **3 karakter:**
  | Karakter | Üslup |
  |---|---|
  | ORION | Sabırlı; adım adım, yargılamadan anlatır |
  | NOVA | Esprili; doğru bilgi, bol espri |
  | TITAN | Disiplinli; net, kısa, madde madde |

  Karakter değişince sohbet ve hafıza korunur, sadece üslup değişir.
- **Sohbet listesi ve arama:** yan panelde eski sohbetler; tıklayınca geri açılır, ✕ ile silinir, üstteki kutuyla başlıklarda ve mesajlarda aranır. "Yeni sohbet" temiz bir sohbet açar.
- **Akıllı başlık:** ilk cevaptan sonra model sohbete 2-5 kelimelik bir başlık verir ("Python Liste Sıralama" gibi).
- **Mikrofonla yazma:** yan paneldeki kaydediciyle konuş; ses Groq Whisper ile Türkçe metne çevrilip mesaj olarak gönderilir (eski sesli V.E.T.R.I.'ye selam).
- **Belge yükleme:** PDF, TXT veya MD yükle, o belge hakkında soru sor. Belge o sohbete bağlı kalır.
- **Yeniden üret / Düzenle:** son cevabın altındaki butonlarla cevabı yeniden ürettir ya da son mesajını düzenleyip tekrar gönder.
- **İki katmanlı hafıza:**
  - *Kısa süreli:* açık sohbetin tüm mesajları her istekte modele gönderilir ("Adım Ali" → "Adım neydi?" testi).
  - *Kalıcı:* sadece önemli bilgiler (ad, okul, hedef, tercih…) saklanır. Selamlaşma, sorular, teşekkür gibi geçici şeyler kaydedilmez. Bütün modlar aynı hafızayı kullanır; yeni sohbette ve uygulama yeniden açıldığında da durur. Hafıza arayüzde gösterilmez; bir bilgiyi sildirmek için bota "bunu unut" demek yeterli.
- **Hata yönetimi:** anahtar yok/yanlış, internet yok, kota dolu gibi durumlarda program çökmez, anlaşılır mesaj gösterir.

## Kurulum

```bash
# 1) Projeyi indir
git clone https://github.com/Vetrasky/Vetri-chatbot.git
cd Vetri-chatbot

# 2) Sanal ortam oluştur ve aktif et
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 3) Paketleri kur
pip install -r requirements.txt

# 4) API anahtarını ayarla
#    .env.example dosyasını kopyalayıp adını .env yap, içine kendi anahtarını yaz
copy .env.example .env      # Windows
cp .env.example .env        # macOS / Linux
```

`.env` içeriği:
```
GROQ_API_KEY=gsk_...
MODEL=openai/gpt-oss-120b
```
Anahtarı https://console.groq.com/keys adresinden ücretsiz alabilirsiniz. Aynı anahtar ses (Whisper) ve başlık modeli için de kullanılır. Model çalışmazsa `MODEL` satırını `openai/gpt-oss-20b` yapabilirsiniz.

## Çalıştırma
```bash
python -m streamlit run app.py
```
Tarayıcıda otomatik olarak `http://localhost:8501` açılır.

## Testler
```bash
python -m unittest -v
```
- `test_hafiza.py` (12 test): önemli/gereksiz bilgi ayrımı, etiket işleme, unutma, dosyaya kaydetme/yükleme, akış sırasında etiket gizleme.
- `test_araclar.py` (11 test): PDF/TXT okuma, Türkçe kodlama, uzun belge kesme, başlık temizleme, Türkçe harflere duyarlı arama.

## Dosyalar
| Dosya | Açıklama |
|---|---|
| `app.py` | Arayüz, modlar, sohbet listesi, Groq API çağrısı |
| `hafiza.py` | Kalıcı hafıza mantığı (Streamlit'ten bağımsız, test edilebilir) |
| `araclar.py` | Belge okuma, başlık temizleme, sohbet arama |
| `test_hafiza.py`, `test_araclar.py` | Testler |
| `stil.css` | HUD teması ve maskot animasyonu |
| `.streamlit/config.toml` | Koyu tema renkleri, sade araç çubuğu |
| `requirements.txt` | Gerekli paketler |
| `.env.example` | Örnek ortam değişkenleri (gerçek anahtar içermez) |
| `.gitignore` | `.env`, `.venv/`, `__pycache__/`, hafıza ve sohbet dosyaları GitHub'a gitmez |
| `NOTLAR.md` | Proje süresince aldığım notlar |

## Nasıl çalışıyor?
1. Kullanıcı mesaj yazar → mesaj açık sohbetin listesine eklenir.
2. Program; seçili karakterin talimatını (system prompt), kalıcı hafızadaki bilgileri, (varsa) yüklenen belgeyi ve sohbetin tüm geçmişini Groq API'ye gönderir. Sesli mesaj önce Whisper ile yazıya çevrilir.
3. Cevap parça parça gelir ve ekrana yazılır; bitince sohbet geçmişine eklenir.
4. Model kendiliğinden hatırlamaz; kısa süreli hafıza, her istekte geçmişin tamamının yeniden gönderilmesinden gelir.
5. Kalıcı hafıza için modele, önemli bir bilgi görünce cevabının sonuna `[[HATIRLA: ...]]` etiketi eklemesi söylenir. Program bu etiketi ekrandan siler, bilgi önemliyse (filtreden geçerse) gizli `.vetri_hafiza.json` dosyasına yazar ve sonraki her isteğin system prompt'una ekler. `[[UNUT: ...]]` etiketi bilgiyi siler.
