# 🎬 Video Kurgu Rehberi — DACH İçerik Motoru

> **Amaç:** Bu dosya, Remotion tabanlı video düzenleme aracına beslenecek teknik/editoryal
> spesifikasyondur. İçerik motorunun ürettiği her paketin (`hook_visual`, `full_script`,
> `shooting_notes`, `duration_target`) gerçek bir videoya nasıl dönüşmesi gerektiğini tanımlar.
> Kaynak: bu projede üretilen 10+ gerçek içerik paketi, sakin talking-head Reels üslubu üzerine
> genel gözlemler ve içerik sahibinin canlı geri bildirimleriyle şekillendi.
> **Kalite önceliklidir** — hız/miktar değil.

---

## 1. Genel Format Felsefesi (kırmızı çizgi)

Sistem iki uç noktayı da test etti ve ikisi de reddedildi. Bu, kurgu aracının asla ihlal etmemesi
gereken temel kural:

| Reddedilen uç | Neden reddedildi |
|---|---|
| **Saf demo/tutorial** ("bak nasıl yapılıyor", ekran baştan sona gösteriliyor, her tıklama anlatılıyor) | Çok "eğitim videosu" gibi durdu, konuşmacının kişisel markasını değil aracı öne çıkardı |
| **Saf boş-arka-plan talking-head** (30 sn boyunca sadece konuşma, hiç görsel kanıt yok) | "İçime sinmiyor, video içinde bir şeyler göstermemiz lazım" — çok statik, kanıtsız durdu |

