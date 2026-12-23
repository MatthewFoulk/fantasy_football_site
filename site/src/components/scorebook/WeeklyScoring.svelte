<script lang="ts">
  // One week's scores on a line: filled green = won, hollow red = lost.
  // Close scores stack upward so no dot hides another. Hover or focus a dot for details.
  type Dot = { id: number; owner: string; team: string; points: number; opp: string; oppPoints: number | null; result: string | null; allPlay: string };
  type M = { a: string; ap: number; b: string; bp: number | null };
  let { dots, domain, avg, matchups }: { dots: Dot[]; domain: [number, number]; avg: number; matchups: M[] } = $props();

  let width = $state(900);
  let hover: (Dot & { x: number; y: number }) | null = $state(null);
  let showAll = $state(false);
  const r = 7, base = 118, height = 150, m = { l: 18, r: 18 };
  const x = (p: number) => m.l + ((p - domain[0]) / (domain[1] - domain[0])) * (width - m.l - m.r);
  const ticks = $derived(Array.from({ length: Math.floor((domain[1] - domain[0]) / 20) + 1 }, (_, i) => Math.ceil(domain[0] / 20) * 20 + i * 20).filter((t) => t <= domain[1]));
  const f2 = (n: number | null) => (n == null ? "–" : n.toFixed(2));

  // stack: each dot sits on the lowest level where it doesn't touch an earlier dot
  const placed = $derived.by(() => {
    const out: (Dot & { x: number; y: number })[] = [];
    for (const d of [...dots].sort((a, b) => a.points - b.points)) {
      const px = x(d.points);
      let level = 0;
      while (out.some((o) => o.y === base - level * (2 * r + 2) && Math.abs(o.x - px) < 2 * r + 2)) level++;
      out.push({ ...d, x: px, y: base - level * (2 * r + 2) });
    }
    return out;
  });
  const lo = $derived(placed[0]);
  const hi = $derived(placed.at(-1));
  // a label sits above the tallest stack under its own width, so nearby dots never cover it
  const labelY = (e: { x: number; y: number }) => Math.min(e.y, ...placed.filter((o) => Math.abs(o.x - e.x) < 34).map((o) => o.y));
</script>

