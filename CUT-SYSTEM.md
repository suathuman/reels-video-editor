
# CUT-SYSTEM.md — Profesyonel Konuşma Kesim Sistemi (talking-head reels)

Bu dosya, ham konuşma videosunun yayına hazır kesime dönüşme kurallarını
tanımlar. Amaç: duraksamalar, dolgu sesleri ("ııı", "eee") ve kötü take'ler
temizlenir; ANCAK kesimler asla hissedilmez — sert kesme, kelime ortası kesme
ve robotik ritim YASAKTIR. Tüm sayısal değerler bağlayıcıdır.

═══════════════════════════════════════════
0. TEMEL FELSEFE — "GÖRÜNMEZ EL"
═══════════════════════════════════════════
İyi kesim fark edilmeyen kesimdir. İzleyici "video hızlı ve akıcı" demeli,
"video kesilmiş" DEMEMELİ. Bu yüzden:
- Konuşmanın DOĞAL RİTMİ korunur: insanlar nefes alır, mikro duraklar yapar.
  Her boşluğu silmek konuşmayı makineli tüfeğe çevirir → yorucu, samimiyetsiz.
- Kesim her zaman SES sınırında planlanır, görüntü sesi takip eder.
- Şüphede kal → KESME. Fazla kesilmiş video, az kesilmiş videodan kötüdür.

═══════════════════════════════════════════
1. GİRDİ — WHISPER VERİSİ
═══════════════════════════════════════════
- faster-whisper, word_timestamps=True, dil: tr (veya de/en).
- Her kelime: {word, start, end, probability}.
- probability < 0.45 olan kelimeler "şüpheli" işaretlenir → bu bölgelerde
  kesim kararı verilmeden önce timeline_view/waveform kontrolü yapılır
  (Whisper dolgu seslerini bazen yanlış kelimeye çevirir).
- Boşluk haritası çıkarılır: her ardışık kelime çifti arasındaki süre.

═══════════════════════════════════════════
2. NE KESİLİR — TESPİT KURALLARI
═══════════════════════════════════════════

### 2.1 Sessizlik / duraksama
- 0.00-0.35 sn boşluk → DOKUNMA (doğal konuşma ritmi).
- 0.35-0.70 sn boşluk → %50 kısalt (tamamen silme; nefes payı bırak).
- 0.70-1.50 sn boşluk → 0.25 sn'ye indir.
- > 1.50 sn boşluk → 0.30 sn'ye indir (tamamen sıfırlama — sıfır boşluk
  iki cümleyi yapıştırır ve sert kesme hissi yaratır).
- İSTİSNA — dramatik durak: vurgulu bir cümleden hemen önce veya sonra
  gelen bilinçli sessizlik (öncesinde "bakın", "şunu söyleyeyim" gibi
  kurulum varsa) KORUNUR, maksimum 0.9 sn'ye kadar.
- İSTİSNA — cümle sonu nefesi: cümlenin son kelimesinden sonraki ilk
  0.20 sn her zaman korunur (kelimenin kuyruğu + doğal düşüş tonu).

### 2.2 Dolgu sesleri (filler)
Türkçe tespit listesi: "ııı", "eee", "ıı", "ee", "aa", "mm", "hmm", "şey"
(tek başına, cümle içi anlamlı kullanım hariç), "yani" (cümle BAŞINDA ve
ardından 0.3sn+ durak varsa), "hani" (aynı kural), "işte" (aynı kural),
"nasıl desem", "ne bileyim".
Almanca: "ähm", "äh", "ehm", "halt" (dolgu konumunda), "quasi", "sozusagen",
"ja also" (cümle başı). İngilizce: "um", "uh", "like" (dolgu konumunda),
"you know", "sort of".
Kurallar:
- Dolgu kelimesi + çevresindeki boşluklar TEK segment olarak kesilir
  (kelimeyi kesip boşlukları bırakmak "hayalet durak" yaratır).
- Kesim sınırı: dolgudan önceki kelimenin end'inden +60ms sonra başlar,
  dolgudan sonraki kelimenin start'ından -60ms önce biter (komşu
  kelimelerin kuyruğu/girişi asla tıraşlanmaz).
- "yani/hani/işte" SADECE dolgu konumundayken kesilir. Anlam taşıyorsa
  ("yani şunu demek istiyorum" cümlesinin parçasıysa) DOKUNULMAZ.
  Karar: kelimeden sonra 0.3sn+ durak VE cümlenin öğesi değilse → dolgu.
- Art arda 3+ dolgu kesimi 10 saniyelik pencereye denk geliyorsa →
  o pencerede yalnızca en bariz 2'si kesilir (aşırı temizlik ritmi bozar).

### 2.3 Tekrarlar & yanlış başlangıçlar (retake/restart)
Tespit:
- YANLIŞ BAŞLANGIÇ: cümle 2-6 kelimede kesilip aynı/benzer kelimelerle
  yeniden başlıyorsa ("Bu sistem... bu sistem sayesinde") → ilk parça kesilir.
