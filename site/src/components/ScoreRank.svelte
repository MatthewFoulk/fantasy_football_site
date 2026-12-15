<script lang="ts">
  // "Where does this score rank?" Every completed score since 2009 as a histogram,
  // with the chosen score marked and ranked. D3 does the math; Svelte draws the SVG.
  import { bin, max, scaleLinear } from "d3";

  type Row = [season: number, points: number];
  let { rows, initial = 27.54 }: { rows: Row[]; initial?: number } = $props();

  let score = $state(initial);
  let since = $state(2009);
  let width = $state(720);
  let hovered: number | null = $state(null);
  let showTable = $state(false);

  const height = 300;
  const m = { top: 46, right: 16, bottom: 40, left: 44 };
  const firstSeason = Math.min(...rows.map((r) => r[0]));
  const lastSeason = Math.max(...rows.map((r) => r[0]));
  const eras = [
    { from: firstSeason, label: "All years" },
    { from: 2018, label: "Since 2018" },
    { from: 2022, label: "Since 2022" },
    { from: lastSeason, label: `${lastSeason} only` },
  ];

  const pool = $derived(rows.filter((r) => r[0] >= since).map((r) => r[1]));
  const x = $derived(scaleLinear().domain([0, Math.ceil((max(rows, (r) => r[1]) ?? 200) / 10) * 10]).range([m.left, width - m.right]));
  const bins = $derived(bin().domain(x.domain() as [number, number]).thresholds(x.ticks(36))(pool));
  const y = $derived(scaleLinear().domain([0, max(bins, (b) => b.length) ?? 1]).nice().range([height - m.bottom, m.top]));

  const valid = $derived(Number.isFinite(score) && score >= 0);
  const lower = $derived(pool.filter((p) => p < score).length);
  const higher = $derived(pool.filter((p) => p > score).length);
  const lowRank = $derived(lower + 1);
  const highRank = $derived(higher + 1);
  const pct = $derived(pool.length ? (lower / pool.length) * 100 : 0);
  const sx = $derived(Math.min(Math.max(x(score), m.left), width - m.right));
  const anchor = $derived(sx > width * 0.6 ? "end" : "start");

  const ord = (n: number) => { const s = ["th", "st", "nd", "rd"], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); };
  const barW = (b: d3.Bin<number, number>) => Math.max(0, x(b.x1!) - x(b.x0!) - 2);  // 2px surface gap
  const barPath = (b: d3.Bin<number, number>) => {
    const x0 = x(b.x0!) + 1, w = barW(b), y0 = y(b.length), base = y(0), r = Math.min(4, w / 2, base - y0);
    if (base - y0 <= 0) return "";
    return `M${x0},${base}V${y0 + r}Q${x0},${y0} ${x0 + r},${y0}H${x0 + w - r}Q${x0 + w},${y0} ${x0 + w},${y0 + r}V${base}Z`;
  };
</script>

