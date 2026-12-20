# TOOLING: araçlar ve kurulum durumu

Son güncelleme: 2026-12-16. **Oturumu yeniden başlattıktan sonra buradan devam et:** FAZ 2 tamam, plan
`docs/ROADMAP.md` içinde. FAZ 3'e (yeni geliştirme) kullanıcı planı onaylamadan geçme. FAZ 3'te her adım ayrı commit;
önce bir başlangıç commit'i gerekir (`pipeline/`, `remotion/`, `docs/` henüz git'te değil) ve bunun için onay bekleniyor.

## Kuruldu ve kontrol edildi

| Araç | Nerede | Ne için |
|---|---|---|
| remotion, hyperframes, superpowers, ui-design, motion-design, ui-ux-pro-max (plugin) | kullanıcı kapsamı | `claude plugin list` hepsini "enabled" gösteriyor. Yeni oturumda yüklenir |
| ffmpeg-skill 4.40.16 | `~/.claude/skills/` (ayrıca `~/.agents/skills/`) | Yerel ffmpeg araçları |
| auto-editor 31.12.0 | `~/.local/bin/auto-editor` + 5 skill (proje) | Sessizlik kesimi. Karşılaştırma ve yedek |
| emilkowalski/skills (22 skill) | proje `.claude/skills/` | Animasyon kuralları |
| impeccable | proje `.claude/skills/` ve `.claude/agents/` | Uygulama arayüzü. Hook'lar kapalı |
| video-use (upstream) | `~/tools/video-use`, `~/.claude/skills/video-use` bağlantısı | Sadece referans |
| kinocut 2.4.0, playwright (MCP) | bu proje, local kapsam | `claude mcp list`: ikisi de Connected |
| 8 ajan | `.claude/agents/` | python-pro, typescript-pro, code-reviewer, performance-engineer, debugger, test-automator, ui-designer, product-manager |

Context7 MCP zaten bağlı. OAuth'lu sürüm istenirse kullanıcı çalıştırır: `npx ctx7 setup --claude`

## Bilerek farklı yapılanlar

- **auto-editor `brew` ile kurulmadı.** `brew install auto-editor` ffmpeg'i 8.1 → 9.1 ve 23 paketi daha yükseltecekti.
  Aynı kurulum sayfasındaki resmi ikili dosya kullanıldı, SHA-256 doğrulandı.
- **ffmpeg-skill `--no-ffmpeg` ile kuruldu**, sistemdeki ffmpeg'e dokunmasın diye. Bu ffmpeg'de `drawtext`, `subtitles`,
  `vidstab*`, `zscale` yok; o skill'in bu filtreleri isteyen araçları çalışmaz. Bizim pipeline bunları kullanmıyor.
- **Impeccable `--no-hooks` ile kuruldu**, her dosya düzenlemesinde araya girmesin diye.
  **Yan etki:** kurulum, proje dışına da yazdı: `~/.impeccable/` ve Chrome, Edge, Brave, Chromium için
  `NativeMessagingHosts/style.impeccable.browser.json`. Bu kayıt, Impeccable tarayıcı eklentisinin yerel programla
  konuşmasına izin verir. Chrome'da eklenti bulunmadı; eklenti yokken kayıt bir şey yapmaz. Kullanıcı karar verecek.
- **superpowers her oturumun başında hook çalıştırır** (SessionStart) ve kullanıcı kapsamında olduğu için diğer projelerde ve
  `claude -p` ile çalışan otomatik görevlerde de yüklenir. Kapatmak için: `claude plugin disable superpowers@claude-plugins-official`.
- **Ajanlar:** Python (pipeline) ve TypeScript (Remotion) birlikte kullanıldığı için ikisi de indirildi. Var olmayan
  "context-manager" ajanına mesaj gönderen satırlar ve "Communication Protocol" bölümü çıkarıldı.

## Aynı adda iki kopyası olanlar

- **video-use:** pipeline PROJEDEKİ kopyayı kullanır (`.venv` ve anahtar orada). `~/tools` kopyası referanstır.
- **hyperframes, remotion, ui-ux-pro-max:** hem eski skill hem yeni plugin var. Hiçbir şey silinmedi. Yanlış olan seçilirse
  `claude plugin disable <ad>` ile plugin kapatılır.

## Geri alma

Kurulum öncesi yedek (ayarlar ve bütün kullanıcı skill'leri): `~/.claude/backups/tooling-20261215-235717/`.
Plugin: `claude plugin uninstall <ad>` · MCP: `claude mcp remove kinocut` / `playwright`.

## İncelenen depolar (kurulmadı)

| Depo | Lisans | Karar |
|---|---|---|
| faster-whisper, silero-vad, mediapipe | MIT / MIT / Apache-2.0 | Zaten kurulu ve kullanılıyor |
| whisperX | BSD-2 | Önce ölç (ROADMAP 8). Senkron hatasının sebebi transkripsiyon değil kesimdi |
| PySceneDetect | BSD-3 | Tek çekimlik konuşma videosunda işi yok. Uzun ve çok çekimli video gelirse |
| openshorts | MIT | En değerli referans: `hook_placement.py` (hook'u yüzden uzak tutma), `hook_grounding.py` (hook'u ekranda görünene göre yazma), kuyruk ayrımı |
| video-use | MIT | Planı onaylatma akışı. Bizde `cut_report.md` + `revise.py` |
| template-tiktok | Remotion lisansı | Sadece referans. Bizde karşılığı var (`SeamCaption`) |
| chrislema/videoeditor | **lisans dosyası yok** | Kod kopyalanamaz. Yalnız iş akışı fikri |
| captacity | MIT | Bizdekinden basit, gerek yok |
