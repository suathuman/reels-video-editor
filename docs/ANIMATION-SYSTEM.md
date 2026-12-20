# ANIMATION-SYSTEM.md — Reels Motion Spesifikasyonu (ölçülmüş değerler)

Bu dosya, hedeflenen reels formatının HAREKET sistemini tanımlar. Tüm değerler
30fps kaynak videolardan frame-frame ölçülmüştür ve BAĞLAYICIDIR. Claude bu
değerleri Remotion'da birebir uygular; kendi timing/easing uydurmaz.

## GLOBAL KURALLAR
- fps: 30 (tüm frame değerleri 30fps bazlıdır)
- Ekranda aynı anda MAKSİMUM 1 overlay animasyonu. Çakışma yasak.
- İki overlay arası minimum boşluk: 45 frame (1.5s).
- Hiçbir elementte bounce/elastic overshoot %4'ten fazla olamaz. Hareket dili
  "hızlı gir, yumuşak dur" — asla zıplama, asla salınım.
- Ana easing (tüm girişler): cubic-bezier(0.22, 1, 0.36, 1)  [easeOutQuint benzeri]
- Çıkış easing (tüm çıkışlar): cubic-bezier(0.55, 0, 1, 0.45) [easeInCubic benzeri]

## M1 — CAPTION KELİME DEĞİŞİMİ (sürekli aktif)
- Grup boyutu: 1-3 kelime, konuşmayla senkron (Whisper word start'ında değişir)
- Değişim: HARD SWAP — eski grup anında kaybolur, yeni grup anında belirir.
  Fade YOK, slide YOK, scale-pop YOK. (Ölçüm: 1 frame içinde değişim.)
- Pozisyon: sabit, x=merkez, y=%82. Kayma/takip yok.
- İstisna: cümle sonu noktalı gruplar 2-4 frame daha uzun ekranda kalabilir.

## M2 — HOOK BANDI (0-5sn arası, video başına 1 kez)
- Giriş: frame 0-9 (0.30s)
  - translateY: -28px → 0
  - opacity: 0 → 1
  - easing: global giriş eğrisi
- Bekleme: 90-140 frame (3.0-4.6s), tamamen statik
- Çıkış: 7 frame (0.23s)
  - opacity: 1 → 0, translateY: 0 → -12px

## M3 — TERMINAL/DOSYA KARTI (kafa üstü overlay)
- Giriş: 9 frame (0.30s) — ÖLÇÜLMÜŞ ANA DEĞER
  - translateY: +32px → 0 (aşağıdan yukarı)
  - opacity: 0 → 1
  - scale: 0.96 → 1.00 (hafif, fark edilir-edilmez)
  - easing: global giriş eğrisi
- Kart İÇİ animasyon (opsiyonel, karttaki metin satırları):
  - Satırlar 6 frame arayla sırayla belirir (typewriter DEĞİL, satır-fade)
  - Vurgu değer (yeşil ✓, turuncu sayı) son satırdan 4 frame sonra gelir
- Bekleme: 90-120 frame (3-4s)
- Çıkış: 6 frame (0.20s) — opacity 1→0, translateY 0→+8px
- Pozisyon: x=merkez, kart üst kenarı y=%8. SABİT — kafa hareketini TAKİP ETMEZ.

## M4 — TAM EKRAN INSERT (cutaway) — imza hareket
- Giriş: HARD CUT (0 frame) veya maksimum 4 frame cross-fade. Uzun geçiş YASAK.
- İçerik hareketi (Ken Burns): görünür kaldığı sürece boyunca
  - scale: 1.00 → 1.04 LINEAR (sabit hız, easing yok)
  - Alternatif her 2. insert'te: translateY %0 → %-2 linear (yukarı süzülme)
- Süre: 60-120 frame (2-4s)
- Çıkış: HARD CUT ile talking head'e dönüş
- Ses: kesintisiz devam eder — insert yalnızca görüntü katmanıdır

## M5 — SAYI/COUNTER ANİMASYONU (stat kartlarında)
- Büyük sayılar ($720K, 8M, $31.247) ekrana geldiğinde:
  - 0'dan değil, hedefin %70'inden başlayarak sayar (219→31.247 gibi değil,
    22.000→31.247 gibi) — hızlı ve premium hissettirir
  - Süre: 20 frame (0.66s), easing: global giriş eğrisi
  - Sayı sayarken font boyutu SABİT (layout zıplaması yasak)

## M6 — PROGRESS DOT / MİKRO ELEMENTLER
- Aktif dot rengi değişimi: 5 frame fade
- Ok/işaret elementleri: 8 frame slide-in (hareket yönünden gelir), overshoot yok

## M7 — KESİM RİTMİ (edit pacing)
- Jump-cut sıklığı: ortalama 2.5-4 saniyede bir (konuşma cümle sınırlarında)
- Her ses kesiminde 30ms (1 frame) audio crossfade
- Insert yerleşimi: her 8-15 saniyede bir K5 insert — video talking head ↔
  insert ping-pong ritmiyle akar
- İlk 3 saniye: minimum 1 hareket olayı (hook bandı girişi sayılır)

## REMOTION UYGULAMA NOTU
Tüm girişler şu tek helper ile yazılır:
```tsx
const enter = (frame: number, delay = 0, dur = 9) =>
  interpolate(frame - delay, [0, dur], [0, 1], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });
// kullanım: opacity = enter(frame, giriş_frame'i)
// translateY = 32 * (1 - enter(frame, giriş_frame'i))
```
spring() KULLANMA — spring parametreleri bu sistemin ölçülmüş eğrisinden sapar.
interpolate + yukarıdaki bezier her hareketin tek kaynağıdır.

## SELF-EVAL KONTROL LİSTESİ (her render sonrası)
1. Overlay girişi 9 frame mi? (frame 0 ve frame 9'u karşılaştır)
2. Caption değişimi hard swap mı? (ara frame'de iki grup aynı anda görünüyorsa HATA)
3. Insert'te Ken Burns linear mı, süre içinde durmuyor mu?
4. Aynı anda 2 hareket var mı? (varsa HATA)
5. Herhangi bir yerde bounce/overshoot %4'ü aşıyor mu? (aşıyorsa HATA)
6. `python3.12 pipeline/verify_motion_quality.py` temiz mi? (spring() card-entrance'larda kullanılmış mı, panel-benzeri her component ölçülmüş eğriyi referans alıyor mu — otomatik statik kontrol, her render öncesi/sonrası çalıştır)

## UYGULAMA DURUMU (2026-07-17 denetimi, standing not)

Bu spesifikasyon 2026-07-16'ya kadar büyük ölçüde YAZILI ama UYGULANMAMIŞ durumdaydı —
`measuredEnter`/`measuredExit` (remotion/src/motion/animations.ts) inşa edilmişti ama hiçbir
gerçek component onu çağırmıyordu; her component spring()'e dayanıyordu (spec'in açıkça
yasakladığı şey), ve panel_beats'in (split-screen layout'un varsayılan içerik sistemi) panel
değişimlerinde HİÇBİR geçiş animasyonu yoktu — anlık, sert bir kesim, spec'in "hemen hemen hiç
hard cut yok" ilkesinin tam tersi. Kapsamlı bir denetimle bulundu ve düzeltildi:

- `PanelSequencer.tsx`: artık gerçek bir crossfade uyguluyor — önceki panel arka planda sabit
  kalırken aktif panel M3'ün 9-frame eğrisiyle üstüne biner (`panelEnter`, `animations.ts`). İlk
  panel (idx 0) HOOK-SYSTEM.md'nin "ilk kare asla boş olamaz" kuralına göre giriş animasyonu
  ATLAR, direkt tam görünür başlar.
  Panel component'leri de kendi iç alt-elementlerini (ikon→metin, satır satır) 4-6 frame arayla
  kademeli açar (`skipEntranceStagger` prop'u panel 0 için bunu da atlar) — M3'ün "satırlar 6
  frame arayla belirir" kuralının gerçek uygulaması.
- `animations.ts`'in `fadeSlideUp`/`scaleIn` (projedeki VARSAYILAN giriş helper'ları,
  ScreenshotOverlay/InstallCard/AppGallery/IntegrationCards/TerminalWindow/WorkflowDiagram'ın
  hepsi bunları çağırıyor) spring()'den ölçülmüş bezier'e çevrildi.
- `ConceptBeats.tsx`, `IconBeats.tsx`, `TopCTABar.tsx`, `StatusBadge.tsx`, `ListChip.tsx`
  kendi inline spring() çağrılarını aynı şekilde ölçülmüş eğriye çevirdi.
- `CaptionTrack.tsx` (cümle-seviyesi fallback caption) gerçek hard-swap'a çevrildi — M1 kuralı
  literal olarak "Fade YOK, slide YOK" diyor, önceden damping=200 bir spring vardı (neredeyse
  anlık ama teknik olarak spec ihlali).
- Meşru fiziksel spring kullanımları (CursorPointer'ın click-bump'ı, LaptopMockup3D'nin menteşe
  dönüşü, PhoneMockup'ın tilt-settle'ı, ScreenshotOverlay'in entrance3D hinge-flip'i) kasıtlı
  olarak KORUNDU — bunlar M3'ün kapsadığı düz kart girişleri değil, gerçek fiziksel
  ikincil-hareket kullanımları.

**Bu sınıf regresyonun tekrar sessizce girmesini önlemek için `pipeline/verify_motion_quality.py`
eklendi** — spring() kullanımlarını CARD_LIKE_FILES/ALLOWED_SPRING_FILES allowlist'ine karşı
statik olarak kontrol eder, her yeni panel/beat component'i eklendiğinde çalıştırılmalı.

4 mevcut job (hook-cpc-ads, produktvideo-5szenen, skill-datei-automation, stitch-design-bridge)
bu düzeltmelerle yeniden render edildi ve QC'den geçti (ses hariç — bkz. CLAUDE.md'nin Stage 1c
notu, -14 LUFS düzeltmesinden önceki job'lar hâlâ eski -16 LUFS hedefinde, ayrı ve önceden
belgelenmiş bir konu, bu denetimle ilgisiz).
