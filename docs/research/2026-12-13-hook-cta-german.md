# Hook- & CTA-Report (DE/DACH): talking-head Reels on AI tools, Claude Code, automation, ads, freelancing

Date: 2026-12-13 · Read-only research. Only this file was written.
Builds on `docs/research/2026-12-13-edit-craft-research.md` (hook-band visuals, CTA timing, loops, pacing, safe zones), which this report doesn't repeat, and uses the same evidence legend:

- **[P]** primary source (platform doc, standards body, peer-reviewed paper) that I fetched or quoted
- **[C]** third-party consensus or reporting, where the primary page wasn't retrievable
- **[D]** my own derivation from this codebase or data
- **[OP]** editorial opinion or craft judgment, with no data behind it
- **[HOUSE]** this project's own rule (HOOK-/SCRIPT-SYSTEM) with no external evidence

Provenance: every template and rewrite below is my own wording, built from generic, widely published technique names. None is modelled on a specific creator's lines. Rewrites use only facts that appear in that job's own `full_script`.

---

## 0. Codebase facts that change how `hook_text` must be written (read first)

1. **`hook_text` is the on-screen hook band, not the spoken line.** `SplitScreenReel.tsx:117` renders `<HookBand text={pkg.hook_text}>`. If `--hook-text` is omitted, `package_generator.py:254` falls back to `first_sentence(script)`. So all 10 jobs currently show a full spoken sentence (14–20 words, 70–127 chars) as the band. The edit-craft report's spec for the band is **3–7 words, ≤ 32 chars** [D]. HOOK-SYSTEM §4 says the band must be "kısaltılmış vurucu hali", a distilled version and not a copy. **Every current `hook_text` violates both.**
2. **Duplicate check.** `hookDuplicateUntilSec()` hides the seam captions while the band is up if ≥ 60 % of the spoken words match the band. A verbatim band therefore removes the caption channel for 3–4.6 s. A distilled band keeps captions running underneath, so both channels are active, which is what HOOK-SYSTEM §6.1 asks for.
3. **The band highlights only digits, `€` and `%`** (`/\d|€|%/`). The spoken script spells numbers out ("neunzehntausend", which SCRIPT-SYSTEM §5 requires for ASR). **`hook_text` must use digits** ("19.000 €"), otherwise the number highlight never fires.
4. **Non-breaking spaces are lost in the band.** HookBand splits on `/\s+/` (JS `\s` includes U+00A0) and re-joins with a normal space. So `19.000 €` can still break between the number and `€`. Fix: split on `/[ \t\n]+/` only. **Anton has no U+202F** (narrow NBSP; Inter does), so use U+00A0 in band text.
5. **Fonts are fine for German.** Anton, Inter, JetBrains Mono and Pixelify all contain ä ö ü Ä Ö Ü ß **ẞ** € „ “ ‚ ‘ – (checked with fontTools). But CSS `text-transform: uppercase` and JS `toUpperCase()` turn ß into **SS**, never ẞ. Four components use uppercase transforms (`InstaPost`, `ConceptBeats`, `UIScreenshotPanel`, `ObjectShowcasePanel`).
6. **No `lang="de"` and no `hyphens` anywhere in `remotion/src`.** The browser therefore never auto-hyphenates long compounds (§4.1).
7. **Real hook durations are 4.3–9.0 s, against HOOK-SYSTEM's 1.8–3.5 s** [D, measured from `word_timings.json`]. Total video lengths are **42–73 s**, against SCRIPT-SYSTEM's 25–45 s target.
8. **CTA state across the 10 jobs:**
   - 4 have `cta_text` (FLOW, KALT, VIDEO, WEBSEITE). 6 have `cta_text: None`.
   - In 3 of those 6 the spoken CTA is **"Folgt mir"**, which is ihr/plural form inside an otherwise du-form script. It should be "Folg mir".
   - `webseite-19k`: on-screen "unter **das** Video" vs spoken "unter **dem** Video". The dative "unter dem Video" is correct.

---

## 1. The 10 existing hooks, scored with the HOOK-SYSTEM §2 rubric

Signals (+1 each): **N** concrete number · **K** negation or contrast · **E** result, not process · **D** direct address (du, imperative, question) · **G** curiosity gap · **S** under 12 words.
"Whole" scores the current `hook_text`. "S1" scores its first sentence alone. Spelled-out numbers count as N.

| # | Job | Current hook_text (abridged) | Words / spoken s | N | K | E | D | G | S | Whole | S1 | Formula |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | content-system-im-schlaf | "Ich hab ein System gebaut, das Content produziert, während ich schlafe. ganz ohne Werbebudget." | 14 / 6.8 | 0 | 1 | 1 | 0 | 1 | 0 | **3** | 3 | F1 result-first (without the "here's how") |
| 2 | drei-rollen-claude-code | "Die meisten lassen Claude Code eine App bauen und wundern sich, warum sie nach zwei Tagen auseinanderfällt." | 17 / 6.8 | 1 | 1 | 1 | 0 | 1 | 0 | **4** | 4 | Mistake callout ("Die meisten…") |
| 3 | hook-cpc-ads | "Die Werbebudget verbrennt in den ersten drei Sekunden – und die meisten merken es nicht mal." | 15 / ~5.6 | 1 | 1 | 1 | 0 | 1 | 0 | **4** | 4 | F3 loss warning / stakes-first |
| 4 | kalte-akquise-vor-ads | "Bevor du auch nur einen Euro in Meta Ads steckst, mach genau das hier." | 14 / 4.8 | 1 | 0 | 0 | 1 | 1 | 0 | **3** | 3 | "Before you X, do this" (deictic tease) |
| 5 | produktvideo-5szenen | "Für ein einziges Produktvideo zahlst du eine Agentur oft mehrere hundert Euro. Dabei brauchst du dafür heute keine Kamera mehr." | 20 / 7.8 | 1 | 1 | 1 | 1 | 1 | 0 | **5** | 3 | F3 cost frame + contrast |
| 6 | skill-datei-automation | "Die meisten machen dieselbe Arbeit jeden Tag von Hand. Dabei kannst du sie einmal beschreiben und danach nie wieder anfassen." | 20 / 7.2 | 0 | 1 | 1 | 1 | 1 | 0 | **4** | 2 | Mistake callout + promise |
| 7 | skill-datei-v2 | "Die Leute glauben, sie brauchen zehn Tools und ein ganzes Team. In Wirklichkeit reicht nur eine einzige Datei." | 18 / 7.3 | 1 | 1 | 1 | 0 | 1 | 0 | **4** | 2 | Myth → reality (contrarian) |
| 8 | stitch-design-bridge | "Claude Code kann programmieren wie ein Senior Entwickler, aber beim Design scheitert es fast immer." | 15 / 5.6 | 0 | 1 | 1 | 0 | 1 | 0 | **3** | 3 | Contrast ("kann X, aber Y") |
| 9 | trustmrr-saas-ideen | "Du musst nie wieder raten, welche App-Idee wirklich Geld bringt. Es gibt eine Seite, die dir echte Umsätze zeigt." | 19 / 9.0* | 0 | 1 | 1 | 1 | 1 | 0 | **4** | **5** | F2-adjacent ("nie wieder") + tool reveal |
| 10 | webseite-19k-agentur | "Ein Agentur wollte neunzehntausend Euro für eine Webseite. Ich hab dieselbe für zwanzig Euro gebaut." | 15 / 6.9 | 1 | 1 | 1 | 0 | 1 | 0 | **4** | 3 | F1 + F6 proof-claim (price contrast) |

