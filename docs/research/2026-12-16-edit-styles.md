# How often to leave the speaker: what is known, what is not (2026-12-16)

**Read in full text:** Huber et al., "B-Script", CHI 2019 (arXiv 1902.11216)
- 1,100 popular YouTube vlogs: an insert lasts 0.5-8 s, median 9 s between the end of one and the start of the next.
- 115 edits by experts of 5 talking-head clips: on average 13.2 % of the video replaced, median 8 inserts.
- For 73 % of the inserts the word that was searched for is spoken within 1 s of the insert's start. Pauses, sentence ends
  and blinks predicted the place less well than the word. (The authors note that their tool works on the transcript, which favours this.)
- Limits: long YouTube vlogs, 2019, stock footage; not Reels, not graphics.

**Only seen as search-result summaries, not read, do not cite as fact:** inverted-U results (medium stimulation, most interaction)
in short video; a 2026 experiment on jump cuts with 242 people (the PDF could not be downloaded).

**No reliable source found** for: "x cuts per minute", full screen against split screen, "less edited wins in 2026". Those numbers come from
tool vendors and agencies without data. So nothing like that is built in as a rule.

**What was built from it:** scenes start on the word that is shown (`word_index`), moved onto a picture cut or 0.1 s into the pause before it;
inserts 1.2-7 s; far fewer graphics than before (at most duration / 8 + 1, natural: / 13 + 1); the speaker alone is the normal state.
The shares in `formats/styles.json` are our own setting, not a finding. Only the views of the published videos can check them: every
plan keeps `analysis`, `style`, `skin`, `pace` and `scenes.json`, so that they can be compared later.

**Delivery (loudness, speed, pauses), own measurement on the raw clips of 3 videos:** this speaker talks very evenly (sentences mostly within
+-3 dB of the median). It is given to the planner as a hint only; the content decides.
