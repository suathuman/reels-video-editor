// Shared props for every animated concept graphic. `progress` (0..1) tracks
// reveal across the whole beat's hold duration — for sequential/staggered
// reveals (panels lighting up, lines writing in). `frame`/`fps` are for
// continuous loops (spinning, twinkling) that keep animating the entire time
// the beat is on screen, not just once at entrance.
export interface ConceptProps {
  frame: number;
  fps: number;
  progress: number;
}
