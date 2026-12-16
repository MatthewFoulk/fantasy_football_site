# Art direction: The Foulk Times

Each issue can have one **hero** illustration (the wide picture under the headline)
and any number of **spot** illustrations (small pictures beside a `{{stat ...}}` callout).
They are made in ChatGPT, one at a time, by pasting the house style below followed
by the issue's brief.

## House style (paste this first, every time)

> Pen-and-ink engraving illustration in a vintage mid-century sports style: fine
> cross-hatching and stippling, crisp linework.
>
> STRICT COLOR RULES. Use exactly three colors and nothing else:
> 1. Paper: flat off-white #FBF8F1 everywhere there is no ink. Not yellowed, not aged,
>    not sepia, not cream-tinted, no paper texture, no vignette, no stains.
> 2. Ink: one dark forest green #1F3D2B for all linework, hatching and shading, including
>    grass, sky, skin and shadows. Lighter areas come from thinner, sparser lines, never
>    from a lighter or brighter green, olive, yellow, brown or gray.
> 3. Accent: brick red #9E1B1B only on one or two small objects named in the brief
>    (for example a pylon, pennants or sleeve stripes). Nothing else is red.
> No other colors at all: no blue sky, no yellow light, no skin tones.
>
> 1950s football era: leather-style helmets, canvas pants, wool jerseys. No words,
> letters or logos anywhere except jersey numbers. No real NFL or college teams and no
> real people's faces.
>
> Give me the image exactly as drawn. Do not recolor it, reduce its colors or
> post-process it with code afterwards.

Even with these rules ChatGPT drifts a little (the week 13 hero came back on yellowed
paper with brighter green ink), so every image also goes through the palette lock
below before it reaches the site. The palette lock sets the colors, not ChatGPT: the
2026 week 14 images came back already forced to exactly three colors (likely by
ChatGPT running code), which loses the soft inked edges the other images keep.

## Getting an image onto the site

1. Save the ChatGPT image to `data/raw/art/<issue>/` (private, never committed).
2. Run the palette lock, which maps the paper, ink and red onto the exact house colors:

   ```
   python pipeline/prepare_art.py 2026-week-13 data/raw/art/2026-week-13/hero-original.png hero
   ```

   It writes `site/src/assets/newsletters/<issue>/hero.webp`.
3. Add `file: hero.webp` under that picture in the issue's front matter.

## Sizes

| Kind | Shape | Name for prepare_art.py |
|---|---|---|
| Hero | wide 3:1 (for example 2400 x 800) | `hero` |
| Spot | square 1:1 (for example 1200 x 1200), plain paper background | `spot-<name>` |

Until a file is added, the page shows the shared placeholder art (a groundskeeper chalking
the field for heroes, a pencil on blank paper for spots), from
`site/src/assets/newsletters/_placeholder/`. Its briefs are in [art-briefs.md](art-briefs.md).

## Writing a brief

- Every image needs a **hook**: one detail from the issue that a reader would recognise.
  It can be a number worn as a jersey number (10 for ten straight wins), a team name made
  literal (a raven, a fish, a hammer, a beach), the headline itself (a ticket punch for
  "The first tickets are punched"), or something from real life (a holiday, a new baby).
  Football is preferred but not required.
- Pick the issue's single biggest moment: the headline story, not a summary of the week.
- Describe one action and one setting. Say where the main figure sits in the frame.
- Use jersey colors to stand for teams (green for the hero of the story, white with
  red for the opponent), never names.
- Spots are objects, not scenes: one or two things that make the joke (a hammer and a
  deflated football for "Lil Hammer").

## Briefs by issue

The full, current list for every issue is in [art-briefs.md](art-briefs.md).

### 2026 week 13: "Ten straight."

**Hero** (Andrew's tenth straight win, decided on Monday night):
A ball carrier in a dark forest-green jersey with the number 10 dives full-length toward
the goal line, stretching the ball out to touch a brick-red pylon, while a defender in a
white jersey with red sleeve stripes lunges from behind and just misses. Low camera angle
at grass level, packed wooden grandstands and pennants in the background, late-afternoon
light. Wide 3:1 banner composition with the diving player right of center.

**Spot `hank`** (beside the 27.54 callout):
A small spot illustration: a claw hammer leaning against a football that is slightly
deflated and sagging, on a little patch of ground, isolated on a plain cream background.
Square 1:1 composition.
