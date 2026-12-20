# ROADMAP: analiz ve iyileştirme planı

2026-12-16. **Durum: onaylandı (16 Aralık), uygulanıyor.** Her madde ayrı commit.

## Proje bugün

- **Dil:** Python (`pipeline/`) + TypeScript/React (`remotion/`, yaklaşık 7.600 satır).
- **Akış:** ham video → ElevenLabs Scribe → `cut_planner.py` (Silero VAD) → `compose_cut.py` → `auto_plan.py` (Claude) →
  `render_reel.py` (Remotion) → QC. Tek komut: `make_reel.py --auto`.
- **Bağımlılıklar:** ffmpeg 8.1, Remotion 4.0.489, MediaPipe, faster-whisper, ElevenLabs (ücretli), Higgsfield (kredili).

## Bugün düzeltildi

| Sorun | Önce | Sonra (ölçüldü) |
|---|---|---|
| Her kesimde 20-30 ms kayma birikiyordu, altyazı ve paneller erken çıkıyordu | 20 kesimde yaklaşık 390 ms, son yarım saniye kayıp | seste ölçüldü: clean.mp4'te 0,3 ms, bitmiş videoda 5 ms. Görüntü kare sayısıyla sabitlendi (1/30 sn ızgara), ayrıca ölçülmedi |
| Görüntü arka arkaya 6 kez kodlanıyordu | yumuşak görüntü | tek kodlama, zoom ham çözünürlükten |
| Kesim aşaması yavaştı | yaklaşık 10 dk | 50-90 sn |
| Zorla kapanınca yarım dosya "bitmiş" sayılabilirdi | var | yok; kodlama ortasında `kill -9` ile test edildi |
| iPhone HDR videosu hata verirdi | `zscale` yok | kendi LUT'umuz. Sentetik HLG'de SDR aslıyla 45 dB |

Yeni kapı: `verify_sync.py` kayma bir kareyi geçerse videoyu reddeder. Eski zincirin dosyasını reddettiği test edildi.

## Zayıf noktalar

| Adım | Zayıflık |
|---|---|
| Transkripsiyon | Tek sağlayıcı. Kota biterse hat durur. Özel isimleri yanlış duyuyor |
| Kesim | Kurallar aynı konuşmacının videolarında ayarlandı |
| Plan | Genel paneller seçebiliyor (dönen küp). CTA'ya konuşmadaki dil hatasını aynen yazıyor |
| Görsel | CTA kutusu panel metnini örtüyor. Üst alanın yarısı boş. "Hareket var" denetimi gözle sabit duran paneli geçiriyor |
| Render | En yavaş adım: 50 sn'lik video yaklaşık 4,5 dk |
| Toplu iş | Kuyruk yok. Videolar tek tek başlatılıyor |
| Test | Otomatik test paketi yok |
| Lisans | Remotion 3 çalışana kadar ücretsiz. Uygulama olarak satılırken koşullar ayrıca teyit edilmeli |

## İlerleme (16 Aralık)

