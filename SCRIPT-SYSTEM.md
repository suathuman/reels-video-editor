# SCRIPT-SYSTEM.md — Konuşma Metni Mimarisi (neuromarketing tabanlı)

Amaç: kamera karşısına geçmeden önce metnin retention'ı garantiye alması.
İyi script = az kesim + güçlü hook + doğal CTA. Bu dosya script üretiminin
ve revizyonunun kurallarını tanımlar.

═══════════════════════════════════════════
1. YAPI — 4 PERDELİK OMURGA
═══════════════════════════════════════════
Toplam hedef süre: 25-45 sn (konuşma hızı ~2.4 kelime/sn → 60-110 kelime).

P1 HOOK (0-3.5 sn, 1-2 cümle)
   HOOK-SYSTEM.md formülleriyle (F1-F6). Sonuç/şok önce, açıklama asla.
P2 GERİLİM/BAĞLAM (3.5-12 sn)
   Problemin maliyeti veya statükonun yanlışlığı. İzleyicinin kendi
   durumunu tanıması için "sen" dili. Bir adet somut sayı zorunlu.
P3 ÇÖZÜM/GÖSTERİM (12-35 sn)
   Sistemin kendisi. Her cümle bir panel değişimini besleyecek şekilde
   görsel referanslı yazılır ("şu ekranda", "bu dosya" → P4/P5 tetikleyici).
   Max 3 adım; her adım tek cümleyle adlandırılır, sonra 1-2 cümle detay.
P4 KAPANIŞ + CTA (son 4-7 sn)
   Merak boşluğunun son parçası kapanır + tek CTA.

═══════════════════════════════════════════
2. CÜMLE KURALLARI
═══════════════════════════════════════════
- Maksimum 12 kelime/cümle. 12+ kelimelik fikir ikiye bölünür.
- Konuşma dili: "yapmaktayız" değil "yapıyoruz"; "oldukça" değil "çok".
- Her 3. cümlede en az bir somut öğe: sayı, araç adı, süre, para.
- Pasif yapı YASAK ("kuruldu" → "kurdum").
- Art arda iki cümle aynı kelimeyle başlayamaz (ritim tekdüzeleşir);
  İSTİSNA: bilinçli anafora (3 kez tekrarla vurgu) videoda 1 kez kullanılabilir.
- Yabancı terim geçiyorsa ilk geçişte 2-4 kelimelik mikro-tanım eşlik eder
  ("RAG — yani belgelerinden cevap üreten sistem").
- Dolgu üretmeye açık kalıplar script'te ÖNLENİR: cümleye "yani/işte/hani"
  ile başlamak yasak (CUT-SYSTEM'in işini baştan azaltır).

═══════════════════════════════════════════
3. RETENTION MEKANİKLERİ
═══════════════════════════════════════════
- AÇIK DÖNGÜ: P1'de açılan merak P3 ortasında %70, P4'te %100 kapanır.
- RE-HOOK: 20 sn+ videolarda 12-18 sn bandına merak tazeleme cümlesi
  ("asıl kısım şimdi", "ama bir şey daha var") — script'te işaretlenir: [RE-HOOK].
- SAYILI VAAT: "3 adım" dendiyse adımlar net numaralanır; caption
  numaraları gösterir.
- KAYIP ÇERÇEVESİ > kazanç çerçevesi: "kazanırsın" yerine "kaybediyorsun /
  kaçırıyorsun" formu haftalık planda en az %40 ağırlıkta.
- SPESİFİKLİK İLKESİ: "çok para" değil "$31.247"; "kısa sürede" değil
  "4 dakikada". Yuvarlak olmayan sayılar (31.247) yuvarlak olandan (30 bin)
  daha inandırıcıdır — mümkünse gerçek küsuratlı değer.
- GÖRSEL SENKRON NOTLARI: script her cümlenin yanına panel önerisi taşır:
  [P1] [P2:araç_adı] [P4:ekran] [P5:prompt] [K5:insert] — edit planının tohumu.

═══════════════════════════════════════════
4. CTA SİSTEMİ ("Yorumlara X yaz" mekaniği)
═══════════════════════════════════════════
- Video başına TEK CTA. (Takip + yorum + kaydet üçlüsü istemek = hiçbirini almamak.)
- Anahtar kelime CTA'sı: "Yorumlara [KELİME] yaz, [somut şeyi] DM'den göndereyim."
  - KELİME: tek kelime, büyük harf, telaffuzu net (CLAUDE, REHBER, SISTEM).
  - Vaat somut ve teslim edilebilir olmalı (rehber PDF, kurulum linki, prompt seti).
- CTA cümlesi kapanış merakının ÇÖZÜMÜNÜ taşır: "gerisini DM'de anlatıyorum"
  formu, açık döngünün son parçasını CTA'ya bağlar.
- CTA anında görsel: caption'da kelime vurgulu (accent renk), üst panelde
  P2 kartı CTA kelimesini gösterir.
- Yasak: "beğenmeyi unutma", "link bio'da" (reels'te ölü kalıp), yalvarma tonu.

═══════════════════════════════════════════
5. ÇEKİM NOTLARI (script çıktısının parçası)
═══════════════════════════════════════════
Script tesliminde her paragrafa eklenir:
- [NEFES] işareti: vurgulu cümle öncesi bilinçli durak (CUT-SYSTEM bunu korur).
- [İŞARET] işareti: konuşmacının üst panele el/baş işareti yapacağı an
  (K4/P4 senkronu güçlenir).
- [TEKRAR-OK] işareti: bu cümle zor, 2-3 kez çekilebilir — retake sistemi
  en iyisini seçecek (konuşmacıya baskı azalır).
- Telaffuz notu: sayılar yazıyla ("otuz bir bin iki yüz kırk yedi") —
  Whisper sayıları böyle daha doğru zamanlar.

═══════════════════════════════════════════
6. SCRIPT SELF-EVAL
═══════════════════════════════════════════
1. Kelime sayısı 60-110 bandında mı; tahmini süre 25-45 sn mi?
2. Hook 3.5 sn'de bitiyor mu, HOOK-SYSTEM puanı ≥3 mü?
3. 12+ kelimelik cümle var mı? (varsa böl)
4. Somut sayı ≥2, araç/dosya adı ≥1 mi?
5. Tek CTA mı, anahtar kelime tek ve net mi?
6. Her cümlenin panel etiketi var mı? ([P#]/[K5])
7. Sesli oku testi: bir nefeste okunamayan cümle kaldı mı?