\* trustmrr: the second sentence of `hook_text` is a paraphrase and isn't spoken (the script says "Es gibt eine Seite namens Trust MRR…"). That's fine for a band, but it shows the field is already being treated as band text.

### Cross-cutting findings [D]

- **No hook scores the S point** (all 14–20 words). Spoken hooks run 4.8–9.0 s. The rubric's ≤ 3.5 s is met by no job (the closest first sentences: skill-datei-automation 3.3 s, webseite 3.8 s).
- **D (direct address) is missing in 6 of 10.** "Die meisten…" or "Die Leute…" opens 4 of 10 hooks (#2, #3, #6, #7). It is also a phrase the creator repeats inside bodies (#4, #5, #8, #9). Within his own catalogue it is becoming a tic [OP].
- **Formula spread:** no F4 (time shock) or F5 (secret reveal) hook exists, even though #6's script contains a ready-made F4 sentence.
- **Grammar/ASR defects in current `hook_text`:**
  - #3 "Die Werbebudget" → "Dein Werbebudget". This also adds the D point.
  - #5 "zahlst du eine Agentur" → "einer Agentur" (dative). The `full_script` already has "einer".
  - #10 "Ein Agentur" → "Eine Agentur".
  - #1 lowercase "ganz" fragment.
  - #8 "Senior Entwickler" → "Senior-Entwickler" (Durchkopplung, §4.1).
  - From text alone I can't tell whether these were spoken or are ASR mis-hearings. Check the audio. If the band text is rewritten (below), it no longer matters on screen.
- **Truthfulness check (hook-frameworks checklist, "no bait-and-switch"):**
  - #10 "dieselbe" (the identical site) is a strong claim. "So eine" or "eine vergleichbare" is safer if the sites aren't identical.
  - #1 "ohne Werbebudget" doesn't match the payoff, which is automation, not ad spend.

### Rewrites, two tiers per job

- **A. Band text (`hook_text`)**: usable now, no re-record. 3–7 words, ≤ 32 chars, digits.
- **B. Spoken hook**: either a `hook_lift` (a sentence the speaker actually said, moved to the front; HOOK-SYSTEM §1), or **[re-record]**, a new sentence built only from facts in that script.

**1 · content-system-im-schlaf**
- A: `3 Apps. 1 Klick. Täglich Posts.` (31 chars)
- B lift: "Ich klicke nur einmal, dann läuft alles allein." (8 words; E+G+S = 3. Strong as a re-hook too.)
- B [re-record]: "Drei Apps, ein Klick – und jeden Tag geht ein Post raus." (N+E+G+S = 4. "ohne dass ich davor sitze" could be added as the K point.)

**2 · drei-rollen-claude-code**
- A: `1 Prompt? Du brauchst 3 Rollen.` (31 chars)
- B lift: "So habe ich letzte Woche eine App in einem Nachmittag fertig gehabt." It needs "So", so it only works after the reveal. Not a good lift; keep it as payoff.
- B [re-record, F2]: "Gib Claude Code nicht einen Prompt. Gib ihm drei Rollen." (10 words; N+K+D+G+S = 5. Deliberate anaphora "Gib…", once per video is allowed.)

**3 · hook-cpc-ads**
- A: `Dein Budget stirbt in 3 Sekunden` (32 chars)
- Note: `package_v2.json` lifted "Genau die Anzeigen, die so starten, haben bei mir den niedrigsten Klickpreis." The word "so" refers back to something not yet said, so it fails the checklist item "works as a sentence on its own" [OP]. Keep v1's spoken opening, fixed to "Dein Werbebudget…".
- B [re-record]: "Unter fünfzig Prozent Haltezeit nach drei Sekunden? Dann ist deine Kampagne tot." (12 words; N+K+E+D+G = 5. Facts from the script: 50 %, 3 s, "Kampagne ist tot".)

**4 · kalte-akquise-vor-ads**
- A: `Erst 20 Nachrichten. Dann Ads.` (30 chars)
- B [re-record, F2]: "Steck keinen Euro in Meta Ads, bevor zwanzig Leute geantwortet haben." (11 words; N+K+D+G+S = 5. Replaces the vague "mach genau das hier".)

**5 · produktvideo-5szenen**
- A: `Produktvideo ohne Kamera` (24 chars) or `5 Szenen × 6 Sek. = 30 Sek.`
- B [re-record]: "Fünf Szenen, je sechs Sekunden – so entsteht ein Produktvideo ohne Kamera." (12 words; N+K+E+G = 4. "Agentur, mehrere hundert Euro" can follow as the tension line.)

**6 · skill-datei-automation**
- A: `2 Stunden → 1 Befehl` (20 chars)
- B lift (F4 time shock, in the script): "Was vorher zwei Stunden gedauert hat, läuft jetzt in einem Durchgang durch." (12 words; N+K+E+G = 4. The best liftable line in the whole set.)
- B [re-record]: "Zwei Stunden Arbeit – heute ein einziger Befehl." (8 words; N+K+E+G+S = 5.)

**7 · skill-datei-v2**
- A: `10 Tools? 1 Datei reicht.` (25 chars)
- B [re-record, du-form]: "Du brauchst keine zehn Tools. Dir reicht eine einzige Datei." (10 words; N+K+E+D+G+S = **6/6**.)

**8 · stitch-design-bridge**
- A: `Code: top. Design: 2012.` (24 chars)
- B lift: "Die Logik sitzt, doch die Webseite sieht aus wie aus 2012." (11 words; N+K+E+G+S = **5**. Clearly the strongest sentence in this script, and it's already said.)
- B [re-record]: "Deine Claude-Code-Webseite sieht aus wie 2012? Dann fehlt ein Tool davor." (N+K+D+G = 4+; S at exactly 11 words.)

**9 · trustmrr-saas-ideen**
- A: `Echte App-Umsätze – verifiziert` (31 chars)
- B: keep the first sentence (score 5, 4.3 s). Cut the second sentence from the hook.
- [re-record] alternative: "Manche Apps machen ein paar hundert Euro im Monat, andere fünfstellig." (N+K+E+G = 4; facts from the script.)

**10 · webseite-19k-agentur**
- A: `19.000 € vs. 20 €` (17 chars; both numbers get the highlight colour)
- B: keep. First sentence fixed to "Eine Agentur wollte neunzehntausend Euro für eine Webseite." Then "Ich hab so eine für zwanzig Euro gebaut." (Safer than "dieselbe" unless the sites really are identical.)

---

## 2. German hook phrase bank (du-form, DACH-neutral)

Conventions: `[X]` = slot. ⚠️ = overused or cliché in German short-form content [OP: my judgment from general familiarity with German social copy, not measured]. ✅ = fresher alternative. Numbers in **spoken** templates are spelled out; band versions use digits.

### F1 Result-first ("[result]. Here's how.")
1. "[Ergebnis] – mit [Werkzeug] und ohne [erwarteter Aufwand]."
2. "Seit [Zeitpunkt] macht [System] [Aufgabe] für mich."
3. "[Zahl] [Einheit] in [Zeitraum]. So sieht das System dahinter aus."
4. "Das hier hat [Werkzeug] in [Zeit] gebaut." (with proof panel)
5. "Mein [Prozess] läuft inzwischen ohne mich."
6. "[Vorher-Zustand] war gestern – heute: [Nachher-Zustand]."
7. ⚠️ "Ich zeig dir, wie ich [X] mache" (process-first, announces instead of hooking) → ✅ "[X] ist erledigt, bevor ich den Laptop aufklappe."
8. ⚠️ "Das hat mein Leben verändert" → ✅ name the concrete change ("…spart mir jeden Montag zwei Stunden").

### F2 Negative command
1. "Gib [Tool] nicht [übliche Eingabe]. Gib ihm [bessere Eingabe]."
2. "Lass [Tool] nicht alles allein machen."
3. "Steck keinen Euro in [Kanal], bevor [Bedingung]."
4. "Schreib nie wieder [Routinetext] von Hand."
5. "Fang nicht mit [üblicher erster Schritt] an. Fang mit [besserer Schritt] an."
6. "Kauf kein [Tool/Kurs], bis du [X] ausprobiert hast."
7. ⚠️ "Hör auf, [X] zu machen!" (the most-used German opener of this type) → ✅ "Lass [X] weg" / "Streich [X]" / "[X] kannst du dir sparen."
8. ⚠️ "Mach diesen Fehler nicht!" (no content) → ✅ name the mistake: "Ein Prompt für alles – genau daran scheitert's."

### F3 Loss warning
1. "Wenn du [X] nicht kennst, zahlst du [konkreter Verlust]."
2. "Ohne [X] verschenkst du [Zahl] [Einheit] pro [Zeitraum]."
3. "Dein [Budget/Zeit] verschwindet in [Stelle] – und du siehst es nicht."
4. "Jeder [Einheit], den du [falsch machst], kostet dich [Y]."
5. "[Zahl] von [Zahl] [Dingen] scheitern an derselben Stelle."
6. "Das Teure an [X] ist nicht [offensichtlicher Kostenpunkt]."
7. ⚠️ "Du verlierst gerade bares Geld!" (alarmist, vague) → ✅ quantify: "Unter fünfzig Prozent Haltezeit zahlst du für Klicks, die nie kommen."

### F4 Time shock
1. "[Langer Prozess] – früher [lange Zeit], heute [kurze Zeit]."
2. "Was [Zeit] gedauert hat, ist jetzt ein Befehl."
3. "[Aufgabe] in [Zeit] statt [Zeit]."
4. "Eine Webseite an einem Nachmittag. Ohne Agentur."
5. "Von [Zeit] auf [Zeit]: so hab ich [Prozess] umgebaut."
6. ⚠️ "In nur 5 Minuten!" (ad-speak; "nur" sounds salesy in DACH) → ✅ "In fünf Minuten. Ich hab mitgestoppt."

### F5 Secret reveal / overlooked
1. "Die meisten übersehen eine Einstellung in [Tool]."
2. "[Tool] kann [Fähigkeit] – das steht nur nirgends groß."
3. "Die dritte [Rolle/Stufe] nutzt fast keiner."
4. "Agenturen verdienen an [X] – du brauchst es nicht."
5. "Es gibt eine Seite, auf der [ungewöhnliche Information] öffentlich ist."
6. ⚠️ "Niemand redet darüber" / "Das will dir keiner sagen" (heavily overused, and usually false) → ✅ "Das steht in keiner Anleitung" / "Hab ich erst nach [Zeit] gemerkt."
7. ⚠️ "Geheimtipp" / "Dieser Trick" (the creator's own scripts use "Der Trick ist" in 4 of 10) → ✅ name the mechanism: "Eine Datei. Mehr ist es nicht."

### F6 Proof claim (claim + proof on screen)
1. "Diese Webseite hat [Betrag] gekostet." (proof panel shows the site)
2. "Dieses Video hat kein Mensch geschnitten." (only if true)
3. "[Zahl] Posts, null Handarbeit – hier ist der Ablauf."
4. "Das hier läuft seit [Zeit] ohne mich."
5. "[Konkurrenzangebot] wollte [Betrag]. Ich hab [Betrag] bezahlt."
6. ⚠️ "Glaub mir, das funktioniert" (claim without proof) → ✅ "Schau auf den Bildschirm, nicht auf mich."

### Additional patterns with evidence or wide documented use

**Myth → reality (contrarian).** Rooted in information-gap curiosity, an expectation violation [P Loewenstein 1994].
1. "Du brauchst keine [großes Ding]. Dir reicht [kleines Ding]."
2. "Alle denken, [X] liegt an [A]. Es liegt an [B]."
3. "[Tool] ist nicht das Problem. [Prozess] ist es."
4. "Mehr [Budget/Zeit] hilft nicht. [Struktur] hilft."
5. ⚠️ "Alles, was du über [X] weißt, ist falsch" → ✅ a specific A-vs-B claim.

**Specific-number list** (numbered promise; HOOK-SYSTEM §5 shows the steps on screen)
1. "Drei Rollen, und Claude Code baut kein Chaos mehr."
2. "Fünf Szenen à sechs Sekunden – das ist das ganze Rezept."
3. "Zwei Zahlen entscheiden, ob deine Anzeige lebt."
4. "Eine Zahl schau ich mir bei jeder Anzeige zuerst an."
5. ⚠️ "Top 5 Tools, die du kennen musst" (listicle cliché, "musst" is pushy) → ✅ "Fünf Szenen" style: a number tied to a method, not a ranking.

**Sharp direct question.** It only works if the viewer is already asking it (hook-frameworks #5) [OP].
1. "Warum fällt deine KI-App nach zwei Tagen auseinander?"
2. "Woher weißt du, ob deine App-Idee Geld bringt – bevor du sie baust?"
3. "Was kostet dich eine Agentur wirklich?"
4. ⚠️ "Wusstest du, dass…?" (school-quiz feel) → ✅ state the fact directly.

**Comparison / price anchor** (anchoring effect: the first number frames how the second is judged; a classic, widely replicated bias [C])
1. "[Anbieter-Typ]: [hoher Betrag]. Ich: [niedriger Betrag]."
2. "[Option A] oder [Option B]? Ich hab beides getestet."
3. "Gleiches Ergebnis, [Faktor]-mal günstiger."

**Mini-story / experiment** ("ich hab getestet": personal first person, credible in DACH)
1. "Ich hab [Zahl] Leute angeschrieben, bevor ich einen Euro ausgegeben hab."
2. "Ich hab [Tool] eine Woche lang [Aufgabe] machen lassen."
3. "Letzte Woche: eine App an einem Nachmittag. So lief's."

### Tone notes for DACH [OP]

- Calm and declarative beats hype. Exclamation marks, "krass", "Wahnsinn", "Game-Changer", "das ändert ALLES", "Leute!" and English hype ("insane") read as US imports or salesy, and against the guide's "kein Influencer-Brüllton".
- Avoid Germany-only colloquialisms if Austrian or Swiss viewers matter: "Digga", "Moin", "Alter" as an interjection, "lecker" in a non-food sense. Neutral Standard German works across DACH. Swiss viewers write and expect **ss for ß** (§4.2). In Austria the lexicon differs ("Jänner", "heuer"), but none of it is relevant to these topics.
- "Wusstest du…", "Warte bis zum Ende" and "Lass ein Like da" are dead patterns. SCRIPT-SYSTEM already bans the last one.

---

## 3. German CTA research: comment-keyword → DM

### 3.1 How comment-to-DM automation works (general)

- **Mechanism [P].** Tools such as ManyChat, InstantDM and similar subscribe to Instagram's `comments` webhook through the official Instagram Platform API. When a comment matches a keyword, the tool sends a **Private Reply**, a DM tied to that comment.
- **Meta's limits** (Instagram Platform docs, fetched):
  - "Only one message can be sent to the commenter."
  - It must be sent "within 7 days of the comment".
  - Further messages are allowed only after the person responds, inside the 24-hour messaging window.
  - Source: developers.facebook.com/docs/instagram-platform/private-replies/
- **Keyword matching [C, ManyChat help and community].**
  - **Case-insensitive.**
  - ManyChat comment triggers have **no exact-match mode**. They match by "contains", which is substring-based (a moderator's example: "abhi" contains "hi"). The fix is exclusion words; a "full word" option exists for some trigger types.
  - With several keywords or automations, only the first match fires.
  - Some competitors (e.g. InstantDM) offer an exact-match tick box.
  - **This is the same failure class as this project's `findWordWindow()` substring-collision bug.**

### 3.2 What Meta says about engagement bait and "comment X" CTAs

- **Facebook, 2017, primary (fetched, about.fb.com):**
  - Engagement bait "seeks to take advantage of our News Feed algorithm by boosting engagement in order to get greater reach."
  - Example: "LIKE this if you're an Aries!"
  - Updates: "we will be demoting comments which contain engagement bait" and "demoting videos which contain engagement bait in the audio".
  - Exceptions: "Posts that ask people for help, advice, or recommendations."
  - The "in the audio" part matters here: a **spoken** comment request is inside the scope Facebook describes.
- **Meta Transparency Center, Content Distribution Guidelines, "Engagement bait":** the page exists, but only its title was retrievable (JS-rendered). **Primary text not retrievable, nothing quoted.** Search snippets say Meta demotes accounts that repeatedly share engagement bait [C].
- **Instagram "Empfehlungen und Originalität" (creators.instagram.com, fetched, German):**
  - Content "den Nutzer*innen allgemein als unerwünscht melden, wie Clickbait oder Engagement-Baiting" is low-quality and not recommended.
  - Repeated violations mean "kann das Konto für eine gewisse Zeit von Empfehlungen ausgeschlossen werden".
  - Non-recommended content can still reach followers [P].
- **Instagram, late May 2024** (video later deleted; transcript via Social Media Today, 2 Jun 2024) [C]:
  - "If we believe your content explicitly asks for engagement through shares, comments, tags, or other actions, then we won't recommend it."
  - Its explicit example: "**asking people to comment with a specific word, number, or emoji.**"
  - Open-ended questions are "fair game".
- **Instagram clarification, early June 2024** (Social Media Today, 5 Jun 2024) [C]:
  - "creators can still use 3rd party services such as ManyChat."
  - "Earnestly engaging with your audience in the comments and DMs to connect personally… is not considered to be engagement bait."
  - The test is intent: bait is when "the end goal is to simply maximize the quantity of engagements."
  - No change to the guidelines, and no disclosure of detection signals.

**Synthesis (honest version):**
- Keyword-to-DM is **allowed**, and the tooling is officially supported by the API.
- But Instagram itself has named "comment a specific word" as an **example** of what it may not recommend to non-followers. It then softened that to an intent test it doesn't define.
- There is no published magnitude for any penalty.
- So the realistic risk is **reduced non-follower (recommendation) reach**, not removal [C/OP].
- It grows when:
  - the delivered thing is thin or missing,
  - the CTA dominates the video (in the hook, repeated, on screen the whole time),
  - every video uses it.
- **Measure, don't guess:**
  - Compare the "non-followers reached" share and skip rate for keyword-CTA reels vs. "Folg mir" or no-CTA reels in Insights.
  - Use Trial Reels (shown to non-followers first) for A/B tests [C].

**Mitigations that follow from the stated intent test [D/OP]:**
- Always deliver a real, concrete asset: a script template, checklist, prompt file or setup guide. SCRIPT-SYSTEM already requires this.
- One spoken CTA, in the last 4–7 s only. Never in the hook. The on-screen CTA appears only from the CTA sentence onward, which the current `ctaStartFrame()` already does.
- Rotate CTA types across the week:
  - keyword DM,
  - **send/share** ("Schick das jemandem, der…", aligned with sends per reach [C, Mosseri 2025]),
  - follow for part 2,
  - an open question ("Welches Tool nutzt du dafür?", which Instagram called "fair game").
- Don't add "Kommentier auch, wenn…" style comment farming on top of the keyword.

### 3.3 Keyword choice

Audit of the 4 keywords in use [D]:

| Keyword | Problem under "contains" matching | Verdict |
|---|---|---|
| VIDEO | Fires on every "tolles Video" or "gutes Video!" comment; the topic is literally video | ❌ replace |
| FLOW | Substring of **Workflow**, a likely word in comments on an n8n video | ⚠️ replace, or exclude "workflow" |
| KALT | Inside "kalte", "eiskalt", "Kaltakquise", the topic's own vocabulary | ⚠️ |
| WEBSEITE | Topic word (false positives). Also misses spelling variants: Website (also Duden-valid), Webseiten, Web-Seite, typos | ❌ replace, or add variants |

**Rules for a good keyword:**
1. **One word, 4–8 letters**, easy to say and to spell from hearing alone. The viewer hears it before reading it.
2. **ASCII only: no ä/ö/ü/ß.** Swiss keyboards have no ß. People substitute ae/oe/ue or drop the dots, and phone autocorrect varies.
3. **Not a substring of a word likely in normal comments on that video**, and not the topic word itself. Check it against the video's own transcript and against common praise words (Video, danke, mega, Info, Link).
4. **Only one spelling.** Avoid words with variants (Webseite/Website, Skript/Script, Mail/E-Mail) and anglicisms that German speakers spell either way.
5. Case doesn't matter for matching (case-insensitive). **Show it in caps on screen** for salience. That's convention [OP], not a technical need.
6. Configure in the tool: whole-word matching where available, exclusion words, and at most 1–2 explicit spelling variants (e.g. `SKRIPT` + `SCRIPT`).
7. Prefer a keyword tied to the **deliverable**, not the topic: e.g. BAUPLAN, ABLAUF, VORLAGE, CHECK, SKRIPT (if "Script" is added as a variant), ROLLEN, SZENEN, STACK. Still check each against the transcript.

### 3.4 German CTA templates

**Keyword → DM** (du-form; one CTA; concrete deliverable; no begging):
1. "Schreib **[WORT]** in die Kommentare, dann schick ich dir [konkretes Ding] per DM."
2. "Kommentier **[WORT]** – ich schick dir [die Vorlage / den Ablauf] direkt ins Postfach."
3. "Willst du [das Skript / die Checkliste]? Ein Kommentar mit **[WORT]** reicht."
4. "Den kompletten Ablauf hab ich als [PDF/Datei] aufgeschrieben. **[WORT]** in die Kommentare, und er ist bei dir."
5. "[WORT] unter das Video – und du bekommst [X]." Grammar: "unter **das** Video schreiben" (direction, accusative) is correct; "unter **dem** Video" (location, dative) is correct with "steht/findest". The current `cta_text` "Schreib … unter das Video" is fine. The spoken "Schreib mir … unter dem Video" is colloquially accepted.

**Alternatives** (rotate):
- Send: "Schick das jemandem, der noch [Problem] hat."
- Follow + series: "**Folg mir** – im nächsten Video bau ich [X] von null auf." (singular "Folg", not "Folgt", to stay consistent with du)
- Save: "Speicher dir das für dein nächstes [Projekt]."
- Question: "Welches Tool nutzt du für [X]? Schreib's mir."

**Avoid:**
- "Link in Bio" (ban in SCRIPT-SYSTEM), "Vergiss nicht zu liken", "Lass ein Abo da".
- Stacked asks ("Like, kommentier und folg").
- "Sie" form.
- Promising a DM you can't send. Only 1 private reply is allowed per comment, within 7 days.

**`cta_text` format for the pipeline [D]:**
- The keyword must sit in quotes, because `ctaStartFrame()` extracts it with a regex on `"„“'`.
- Use German quotes „WORT“, or straight quotes. Mixed „WORT" also matches the regex.
- Match the spoken sentence (same keyword, same preposition case).
- Keep it at ≤ 1 line.

### 3.5 Legal note (not legal advice) [OP]

- The DM is user-initiated (a reply to the user's comment), which is the opposite of unsolicited messaging.
- The automation provider still processes commenters' data (GDPR/DSGVO). The tool's DPA and the creator's privacy notice should cover this.
- Price claims used as hooks ("19.000 € vs. 20 €") must be accurate. German unfair-competition law (UWG) treats misleading comparative claims strictly in a commercial context.

---

## 4. German-specific on-screen text rules

### 4.1 Compound words and line breaking

- **German compounds get long.** At the band's minimum 76 px Anton (~0.47 em per char), about 25 characters fit per line. At 104 px, about 18 [D, from `TYPE.hook`/`hookMin` and `fitSize`'s 0.47 ratio].
- **Rule:** no single word over 18 characters in `hook_text`, and none over 14 in seam captions. Rephrase ("Nachrichten für Kaltakquise", not "Kaltakquise-Nachrichten"), or break manually.
- **Durchkopplung** (Duden hyphen rule for multi-part compounds with a proper noun or English part): "Claude-Code-App", "Senior-Entwickler", "Meta-Ads-Kampagne", "n8n-Workflow", "Skill-Datei". Not "Claude Code App". The hyphens also give the browser legal break points.
- **No `hyphens: auto` today**, because there's no `lang="de"` in `remotion/src`.
  - If added, set `lang="de"` on the root and `hyphens: auto` only on body-size text. Verify by render: Chrome's hyphenation dictionaries in a headless build are an assumption, not verified here.
  - **Never auto-hyphenate the hook band.** Use manual breaks or a soft hyphen (U+00AD) at a morpheme boundary.
- **Break at the Fuge (morpheme joint), not mid-syllable:** "Werbe-|budget", "Produkt-|video", not "Werb-|ebudget" [OP, standard typesetting practice].
- **Don't split proper names, numbers and their units.** Use a NBSP: "19.000 €", "3 Sek.", "50 %". Fix the HookBand split regex first (§0.4).

### 4.2 Umlauts and ß in caps

- Fonts in `remotion/public/fonts/` all cover ÄÖÜäöü ß ẞ € and German quotes [D, fontTools].
- **ẞ vs SS:**
  - Since 2017 the Rat für deutsche Rechtschreibung permits capital **ẞ** *alongside* **SS** in all-caps (§25 E3: "STRAẞE – STRASSE"). It ranks neither [P/C].
  - Duden calls ẞ optional, with SS traditional [C].
  - **Switzerland** doesn't use ß at all: always ss, also in lowercase [C: Duden Schweizerhochdeutsch; Swiss Federal Chancellery practice].
  - **Pipeline rule:** CSS `uppercase` and JS `toUpperCase()` always produce SS. Avoid all-caps on any string containing ß, i.e. keep sentence case. That's the edit-craft report's recommendation too: German noun capitalisation is a reading cue. If caps are required, pre-convert explicitly to ẞ (allowed, but less familiar) or SS.
- **Never transliterate umlauts on screen** (ae/oe/ue looks broken). The exception is the comment keyword (§3.3), where ASCII is safer.
- **German quotes:** „…“ (DE/AT); « » or „…“ (CH). The current `cta_text` values use straight `"`, or the mismatched „kalt". Prefer „WORT“.

### 4.3 Numbers and currency (DE / AT / CH)

| | Germany | Austria | Switzerland |
|---|---|---|---|
| Thousands | Common practice **19.000** (point). DIN 5008 descriptions favour a **space** (19 000). Secondary sources conflict, and the point is widely accepted for money [C] | Same as DE [C] | Federal style: **space / fixed space**, 4-digit numbers unspaced (1234). "Die früher gebräuchliche Schreibung mit Apostroph … sollte nicht mehr angewendet werden"; points or commas "nicht korrekt" [**P**, Schreibweisungen der Bundeskanzlei]. Everyday Swiss usage still shows 19'000 a lot [OP] |
| Decimal | comma: 2,5 Std. | comma | comma in general (88,5 m), but **point in money amounts**: "Fr. 327.65", "€ 64.15" [**P**] |
| € placement | **after** the amount with a space in running text: "19.000 €" (Duden/DIN-based descriptions allow it before or after; after is standard in prose) [C] | Often reported as **before**: "€ 19.000". Single secondary source, low confidence [C-weak] | Currency code or abbreviation **before**: "Fr. 20.–", "CHF 19 000", "€ 64.15" [**P**] |
| Never | "€19.000" (English order, no space) or "19,000" (reads as 19 in DE) | | |

**Pipeline recommendation [D/OP]:**
- The creator is Germany-based and quotes €. Use the **DE form everywhere: "19.000 €"**, with U+00A0 before €.
- Don't localise per country (one video goes to all of DACH). Swiss viewers parse "19.000 €" without trouble.
- In the hook band, short forms are fine: "19.000 €", "20 €", "2 Std.", "3 Sek.", "50 %" (DIN puts a space before %; in display type a NBSP or no space are both seen; pick one and stay consistent).
- "19k" is understood in tech/marketing circles but is an anglicism. "19.000 €" is clearer [OP].
- **Spoken script: spell numbers out** (SCRIPT-SYSTEM §5, ASR timing). **Band and panels: digits.**

### 4.4 du vs Sie

- Social-media German, especially creator, tech and startup content, is overwhelmingly **du** [OP: editorial consensus, no study fetched].
- "Sie" on Reels reads as a bank or a lawyer.
- Lowercase "du/dein" is correct in general text. Capitalising "Du" is optional only in letter-like address [C, Duden rule since 2006].
- **Consistency matters more than the choice:**
  - Fix "Folgt mir" (ihr) → "Folg mir".
  - Don't mix "ihr" in group address ("Schreibt mir…") with "du" in the same video. Pick du-singular, since a Reel speaks to one viewer.

### 4.5 Anglicisms in the tech niche

- Established terms are normal and expected in DACH tech, marketing and freelancing content: Prompt, Tool, Workflow, Setup, Ads, CPA, CPC, Hook, Content, Reels, Skill, Frontend/Backend, SaaS, MRR [OP].
- **Rules [OP]:**
  1. Product and feature names stay as they are (Claude Code, n8n, Meta Ads, Stitch).
  2. Jargon gets a 2–4-word German micro-definition on first use (SCRIPT-SYSTEM §2), e.g. "MRR – also monatlicher Umsatz". The trustmrr script already does this implicitly.
  3. Don't replace a common German word with English for flavour ("insane", "next level", "mindset", "Hustle").
  4. Write compounds per Duden: "das Tool", "die Ads", "der Workflow", plural "Prompts". Hyphenate mixed compounds ("Ad-Angle" or "Ad Angle"; Duden prefers the hyphen).
- Older research found English **ad slogans** often misunderstood by German audiences. That's widely cited (e.g. Endmark studies, 2003/2006), but I didn't fetch it, so I'm not quoting figures [C-unverified]. The point is to keep *slogan-like* hook lines German, even when tool names are English.

---

## 5. Retention structure for 30–60 s educational Reels

### What's actually evidenced

- **Hook window = first 3 s.**
  - Instagram's **Skip rate** (Insights, rolled out late 2025 with a retention chart) is reportedly defined as views skipped within the **first 3 seconds** ÷ initial plays, excluding replays. Meta labels it estimated [C, attributed to Meta API docs via Sprout Social and others; primary page not fetched].
  - TikTok: "Introduce your content proposition in the first 3 seconds" [P, via edit-craft report].
  - YouTube Shorts exposes "Viewed vs. swiped away" [P, via edit-craft report].
  - This is the strongest platform-side anchor for HOOK-SYSTEM's ≤ 3.5 s, and all 10 current spoken hooks exceed it (§1).
- **Ranking signals (Instagram).** Mosseri, early 2025: "watch time, likes and sends"; track "average watch time, likes per reach, and sends per reach". Sends weigh more for non-follower reach [C, Social Media Today/t3n quotes]. Watch time reportedly counts both relative (% watched) and absolute seconds [C].
  - Implication [D]: a 60 s reel needs proportionally more held attention than a 30 s one to match % completion. Longer isn't free.
- **Length.** In mid-2024 Instagram said it "won't recommend Reels that are over 90 seconds long" [C, Social Media Today]. That may since have changed with longer Reel uploads, so check current guidance. All 10 jobs are 42–73 s (inside 90 s), but SCRIPT-SYSTEM's own target is 25–45 s. Six jobs exceed 50 s.
- **Feed attention.** Facebook IQ research ("Capturing Attention in Feed"): people can recall mobile-feed content after **0.25 s** exposure at a statistically significant rate [C, trade coverage of the Facebook report]. The often-quoted "47 % of a campaign's value in the first 3 s" is **second-hand only**, primary not located [C-unverified]. Don't cite it as fact.
- **Curiosity / open loops.**
  - Loewenstein's (1994) information-gap theory: curiosity arises from a perceived gap between what one knows and wants to know [P].
  - Kang et al. (2009, *Psychological Science*): curiosity follows an **inverted U** against confidence, and is highest at moderate uncertainty. Curiosity activated reward circuitry and **improved memory** for answers, especially surprising ones [P].
  - Implication: the hook must give enough context that the gap feels *closable* (the topic is clear, the answer is not). A pure tease like "mach genau das hier" sits at the low-information end [D/OP].
- **Zeigarnik caveat.** A 2025 meta-analysis (Ghibellini & Meier, *Humanities & Social Sciences Communications*) found **no general memory advantage for interrupted tasks** (Zeigarnik doesn't replicate). It did find a reliable tendency to **resume** them (Ovsiankina effect) [P, abstract-level]. So justify open loops with information-gap curiosity and the urge to resume, not "unfinished things are remembered better."

### What is house rule or opinion (no external evidence found)

- **Payoff timing** (70 % of the loop closed in act 3, 100 % at CTA). [HOUSE] No study found.
- **Re-hook at 12–18 s.** [HOUSE] No platform or peer-reviewed number. A reasonable heuristic, given that most drop-off happens early and a second, smaller drop is often visible mid-video in retention charts [OP].
- **"Visual event every ≤ 4 s".** [D, edit-craft report §7] Derived, not evidenced.
- Vendor benchmarks ("median Shorts view-through ~45 %", "aim ≥ 70 % for < 30 s") are [C, vendor datasets].

### Recommended retention skeleton for this pipeline (30–60 s) [D/OP, consistent with the house rules]

| Beat | Time | Content | Check |
|---|---|---|---|
| Hook | 0–3.5 s | 1 sentence, ≤ 11 words, score ≥ 4; band text 3–7 words with digits | Skip-rate window |
| Tension | 3.5–10 s | the cost of the problem, du language, 1 concrete number | |
| Promise | ~10 s | numbered promise ("drei Rollen", "fünf Szenen"), shown as on-screen numbering | |
| Steps | 10–35 s | ≤ 3 named steps, 1 panel per step | |
| Re-hook | 12–18 s, or just before the best step | ✅ "Und genau hier scheitern die meisten." / "Der dritte Teil ist der, den kaum einer nutzt." / "Jetzt kommt der Teil, der den Unterschied macht." ⚠️ "Aber warte, es wird noch besser" (cliché) | Must be said; can be lifted (e.g. drei-rollen's "die fast keiner nutzt", produktvideo's "Genau daran scheitern die meisten") |
| Payoff | last third | the result or proof (panel) | Must deliver exactly what the hook promised |
| CTA | last 3–6 s | one CTA (§3.4), cut ≤ 0.2–0.3 s after the last word | Optionally a narrative loop back into the hook |

**Build your own evidence [D]:** per job, log skip rate, average watch time, sends per reach and retention-chart drop points against `word_timings` timestamps (hook end, re-hook, panel switches, CTA start). After 10–20 jobs this beats every vendor number above.

---

## 6. Top 10 rules for `hook_text` and `cta_text` in this pipeline

1. **`hook_text` is band text, not the spoken sentence:** 3–7 words, ≤ 32 chars, distilled, never a copy. Always pass `--hook-text`, because the `first_sentence()` fallback guarantees a too-long band and hides captions.
2. **Use digits and € in `hook_text`** ("19.000 €", "3 Sek.", "50 %"). The spoken script keeps spelled-out numbers. Use U+00A0 between number and unit (and fix HookBand's `\s+` split).
3. **The spoken hook is ≤ 11 words and ≤ 3.5 s, with a rubric score ≥ 4.** The score must include D (du, imperative or question). If the opening scores < 4, `hook_lift` a stronger *spoken* sentence (check the transcript first; e.g. stitch's "…sieht aus wie aus 2012", skill-datei's "zwei Stunden → ein Durchgang"), or flag a re-record.
4. **Never add facts the script doesn't contain**, and don't overstate ("dieselbe" → "so eine"). The hook must be paid off inside the video.
5. **Rotate formulas and drop tics.** F2 or F4 at most twice a week. Retire "Die meisten…" as the default opener (4 of 10 hooks), and avoid "Niemand redet darüber", "Hör auf…!", "Dieser Trick" and "mach genau das hier".
6. **Sentence case in band and captions. No all-caps transform on anything containing ß** (it becomes SS). Hyphenate compounds per Duden (Claude-Code-App), no word over 18 chars in the band, and break at the Fuge.
7. **Exactly one CTA, spoken in the last 3–6 s, never in the hook**, with a concrete deliverable. `cta_text` must match the spoken sentence (same keyword, same preposition case) and quote the keyword („WORT“) so `ctaStartFrame()` can find it.
8. **Comment keyword: 4–8 ASCII letters, one spelling, no umlaut or ß.** It must not be a substring of the topic or of common praise words (VIDEO, FLOW⊂Workflow, KALT⊂kalte and WEBSEITE all fail). Tie it to the deliverable (BAUPLAN, VORLAGE, ROLLEN…) and set whole-word matching plus exclusions in the tool.
9. **Treat keyword CTAs as a reach risk, not a free win.** Instagram named "comment a specific word" as an example of non-recommendable bait (May 2024), then softened that to an intent test. Rotate with send ("Schick das jemandem, der…"), "Folg mir" plus part 2, and open questions. Compare non-follower reach in Insights.
10. **Stay du-singular throughout** ("Folg mir", not "Folgt mir"; "Schreib", not "Schreibt"). Use DE number format ("19.000 €", decimal comma). Keep Standard German that works across DACH (no ß-dependent wordplay for Swiss viewers, no Germany-only slang).

---

## Sources

**Primary (fetched):**
- Meta, "News Feed FYI: Fighting Engagement Bait on Facebook" (2017): https://about.fb.com/news/2017/12/news-feed-fyi-fighting-engagement-bait-on-facebook/
- Instagram Creators, "Empfehlungen und Originalität": https://creators.instagram.com/recommendations-and-originality
- Meta for Developers, Instagram Platform, Private Replies: https://developers.facebook.com/docs/instagram-platform/private-replies/
- Schweizerische Bundeskanzlei, *Schreibweisungen* (2015 ed.; copy hosted by Kanton Zug): https://kr-geschaefte.zug.ch/dokumente/11187/3468-2-17179_Beilage2-Schreibweisungen-Bund.pdf (sections Zahlen gliedern; Geldbeträge 539–546)
- Kang et al. (2009), "The Wick in the Candle of Learning", *Psychological Science*: https://www.cmu.edu/dietrich/sds/docs/loewenstein/WickCandleLearning.pdf
- Ghibellini & Meier (2025), "Interruption, recall and resumption: a meta-analysis of the Zeigarnik and Ovsiankina effects": https://ideas.repec.org/a/pal/palcom/v12y2025i1d10.1057_s41599-025-05000-w.html

**Primary, not retrievable (title only):** Meta Transparency Center, "Engagement bait": https://transparency.meta.com/features/approach-to-ranking/content-distribution-guidelines/engagement-bait/ · Instagram Help, Recommendation Guidelines: https://help.instagram.com/313829416281232

**Reporting / secondary:**
- Social Media Today, "Instagram says using certain CTAs can impact post reach" (2 Jun 2024): https://www.socialmediatoday.com/news/instagram-says-using-certain-ctas-can-impact-post-reach/717732/
- Social Media Today, "Instagram clarifies advice on single word CTAs and longer Reels" (5 Jun 2024): https://www.socialmediatoday.com/news/instagram-clarifies-advice-on-single-word-ctas-and-longer-reels/718151/
- Social Media Today, Instagram algorithm insights 2025 (Mosseri signals): https://www.socialmediatoday.com/news/instagram-shares-algorithm-2025/738034/
- t3n on Mosseri Reels metrics: https://t3n.de/news/instagram-chef-mosseri-warum-viele-reels-views-kein-zeichen-fuer-erfolg-sind-1744320/
- Social Media Today, retention insights / skip rate: https://www.socialmediatoday.com/news/instagram-adds-retention-insights-reels/758464/
- Sprout Social help (skip-rate definition): https://support.sproutsocial.com/hc/en-us/articles/44454470746253
- Social Media Today, Facebook "Capturing attention in feed" coverage: https://www.socialmediatoday.com/news/facebook-releases-new-guide-to-help-advertisers-maximize-video-ad-performan/450818
- ManyChat community, no exact-match comment trigger: https://community.manychat.com/general-q-a-43/instagram-comment-trigger-exact-match-for-thanks-in-manychat-9037
- ManyChat, Instagram Live comments trigger ("contains full word"): https://help.manychat.com/hc/en-us/articles/14281275933724-Instagram-Live-Comments-Trigger
- InstantDM, how trigger keywords match: https://instantdm.com/faqs/how-trigger-keywords-match
- Rat für deutsche Rechtschreibung, press release 29 Jun 2017 (ẞ): https://www.rechtschreibrat.com/DOX/rfdr_PM_2017-06-29_Aktualisierung_Regelwerk.pdf · Unicode list discussion of the §25 E3 wording and Duden "fakultativ": https://corp.unicode.org/pipermail/unicode/2024-December/011214.html
- The Local CH, why ß isn't used in Switzerland: https://www.thelocal.ch/20231116/why-is-the-german-letter-s-not-used-in-switzerland
- Haufe Akademie, DIN 5008 summary: https://www.haufe-akademie.de/blog/themen/assistenz-und-office-management/din-5008/ · dasfinanzen.de on € placement (incl. the Austria claim): https://dasfinanzen.de/wie-gibt-man-wahrungen-an
- Edit-craft research (this repo): `docs/research/2026-12-13-edit-craft-research.md`
