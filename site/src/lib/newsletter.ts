// Split an issue's Markdown into an intro, stories ("## " sections) and a sign-off,
// and turn each block into simple newspaper HTML. Deliberately small: newsletters
// are plain email text, so paragraphs, *italic*, **bold**, score lines and
// "> " pull quotes and {{stat 27.54 | Points · Season low | spot}} callouts are enough.
// A callout leaves two markers for the page to fill: <!--rank:27.54--> (where the
// number ranks all-time, if it is a score) and <!--spot:key--> (its illustration).

export type Story = { title: string; slug: string; html: string; words: number };
export type Issue = { intro: string; stories: Story[]; signoff: string };

const escape = (s: string) =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

const inline = (s: string) =>
  escape(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*(.+?)\*/g, "<em>$1</em>");

// "115.46 – 58.40" or "BigBaller Brand 80.29 – The Last Jaxon Standing 57.03"
const SCORE_LINE = /^[^.!?]*\d+\.\d+\s*[–-]\s*[^.!?]*\d+\.\d+\s*$/;

function toHtml(block: string): string {
  return block
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean)
    .map((p) => {
      const stat = p.match(/^\{\{stat\s+([^|}]+?)\s*\|\s*([^|}]+?)\s*(?:\|\s*([\w-]+)\s*)?\}\}$/);
      if (stat) {
        const [, value, label, spot] = stat;
        return `<div class="stat${spot ? " has-spot" : ""}"><div class="stat-text"><span class="stat-num">${escape(value)}</span>` +
          `<span class="stat-label">${inline(label)}</span><!--rank:${escape(value)}--></div>${spot ? `<!--spot:${spot}-->` : ""}</div>`;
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
  const intro = toHtml(parts[0]);
  const stories: Story[] = parts.slice(1).map((part) => {
    const nl = part.indexOf("\n");
    const title = part.slice(0, nl).trim();
    return { title, slug: slugify(title), html: "", words: 0, _raw: part.slice(nl + 1) } as Story & { _raw: string };
  });

  // The sign-off ("Good Luck,\nCommish") is the last paragraph of the last story.
  let signoff = "";
  const last = stories.at(-1) as (Story & { _raw: string }) | undefined;
  if (last) {
    const paras = last._raw.trim().split(/\n\s*\n/);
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
  return { intro, stories, signoff };
}
