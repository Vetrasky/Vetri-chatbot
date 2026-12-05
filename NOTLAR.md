# Proje Notları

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
  `test_hafiza.py` içinde 87 test var (`python -m unittest -v`). Testler ilk çalıştırmada gerçek bir hata buldu:
  sadece "Kullanıcı" yazan boş bir not filtreden geçiyordu; filtreyi "Kullanıcı kelimesi dışında içerik olmalı" diye düzelttim.
- **Maskot:** Sohbet ekranında gezinen küçük bir V.E.T.R.I. dronu çizdim. Sadece HTML + CSS animasyonu
  (`@keyframes`): ekranda dolaşıyor, göz kırpıyor, anteni yanıp sönüyor. Model düşünürken köşede durup turuncuya
  dönüyor ve gözüyle tarama yapıyor. Streamlit `<script>` çalıştırmadığı için JavaScript yerine CSS kullandım.
  Tıklamaları engellememesi için `pointer-events:none`. İlk sürümde ekranın ortasında dolaşıp mesajların üstüne
  geliyordu; gezinme alanını sağ kenardaki boş şeritle sınırladım, yer yoksa (1150px'ten dar ekran) gizleniyor.
- **Mikrofonla yazma (ilk sürüm):** `st.audio_input` ile ses kaydı alıp Groq'un `whisper-large-v3-turbo` modeline gönderiyorum.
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
- **Test:** Yeni yardımcı fonksiyonlar için `test_araclar.py` yazdım (şu an toplam 87 test: hafıza, araçlar, görsel, maskot sunucusu, doğal ses). Arayüz akışını (mesaj, yeniden
  üret, düzenle, ses, belge, arama, hata durumları) sahte bir Streamlit/Groq ile simüle ederek de denedim.
- **Fotoğraf yükleme:** Groq'un görsel modeline resimler `content` içinde `image_url` (base64 data URL) olarak gidiyor;
  istek başına en fazla 3 resim. Büyük resimleri Pillow ile 1280 px'e küçültüp JPEG yapıyorum (hız ve kota için).
  Resimleri diske yazmıyorum (ekranda şifre olabilir), sadece `session_state`'te duruyor; bu yüzden uygulama yeniden
  açılınca eski sohbette resim yerine "GÖRSEL" etiketi kalıyor. Resim sadece son birkaç mesajda modele tekrar gönderiliyor.
  Görsel modeller bazen `<think>...</think>` bloğu yazıyor; akış sırasında bunu `gorunur_metin()` ile gizliyorum.
- **Ekran yansıt + maskot:** İlk denemede Python tarafında `PIL.ImageGrab` ile ekran görüntüsü aldım, ama istediğim şey
  Gemini'deki gibi "ekranı yansıt, başka sekmeye geç, maskot yanımda dursun" idi. Bunun için tarayıcı tarafı gerekti:
  `getDisplayMedia` ile ekran paylaşımı, maskot için **Document Picture-in-Picture** (diğer sekmelerin üstünde duran
  küçük pencere). Streamlit'te JavaScript için "bileşen" yazdım: `ekran_bilesen/index.html`, derleme gerektirmeyen tek dosya.
  Karşılaştığım sorunlar ve çözümler:
  (1) PiP penceresi iframe içinden açılamıyor; bu yüzden bileşen arayüzü iframe'e değil **üst sayfaya** yerleştiriyor
  (aynı origin olduğu için `window.parent` kullanılabiliyor). Böylece ekran yansıtma durumu `window.__vetri` içinde yaşıyor ve
  Streamlit bileşeni yeniden çizse bile kesilmiyor.
  (2) PiP açmak da ekran seçmek de kullanıcı tıklaması istiyor; bu yüzden iki adım: önce ekranı seç, sonra turuncu maskot düğmesi.
  (3) Ekran seçince tarayıcı paylaşılan sekmeye otomatik geçiyor; `CaptureController.setFocusBehavior("no-focus-change")` ile engelledim.
  (4) Arka plandaki sekmede `<video>` karesi güncellenmeyebilir; kareyi `ImageCapture.grabFrame()` ile alıyorum.
  (5) **Başka sekmedeyken cevap gelmiyordu:** Tarayıcı arka plandaki Streamlit sayfasını güncellemiyor, cevap ancak sekmeye
  dönünce görünüyordu (bir de sayfa donmuş gibi kaldı). Çözüm: maskotun sorusu Streamlit'ten geçmiyor; `ekran_sunucu.py`
  içinde 127.0.0.1'de rastgele portta çalışan küçük bir HTTP sunucusuna gidiyor, cevap doğrudan maskota dönüyor. Sunucu
  rastgele üretilen gizli anahtar istiyor ve sadece localhost kaynaklı isteklere izin veriyor (başka bir web sitesi API
  kotamı harcayamasın diye). Konuşma ayrıca bir listeye yazılıyor; sohbet sekmesine dönünce uygulama bunları sohbete ekliyor.
  Opera GX gibi tarayıcıların "sekme uyutma" özelliği arka plandaki sekmeyi dondurabiliyor; Chrome'da sorun yok.
  Kareyi sadece soru sorduğum anda alıyorum, sürekli kayıt yok.
- **Arayüzü sadeleştirme:** Yan panelde ses kaydedici, dosya yükleyici ve ekran düğmesi kalabalık yapıyordu (ekran düğmesinin
  yarısı kesik görünüyordu). Hepsini sohbet kutusunun içindeki "+" ve mikrofon düğmelerine taşıdım. Ses için `st.audio_input`
  yerine tarayıcıda `MediaRecorder` kullanıyorum; dosyalar ve ses base64 olarak bileşen değeriyle Python'a geliyor.
- **Ek kartları, sürükle-bırak, uzun yapıştırma:** Streamlit'in kendi yükleyicisi sohbet kutusunun içine konamıyor, bu yüzden
  ek kartlarını (belge, fotoğraf, yapıştırılan metin) de üst sayfadaki arayüze çizdim; kartların içeriği Python'dan bileşene
  argüman olarak geliyor, ✕ ile kaldırma Python'a değer olarak dönüyor. Sürükle-bırak için `dragenter/drop`, yapıştırma için
  `paste` olaylarını dinliyorum; 1500 karakterden uzun metin kutuya yapışmak yerine ek kartı oluyor (Claude'daki gibi).
- **Opera GX'te maskot:** Opera'da `documentPictureInPicture` yok; "desteklenmiyor" hatası verdi. Yedek olarak `window.open`
  ile ayrı küçük pencere açıyorum (aynı içerik, aynı soru-cevap). Pencere-üstü olmadığı için tarayıcıyla yan yana koymak gerekiyor.
- **Karakter değişince yan panel titremesi:** Streamlit yeniden çalışırken eski öğeleri soluklaştırıp sonra yeniliyor; gizli
  bileşenin yer kaplaması da kaymaya yol açıyordu. Bileşeni `st.container(key=...)` içine alıp sabit bir CSS ile gizledim ve
  yan paneldeki "stale" soluklaştırmayı kapattım.
  Asıl neden ise karakter seçince `session_state` yazıp `st.rerun()` çağırmamdı (sayfa iki kez çizilip eski/yeni liste üst üste
  görünüyordu). Radyo artık doğrudan `key="karakter"` ile `session_state`'e bağlı, ek `rerun` yok.
- **Sohbetteki ekran görüntüsü siyah çıkıyordu:** Görseli `st.image` yerine sohbet balonunun içine gömülü `<img>` (base64) olarak
  koydum; büyütme için Streamlit'in tam ekranı yerine kendi büyütme penceremi yazdım (tıkla → büyür, Esc/tıkla → kapanır).
- **Yapıştırılan uzun metin:** Yazı kutusundaki kartta ve sohbet balonunda metnin ilk satırları önizleme olarak görünüyor.
- **Maskot duyguları:** mutlu (cevap gelince), üzgün (hata olunca), şaşırdı (kullanıcı hareket edince), uykulu (8 sn etkileşim yoksa).
  Hem sohbet yanında gezen maskot hem ekran yansıtma penceresindeki maskot aynı davranışı gösteriyor. Boştayken 2,5 sn sonra kendi
  kendine konuşuyor ya da oyuncakla (top, kelebek, uçak, yıldız) oynuyor; uyurken ara sıra uyanıp biraz oynayıp tekrar uyuyor.
- **Büyütme/sürükle-bırak katmanı yan panelin altında kalıyordu:** katmanlar z-index'i yan panelden düşük olan bir kapsayıcının
  içindeydi; kapsayıcının z-index'i yükseltildi. Sohbetteki resim ve yapıştırılan metin kartı artık mesaj balonunun içinde (aynı blokta).
- **Model seçimi:** Groq'ta Llama 3.3 gibi bazı modeller ücretsiz anahtarla kullanılamıyor/kaldırılmış; model adını koda gömmek yerine `.env` içindeki `MODEL` satırından okuyorum, böylece model değişirse sadece bir satırı düzenlemek yetiyor.

## Test
- [x] "Merhaba, adım Ali." → "Adım neydi?" → bot "Ali" diye cevap veriyor
- [x] "Yeni sohbet"e basınca bot hâlâ adımı biliyor
- [x] Mod değiştirince (ORION → NOVA → TITAN) bot hâlâ adımı biliyor
- [x] "Merhaba", "teşekkürler", soru sormak gibi şeyler hafızaya eklenmiyor
- [x] Yan paneli kapatıp tekrar açabiliyorum
- [x] Cevap kelime kelime geliyor, `[[HATIRLA` etiketi ekranda hiç görünmüyor
- [x] Eski bir sohbete tıklayınca geri açılıyor, ✕ ile silinebiliyor
- [x] Maskot sağ kenarda geziyor, mesajların üstüne gelmiyor, düşünürken turuncuya dönüyor
- [x] Mikrofon düğmesine basınca animasyonlu panel açılıyor; GÖNDER'den sonra konuşma metin olarak gidiyor
- [x] + menüsünden PDF ekleyip "bu belgeyi özetle" deyince belgeye göre cevap veriyor
- [x] "Yeniden üret" farklı bir cevap veriyor, "Düzenle" ile mesajı değiştirebiliyorum
- [x] İlk cevaptan sonra sohbetin başlığı kısa ve anlamlı bir başlığa dönüşüyor
- [x] Arama kutusu sohbetleri süzüyor
- [x] Fotoğraf yükleyip "bunda ne var?" deyince model resme göre cevap veriyor
- [x] + menüsü → Ekran yansıt → sekme seç → turuncu maskot düğmesi → başka sekmeye geç; maskot üstte duruyor, üstüne gelince animasyon yapıyor
- [x] Maskota tıklayıp soru yazınca cevap hemen maskot penceresinde çıkıyor; sohbet sekmesine dönünce konuşma sohbette de var
- [x] `python -m unittest -v` → 81 test geçiyor
- [x] Uygulamayı kapatıp açınca kalıcı hafıza duruyor
- [x] `.env` silinince uygulama çökmüyor, anahtar uyarısı gösteriyor
- [x] İnternet kapalıyken bağlantı hatası mesajı geliyor

## Son eklemeler
- **Resim kutusu:** Sabit piksel yüksekliği kaldırıldı; resim `aspect-ratio` + `max-height:240px` ile balonun içine sığıyor, balon `overflow:hidden`.
- **Canlı sohbet arama:** Bileşen arama kutusundaki her tuşu (180 ms gecikmeyle) Python'a `{tur:"ara"}` olarak gönderir; Enter gerekmez.
- **Maskot (sohbet yanı):** Sayfaya eklenen kalıcı bir düğüm. Eylemler: uçup takla atma, ekrandaki düğme/radyo/arama/ışık/balonlara
  gidip bakma-dokunma, sohbet kutusuna yaslanma, yan paneli çekmeye çalışıp düşme, oyuncakla oynama, kendi kendine konuşma.
  Yazıların üstüne gelmemek için her nokta `elementsFromPoint` ile yoklanır. 8 sn etkileşim yoksa uyur, ara sıra uyanıp oynar.
- **Sesler:** WebAudio ile küçük robotik bip'ler (konuşma, mutlu, üzgün, şaşırma, uçuş, takla, düşme, dokunma); hem sohbet yanındaki hem
  ekran yansıtma penceresindeki maskotta. Tarayıcı kullanıcı etkileşimi görene kadar sessiz kalabilir.
- Maskot gardırobu: maskota tıklayınca açılır (şapka, gözlük, boyun, sırt, renk); seçim tarayıcıda saklanır. Aksesuarlar emoji değil, maskota göre çizilmiş vektörler. Ekran yansıtma penceresinde gardırop yok, yalnızca soru-cevap; tüm ekran paylaşılırken maskot kendini ekranda görüp yansımasıyla sohbet eder.
- Robot sesi: sohbet kutusunun solundaki hoparlör düğmesi (ve maskot penceresinde "sesi kapat") sesleri kapatır; seçim saklanır.
- Ayarlar paneli (dişli düğmesi): vurgu rengi, sesli mod hızı, mikrofon hassasiyeti, robot sesi, maskot, sade animasyon; tarayıcıda saklanır.
- Sohbetteki görseller piksel boyutuyla kutuya sığdırılır.
- Sesli mod: sohbet kutusunun solundaki mor dalga düğmesi tam ekran sesli sohbeti açar (dinle → Whisper → cevap → sesli oku). Konuşurken araya girilebilir, Esc kapatır. Cevaplar kısa ve konuşma dilinde istenir; ses tarayıcının Türkçe sesiyle okunur.
- **Paneller üst üste biniyordu:** Ayarlar, gardırop ve sesli mod birbirinden habersiz açılıyordu. Hepsi tek bir `digerPanelleriKapat()` fonksiyonundan geçiyor: biri açılınca diğerleri kapanıyor.
- **Ayarlardaki anahtar eski kalıyordu:** Robot sesini sohbet kutusundaki düğmeden kapatınca ayarlar panelindeki anahtar değişmiyordu. Ses durumu tek bir fonksiyonda (`sesAyar`) değişiyor ve açık paneli de güncelliyor; iki yer hep aynı durumu gösteriyor.
- **Mesaj düğmeleri:** Streamlit mesajları her çalışmada yeniden çizdiği için düğmeleri bir `MutationObserver` ile her bot mesajına yeniden ekliyorum (250 ms gecikmeli). Beğeni, mesaj metninin özetiyle `localStorage`'a yazılıyor; sunucuya gitmiyor.
- **Sohbeti indirme:** Sayfadaki mesajlardan Markdown üretip `Blob` ile indiriyorum. PDF için kütüphane eklemedim: temiz bir yazdırma sayfası açıp `print()` çağırıyorum, 'PDF olarak kaydet' seçiliyor.
- **Doğal ses:** Tarayıcının kendi Türkçe sesi robotik kalıyordu. `edge-tts` paketiyle Microsoft'un Türkçe sinir ağı seslerini (Ahmet, Emel) kullandım: `tts.py` metni MP3'e çeviriyor, yerel sunucuya (`/ses`, aynı gizli anahtar ve localhost kuralı) bağladım, tarayıcı `Audio` ile çalıyor. ORION/TITAN erkek sesi, NOVA kadın sesi; hız ve perde karaktere göre ayarlı. Paket ya da internet yoksa tarayıcı sesine düşüyor (60 sn sonra tekrar deniyor). Bu ses akışını `AnalyserNode`'a bağladım: sesli moddaki küre artık kelime tahminine değil sesin gerçek seviyesine ve frekansına tepki veriyor. Ayarlar panelinden 'Tarayıcı sesi' seçilirse metin internete gitmiyor. Testlerde `edge-tts` sahte modülle taklit ediliyor.
- **İnternette arama:** Groq'un yerleşik `browser_search` aracı yalnızca gpt-oss modellerinde çalışıyor, akış ve kaynak biçimi belgelenmemiş (belgede hep `stream:false`), bu yüzden riskliydi. Bunun yerine Tavily'yi `arama.py` içinde standart `urllib` ile kullandım (yeni paket yok, model değişmiyor). Sonuçlar sistem istemine eklenir, kaynaklar mesajla saklanır ve cevabın altında bağlantı olarak çizilir; yalnızca http(s) adresleri kabul edilir. Anahtar/arama hatasında uyarı verilip aramasız cevaplanır. Sesli okuma ve kopyalama kaynak listesini dışarıda bırakır.
- **Mesaj düğmeleri:** Kopyala/sesli oku/beğen düğmeleri ikiye katlanıyordu (eski daireli set + yenisi). Yenisini kaldırdım; daireli set kaldı ve "sesli oku" artık doğal sesi kullanıyor.
- **Öneri çipleri ve kısayollar:** Boş sohbette her karakterin 3 önerisi `st.button` ile gösteriliyor, tıklayınca `bekleyen` üzerinden normal mesaj gibi gidiyor. Kısayollar bileşende; yazı alanındayken `/` normal karakter olarak yazılıyor, sesli mod açıkken kısayollar kapalı.
- **Notlar/hatırlatıcılar:** `gorevler.py` (saf mantık, test edilebilir) + yan panelde `st.fragment(run_every=30)`; zamanı gelen `st.toast` ile haber verilir. Tarayıcı kapalıyken bildirim çıkmaz, bunu bilerek basit tuttum.
- **Mobil:** `konumla()` 760 px altında düğmeleri yazı kutusunun üstüne tek sıraya dizer; CSS kenar boşluklarını küçültür, Python maskotunu gizler.
- **Dayanıklılık:** `cevap_akisi` yalnızca ekrana yarım cevap basılmadıysa ve hata geçiciyse (bağlantı, 429, 5xx) bir kez daha dener. Sohbet/hafıza/görev dosyaları `atomik_yaz` ile yazılır. Kimlik/model hatalarında tekrar denenmez.
- **CI:** GitHub Actions ile her push'ta testler çalışır.
- **Belge parçalama:** Belge artık 400.000 karaktere kadar saklanıyor; `ilgili_kisim` her soruda belgeyi ~1200 karakterlik parçalara bölüp soruyla ortak kelime (ilk 5 harf kökü) sayısına göre seçiyor. Gömme/vektör kullanmadım, basit ve ücretsiz kalsın diye.
- **Hatırlatıcı:** Sohbetteki "N dakika/saat sonra" ve "saat HH:MM" kalıpları `gorevler.hatirlatma_coz` ile çözülüyor; bildirim sesi `components.html` içindeki WebAudio ile çalıyor ve not siliniyor.
- **Dil:** Cevap dili, Whisper dili, öneri çipleri ve doğal ses (en-US/en-GB sesleri) seçime bağlı. Arayüz yazılarını çevirmedim.
- **Ses ön-yükleme:** Bir cümle okunurken sonrakinin sesi önceden isteniyor. Karakter başına ses zaten ayrı (ORION/TITAN Ahmet, NOVA Emel); kullanıcının kendi ses seçmesi eklenmedi.
- **Yapılmayanlar:** Sohbetleri klasörleme eklenmedi (sabitleme ve arama yeterli görüldü).
- **Dil çevirisi:** Tek tek her yazıyı değiştirmek yerine bileşen, sayfadaki metinleri (ve title/placeholder/aria-label) `ceviri.py` sözlüğüyle tam eşleşmeye göre değiştiriyor; MutationObserver sonradan çizilenleri de çeviriyor, Türkçeye dönünce orijinaller geri konuyor. Maskot penceresi (PiP) ayrı belge olduğu için ona da gözlemci takılıyor. Yeni bir yazı eklenirse `ceviri.SOZLUK`'a eklenmeli; `test_ceviri.py` app.py'deki etiketleri denetliyor.
- **Düğmeler dar kutuda:** Yazı kutusu 420 px'ten dar ya da düğmeler yan panele taşıyorsa düğmeler kutunun üstüne tek sıra geçiyor. Sabit paneli sütunsuz (harf harf kırılma düzeldi).
- **Sesli mod ve İngilizce:** Dil English iken sesli mod paneli çevrilir, doğal ses en-US/en-GB sesleriyle konuşur, mikrofon tanıma İngilizce olur; tarayıcı yedek sesi de İngilizce ses arar (S.en bayrağı).
- **Mesaj düğmeleri (son hali):** kopyala/sesli oku/beğen/beğenme yalnızca yapay zekanın cevaplarında ve cevabın altında (üstte kırpılıyordu); Yeniden üret/Düzenle/Sabitle aynı daireli simge görünümünde, açıklamaları üzerine gelince görünür. Sesli modun açılış cümlesi de dile göre.
- **Enter kısayolları:** Mesaj düzenlerken Enter = Gönder, not yazarken Enter = Ekle, ses kaydı açıkken Enter = Gönder; Shift+Enter satır atlar. Streamlit değeri blur ile aldığı için tıklama 300 ms gecikmeli.
- **Düzenleme sonrası ikonlar:** Streamlit aynı mesaj kutusunu başka mesaj için yeniden kullanabildiğinden ikon çubuğu 0,8 sn'de bir kontrol ediliyor (kullanıcı mesajına dönüşürse çubuk kalkar, bot olursa eklenir). Düzenleme alanı yumuşak açılır.
- **Kaydırma çubukları:** İnce, vurgu renkli ve parlayan; oklar kaldırıldı (hem yan panel hem sohbet).
- **Kaydırma çubuğu:** Standart `scrollbar-color` Chrome 121+ sürümünde `::-webkit-scrollbar` stilini iptal ediyordu (kullanırken/çubuk sade görünmesinin nedeni); artık yalnızca Firefox için `@supports` içinde. Neon hap biçimli çubuk; üzerine gelince ve sürüklerken daha parlak.
- **Kaydırma çubuğu (2):** Streamlit kendi scrollbar-width/color değerlerini koyduğu için Chrome özel çubuğu hiç çizmiyordu; stil.css bunları !important ile sıfırlıyor (Streamlit benzeri kuralla simüle edilip doğrulandı).
- **Kaydırma çubuğu (3):** Dışarı taşan parlama (box-shadow) ve koyu şerit kaldırıldı; çubuk temiz, tema renkli, üzerine gelince açılıyor.