<section class="ws" aria-labelledby="ws-h">
  <div class="top">
    <h2 id="ws-h" class="sb-title">Weekly scoring</h2>
    <span class="key"><i class="k w"></i> Win</span>
    <span class="key"><i class="k l"></i> Loss</span>
    <span class="stats">League average {avg.toFixed(1)}</span>
    <button type="button" class="all" aria-expanded={showAll} onclick={() => (showAll = !showAll)}>All matchups {showAll ? "↑" : "↓"}</button>
  </div>

  <div class="plot" bind:clientWidth={width}>
    <svg {width} {height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Every score this week, from ${f2(lo?.points ?? null)} to ${f2(hi?.points ?? null)}`}>
      <line x1={m.l} x2={width - m.r} y1={base + r + 6} y2={base + r + 6} class="axis" />
      {#each ticks as t}
        <line x1={x(t)} x2={x(t)} y1={base + r + 6} y2={base + r + 11} class="axis" />
        <text x={x(t)} y={height - 2} text-anchor="middle" class="tick">{t}</text>
      {/each}
      <line x1={x(avg)} x2={x(avg)} y1={22} y2={base + r + 6} class="med" />
      <text x={x(avg)} y={14} text-anchor="middle" class="lab">Average</text>
      {#each [lo, hi] as e}
        {#if e}
          <text x={e.x} y={labelY(e) - r - 22} text-anchor="middle" class="lab">{e.owner}</text>
          <text x={e.x} y={labelY(e) - r - 8} text-anchor="middle" class="lab">{f2(e.points)}</text>
        {/if}
      {/each}
      {#each placed as d (d.id)}
        <circle
          cx={d.x} cy={d.y} r={r} class={d.result === "W" ? "dot w" : "dot l"} class:on={hover?.id === d.id}
          tabindex="0" role="img" aria-label={`${d.owner}, ${f2(d.points)}, ${d.result === "W" ? "won" : "lost"} vs ${d.opp}`}
          onmouseenter={() => (hover = d)} onmouseleave={() => (hover = null)} onfocus={() => (hover = d)} onblur={() => (hover = null)}
        />
      {/each}
    </svg>
    {#if hover}
      <div class="tip" style={`left:${Math.min(Math.max(hover.x - 110, 0), width - 220)}px; top:${hover.y - 120}px`}>
        <strong>{hover.owner}</strong> <span class="muted">{hover.team}</span>
        <div class="big">{f2(hover.points)}</div>
        <div>{hover.result === "W" ? "Beat" : hover.result === "L" ? "Lost to" : "Tied"} {hover.opp} {f2(hover.oppPoints)}</div>
        <div class="muted">All-play this week: {hover.allPlay}</div>
      </div>
    {/if}
  </div>

  {#if showAll}
    <ul class="mus">
      {#each matchups as g}
        {@const aWon = g.ap > (g.bp ?? -1)}
        <li><span class:win={aWon}>{g.a}</span> <b class:win={aWon}>{f2(g.ap)}</b> <span class="muted">–</span> <b class:win={!aWon}>{f2(g.bp)}</b> <span class:win={!aWon}>{g.b}</span></li>
      {/each}
    </ul>
  {/if}
</section>

<style>
  .ws { padding: 1.5rem 0 1rem; border-bottom: 1px solid var(--rule); font-family: var(--font-serif); }
  .top { display: flex; align-items: center; flex-wrap: wrap; gap: .5rem 1.4rem; }
  h2 { font-size: clamp(1.7rem, 3.4vw, 2.3rem); color: var(--forest); margin: 0 .4rem 0 0; }
  .key { display: inline-flex; align-items: center; gap: .4rem; font-size: 1.05rem; }
  .k { width: 13px; height: 13px; border-radius: 50%; display: inline-block; }
  .k.w { background: var(--win); }
  .k.l { border: 2px solid var(--stat-red); box-sizing: border-box; }
  .stats { padding-left: 1.2rem; border-left: 1px solid var(--rule); font-size: 1.05rem; }
  .sep { color: var(--text-muted); margin: 0 .3rem; }
  .all { margin-left: auto; all: unset; margin-left: auto; cursor: pointer; font-size: 1.05rem; color: var(--forest); border-bottom: 1.5px solid var(--forest); }
  .all:focus-visible { outline: 2px solid var(--gold); outline-offset: 3px; }
  .plot { position: relative; margin-top: .5rem; }
  /* scales with its box until hydrated (client:visible renders at the default width), 1:1 after */
  svg { display: block; overflow: visible; width: 100%; height: auto; }
  .axis { stroke: #3a3a36; stroke-width: 1.2; }
  .tick { font: 15px var(--font-serif); fill: var(--text); }
  .lab { font: 14px var(--font-serif); fill: var(--text); }
  .med { stroke: #3a3a36; stroke-dasharray: 3 3; }
  .dot { cursor: pointer; outline: none; }
  .dot.w { fill: var(--win); stroke: var(--surface); stroke-width: 1.5; }
  .dot.l { fill: var(--surface); stroke: var(--stat-red); stroke-width: 2; }
  .dot.on, .dot:focus-visible { stroke: var(--text); stroke-width: 2.5; }
  .tip { position: absolute; width: 220px; box-sizing: border-box; pointer-events: none; background: #fffdf8; border: 1px solid #d8d3c6; border-radius: 6px;
    padding: .55rem .7rem; box-shadow: 0 4px 14px rgb(0 0 0 / .08); font: .85rem/1.35 var(--font-sans); }
  .tip .big { font-family: var(--font-athletic); font-weight: 800; font-size: 1.7rem; line-height: 1.1; }
  .muted { color: var(--text-muted); }
  .mus { list-style: none; margin: 1rem 0 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(16rem, 1fr)); gap: .4rem 1.5rem; font: .92rem var(--font-sans); }
  .mus li { padding: .3rem 0; border-bottom: 1px solid #e6e1d4; font-variant-numeric: tabular-nums; }
  .mus .win { font-weight: 700; }
  .mus b { font-weight: 500; }
  .mus b.win { font-weight: 700; }
</style>
