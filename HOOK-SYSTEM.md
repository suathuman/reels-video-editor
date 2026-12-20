# HOOK-SYSTEM.md — İlk 3 Saniyenin Sistemi

Amaç: izleyicinin başparmağını durdurmak. Reels'te karar 0.8-1.5 sn içinde
verilir; hook başarısızsa videonun geri kalanının kalitesi ANLAMSIZDIR.
Bu dosya hook seçimi, üretimi ve görsel kurulumunu tanımlar. Değerler bağlayıcı.

═══════════════════════════════════════════
1. HOOK'UN YETKİLERİ
═══════════════════════════════════════════
- Hook, videonun KRONOLOJİSİNİ BOZMA yetkisine sahiptir: en çarpıcı cümle
  videonun ortasında/sonunda söylenmişse hook olarak BAŞA taşınır
  (kesim planında bu taşıma "hook_lift" olarak işaretlenir).
- Hook, transcript'te hiç olmayan bir cümle OLAMAZ (senkron bozulur).
  Yeniden çekim önerilecekse script aşamasında önerilir.
- Hook süresi: 1.8 - 3.5 sn arası. 3.5 sn'de merak yaratılmadıysa hook
  başarısız kabul edilir.

═══════════════════════════════════════════
2. HOOK SEÇİM KRİTERLERİ (transcript'ten)
═══════════════════════════════════════════
Aday cümleler şu sinyallere göre puanlanır (her sinyal +1):
- Somut sayı içeriyor ("31 bin", "6 saat", "%90")
- Zıtlık/negasyon içeriyor ("kullanma", "yanlış", "kimse söylemiyor", "artık gerek yok")
- Sonuç bildiriyor, süreç değil ("ekibi kovdu", "kendi kendine hazırlıyor")
- İzleyiciye doğrudan hitap ("sen", "senin", soru formu)
- Merak boşluğu açıyor (nasıl'ı söylemeden ne'yi söylüyor)
- 12 kelimeden kısa
En yüksek puanlı cümle hook olur. Eşitlikte: sayı içeren > kısa olan.
Puanı 3'ün altındaysa → bölüm 3'teki formüllerle cümle YENİDEN kurulur ve
kullanıcıya "bu cümleyi çekim başına ekle" önerisi yapılır.

═══════════════════════════════════════════
3. HOOK FORMÜLLERİ (script yazımında)
═══════════════════════════════════════════
F1 SONUÇ-ÖNCE: "[Çarpıcı sonuç]. Nasıl yaptığımı gösteriyorum."
   → "Ayda 31 bin dolar, sıfır maaş. Sistemi gösteriyorum."
F2 NEGATİF EMİR: "[Herkesin yaptığı şey] yapmayı bırak."
   → "Claude'u arayüzden kullanmayı bırak."
F3 KAYIP UYARISI: "[Şunu bilmiyorsan] [şunu kaybediyorsun]."
   → "Bunu bilmiyorsan Claude'un %90'ını kullanmıyorsun."
F4 ZAMAN ŞOKU: "[Uzun süren iş] artık [kısa süre]."
   → "6 saatlik edit artık 4 dakika."
F5 SIR İFŞASI: "[Otorite/rakipler] bunu [saklıyor/kaçırdı]."
   → "Fable 5 geri döndü — çoğu kişi kaçırdı."
F6 KANIT-İDDİA: "[İnanılmaz iddia] + kanıtı ekranda."
   → "Tüm marketing ekibini Claude ile kurdum." (+ P1 paneli kanıt gösterir)
Kural: bir haftalık içerik planında aynı formül en fazla 2 kez kullanılır.

═══════════════════════════════════════════
4. GÖRSEL HOOK KURULUMU (0-3.5 sn)
═══════════════════════════════════════════
- ÜST PANEL: ilk frame'den itibaren DOLU olmak zorunda. Açılış paneli
  P1 (piksel başlık) veya P2/P6 (konu nesnesi). Boş panel = ölü ilk frame.
- HOOK BANDI (K3): frame 0-9'da girer (M2 kuralı), hook cümlesinin
  yazılı versiyonunu taşır — ama BİREBİR aynı kelimelerle değil,
  kısaltılmış vurucu haliyle (konuşma: "Eğer Claude'u arayüzden bu
  şekilde kullanıyorsan..." → bant: "Claude'u yanlış kullanıyorsun.")
- İLK FRAME kuralları (kapak değeri taşır):
  - Konuşmacının yüzü net, gözler kameraya bakıyor VEYA panele işaret ediyor
  - Caption ilk kelime grubuyla hazır (boş caption alanı yasak)
  - Hareket halinde başla: ilk frame'de bir şey ZATEN hareket ediyor
    olmalı (panel Ken Burns'ü, cursor blink) — statik ilk frame kaydırılır.
- SES: video sessizle AÇILMAZ. İlk 100ms içinde konuşma başlar; ham
  çekimde baştaki nefes/boşluk hook_lift ile temizlenir.

═══════════════════════════════════════════
5. AÇIK DÖNGÜ & RE-HOOK
═══════════════════════════════════════════
- Hook'ta açılan merak SONA KADAR tam kapatılmaz; %70'i 2. bölümde,
  kalanı CTA öncesi kapanır.
- RE-HOOK kuralı: 20 sn'yi geçen videolarda 12-18 sn arasına bir mini
  merak tazeleme cümlesi yerleştirilir ("asıl numara şimdi geliyor",
  "ama bir sorun var"). Transcript'te varsa öne çekilir; yoksa script
  aşamasında eklenmesi zorunludur.
- Sayı vaadi verildiyse ("3 adımda") adımlar caption'da numaralandırılır —
  izleyici ilerlemeyi görür, drop düşer.

═══════════════════════════════════════════
6. HOOK SELF-EVAL
═══════════════════════════════════════════
1. İlk 1.0 sn'de görsel + işitsel + yazılı üç kanal da aktif mi?
2. Hook cümlesi 3.5 sn içinde bitiyor mu?
3. Bant metni konuşmanın kopyası değil, damıtılmış hali mi?
4. Hook'un cevabı ilk 5 saniyede tamamen veriliyor mu? (veriliyorsa HATA —
   merak boşluğu ölmüş)
5. İlk frame kapak olarak kullanılabilir mi? (yüz + panel + caption üçlüsü)