- TAM RETAKE: aynı cümle/fikir 2+ kez art arda söylenmişse (kelime dizisi
  benzerliği >%60), EN İYİ take tutulur, diğerleri komple kesilir.
En iyi take seçim kriterleri (sırayla):
  1. Akıcılık: içinde dolgu/duraksama en az olan
  2. Tamlık: cümleyi eksiksiz bitiren
  3. Enerji: genelde SON take en iyisidir (konuşmacı ısınmıştır) —
     eşitlikte son take'i seç
  4. Süre: eşitlikte kısa olanı seç
- Kesilen retake'in yerinde kalan boşluk 2.1 kurallarıyla kapatılır.
- ŞÜPHE KURALI: iki cümle benzer ama FARKLI bilgi içeriyorsa (biri örnek
  veriyor, diğeri tanım yapıyor) bu retake DEĞİLDİR — ikisi de kalır.

### 2.4 Kekeleme & kelime içi takılma
- "sis-sistem" tarzı hece tekrarı: takılan parça + arası kesilir, temiz
  telaffuz kalır. Kesim yine ±60ms komşu koruması ile.
- Whisper hece tekrarını tek kelime olarak yazabilir → probability düşükse
  waveform'a bak, iki enerji tepesi varsa ilki kesilir.

### 2.5 KESİLMEYECEKLER (dokunulmazlar listesi)
- Gülme, iç çekme, "vay", "of" gibi DUYGU sesleri → kişilik bunlar, kalır.
- Vurgu tekrarları: "çok, çok önemli" → bilinçli retorik, kalır.
- Cümle içi düşünme durağı ardından güçlü devam ("bu da demek oluyor ki...
  [0.6sn] ...işiniz bitti") → durak dramatik değer taşıyorsa 2.1 istisnası.
- Nefes sesleri: cümle BAŞINDAKİ kısa nefes, vurgulu cümleye girişse kalır
  (izleyici bilinçaltında "önemli bir şey geliyor" okur).

═══════════════════════════════════════════
3. NASIL KESİLİR — SERT KESME YASAĞI
═══════════════════════════════════════════
Her kesimde üç katman birlikte yönetilir: SES, GÖRÜNTÜ, RİTİM.

### 3.1 Ses katmanı (pop/klik önleme)
- Her kesim noktasında 30ms audio crossfade (iki tarafa 15'er ms).
  FFmpeg: acrossfade=d=0.03 veya segment bazlı afade in/out 15ms.
- Kesim SIFIR GEÇİŞ noktasına (zero-crossing) hizalanır — waveform'un
  sıfırı kestiği en yakın örneğe snap → klik sesi imkansızlaşır.
- Kesim sonrası iki segmentin ortam gürültüsü (room tone) farklıysa:
  10-15ms'lik fark bile "hava değişimi" olarak duyulur → tüm videoya
  hafif ortak room tone yatağı serilir (orijinal sessiz bölgeden alınan
  0.5sn'lik döngü, -38dB altında) — kesimleri akustik olarak yapıştırır.
- Kelimenin İLK 80ms'i ve SON 80ms'i asla tıraşlanmaz (patlayıcı
  ünsüzler ve kuyruk tınısı burada yaşar; tıraşlanırsa "yutulmuş" duyulur).

### 3.2 Görüntü katmanı (jump-cut yönetimi)
Aynı kadrajda ses kesilince görüntüde kafa "zıplar" (jump cut). Çözüm
hiyerarşisi (sırayla dene):
1. PUNCH-IN ALTERNANSI (ana yöntem): her kesimde ölçek değiştir —
   %100 → %106 → %100 → %108... Kural: ardışık iki segment arasında
   minimum %5, maksimum %10 ölçek farkı. İzleyici bunu "iki kamera"
   olarak okur, kesim görünmez olur. Ölçek merkezi göz hizasında sabit
   tutulur (yüz merkezi kaymaz, sadece yakınlık değişir).
2. B-ROLL / INSERT KÖPRÜSÜ: kesim anına K5 tam ekran insert veya P4
   panel denk getirilebiliyorsa jump cut komple görünmez → edit planı
   yapılırken insert'ler ÖNCELİKLE kesim yoğun bölgelere yerleştirilir.
3. HAREKET MASKESİ: kesimi konuşmacının el hareketi/baş dönüşü anına
   hizala — hareket bulanıklığı kesimi yutar.
YASAK: crossfade/dissolve ile jump cut gizlemeye çalışmak (amatör
görünür), flash/beyaz frame geçişi, gereksiz zoom animasyonu.

### 3.3 Ritim katmanı (müzikalite)
- Ardışık kesim yoğunluğu: 10 saniyelik pencerede maksimum 6 kesim.
  Daha fazlası gerekiyorsa o bölgeye insert köprüsü koy.
- Kesim sonrası ilk kelime asla cümlenin EN vurgulu kelimesi olmasın —
  vurgudan 1 kelime önce girilir (vurgu havada kalmaz, kazanılır).
- Segment uzunluğu çeşitliliği: art arda 3+ segment aynı uzunluktaysa
  (±%15) ritim mekanikleşir → bir dramatik durak istisnasıyla kır.
- Müzik varsa: kesimler beat grid'ine ±80ms toleransla hizalanabilir,
  AMA konuşma sınırı her zaman beat'ten önce gelir (konuşmayı beat için
  kesme; beat'i konuşmaya kaydır).

═══════════════════════════════════════════
4. EDL FORMATI (çıktı)
═══════════════════════════════════════════
```json
{
  "fps": 30,
  "segments": [
    {"keep": [0.00, 4.18], "scale": 1.00,
     "cut_reason": null},
    {"keep": [5.02, 9.86], "scale": 1.06,
     "cut_reason": "filler:ııı+gap 4.18-5.02"},
    {"keep": [9.86, 14.20], "scale": 1.00,
     "cut_reason": "restart: ilk deneme 14.20-16.90 kesildi",
     "bridge": {"type": "K5_insert", "asset": "assets/terminal_demo.mp4",
                "span": [13.60, 16.10]}}
  ],
  "audio": {"crossfade_ms": 30, "zero_crossing_snap": true,
            "room_tone": "auto_from_silence"},
  "protected": [[22.40, 23.10, "dramatik durak"],
                [31.00, 31.35, "gülme - kişilik"]]
}
```
- "protected" listesi: self-eval ve sonraki revizyonlarda bu aralıklara
  dokunulmaz.

═══════════════════════════════════════════
5. FFMPEG UYGULAMA ŞABLONU
═══════════════════════════════════════════
```bash
# 1) Segmentleri kes (her keep aralığı, ±0 frame hassasiyet)
ffmpeg -ss 5.02 -to 9.86 -i raw.mp4 -c:v libx264 -crf 16 \
  -af "afade=t=in:d=0.015,afade=t=out:st=4.825:d=0.015" seg_02.mp4

# 2) Punch-in ölçeği (göz hizası merkezli crop→scale)
#    %106 için: crop=iw/1.06:ih/1.06:(iw-iw/1.06)/2:(ih-ih/1.06)*0.35
#    (0.35 = merkez göz hizasına kayık; 0.5 değil!)

# 3) Concat (re-encode ile, demuxer copy DEĞİL — copy kesim
#    noktalarında keyframe sorunu yaratır)
ffmpeg -f concat -safe 0 -i list.txt -c:v libx264 -crf 16 \
  -af "highpass=f=60" out.mp4

# 4) Room tone yatağı (opsiyonel, kesim çoksa)
ffmpeg -i out.mp4 -stream_loop -1 -i roomtone.wav -filter_complex \
  "[1:a]volume=-38dB[rt];[0:a][rt]amix=duration=first" final.mp4
```

═══════════════════════════════════════════
6. SELF-EVAL — KESİM KALİTE KONTROLÜ (zorunlu)
═══════════════════════════════════════════
Render sonrası HER kesim noktasında kontrol, maksimum 3 iterasyon:
1. SES: kesim ±100ms'i dinle/waveform'a bak → klik, pop, yutulmuş hece,
   room tone sıçraması var mı? (varsa: zero-crossing + crossfade düzelt)
2. GÖRÜNTÜ: kesim frame'i ve +1 frame'i karşılaştır → punch-in farkı
   %5-10 bandında mı, göz hizası sabit mi?
3. ANLAM: kesim sonrası cümle dilbilgisel olarak tam mı? Kesilen retake
   yüzünden eksik bilgi kaldı mı? (transcript'in son halini oku)
4. RİTİM: videoyu 2x hızda tara → makineli tüfek bölgesi (10sn'de 6+
   kesim) var mı? Dramatik duraklar yerinde mi?
5. SÜRE SAĞLAMASI: toplam kesilen süre / ham süre = %15-40 bandında
   olmalı. %40'tan fazlası kesildiyse muhtemelen aşırı agresif →
   protected listesi ve 2.1 istisnaları tekrar kontrol edilir.

═══════════════════════════════════════════
7. HIZLI KARAR TABLOSU
═══════════════════════════════════════════
| Durum | Aksiyon |
|---|---|
| 0.5sn boşluk, cümle ortası | %50 kısalt |
| 2sn boşluk, cümleler arası | 0.30sn'ye indir |
| "ııı" + iki yanında boşluk | tümünü tek segment kes, ±60ms koru |
| Aynı cümle 3 kez | son take kal, önceki 2 git |
| "yani" cümle içinde anlamlı | DOKUNMA |
| Gülme/duygu sesi | DOKUNMA + protected'a ekle |
| Kesim vurgulu kelimeye denk | 1 kelime önceye kaydır |
| 10sn'de 7. kesim gerekiyor | insert köprüsü koy |
| Ardışık punch-in aynı ölçek | %5-10 fark uygula |
| Kesimde tık sesi | zero-crossing snap + 30ms crossfade |