| # | Durum | Sonuç |
|---|---|---|
| 1 | bitti | `visual_review.py`: biten kareleri model inceler, en fazla 2 otomatik düzeltme, sonra "insan baksın". Gerçek ekran kaydı gereken yerde saniyesiyle öneri yazar |
| 2b | bitti | `verify_panel_motion.py`: her panel türünü 7 sn oynatır, duran paneli bulur. Altı panelde hareket anlatılan şeyin üstüne taşındı. Bitmiş videoda donma çıkarsa artık düzeltme turuna gider, video "hata" sayılmaz |
| 2 | bitti | Paneller okunur alanı dolduruyor, CTA çakışması yok, küp kaldırıldı, kontrol listesi söylenen kelimede işaretleniyor |
| 3 | bitti | `batch_queue.py`. 5 video + 2 "elektrik kesintisi": 5/5 hazır. Sonra 6 video arka arkaya: 6/6 hazır, ortalama 4,5 dk. Hiç görülmemiş gerçek çekimlerde (video7, 9, 10: 3-4 dk ham, görsel üretimi ve düzeltme turlarıyla) 9,6-12,5 dk |
| 3b | gereksiz çıktı | Kesimlerdeki gürültü tabanı çoğunlukla -55 ile -75 dB arasında. Eski adım zaten duyulur bir etki yapmıyordu |
| 4 | bitti | `tests/test_pipeline.py` (unittest, ek paket yok): `$VE_PY -m unittest discover -s tests` |
| 5 | bitti | GPU + 6 sekme: 46 sn'lik video 110 sn yerine 65 sn'de. Takas belleğinin tepe değeri neredeyse aynı (9,7 → 9,8 GB; GPU belleği ayrıca ölçülmedi), görüntü farkı seçilmiyor (SSIM en az 0,991) |
| 6 | kısmen | `hook_lab.py` yalnız ekrandaki hook yazısını seçer: 8 aday + planlayıcının metni, kodla eleme, kör puanlama. Bütün puanlar `hooks.json`'da, gerçek izlenmeyle karşılaştırılabilsin. `hook_lift.py`: söylenmiş en güçlü cümleyi öne alır, ancak iki kör karşılaştırmayı da kazanırsa. `verify_opening.py`: ilk karede göz açık mı, söz hemen başlıyor mu (yalnız uyarı). 12-18. saniyedeki merak tazeleme: bkz. 6c |
| 6c | bitti | `recording_notes.py`: dil sürçmesi ve 10-20. saniyede eksik merak cümlesi günlük rapora yazılır, video değişmez. İki okumanın ikisi de aynı cümleyi göstermeli |
| 6b | bitti | `second_opinion.py`: ElevenLabs'in emin olmadığı kelimeleri yerel Whisper ikinci kez dinler, seçenekleri ses puanlar. video7'nin ilk cümlesindeki yanlış altyazıyı düzeltti |
| 7 | sınırlı | `--transcriber local`. Tekrar çekimleri atladığı için (kelimelerin %78'i aynı) kesim hep insan onayında durur |
| 8 | ertelendi | Senkron ölçümü 5 ms; hizalama için yeni bağımlılık gerektiren bir sorun görülmedi |
| 9 | bitti | `formats/topics.json`: 6 konu, her birinin renk görünümü ve panel ağırlığı. Profilde tek sabit renk de seçilebilir |
| 10 | açık | Zamanlanmış görev kurulmadı: `ch.gladsheim.trend-scout` zaten var, ikisi çakışmasın |
| 11 | açık | Önce Remotion lisansı netleşmeli |

## İlerleme (17 Aralık, piyasa araştırması)

- Kaynaklar ve bulgular: `docs/research/2026-12-17-market-edit-practice.md`.
- Yapıldı: ilk 2-3 saniyede görünen bir şey, kesimlerde kafa sıçraması ölçümü (görünür etkisi henüz yok), ekranda görülen şeylere ses (kapalı, örnek hazır).
- Denendi, işe yaramadı: kesimi durağın içinde kaydırmak.
- Kararı bekleyen: ses açık/kapalı, açılışta yüz görünsün mü, 3D görsel yerine gerçek fotoğraf, yayınlanan videoların Insights verileri.

## Plan

| # | İş | Araç / repo | Beklenen etki | Risk |
|---|---|---|---|---|
| 1 | **Görüntüyü gören kalite kapısı.** Render sonrası kareleri model inceler: örtüşme, boşluk, anlamsız panel, dil hatası. Bir kez kendisi düzeltir, olmazsa "insan baksın" der | `revise.py`, motion-design `shot-sheet-qc` yöntemi | Bugün gözle bulduğum hataları insansız yakalar | Yanlış alarm. Önce bilinen hatalı videolarla ayarlanır. Video başına ek model çağrısı |
| 2 | **Bilinen görsel hatalar.** CTA çakışması, üst alanı dolduran yerleşim, küpün çıkarılması, CTA dil düzeltmesi, daha sıkı hareket denetimi | Remotion, emilkowalski kuralları, openshorts `hook_placement` fikri | Her yeni videoda doğrudan görünür | Eski videolar değişmez. Yeni görünüm onayına sunulur |
| 3 | **Kuyruk.** Klasöre bırak, sırayla işlesin. Yeniden başlatmada devam, bellek kontrolü, günlük kredi sınırı, günlük rapor | Python + SQLite, openshorts kuyruk yapısı | 30-50 video/gün, başında beklemeden | Bu Mac'in belleği dolu çalışıyor; uzun süreli test şart |
| 3b | **Oda sesi.** Şu an hiç uygulanmıyor: 0,5 sn sessizlik arıyor, ama duraklar 0,3 sn'ye kısaltılmış oluyor. Sessizlik ham videodan alınmalı | `add_room_tone.py --silence-source` | Kesimlerdeki hava değişimi duyulmaz | Düşük |
| 4 | **Otomatik testler.** Bugünkü hatalar kalıcı test olur (senkron, HDR, döndürme, yarım dosya) | pytest | Düzelen hata geri gelmez | Yok denecek kadar az |
| 5 | **Render hızı.** Paralellik ve önbellek ölçümü | Remotion `benchmark` | Günlük kapasite artar | Fazla paralellik belleği taşırır |
| 6 | **Hook motoru.** Video başına birden çok aday, puanlama, en iyisini seçme; hook'u ekrandaki görüntüyle eşleme | HOOK-SYSTEM.md, openshorts `hook_grounding` fikri | Daha güçlü ilk 3 saniye | Puan, gerçek izlenmeyi garanti etmez. Yayın verisi gerekir |
| 7 | **Yedek transkripsiyon** | faster-whisper (kurulu) | Kota bitince hat durmaz | Kelime zamanı Scribe'dan zayıf olabilir |
| 8 | **Kelime hizalama ölçümü** (Almanca, Türkçe) | whisperX | Yalnız ölçüm gerektirirse kullanılır | Büyük bağımlılık (torch) |
| 9 | **Konuya göre şablonlar** (eğitim, satış, hikâye, e-ticaret) | `formats/`, `profiles/` | Videolar birbirine benzemez | 1 ve 2 bitmeden çeşit, hatayı çoğaltır |
| 10 | **Haftalık piyasa takibi.** Tarihli not ve öneri yazar, koda dokunmaz | launchd + `claude -p` | Trendler plana girer | Otomatik çalışan yeni görev kurar |
| 11 | **Uygulama arayüzü** | impeccable, ui-ux-pro-max, playwright | Influencer ürünü | 1-5 bitmeden başlanmamalı. Remotion lisansı önce netleşmeli |

## Stüdyo görünümü ve yapay görsel yasağı (2026-12-17)

- [x] Yapay 3D görseller kapatıldı; planlayıcı yeni videoda kullanamıyor.
- [x] Yeni görünüm `studio`: koyu sahne, cam, ince + kalın yazı, bulanıktan netleşen girişler.
- [x] `trend` (yalnızca söylenen artış/düşüş) ve `reveal` (söylendikçe açılan maddeler).
- [ ] Gerçek ekran kaydına girip sayıyı işaretleme: Ads Manager / n8n kayıtları bekleniyor.
- [ ] Beğenilen Reels'lerin hareketli hali: ekran kaydı gelirse geçişler ona göre ölçülecek.

## Kapasite

**30 video art arda (2026-12-16):** 30/30 bitti, toplam 4 sa 3 dk, video başına 8,1 dk (5,6-16,2). Hepsi ses eşzamanı, donma ve çıkış
kontrolünden geçti. İlk sürümü kabul edilen 16/30, kalan 14'ü sistem 1-2 turda kendisi düzeltti. Bu hızla 50 video yaklaşık 6,8 saat.
Sınırları: 30 dosya aslında 5 çekimin 6'şar kopyası; transkript ve yeni görsel üretimi bu testte çalışmadı (para harcamasın diye).

**Sonraki düzeltmelerle:** aynı çekimlerden en çok geri dönen üçü (video5, 7, 10; önce 18 denemenin 14'ü geri dönmüştü) yeniden işlendi,
üçü de ilk sürümde kabul: 4,9 / 6,8 / 5,5 dk. Üç video küçük bir örnek, kesin oran değil; yeni üretilmiş görselle de denenmedi.
**Kendi ekran kaydı:** `<çekim adı>-ekran/` klasörü. İki yapay kayıtla denendi (yatay: baştan; dikey: sonradan `retry` ile), gerçek kayıtla henüz değil.

**SSD:** video başına yaklaşık 1,6 GB yerine 0,55 GB (ham dosya artık klonlanıyor). Ham çekimlerin kendisi (dakikası ~0,3 GB) buna dahil değil.
**Transkripsiyon:** ham 3,4 dk ortalamayla 50 video yaklaşık 170 dk, günlük sınır 180 dk. 50 videodan fazlası ya da uzun çekimler sınıra takılır.
**Bellek:** takas alanı test boyunca 8-13,6 GB arasında, video sırasında başka programlar da açıktı.

**Görsel kredisi:** günlük sınır 100 kredi. Görseller artık 1K boyutunda (1,25 kredi, önceden 2; 1024 px genişlik, ekranda 1080 px). Kuyruk günün
kalan kredisini bekleyen videolara böler, böylece ilk videolar hepsini harcamaz. Kredi yetmezse son 8 videoda kullanılmamış,
parası ödenmiş görseller bedava önerilir.

## Kanıtlanmamış olanlar

- Bütün testler **tek konuşmacı ve Almanca** ile yapıldı. Farklı kişi, ışık ve dil denenmedi.
- Daha önce yayınlanan çok kesimli videolarda da kayma olması muhtemel (aynı eski zincir), ama **ölçülmedi**.
- 14-15 Aralık'taki kapanmanın kök sebebi belirlenemedi. Sistem kaydında watchdog sıfırlaması (`wdog`) var; 15 Aralık 10:27'de
  ayrıca bellek baskısı kaydı var. İkisinin bağlantısı kanıtlanmadı. Kuyruk (madde 3) bu yüzden bellek kontrolü ile gelmeli.
- HDR testi sentetik dosyayla yapıldı, gerçek iPhone çekimiyle değil.