<div class="film">
  <div class="controls">
    <label>
      <span>Score</span>
      <input type="number" step="0.01" min="0" bind:value={score} />
    </label>
    <div class="eras" role="group" aria-label="Which years to compare against">
      {#each eras as e}
        <button type="button" aria-pressed={since === e.from} onclick={() => (since = e.from)}>{e.label}</button>
      {/each}
    </div>
  </div>

  {#if valid}
    <p class="verdict" aria-live="polite">
      <strong>{score.toFixed(2)}</strong> would be the
      <strong>{ord(lowRank)} lowest</strong> and <strong>{ord(highRank)} highest</strong>
      of {pool.length.toLocaleString()} scores ({eras.find((e) => e.from === since)?.label.toLowerCase()}).
      It beats {pct.toFixed(1)}% of them.
    </p>
  {/if}

  <div class="chart" bind:clientWidth={width}>
    <svg {width} {height} role="img" aria-label="Histogram of every score, with the chosen score marked">
      {#each y.ticks(4) as t}
        <line class="grid" x1={m.left} x2={width - m.right} y1={y(t)} y2={y(t)} />
        <text class="tick" x={m.left - 8} y={y(t)} dy="0.32em" text-anchor="end">{t}</text>
      {/each}
      {#each x.ticks(width < 500 ? 5 : 10) as t}
        <text class="tick" x={x(t)} y={height - m.bottom + 18} text-anchor="middle">{t}</text>
      {/each}
      <text class="axis-label" x={width - m.right} y={height - 4} text-anchor="end">points scored in one game</text>
      <text class="axis-label" x={m.left} y={m.top - 30}>games</text>

      {#each bins as b, i}
        <path class="bar" class:hot={valid && score >= b.x0! && score < b.x1!} class:dim={hovered !== null && hovered !== i} d={barPath(b)} />
        <!-- hit target: the full column, bigger than the bar -->
        <rect class="hit" x={x(b.x0!)} y={m.top} width={Math.max(0, x(b.x1!) - x(b.x0!))} height={height - m.top - m.bottom}
          role="presentation" onmouseenter={() => (hovered = i)} onmouseleave={() => (hovered = null)} />
      {/each}

      {#if valid}
        <line class="marker" x1={sx} x2={sx} y1={m.top - 6} y2={height - m.bottom} />
        <text class="chalk-note" x={sx + (anchor === "start" ? 8 : -8)} y={m.top - 12} text-anchor={anchor}>
          {score.toFixed(2)} · {ord(lowRank)} lowest
        </text>
      {/if}

      {#if hovered !== null && bins[hovered]}
        {@const b = bins[hovered]}
        {@const tx = Math.min(Math.max(x((b.x0! + b.x1!) / 2), m.left + 70), width - m.right - 70)}
        <g class="tip" transform={`translate(${tx},${Math.max(y(b.length) - 14, m.top + 4)})`}>
          <rect x="-70" y="-34" width="140" height="38" rx="4" />
          <text y="-19" text-anchor="middle">{b.x0}–{b.x1} points</text>
          <text y="-4" text-anchor="middle" class="strong">{b.length.toLocaleString()} games</text>
        </g>
      {/if}
    </svg>
  </div>

  <button type="button" class="table-toggle" aria-expanded={showTable} onclick={() => (showTable = !showTable)}>
    {showTable ? "Hide" : "Show"} the numbers as a table
  </button>
  {#if showTable}
    <table>
      <thead><tr><th>Points</th><th class="num">Games</th></tr></thead>
      <tbody>
        {#each bins.filter((b) => b.length) as b}
          <tr><td>{b.x0}–{b.x1}</td><td class="num">{b.length}</td></tr>
        {/each}
      </tbody>
    </table>
  {/if}
</div>

<style>
  .film { font-family: var(--font-sans); }
  .controls { display: flex; flex-wrap: wrap; gap: 1rem; align-items: end; margin-bottom: .75rem; }
  label { display: grid; gap: .2rem; font-size: .7rem; text-transform: uppercase; letter-spacing: .12em; color: var(--text-muted); }
  input { width: 8rem; font: 600 1.25rem var(--font-sans); padding: .3rem .5rem; border-radius: 4px;
    border: 1px solid var(--rule); background: var(--surface-2); color: var(--text); font-variant-numeric: tabular-nums; }
  .eras { display: flex; flex-wrap: wrap; gap: .35rem; }
  .eras button, .table-toggle { font: 500 .8rem var(--font-sans); padding: .4rem .75rem; border-radius: 999px; cursor: pointer;
    border: 1px solid var(--rule); background: transparent; color: var(--text); }
  .eras button[aria-pressed="true"] { background: var(--chalk); color: var(--forest-deep); border-color: var(--chalk); }
  .verdict { font-size: 1rem; line-height: 1.5; margin: 0 0 .5rem; max-width: 46rem; }
  .verdict strong { color: #fff; }
  .chart { width: 100%; }
  svg { display: block; overflow: visible; }
  .grid { stroke: var(--rule); stroke-width: 1; }
  .tick, .axis-label { fill: var(--text-muted); font-size: 11px; font-variant-numeric: tabular-nums; }
  .bar { fill: var(--chalk); opacity: .78; transition: opacity .15s; }
  .bar.dim { opacity: .4; }
  .bar.hot { fill: var(--gold-light); opacity: 1; }
  .hit { fill: transparent; }
  .marker { stroke: var(--gold-light); stroke-width: 2; stroke-dasharray: 6 4; }
  .chalk-note { font-family: var(--font-chalk); font-size: 17px; fill: var(--gold-light); }
  .tip rect { fill: var(--forest-deep); stroke: var(--chalk); stroke-width: 1; }
  .tip text { fill: var(--chalk); font-size: 11px; }
  .tip text.strong { font-weight: 700; font-size: 12px; }
  .table-toggle { margin-top: .75rem; }
  table { margin-top: .75rem; max-width: 22rem; }
  th, td { border-color: var(--rule); }
</style>
