# Proje Notları

> Bu notları kendi deneyimine göre düzenle / genişlet — hoca senin ne yaşadığını görmek istiyor.

## Başlangıç noktası
Elimde daha önce yazdığım **V.E.T.R.I.** adlı sesli bir asistan vardı (faster-whisper ile dinleme,
edge-tts ile konuşma, "Vetri" uyandırma kelimesi, Claude API ile bilgisayarı kontrol eden komutlar).
Bu projede:
- Ses kısımlarını (mikrofon, whisper, edge-tts, uyandırma kelimesi) tamamen çıkardım.
- Bilgisayar kontrol komutlarını (`APP|`, `SES|`, `DOSYA_SIL|` ...) çıkardım; bot artık sadece sohbet ediyor.
- Kendi yazdığım `http.server` + HTML arayüzünün yerine **Streamlit** kullandım.
- Model sağlayıcısını Claude API yerine **Groq** yaptım (ücretsiz anahtar, `groq` kütüphanesi, model: `openai/gpt-oss-120b`).

## Neler öğrendim?
- **Model hafızasızdır.** Eski kodumda her isteği tek mesaj olarak gönderiyordum, geçmişi metin olarak
  prompt'un içine yapıştırıyordum. Doğrusu: `messages` parametresine tüm konuşmayı
  `{"role": "user"/"assistant", "content": ...}` listesi olarak göndermek.
- **System prompt**: Groq (OpenAI uyumlu format) kullandığı için karakter talimatı listenin başına `{"role": "system", ...}` mesajı olarak ekleniyor. Karakterin üslubunu burası belirliyor.
- **Streamlit her etkileşimde dosyayı baştan çalıştırır.** Bu yüzden konuşma geçmişini normal bir
  değişkende değil `st.session_state` içinde tutmak gerekiyor.
- `st.chat_message`, `st.chat_input`, `st.spinner` ile sohbet arayüzü birkaç satırda kuruluyor.
- API anahtarı koda yazılmaz: `.env` + `python-dotenv`, ve `.env` dosyası `.gitignore`'a eklenir.

## Nerede takıldım, nasıl çözdüm?
- **Geçmiş kayboluyordu:** Mesajları normal listede tutunca her mesajda liste sıfırlanıyordu →
  `st.session_state` kullanarak çözdüm.
- **Hata olunca uygulama çöküyordu:** API çağrısını `try/except` içine aldım; anahtar hatası, bağlantı
  hatası, kota hatası için ayrı Türkçe mesajlar gösteriyorum.
- **Hatalı mesaj geçmişte kalıyordu:** Cevap alınamazsa kullanıcının son mesajını geçmişten çıkarıyorum,
  böylece tekrar gönderdiğinde geçmiş bozulmuyor.
- **Hafıza çalışmıyordu:** İlk sürümde karakter değiştirince sohbet sıfırlanıyordu, sayfa yenilenince
  (`st.session_state` tarayıcı oturumuna bağlı olduğu için) geçmiş siliniyordu. Ayrıca `gpt-oss` modeli
  cevaptan önce "düşündüğü" için düşük `max_tokens` değerinde boş cevap dönebiliyordu. Çözüm:
  `max_tokens` değerini 4096 yaptım, system prompt'a "geçmişten hatırla" kuralı ekledim.
- **Yeni sohbette adımı unutuyordu, her şeyi kaydediyordu, karakter değişince hafıza kayboluyordu:**
  Sohbet geçmişi ile hafızanın aynı şey olmadığını anladım. Hafızayı ikiye ayırdım:
  kısa süreli (bu sohbetin mesajları, "Yeni sohbet" ile silinir) ve kalıcı (sadece önemli bilgiler, gizli `.vetri_hafiza.json`).
  Önemli bilgiyi seçmeyi modele bıraktım: eski V.E.T.R.I.'deki `HATIRLA|` komutu gibi, cevabın sonuna
  `[[HATIRLA: ...]]` etiketi ekliyor; program bunu regex ile yakalayıp ekrandan siliyor ve dosyaya yazıyor.
  Kalıcı hafıza bütün karakterlerde ortak ve her isteğin system prompt'una ekleniyor.
