# AUDIO-SYSTEM.md — Ses Mimarisi (konuşma + müzik + SFX)

Amaç: yayın kalitesinde, kulak yormayan, konuşmayı asla ezmeyen ses katmanı.
Tüm dB/LUFS değerleri bağlayıcıdır. Sıralama: önce konuşma zinciri, sonra
müzik, sonra SFX, en son master.

═══════════════════════════════════════════
1. KONUŞMA ZİNCİRİ (voice chain — sıra değişmez)
═══════════════════════════════════════════
1. HIGHPASS: 80 Hz altı kesilir (oda gümbürtüsü, masa titreşimi).
   ffmpeg: highpass=f=80
2. GÜRÜLTÜ TEMİZLİĞİ: arka fon sabit uğultuysa afftdn (nr=12 başlangıç);
   agresif temizlik YASAK — "su altı sesi" artefaktı düşük gürültüden kötüdür.
3. DE-ESSER: 5-8 kHz bandında ıslıksı S sesleri -4 ile -6dB yumuşatılır
   (Türkçe "ş/s" yoğun dildir, atlanmaz).
4. KOMPRESÖR: ratio 3:1, threshold konuşma ortalamasının -8dB altı,
   attack 15ms, release 120ms, makeup ile hedef: konuşma RMS ~ -18dB.
5. EQ RENK: 120-200 Hz +1.5dB (gövde/sıcaklık), 3 kHz +1.5dB (netlik),
   10 kHz raf +1dB (hava). Daha fazlası yapaylaştırır.
6. LIMITER: -1.5dB tavan (master limiter'dan önce güvenlik).
Kural: zincir HAM sese bir kez uygulanır; kesim sonrası segmentlere tekrar
uygulanmaz (çifte kompresyon pompalar).

═══════════════════════════════════════════
2. MÜZİK SİSTEMİ
═══════════════════════════════════════════
### Seçim
- BPM: 80-110 (talking-head anlatım bandı). Enerjik ürün/sonuç videosu: 110-128.
- Enstrümantal ZORUNLU (vokal, konuşmayla frekans savaşır).
- Frekans profili: 200 Hz - 2 kHz bölgesi sakin olan parçalar (konuşmanın
  yaşadığı bant); bas ağırlıklı minimal beat idealdir.
- Telifsiz kaynak havuzundan; parça adı/lisansı assets/music/LICENSES.md'ye işlenir.
### Seviye & ducking
- Konuşma VARKEN müzik: -20dB (konuşma RMS'ine göre ~-38dB mutlak civarı)
- Konuşma YOKKEN (boşluk, insert anı): -10dB'e yükselir
- Geçiş: sidechaincompress veya otomasyon; yükselme 400ms, alçalma 150ms
  (müzik hızlı çekilir, yavaş geri gelir — konuşma asla beklemez).
  ffmpeg örnek: [mus][voice]sidechaincompress=threshold=0.02:ratio=8:attack=150:release=400
- Müzik intro/outro: video başında fade-in 300ms, sonda fade-out 800ms.
- Beat hizası: müzik dosyası, ilk güçlü vuruşu hook bandının giriş
  frame'ine (frame 0-9 bandı) denk gelecek şekilde offset'lenir.
### Yasaklar
- Drop/build-up'lı EDM (konuşmanın üstünde dramaturji kurar) YASAK.
- Şarkı değişimi tek videoda YASAK (tek parça, kesintisiz).

═══════════════════════════════════════════
3. SFX SİSTEMİ (olay → ses eşlemesi)
═══════════════════════════════════════════
| Olay | SFX | Seviye (müziğe göre) | Kural |
|---|---|---|---|
| K4 kart girişi | kısa soft whoosh (150-250ms) | +2dB | her kartta değil, %60'ında |
| K3 hook bandı girişi | subtle pop | +2dB | video başına 1 |
| P3 strike çizgisi | swoosh + hafif impact | +3dB | çizginin tam frame'inde |
| Sayı counter bitişi | tık/click | +1dB | counter durduğu frame |
| Muted green check | soft ding (yumuşak, oyun sesi değil) | +1dB | 10 sn'de max 1 ding |
| K5 insert HARD CUT | SFX YOK | - | cut sessiz kalır, müzik ducking'i açılır |
| Punch-in kesimleri | SFX YOK | - | kesim sesle vurgulanmaz (görünmezlik ilkesi) |
Genel kurallar:
- SFX toplamı: 10 saniyede en fazla 3 adet. Fazlası oyuncak videosu yapar.
- Tüm SFX'ler aynı ailedendir (aynı pack) — farklı paketler tını kaosu yaratır.
- SFX asla konuşulan kelimenin ÜSTÜNE binmez; en yakın 80ms+ boşluğa kaydırılır.

═══════════════════════════════════════════
4. ROOM TONE & SÜREKLİLİK
═══════════════════════════════════════════
- CUT-SYSTEM.md §3.1'deki room tone yatağı burada uygulanır: ham videonun
  en temiz 0.5 sn sessizliğinden loop, -38dB, tüm timeline altına.
- Insert (K5) sırasında konuşma devam ettiği için ses zinciri KESİNTİSİZDİR;
  insert görüntüsünün kendi sesi varsa TAMAMEN mute edilir.

═══════════════════════════════════════════
5. MASTER & TESLİM STANDARDI
═══════════════════════════════════════════
- Hedef loudness: -14 LUFS integrated (Instagram/TikTok normu).
- True peak: maksimum -1.0 dBTP.
- ffmpeg tek geçiş: loudnorm=I=-14:TP=-1.0:LRA=9
- Ölçüm doğrulaması: loudnorm print_format=json çıktısı QC raporuna yazılır.
- Ses formatı: AAC 320kbps, 48 kHz, stereo (mono kaynak stereo'ya kopyalanır).

═══════════════════════════════════════════
6. AUDIO SELF-EVAL
═══════════════════════════════════════════
1. LUFS -14 (±0.5) ve TP ≤ -1.0 mı? (json çıktıyla kanıtla)
2. Ducking çalışıyor mu: konuşma başlarken müzik 150ms'de iniyor mu?
3. Herhangi bir SFX bir kelimenin üstüne biniyor mu? (timeline kontrol)
4. 2x hızda dinle: pompalama (kompresör nefesi) veya su-altı artefaktı var mı?
5. İlk 100ms'de konuşma başlıyor mu, son frame'de müzik fade'i bitti mi?
