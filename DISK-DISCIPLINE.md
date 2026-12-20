# Disk Disiplini — sonraki videolar nasıl yapılmalı

**Neden var:** 2026-08-31'de proje **23 GB**'a şişmişti; teslim edilen iş ise toplam
**276 MB**'lık 7 videoydu. Yani diskin %98'i çöptü. Bu dosya, aynı şeyin tekrar
olmaması için her yeni işte uygulanacak kuralları tutar.

## 23 GB nereye gitmişti

| Sebep | Boyut | Kök neden |
|---|---|---|
| `.git/objects` | 8.1 G | `dji videos/` **.gitignore'da değildi** → `git add` ham MOV'ları objelere yazdı. Commit edilmemişti bile, ulaşılamaz çöp olarak duruyordu. |
| Ham MOV çift kopya | 5.3 G | `dji videos/video9.MOV` ile `projects/<job>/raw/video9.MOV` **bayt bayt aynıydı** — intake kopyalıyor, orijinal de duruyor. |
| Ara render'lar | ~2 G | İş başına aynı ~35 MB videonun 7-9 kopyası: `base → cut → enhanced → beautified → graded → gazed → gazed_h264 → clean` + `clips_graded/` segmentleri. |
| `remotion/public/<job>/` | ~250 M | `clean.mp4`'ün 3. kopyası. |

Tek bir iş için: **32 MB final** üretmek ~**900 MB** disk tüketiyordu.

## Kurallar — her yeni işte uygula

### 1. Video asla git'e girmez
`.gitignore` artık `*.MOV / *.mov / *.mp4 / *.MP4 / dji videos/ / outputs/ /
remotion/public/*/` içeriyor. Yeni bir medya klasörü eklersen **önce ignore'a ekle**.
Kontrol: `git status --porcelain | grep -iE '\.(mov|mp4)$'` → boş dönmeli.

Şişmişse: `git reflog expire --expire=now --all && git gc --prune=now`
(commit geçmişine dokunmaz; sadece ulaşılamaz objeleri atar — 8.1 G → 11 MB yaptı).

### 2. Ham çekim tek kopya
Intake ham dosyayı **kopyalama, taşı** (`mv`) — ya da aynı diskteyse hardlink kur:
```bash
ln "dji videos/video11.MOV" projects/<job>/raw/video11.MOV   # 0 ekstra byte
```
Aynı şey `remotion/public/<job>/clean.mp4` için de geçerli:
```bash
ln projects/<job>/raw/edit/clean.mp4 remotion/public/<job>/clean.mp4
```

### 3. İş bitince ara dosyaları buda
```bash
python3.12 pipeline/cleanup_job.py <job> --dry-run   # önce gör
python3.12 pipeline/cleanup_job.py <job>             # ara render'ları sil (~200 M/iş)
python3.12 pipeline/cleanup_job.py <job> --drop-raw  # ham MOV'u da sil (SADECE yedeklendiyse)
```
Script şunları **asla** silmez: `clean.mp4`, `edl.json`, `word_timings.json`,
`package.json`, `job.json`, transkriptler, `outputs/` teslimler, carousel slaytları.

### 4. Bir işi yeniden render etmek için sadece 3 şey lazım
`clean.mp4` + `package.json` + `word_timings.json`. Gerisi (base/cut/enhanced/
beautified/graded/gazed) **ara üründür, silinebilir** — gerekirse ham MOV'dan
`edl.json` ile yeniden üretilir.
```bash
cd remotion && npx remotion render SplitScreenReel ../outputs/<job>.final.mp4 \
  --props=../projects/<job>/package.json
```

### 5. Teslim edilen iş Mac'te birikmez
Video yayınlandıktan sonra: AirDrop/harici diske al → `outputs/<job>.final.mp4`'ü sil.
`projects/<job>/` altındaki **JSON'lar kalsın** (1.2 MB, işin tarifi — bedava sigorta).

### 6. Aylık kontrol
```bash
du -sh .git projects outputs remotion "dji videos" 2>/dev/null | sort -rh
df -h / | tail -1
```
`.git` 100 MB'ı geçtiyse → kural 1. Boş alan 20 GB'ın altına indiyse → kural 3 + 5.

## Hedef bütçe
| Kalem | Üst sınır |
|---|---|
| `.git` | 100 MB |
| Aktif iş başına `projects/<job>/` | 400 MB (ham dahil), iş bittikten sonra 60 MB |
| `outputs/` | teslim edilmemiş iş sayısı × 45 MB |
| Toplam proje | **< 3 GB** |