- **"Merhaba" bile hafızaya kaydediliyordu:** Model "önemli" kelimesini geniş yorumluyordu. İki katmanlı çözüm:
  talimata "çoğu mesajda hiçbir şey kaydetme" kuralı ve olumsuz örnekler ("Merhaba" → etiket yok) ekledim;
  ayrıca programda `onemli_mi()` filtresi yazdım: not "Kullanıcı ..." ile ilgili olmalı, selamlaşma/teşekkür/soru
  gibi kelimeler içermemeli, bir cevapta en fazla 3 not kaydedilebilir. Modele tamamen güvenmemeyi öğrendim.
- **Hafıza dışarıdan görünmesin:** Yan paneldeki hafıza listesini kaldırdım, dosyayı gizli (`.` ile başlayan) yaptım.
  Hafıza sadece sohbet yoluyla değişiyor ("bunu unut" deyince model `[[UNUT: ...]]` yazıyor).
- **Yan paneli kapatınca bir daha açılmıyordu:** Streamlit'in menüsünü gizlemek için CSS'te `stToolbar`'ı
  tamamen gizlemiştim; paneli geri açan buton da onun içindeymiş. Sadece menü ve deploy butonunu gizleyip
  açma butonunu görünür yaptım, `config.toml`'a `toolbarMode = "minimal"` ekledim.
- **Arayüz:** Eski sesli asistanımın HUD tasarımını (koyu arka plan, dönen halkalar, parlayan çekirdek,
  durum yazısı) Streamlit'e CSS ile taşıdım. Kullanıcı ve bot balonlarını ayırmak için her mesajın içine
  gizli bir `<span class="m-user">` işareti koyup CSS'te `:has()` seçicisiyle yakaladım.
- **`.venv` içindeki `.gitignore`:** Yeni Python sürümleri `python -m venv .venv` komutunda klasörün içine
  otomatik olarak `*` yazan bir `.gitignore` koyuyor; dokunmaya gerek yok. Ana `.gitignore` dosyasına da `.venv/` ekli.
- **Karakterler ve emoji:** Karakterlere özgün isimler verdim: ORION (sabırlı), NOVA (esprili), TITAN (disiplinli).
  Arayüzde sadece isimleri görünüyor; üslup system prompt'tan geliyor. Hepsi V.E.T.R.I.'nin "modu"; aynı sohbeti ve hafızayı paylaşıyorlar. Arayüzdeki ve hata
  mesajlarındaki emojileri kaldırdım, avatarları CSS ile gizleyip mesajın üstüne küçük bir isim etiketi koydum.
- **Kelime kelime cevap (streaming):** `stream=True` ile cevap parça parça geliyor, her parçada `st.empty()` alanını
  güncelliyorum. Sorun: `[[HATIRLA: ...]]` etiketi cevabın sonunda yarım yarım gelirken ekranda görünüyordu.
  `gorunen_metin()` fonksiyonu, etiketin başladığı yerden sonrasını ekranda göstermiyor.