**Doğru format = HİBRİT:** Konuşmacının doğrudan kameraya konuşması **omurga**dır (videonun ~%80-85'i).
Buna **kısa, ölçülü, kanıt niteliğinde görsel kesmeler** (videonun ~%15-20'si) eklenir — "işte
sonuç böyle görünüyor" tarzı, adım adım değil. Kesme görsel bir *iddia* değil bir *kanıt*tır.

---

## 2. Video Yapısı — Sahne Bölümleri

Her video 4 işlevsel bloktan oluşur. Süre hedefi genelde **25-40 saniye** (Instagram Reels).

```
[0.0s ────── 3.0s]  HOOK        — talking-head, kesintisiz, en güçlü cümle
[3.0s ────── ~70%]  GÖVDE        — talking-head omurga + 1-2 kısa kanıt kesmesi
[~70% ────── ~90%]  KÖPRÜ/DÖNÜŞ  — fikrin "asıl payoff"ı, ton hafif ciddileşir
[~90% ────── son]   CTA          — kameraya sabit bakış, net ve sakin davet
```

### 2.1 HOOK (0-3 sn)
- **Kesintisiz tek plan.** Kesme yok, hiçbir b-roll yok — izleyicinin dikkatini kaybetmeden önce
  cümleyi bitirmesi lazım.
- Kadraj: orta plan (göğüsten yukarı) veya yakın plan (omuzdan yukarı). Asla geniş plan.
- Konuşma: iddialı/şaşırtıcı bir cümle, düz sözlü — asla bir demo/aksiyonla açılmaz.
- Remotion: bu blok `<Hook>` komponenti — sabit kamera simülasyonu (crop/zoom animasyonu YOK,
  gerçek statik çekim gibi durmalı).

### 2.2 GÖVDE (3sn – ~%70)
- Talking-head devam eder, konuşma ritmine göre **her 4-6 saniyede bir hafif jump-cut**
  (kadraj mikro değişimi — orta plandan yakın plana geçiş gibi, aynı çekimin farklı bir anı).
- **1-2 adet kısa kanıt kesmesi** buraya yerleştirilir (bkz. Bölüm 4). Kesme uzunluğu **1.5-2.5 sn**.
- Konu birden fazla "adım/katman/aşama" içeriyorsa (ör. "3 katman", "5 sahne"), her biri anılırken
  ekranda kısa bir **metin overlay** (ör. "Frontend / Backend / Analyse") beliriyor — bkz. Bölüm 6.

### 2.3 KÖPRÜ/DÖNÜŞ (~%70 – %90)
- Videonun "asıl mesele bu" anı — ton biraz daha ciddileşir, tempo hafif yavaşlar.
- Genelde tek bir kesme, kameraya en yakın plan burada kullanılır (duygusal/entelektüel vurgu).

### 2.4 CTA (son ~10%)
- Kesme YOK — Konuşmacı kameraya sabit bakar, hafif öne eğilme olabilir.
- Ton: samimi davet, asla satış baskısı değil ("Yorum yaz", "Bir sonraki videoda gösteririm").

---

## 3. Kadraj ve Kamera Kuralları

- **Sabit tripod, sabit çekim.** El kamerası / sallantı YOK. Hedef üslup sakin ve
  kontrollü bir kamera dilidir.
- İzin verilen kadrajlar: **orta plan** (göğüs), **yakın plan** (omuz-baş). Geniş plan / tüm vücut
  YOK — dikkat dağıtır, mobil ekranda okunmaz.
- Göz teması sürekli kameraya — yana bakma, aşağı bakma yok (script okuma hissi vermemeli).
- Doğal ışık veya yumuşak key light. Sert/dramatik ışık yok — "ajans reklamı" değil "güvenilir uzman
  arkadaş" hissi hedefleniyor.
- Arka plan **sade ama tamamen boş değil** — hafif odak-dışı bir çalışma ortamı/masa/monitör ipucu
  yeterli. Yeşil ekran, stüdyo görünümü yok.

---

## 4. Görsel Kanıt Kesmeleri (B-roll) — kritik denge noktası

Bu bölüm, "içime sinmiyor, biraz daha gösterelim" geri bildiriminin doğrudan karşılığıdır.

**Ne zaman kullanılır:**
- Script'te somut bir sonuç/çıktı anıldığında (bitmiş bir uygulama, üretilmiş bir video, kurulan bir
  site, çalışan bir otomasyon).
- Maksimum **2 kesme** per video. Fazlası "demo videosu"na kaydırır.

**Nasıl kullanılır:**
- Süre: **1.5-2.5 saniye**, asla daha uzun.
- İçerik: SONUCUN kendisi (ör. bitmiş ekran görüntüsü, üretilmiş çıktı) — süreç/tıklama ADIMLARI
  DEĞİL. "Nasıl yaptığını" değil "ne elde ettiğini" göster.
- Geçiş: kesme sert olabilir (jump-cut), yumuşak crossfade gerekmez — enerjiyi korur.
- Ses: konuşma kesintisiz devam eder, kesme sadece görsel katmanda olur (voice-over üstüne b-roll).

**Yasak:**
- Ekran kaydının "her adımı" gösterilmesi.
- Elin telefon/klavyeye "dokunuyormuş gibi" aksiyon görüntüsü.
- Kesmenin script'in ana konusundan kopuk, jenerik stok görüntü olması.

---

## 5. Kurgu Ritmi — Kesme Sıklığı Tablosu

| Video bölümü | Kesme sıklığı | Kesme tipi |
|---|---|---|
| Hook (0-3sn) | 0 kesme | — |
| Gövde | ~4-6 sn'de bir | mikro jump-cut (kadraj değişimi) + max 2 kanıt kesmesi |
| Köprü/Dönüş | 1 kesme | yakın plana geçiş |
| CTA | 0 kesme | — |

Toplam video için **4-6 kesme** yeterlidir (30-40 sn'lik bir video için). Daha fazlası TikTok-tarzı
aşırı hızlı kurguya kaçar — bu projenin hedefi o değil, "sakin ama diri" bir tempo.

---

## 6. Metin Overlay / Altyazı

- **Altyazı (caption burn-in) ZORUNLU** — mobilde sessiz izleyen kullanıcı için. Almanca, script ile
  birebir senkron.
- Tipografi: sade, yüksek kontrast, kalın sans-serif. Dekoratif/el yazısı font YOK.
- Anahtar kelime vurgusu: script'te bir kavram/sayı geçtiğinde (ör. "5 Szenen", "drei Ebenen") o
  kelime kısaca büyütülüp/renklendirilip vurgulanabilir — ama sayfa başına en fazla 1 vurgu.
- Liste/adım anma durumunda (ör. "Frontend / Backend / Analyse") kısa bir overlay chip/etiket
  belirip bir sonraki adımda kaybolur — Remotion'da `<Sequence>` ile senkronize edilir.
- Animasyon: giriş/çıkışlar **hızlı ve keskin** olsun (fade değil, hafif slide+fade, ~150-200ms).
  Yavaş/uzun animasyon "kurumsal sunum" hissi verir, istenmiyor.

---

## 7. Ses ve Ton

- Konuşma temposu: **sakin, net, duraksız değil ama acele de değil.** Bağırarak satan "influencer"
  tonu YASAK.
- Vurgu noktaları script'te işaretlenir (bkz. paket `shooting_notes` alanı) — kritik kelimede hafif
  duraklama, ses tonunda küçük bir yükseliş, aşırıya kaçmadan.
- Arka plan müziği: **düşük ses seviyesi, sade/nötr bir beat.** Müzik asla konuşmanın önüne geçmez —
  bu bir "eğlence" videosu değil "değer" videosu.
- Klişe/"yapmacık" ifadeler script aşamasında zaten eleniyor (bkz. `pipeline/package_generator.py`
  sistem promptu) — kurgu bunu SES TONUYLA da desteklemeli: abartılı vurgu, sahte heyecan yok.

---

## 8. Renk / Görsel Kimlik

- Doğal renk paleti — aşırı doygun/filtreli değil. Hafif sıcak ton (cilt tonu için) yeterli.
- Marka rengi/logo overlay'i: sadece video başında (ilk 1 sn, hook ile çakışmadan) veya sonunda
  (CTA sonrası) küçük ve göz yormayan bir köşe filigranı olarak — asla ekranın ortasında değil.
- Yüksek kontrast metin okunabilirliği her zaman önceliklidir; estetik bunun önüne geçmez.

---

## 9. Remotion Teknik Notları

Öneri komponent yapısı (paket alanlarıyla birebir eşleşir):

```
<Video>
  <Sequence from={0} durationInFrames={hookFrames}>
    <Hook text={package.hook_text} visualNote={package.hook_visual} />
  </Sequence>
  <Sequence from={hookFrames} durationInFrames={bodyFrames}>
    <Body script={package.full_script} cutNotes={package.shooting_notes} />
    {/* 0-2 <ProofCutaway durationInFrames={45-75} /> içerir (1.5-2.5sn @ 30fps) */}
  </Sequence>
  <Sequence from={...} durationInFrames={bridgeFrames}>
    <Bridge />
  </Sequence>
  <Sequence from={...} durationInFrames={ctaFrames}>
    <CTA />
  </Sequence>
  <CaptionTrack text={package.full_script} /> {/* tüm video boyunca, senkron */}
</Video>
```

- `duration_target` alanı (ör. "30-40 sn") toplam kompozisyon uzunluğunu belirler — 30fps varsayımıyla
  frame'e çevrilir (30sn = 900 frame).
- Kesme noktaları `shooting_notes` metninden regex/LLM ile ayrıştırılıp `<ProofCutaway>` `from`
  değerlerine map edilebilir (gelecek geliştirme — şimdilik manuel yerleştirme).
- Metin overlay animasyonları için `spring()` kullan (Remotion'ın kendi spring fonksiyonu),
  `duration` bazlı lineer animasyon değil — daha doğal/keskin bir his verir (bkz. Bölüm 6).
- Altyazı senkronu: `full_script` cümle cümle bölünüp yaklaşık konuşma hızına (dakikada ~150 kelime,
  Almanca için ~140) göre frame aralıklarına dağıtılabilir; kesin senkron için ses dosyası üzerinden
  forced-alignment (ör. Whisper timestamps) önerilir.

---

## 10. Kalite Kontrol Checklist (her video render edilmeden önce)

- [ ] Hook'ta kesme yok, tek kesintisiz plan
- [ ] Toplam kesme sayısı 4-6 arası (fazla değil)
- [ ] Kanıt kesmesi sayısı ≤ 2, her biri ≤ 2.5 sn
- [ ] Hiçbir kesme "adım adım tıklama" göstermiyor — sadece sonuç
- [ ] Altyazı senkron ve okunabilir kontrastta
- [ ] CTA'da kesme yok, sabit göz teması
- [ ] Genel tempo "sakin-diri" — ne TikTok-hızlı ne kurumsal-yavaş
- [ ] Video sakin, tutarlı bir uzman talking-head üslubunda hissediyor

---

## 11. Hedef Üslup (özet)

Kurgu aracının hedeflediği genel üslup kalıpları:

- Sakin, kendinden emin, "bağırmayan" bir uzman tonu
- Talking-head omurga, minimal ama var olan görsel destek
- Kısa cümleler, konuşma diline yakın ama düzgün kurulmuş
- Curiosity gap ile biten CTA'lar ("detayını DM'den/yorumda paylaşırım")
- Aşırı prodüksiyon/efekt yok — güvenilirlik prodüksiyon kalitesinden değil içerik netliğinden geliyor

---

*Bu rehber yaşayan bir belgedir — içerik sahibinin onayladığı/reddettiği her yeni video örneğiyle güncellenmeli.*
