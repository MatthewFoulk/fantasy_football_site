// Top-5 lists for the Fieldhouse record boards (the all-time board and each season's).
// Entries are ranked by value; equal values share a rank ("T-1") and the next rank skips
// ahead (1, 1, 1, 4). Every entry ranked 5th or better is shown, so a tie at 5th can make
// a list longer than five. A tied group too big to list one by one (more than 3) becomes
// a single line naming everyone in it.

export type Entry = {
  value: number;   // what is ranked
  show: string;    // how the value is printed; equal strings count as a tie
  who: string;
  short?: string;  // name used when a big tie is folded into one line (defaults to who)
  when: string;
  href?: string;
  note?: string;   // extra line for the record holder, e.g. its all-time rank
};
export type Line = { rank: string; who: string; when: string; show: string; top: boolean; href?: string; note?: string };
export type Record = { label: string; lines: Line[]; note?: string };  // note: small print under the list

export const TOP = 5;
const MAX_LISTED_TIE = 3;

export function topLines(entries: Entry[], dir: "high" | "low", n = TOP, noun = "managers"): Line[] {
  const sorted = [...entries].sort((a, b) => (dir === "high" ? b.value - a.value : a.value - b.value));
  const groups: Entry[][] = [];
  for (const e of sorted) {
    const g = groups.at(-1);
    if (g && g[0].show === e.show) g.push(e); else groups.push([e]);
  }
  const lines: Line[] = [];
  let rank = 1;
  for (const g of groups) {
    if (rank > n) break;
    const label = g.length > 1 ? `T-${rank}` : String(rank);
    const top = rank === 1;
    if (g.length > MAX_LISTED_TIE) {
      lines.push({ rank: label, who: `${g.length} ${noun}`, when: g.map((e) => e.short ?? e.who).join(", "), show: g[0].show, top });
    } else {
      for (const e of g) lines.push({ rank: label, who: e.who, when: e.when, show: e.show, top, href: e.href, note: top ? e.note : undefined });
    }
    rank += g.length;
  }
  return lines;
}
