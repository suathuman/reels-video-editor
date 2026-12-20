# QC-EXPORT.md — Yayın Öncesi Kalite Kontrol & Export Standardı

Amaç: hiçbir video bu kontrol listesinden geçmeden outputs/final/ klasörüne
düşmez. QC raporu her video için otomatik üretilir ve videoyla aynı adla
kaydedilir (video_adi.qc.json).

═══════════════════════════════════════════
1. SAFE ZONE'LAR (IG Reels UI haritası)
═══════════════════════════════════════════
1080x1920 baz — UI'nin kapattığı/riskli alanlar:
- ALT BANT: alt %13 (y > 1670) → caption, önemli görsel öğe YASAK
  (IG caption metni ve ses etiketi burada yaşar).
- SAĞ ŞERİT: sağ %14 (x > 928) → beğeni/yorum/paylaş sütunu; kritik
  içerik bu şeride giremez (özellikle y 900-1700 bandı).
- ÜST BANT: üst %6 (y < 115) → kamera/başlık alanı riskli.
- Bizim layout kontrolü: caption seam'i y=%48'de → güvenli ✓;
  K3 hook bandı üst %6-14 → alt sınırı 115px'in ALTINDA başlamalı;
  K4 kart genişliği %84 → sağ kenarı 928px'i AŞMAMALI (aşarsa %80'e daralt).
- Progress dot'lar ve mikro öğeler alt %13 bandının üstünde biter.

═══════════════════════════════════════════
2. EXPORT SPESİFİKASYONU
═══════════════════════════════════════════
- Çözünürlük: 1080x1920 (kaynak 4K ise downscale lanczos ile).
- FPS: 30 sabit (kaynak 60 ise blend değil frame drop ile 30'a).
- Codec: H.264 High Profile, level 4.2, yuv420p (uyumluluk şartı).
- Kalite: CRF 18, maxrate 12M, bufsize 24M (IG re-encode'una dayanıklı taban).
- Renk: BT.709, full-range DEĞİL limited (tv) — renk kayması önlenir.
  iPhone HDR (BT.2020/HLG) kaynak geldiyse ZORUNLU tonemap:
  zscale=t=linear,tonemap=hable,zscale=p=bt709:t=bt709:m=bt709,format=yuv420p
- Ses: AUDIO-SYSTEM.md §5 (AAC 320k, 48kHz, -14 LUFS, TP -1.0).
- Süre bantları: hedef 25-45 sn; mutlak sınırlar 15-60 sn dışıysa QC FAIL.
- ffmpeg şablon:
  ffmpeg -i in.mp4 -vf "scale=1080:1920:flags=lanczos,fps=30,format=yuv420p" \
    -c:v libx264 -profile:v high -level 4.2 -crf 18 -maxrate 12M -bufsize 24M \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -c:a aac -b:a 320k -ar 48000 -movflags +faststart out.mp4
- +faststart ZORUNLU (moov atomu başta — mobil upload/önizleme sorunsuz).

═══════════════════════════════════════════
3. KAPAK FRAME SEÇİMİ
═══════════════════════════════════════════
- Aday: ilk 3.5 sn içinden 5 frame örneklenir (0.7 sn arayla).
- Kriterler: gözler açık + ağız groteski yok (konuşma ortası ağız donması
  elenır) + üst panel dolu + caption okunur + K3 bandı tam görünür.
- Seçilen frame ayrıca 1080x1920 PNG olarak dışa verilir (cover.png) —
  IG'de "profil ızgarası" görünümü için ortadaki 1080x1350 kırpımı da
  kontrol edilir (yüz + başlık bu kırpımda kalmalı).

═══════════════════════════════════════════
4. QC KONTROL LİSTESİ (otomatik + görsel)
═══════════════════════════════════════════
### Teknik (otomatik, ffprobe/ffmpeg ile)
[ ] 1080x1920, 30fps, yuv420p, bt709, faststart ✓
[ ] Süre 15-60 sn bandında (hedef 25-45)
[ ] LUFS -14 ±0.5, TP ≤ -1.0 (loudnorm json kanıtı)
[ ] Donmuş frame taraması: ardışık 15+ özdeş frame yok (freezedetect)
[ ] Siyah frame taraması: blackdetect=d=0.1 sonucu boş
[ ] Ses-video süre farkı < 50ms
### İçerik (frame örnekleme ile, her 2 sn'de 1 frame)
[ ] Safe zone ihlali yok (§1 koordinatları)
[ ] Caption her örnek frame'de seam pozisyonunda (%48 ±%1)
[ ] Üst panel hiçbir 2 sn penceresinde tamamen statik değil (M8)
[ ] Overlay yüz bbox'ına girmiyor (MediaPipe kontrol)
[ ] Renk token dışı öğe yok (K paleti)
### Sistem çapraz kontrolleri
[ ] CUT-SYSTEM self-eval geçti (kesim raporu ekli)
[ ] AUDIO-SYSTEM self-eval geçti
[ ] HOOK self-eval geçti (ilk frame kapak kalitesinde)
[ ] Kesim oranı %15-40 bandında
[ ] Aynı cinematic klip (P###) videoda 1 kez kullanılmış

═══════════════════════════════════════════
5. DOSYA ADLANDIRMA & ARŞİV
═══════════════════════════════════════════
- Final: outputs/final/YYYY-MM-DD_konu-slug_vN.mp4
  (ör. 2026-07-16_claude-code-kurulum_v2.mp4)
- Yanına: aynı ad .qc.json (tüm kontrol sonuçları + loudnorm çıktısı),
  cover.png, transcript.json, edl.json.
- Ham çekim: raw/ altında dokunulmadan saklanır (silme YASAK — retake
  havuzu ileride yeniden edit için değerlidir).
- Her final export sonrası otomatik git commit:
  "final: <slug> vN — QC pass".

═══════════════════════════════════════════
6. FAIL PROSEDÜRÜ
═══════════════════════════════════════════
- Herhangi bir teknik madde FAIL → export tekrarı (maks 2 deneme),
  düzelmezse insan onayına düşer ("QC FAIL raporu + sorunlu frame'ler").
- İçerik maddesi FAIL → ilgili sistem dosyasının self-eval'ine geri dön
  (safe zone → SKILL.md layout; ses → AUDIO; kesim → CUT).
- QC hiçbir koşulda atlanamaz; "hızlı paylaşım" isteği gelirse yalnızca
  teknik blok çalıştırılır ve rapor "PARTIAL QC" olarak işaretlenir.
