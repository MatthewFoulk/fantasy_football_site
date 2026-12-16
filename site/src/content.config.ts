import { defineCollection } from "astro:content";
import { glob } from "astro/loaders";
import { z } from "astro/zod";

// One Markdown file per issue of The Foulk Times. Stories are the "## " sections,
// kept word for word from the email. Scores, standings and the playoff race are
// filled in from the league data, so they are never typed by hand.
// One picture: a ChatGPT illustration saved under src/assets/newsletters/<issue id>/.
// Until the file exists, the brief is shown as a placeholder (dev) or the data
// figure stands in (live site). See docs/art-direction.md for the house style.
const art = z.object({
  brief: z.string(),            // what to draw (paste after the house-style prompt)
  alt: z.string(),              // description for screen readers
  file: z.string().optional(),  // e.g. hero.png, once it exists
});

const newsletters = defineCollection({
  loader: glob({ pattern: "**/*.md", base: "./src/content/newsletters" }),
  schema: z.object({
    season: z.number(),
    week: z.number(),
    headline: z.string(),          // big headline at the top
    deck: z.string().optional(),   // one or two sentences under it
    lead: z.string(),              // which "## " section runs first
    hero: art.optional(),          // the wide illustration under the headline
    spots: z.record(z.string(), art).default({}),  // small illustrations for {{stat ...}} callouts
    figure: z.object({             // data figure: used until the hero illustration exists
      kind: z.literal("record-race"),
      owners: z.array(z.string()),
      title: z.string().optional(),
      caption: z.string().optional(),
    }).optional(),
    // side cards, top to bottom. Leave out for the default: standings, then the
    // playoff race late in the regular season (or whenever odds exist), then the
    // week's accolades.
    // playoff odds the Commish quoted in this issue (owner key -> percent). When
    // set, the playoff race card shows these so it never contradicts the text.
    playoff_odds: z.record(z.string(), z.number()).optional(),
    sidebar: z.array(z.enum(["accolades", "matchups", "standings", "playoff-race", "season-so-far", "streaks",
      "bracket-set", "bracket", "round-highlights", "title-odds", "awards"])).optional(),
    special_edition: z.boolean().default(false),
    covers: z.array(z.number()).optional(),  // weeks a combined issue covers, e.g. [7, 8]
    // email-only text after "Hi All," (paragraphs, blank-line separated); never shown on the site
    email_intro: z.string().optional(),
    subject_hook: z.string().optional(),  // email subject: "<season> FFFF Week <n> Recap: <hook>"
  }),
});

export const collections = { newsletters };
