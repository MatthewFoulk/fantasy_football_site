// Split an issue's Markdown into an intro, stories ("## " sections) and a sign-off,
// and turn each block into simple newspaper HTML. Deliberately small: newsletters
// are plain email text, so paragraphs, *italic*, **bold**, score lines, "> " pull
// quotes, "### " subheads, "- " lists, "| a | b |" tables and
// {{stat 27.54 | Points · Season low | spot}} callouts are enough. A paragraph starting
// "P.S." or "PS." after the sign-off becomes the postscript. A "# Week 7" line marks
// a part of a two-week issue: it labels the stories that follow it.
// A callout leaves two markers for the page to fill: <!--rank:27.54--> (where the
// number ranks all-time, if it is a score) and <!--spot:key--> (its illustration).

export type Story = { title: string; slug: string; html: string; words: number; part?: string };
export type Issue = { intro: string; stories: Story[]; signoff: string; postscript: string };

const escape = (s: string) =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

// [text](https://...) links, then **bold** and *italic*
const inline = (s: string) =>
  escape(s)
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*(.+?)\*/g, "<em>$1</em>");

// "115.46 – 58.40" or "BigBaller Brand 80.29 – The Last Jaxon Standing 57.03"
const SCORE_LINE = /^[^.!?]*\d+\.\d+\s*[–-]\s*[^.!?]*\d+\.\d+\s*$/;

export function toHtml(block: string): string {
  return block
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean)
    .map((p) => {
      // {{stat VALUE | LABEL | SPOTKEY | NOTE}}: SPOTKEY may be blank; NOTE replaces the automatic rank line
      const stat = p.match(/^\{\{stat\s+([^|}]+?)\s*\|\s*([^|}]+?)\s*(?:\|\s*([\w-]*)\s*(?:\|\s*([^|}]+?)\s*)?)?\}\}$/);
      if (stat) {
        const [, value, label, spot, note] = stat;
        const rank = note ? `=${escape(note)}` : escape(value);
        return `<div class="stat${spot ? " has-spot" : ""}"><div class="stat-text"><span class="stat-num">${escape(value)}</span>` +
          `<span class="stat-label">${inline(label)}</span><!--rank:${rank}--></div>${spot ? `<!--spot:${spot}-->` : ""}</div>`;
      }
      if (p.startsWith("### ")) return `<h3 class="subhead">${inline(p.slice(4).trim())}</h3>`;
      const lines = p.split("\n").map((l) => l.trim());
      if (lines.every((l) => /^- /.test(l))) {
        return `<ul class="list">${lines.map((l) => `<li>${inline(l.slice(2))}</li>`).join("")}</ul>`;
      }
      if (lines.every((l) => l.startsWith("|"))) {
        const cells = (l: string) => l.replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        const rows = lines.filter((l) => !/^\|[\s:|-]+\|$/.test(l)).map(cells);
        const [head, ...body] = rows;
        // a column whose cells are all numbers is right-aligned, heading included
        const isNum = head.map((_, i) => body.every((r) => /^[\d.,%–-]+$/.test(r[i] ?? "")));
        const td = (c: string, i: number, tag: string) => `<${tag}${isNum[i] ? ' class="num"' : ""}>${inline(c)}</${tag}>`;
        return `<div class="table-wrap"><table><thead><tr>${head.map((c, i) => td(c, i, "th")).join("")}</tr></thead>` +
          `<tbody>${body.map((r) => `<tr>${r.map((c, i) => td(c, i, "td")).join("")}</tr>`).join("")}</tbody></table></div>`;
      }
      if (p.startsWith(">")) {
        const q = p.replace(/^>\s?/gm, "").replace(/^["“]|["”]$/g, "");
        return `<blockquote class="inline-quote"><p>“${inline(q)}”</p></blockquote>`;
      }
      const text = inline(p).replace(/\n/g, "<br>");
      return SCORE_LINE.test(p) ? `<p class="scoreline">${text}</p>` : `<p>${text}</p>`;
    })
    .join("\n");
}

export const slugify = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

export function parseIssue(body: string): Issue {
  const parts = body.split(/^## +/m);
  const PART = /^# +(.+)$/m;
  let current: string | undefined;
  const takePart = (raw: string) => {  // a "# Week 7" line inside a block starts a new part
    const m = raw.match(PART);
    if (m) { current = m[1].trim(); raw = raw.replace(PART, ""); }
    return raw;
  };
  const intro = toHtml(takePart(parts[0]));
  const stories: Story[] = parts.slice(1).map((part) => {
    const nl = part.indexOf("\n");
    const title = part.slice(0, nl).trim();
    const story = { title, slug: slugify(title), html: "", words: 0, part: current } as Story & { _raw: string };
    story._raw = takePart(part.slice(nl + 1));
    return story;
  });

  // A postscript ("P.S. ...") at the end is split off first; then the sign-off
  // ("Good Luck,\nCommish") is the last paragraph of the last story.
  let signoff = "", postscript = "";
  const last = stories.at(-1) as (Story & { _raw: string }) | undefined;
  if (last) {
    const paras = last._raw.trim().split(/\n\s*\n/);
    const ps = paras.findIndex((x) => /^P\.?\s?S\.?\s/.test(x.trim()));
    if (ps > 0) postscript = toHtml(paras.splice(ps).join("\n\n"));
    if (paras.length > 1 && paras.at(-1)!.split("\n").length <= 3 && paras.at(-1)!.length < 60) {
      signoff = inline(paras.pop()!).replace(/\n/g, "<br>");
      last._raw = paras.join("\n\n");
    }
  }
  for (const s of stories as Array<Story & { _raw: string }>) {
    s.html = toHtml(s._raw);
    s.words = s._raw.split(/\s+/).filter(Boolean).length;
    delete (s as any)._raw;
  }
  return { intro, stories, signoff, postscript };
}