- **Sohbet listesi:** ChatGPT'deki gibi yan panelde eski sohbetler duruyor. İlk mesaj yazılınca sohbet listeye
  ekleniyor, başlığı ilk mesajdan geliyor; son kullanılan en üste çıkıyor. Liste gizli `.vetri_sohbetler.json`
  dosyasında. Belirli butonları CSS ile seçebilmek için `st.container(key=...)` kullandım (Streamlit'e `st-key-...` sınıfı ekliyor).
- **Hafıza testi:** Hafıza kodunu Streamlit'ten bağımsız `hafiza.py` modülüne taşıdım ki test edilebilsin.
  `test_hafiza.py` içinde 12 test var (`python -m unittest -v`). Testler ilk çalıştırmada gerçek bir hata buldu:
  sadece "Kullanıcı" yazan boş bir not filtreden geçiyordu; filtreyi "Kullanıcı kelimesi dışında içerik olmalı" diye düzelttim.
- **Maskot:** Sohbet ekranında gezinen küçük bir V.E.T.R.I. dronu çizdim. Sadece HTML + CSS animasyonu
  (`@keyframes`): ekranda dolaşıyor, göz kırpıyor, anteni yanıp sönüyor. Model düşünürken köşede durup turuncuya
  dönüyor ve gözüyle tarama yapıyor. Streamlit `<script>` çalıştırmadığı için JavaScript yerine CSS kullandım.
  Tıklamaları engellememesi için `pointer-events:none`. İlk sürümde ekranın ortasında dolaşıp mesajların üstüne
  geliyordu; gezinme alanını sağ kenardaki boş şeritle sınırladım, yer yoksa (1150px'ten dar ekran) gizleniyor.
- **Mikrofonla yazma:** `st.audio_input` ile ses kaydı alıp Groq'un `whisper-large-v3-turbo` modeline gönderiyorum.
  Sorun: Streamlit her yeniden çalışmada kaydı tekrar veriyordu, aynı ses iki kez gönderilebiliyordu. Kaydedicinin
  anahtarına bir sayaç ekledim (`ses_0`, `ses_1`...); ses işlenince sayaç artıyor ve kaydedici sıfırlanıyor.
- **Belge yükleme:** PDF'ten metin çıkarmak için `pypdf` kullandım. Eski Windows'ta kaydedilmiş Türkçe TXT dosyaları
  UTF-8 değil `cp1254` olabiliyor; ikisini de deniyorum. Ücretsiz kotayı aşmamak için belgenin ilk 8000 karakterini
  gönderiyorum. Taranmış (resim) PDF'lerde metin çıkmıyor; o durumda anlaşılır bir uyarı veriyorum.
- **Yeniden üret / Düzenle:** Yeniden üretince son cevabı silip aynı geçmişle tekrar istek atıyorum. Düzenlemede son
  soru-cevap çiftini silip düzenlenmiş mesajı yeni mesaj gibi gönderiyorum. Bu sırada bir hata olursa mesaj cevapsız
  kalıyordu; bunun için "Tekrar dene" butonu ekledim.
- **Akıllı başlık:** İlk cevaptan sonra küçük ve hızlı bir modelden (`gpt-oss-20b`) 2-5 kelimelik başlık istiyorum.
  Model bazen tırnak, nokta ya da "Başlık:" ekliyordu; `baslik_temizle()` bunları siliyor. Başarısız olursa ilk mesajdan
  üretilen başlık kalıyor; uygulama durmuyor.
- **Arama:** Python'un `lower()` fonksiyonu Türkçe "I" harfini "i" yapıyor (doğrusu "ı"). Bu yüzden "SIRALAMA" araması
  "sıralama"yı bulamıyordu. `tr_kucuk()` fonksiyonuyla I→ı, İ→i dönüşümünü elle yaptım.
- **Test:** Yeni yardımcı fonksiyonlar için `test_araclar.py` yazdım (toplam 23 test). Arayüz akışını (mesaj, yeniden
  üret, düzenle, ses, belge, arama, hata durumları) sahte bir Streamlit/Groq ile simüle ederek de denedim.
- **Model seçimi:** Groq'ta Llama 3.3 gibi bazı modeller ücretsiz anahtarla kullanılamıyor/kaldırılmış; model adını koda gömmek yerine `.env` içindeki `MODEL` satırından okuyorum, böylece model değişirse sadece bir satırı düzenlemek yetiyor.

## Test
- [ ] "Merhaba, adım Ali." → "Adım neydi?" → bot "Ali" diye cevap veriyor
- [ ] "Yeni sohbet"e basınca bot hâlâ adımı biliyor
- [ ] Mod değiştirince (ORION → NOVA → TITAN) bot hâlâ adımı biliyor
- [ ] "Merhaba", "teşekkürler", soru sormak gibi şeyler hafızaya eklenmiyor
- [ ] Yan paneli kapatıp tekrar açabiliyorum
- [ ] Cevap kelime kelime geliyor, `[[HATIRLA` etiketi ekranda hiç görünmüyor
- [ ] Eski bir sohbete tıklayınca geri açılıyor, ✕ ile silinebiliyor
- [ ] Maskot sağ kenarda geziyor, mesajların üstüne gelmiyor, düşünürken turuncuya dönüyor
- [ ] Mikrofonla konuşunca metin olarak gönderiliyor
- [ ] PDF yükleyip "bu belgeyi özetle" deyince belgeye göre cevap veriyor
- [ ] "Yeniden üret" farklı bir cevap veriyor, "Düzenle" ile mesajı değiştirebiliyorum
- [ ] İlk cevaptan sonra sohbetin başlığı kısa ve anlamlı bir başlığa dönüşüyor
- [ ] Arama kutusu sohbetleri süzüyor
- [x] `python -m unittest -v` → 23 test geçiyor
- [ ] Uygulamayı kapatıp açınca kalıcı hafıza duruyor
- [ ] `.env` silinince uygulama çökmüyor, anahtar uyarısı gösteriyor
- [ ] İnternet kapalıyken bağlantı hatası mesajı geliyor
