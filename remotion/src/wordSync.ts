import { WordTiming } from "./types";

// Shared by IconBeats/MediaBeats: locates the Nth spoken occurrence of a target
// word/phrase in the real (cut-timeline-remapped) word_timings list.
export const findWordWindow = (
  words: WordTiming[],
  target: string,
  occurrence: number
): WordTiming | null => {
  const cleaned = (s: string) => s.toLowerCase().replace(/[.,!?"„“]/g, "");
  const matches = words.filter((w) => cleaned(w.word).includes(cleaned(target)));
  return matches[occurrence] ?? null;
};
