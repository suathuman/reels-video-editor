import { parseStat } from "./StatCounterPanel";

// Shared parsing for the data panels (2026-12-14). They reuse the EXISTING panel fields (no schema change):
//   status_lines "Label: value"           -> bar_chart rows, before_after states
//   status_lines "Label: left / right"    -> versus rows; subtitle "Left / Right" = column heads
// Every number shown must have been SPOKEN — plan_beats.py validate() checks that (provenance rule).

export type LabeledValue = { label: string; valueText: string; value: number | null };

export const splitLabel = (line: string): { label: string; rest: string } => {
  const i = line.indexOf(":");
  if (i < 0) return { label: "", rest: line.trim() };
  return { label: line.slice(0, i).trim(), rest: line.slice(i + 1).trim() };
};

export const parseLabeledValue = (line: string): LabeledValue => {
  const { label, rest } = splitLabel(line);
  const p = parseStat(rest);
  return { label, valueText: rest, value: p ? p.value : null };
};

export const splitPair = (s: string): [string, string] => {
  const parts = s.split(" / ");
  if (parts.length >= 2) return [parts[0].trim(), parts.slice(1).join(" / ").trim()];
  const alt = s.split("/");
  return alt.length >= 2 ? [alt[0].trim(), alt.slice(1).join("/").trim()] : [s.trim(), ""];
};

/** Count-up text that keeps the original formatting ("19.000 €" stays dotted, unit kept). */
export const countText = (valueText: string, t: number): string => {
  const p = parseStat(valueText);
  if (!p) return valueText;
  const v = p.value * t;
  const fixed = v.toFixed(p.decimals);
  const [int, dec] = fixed.split(".");
  const grouped = p.thousandSep ? int.replace(/\B(?=(\d{3})+(?!\d))/g, p.thousandSep) : int;
  return `${p.prefix}${grouped}${dec ? p.decimalSep + dec : ""}${p.suffix}`;
};
