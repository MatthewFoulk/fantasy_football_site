<script lang="ts">
  // Standings table + season progression chart, linked: click teams in the table
  // (up to four) to trace them in the chart; hover a row to preview its line.
  type Row = {
    id: number; owner: string; team: string; place: number; move: number | null; record: string; pf: number;
    odds: number | null; power: number; form: string[]; streak: string; pa: number; allPlay: string; luck: number; ppg: number; left: string;
  };
  type Series = Record<number, { place: (number | null)[]; points: (number | null)[]; odds: number[] }>;
  let { rows, series, weeks, cut, week, final = false }: { rows: Row[]; series: Series; weeks: number[]; cut: number; week: number; final?: boolean } = $props();

  const palette = ["var(--stat-gold)", "var(--forest)", "var(--stat-blue)", "var(--stat-orange)"];
  let selected: number[] = $state([rows[0].id]);
  let hover: number | null = $state(null);
  let tab: "place" | "points" | "odds" = $state("place");
  let width = $state(520);
  const byId = new Map(rows.map((r) => [r.id, r]));
  const focus = $derived(byId.get(selected.at(-1) ?? rows[0].id)!);

  function toggle(id: number) {
    selected = selected.includes(id) ? selected.filter((s) => s !== id) : [...selected, id].slice(-4);
  }
  const colorOf = (id: number) => { const i = selected.indexOf(id); return i < 0 ? null : palette[i]; };
  const pct = (p: number) => (p >= 99.5 && p < 100 ? ">99%" : p > 0 && p < 0.5 ? "<1%" : `${Math.round(p)}%`);

  // chart geometry
  const height = 380, m = { t: 14, r: 92, b: 40, l: 40 };
  const n = rows.length;
  const yDomain = $derived.by((): [number, number] => {
    if (tab === "place") return [1, n];
    if (tab === "odds") return [0, 100];
    const pts = Object.values(series).flatMap((s) => s.points).filter((p): p is number => p != null);
    return [Math.floor(Math.min(...pts) / 20) * 20, Math.ceil(Math.max(...pts) / 20) * 20];
  });
  const x = (w: number) => m.l + (weeks.length > 1 ? ((w - 1) / (weeks.length - 1)) : 0.5) * (width - m.l - m.r);
  const y = (v: number) => {
    const [a, b] = yDomain;
    const t = (v - a) / (b - a || 1);
    return tab === "place" ? m.t + t * (height - m.t - m.b) : m.t + (1 - t) * (height - m.t - m.b);
  };
  const yTicks = $derived(tab === "place" ? Array.from({ length: n }, (_, i) => i + 1)
    : tab === "odds" ? [0, 25, 50, 75, 100]
    : Array.from({ length: (yDomain[1] - yDomain[0]) / 20 + 1 }, (_, i) => yDomain[0] + i * 20));
  const values = (id: number) => (tab === "place" ? series[id].place : tab === "points" ? series[id].points : series[id].odds);
  const path = (id: number) => {
    let d = "";
    values(id).forEach((v, i) => { if (v != null) d += `${d && values(id)[i - 1] != null ? "L" : "M"}${x(i + 1).toFixed(1)},${y(v).toFixed(1)}`; });
    return d;
  };
  const fmtVal = (v: number | null) => (v == null ? "–" : tab === "place" ? `${v}` : tab === "odds" ? pct(v) : v.toFixed(1));
  const ends = $derived.by(() => {
    // end labels for highlighted teams, nudged apart so they don't overlap
    const ids = [...selected, ...(hover != null && !selected.includes(hover) ? [hover] : [])];
    const out = ids.map((id) => ({ id, y: y(values(id).at(-1) ?? 0), v: values(id).at(-1) ?? null })).sort((a, b) => a.y - b.y);
    for (let i = 1; i < out.length; i++) if (out[i].y - out[i - 1].y < 20) out[i].y = out[i - 1].y + 20;
    return out;
  });
  const tabs = [{ k: "place", label: "Standings" }, { k: "points", label: "Scoring" }, { k: "odds", label: "Playoff odds" }] as const;
  const showOdds = rows.some((r) => r.odds != null);
</script>

<section class="sb" aria-labelledby="sb-h">
  <div class="tablecol">
    <div class="head"><h2 id="sb-h" class="sb-title">{final ? "Final standings" : "Standings"}</h2><span class="sub">{final ? "Regular season" : `Through Week ${week}`}</span></div>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th class="mvh"><span class="visually-hidden">Change since last week</span></th><th class="num">#</th><th>Manager</th><th class="num">W–L</th><th class="num">PF</th><th class="form">Last 5</th>
            {#if showOdds}<th class="oddsh">Playoff odds</th>{/if}
            <th class="num pr" title="Placeholder method: all-play win %">Power<br />ranking</th>
          </tr>
        </thead>
        <tbody>
          {#each rows as r (r.id)}
            {@const c = colorOf(r.id)}
            <tr
              class:cut={r.place === cut} class:sel={c != null} class:hov={hover === r.id}
              style={c ? `--sel:${c}` : ""}
              onclick={() => toggle(r.id)} onmouseenter={() => (hover = r.id)} onmouseleave={() => (hover = null)}
            >
              <td class="mvc">{#if r.move}<span class="mv" class:up={r.move > 0} class:down={r.move < 0} aria-label={`${r.move > 0 ? "up" : "down"} ${Math.abs(r.move)}`}>{r.move > 0 ? "▲" : "▼"}{Math.abs(r.move)}</span>{/if}</td>
              <td class="num place">{r.place}</td>
              <td class="owner">
                <button type="button" aria-pressed={c != null} title={r.team}>{r.owner}</button>
              </td>
              <td class="num">{r.record}</td>
              <td class="num">{Math.round(r.pf)}</td>
              <td class="form" aria-label={`Last ${r.form.length}: ${r.form.join(" ")}`}>
                {#each r.form as f}<i class={f.toLowerCase()}></i>{/each}
              </td>
              {#if showOdds}
                <td class="odds"><span class="pv">{r.odds == null ? "–" : pct(r.odds)}</span><span class="bar"><span style={`width:${r.odds ?? 0}%`}></span></span></td>
              {/if}
              <td class="num">{r.power}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
    <p class="note">Click managers to trace them in the chart. ▲▼ places moved since last week. Last 5: filled = win, hollow = loss. Playoff odds and power rankings use placeholder methods for now.</p>
  </div>

  <div class="chartcol">
    <div class="head"><h2 class="sb-title">Season progression</h2></div>
    <div class="tabs" role="tablist">
      {#each tabs as t}
        <button role="tab" aria-selected={tab === t.k} class:on={tab === t.k} onclick={() => (tab = t.k)}>{t.label}</button>
      {/each}
    </div>
    <div class="chart" bind:clientWidth={width}>
      <svg {width} {height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${tabs.find((t) => t.k === tab)?.label} by week for every team, selected teams highlighted`}>
        {#each yTicks as t}
          <line x1={m.l} x2={width - m.r} y1={y(t)} y2={y(t)} class="grid" />
          <text x={m.l - 8} y={y(t) + 4} text-anchor="end" class="ax">{tab === "odds" ? `${t}%` : t}</text>
        {/each}
        {#each weeks as w}
          <text x={x(w)} y={height - m.b + 18} text-anchor="middle" class="ax">{w}</text>
        {/each}
        <text x={(m.l + width - m.r) / 2} y={height - 4} text-anchor="middle" class="axt">Week</text>
        {#if tab === "place"}
          <line x1={m.l} x2={width - m.r} y1={(y(cut) + y(cut + 1)) / 2} y2={(y(cut) + y(cut + 1)) / 2} class="cutline" />
        {/if}
        {#each rows as r (r.id)}
          {#if colorOf(r.id) == null && hover !== r.id}<path d={path(r.id)} class="line bg" />{/if}
        {/each}
        {#if hover != null && colorOf(hover) == null}<path d={path(hover)} class="line hv" />{/if}
        {#each selected as id, i (id)}
          <path d={path(id)} class="line fg" style={`stroke:${palette[i]}`} />
          {#each values(id) as v, k}
            {#if v != null}<circle cx={x(k + 1)} cy={y(v)} r={k === values(id).length - 1 ? 4.5 : 2.6} style={`fill:${palette[i]}`} />{/if}
          {/each}
        {/each}
        {#each ends as e (e.id)}
          <text x={width - m.r + 8} y={e.y + 4} class="end" style={`fill:${colorOf(e.id) ?? "var(--text)"}`}>{byId.get(e.id)?.owner} ({fmtVal(e.v)})</text>
        {/each}
      </svg>
    </div>
    {#if focus}
      <dl class="detail">
        <div class="dh"><strong>{focus.owner}</strong> <span class="muted">{focus.team}</span></div>
        <div><dt>Streak</dt><dd>{focus.streak}</dd></div>
        <div><dt>Pts against</dt><dd>{Math.round(focus.pa)}</dd></div>
        <div><dt>Per game</dt><dd>{focus.ppg.toFixed(1)}</dd></div>
        <div><dt>All-play</dt><dd>{focus.allPlay}</dd></div>
        <div><dt>Luck</dt><dd>{focus.luck > 0 ? "+" : ""}{focus.luck.toFixed(1)} W</dd></div>
        {#if focus.left}<div class="wide"><dt>Left to play</dt><dd>{focus.left}</dd></div>{/if}
      </dl>
    {/if}
  </div>
</section>

<style>
  .sb { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 2.5rem; padding: 1.5rem 0 1.25rem; border-bottom: 1px solid var(--rule); }
  .chartcol { border-left: 1px solid var(--rule); padding-left: 2.5rem; min-width: 0; }
  .head { display: flex; align-items: baseline; gap: 1rem; margin-bottom: .75rem; }
  h2 { font-size: clamp(1.7rem, 3.4vw, 2.3rem); color: var(--forest); margin: 0; }
  .sub { font-family: var(--font-serif); font-style: italic; font-size: 1.05rem; }
  .scroll { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font: 1rem var(--font-serif); font-variant-numeric: lining-nums tabular-nums; }
  thead th { background: var(--forest); color: #f3ead7; font: 600 .75rem var(--font-sans); letter-spacing: .12em; text-transform: uppercase; padding: .55rem .5rem; text-align: left; border: 0; }
  td { padding: .38rem .5rem; border-bottom: 1px solid #e3ddcf; white-space: nowrap; }
  .num { text-align: right; }
  tbody tr { cursor: pointer; }
  tbody tr:hover, tbody tr.hov { background: #f3eee2; }
  tr.sel td:first-child { box-shadow: inset 4px 0 0 var(--sel); }
  .mvc { width: 1.9rem; padding-right: 0; }
  thead th.pr { line-height: 1.15; font-size: .68rem; }
  tr.sel .owner button { color: var(--sel); font-weight: 700; }
  tr.cut td { border-bottom: 2px dashed var(--red); }
  .place { color: var(--stat-gold); font-weight: 700; width: 1.6rem; }
  .mv { font: 600 .68rem var(--font-sans); white-space: nowrap; }
  .mv.up { color: var(--win); } .mv.down { color: var(--red); }
  .owner button { all: unset; cursor: pointer; font-weight: 600; font-size: 1.05rem; }
  .owner button:focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }
  .form { white-space: nowrap; }
  .form i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 3px; }
  .form i.w { background: var(--win); }
  .form i.l { border: 1.5px solid var(--stat-red); box-sizing: border-box; }
  .form i.t { background: #b7b1a3; }
  th.form { font-size: .7rem; padding-left: .9rem; }
  td.form { padding-left: .9rem; }
  .odds { white-space: nowrap; min-width: 8.5rem; }
  .pv { display: inline-block; width: 2.8rem; text-align: right; font-size: .9rem; margin-right: .5rem; }
  .bar { display: inline-block; width: 4.8rem; height: 9px; background: #e4dfd2; vertical-align: middle; }
  .bar span { display: block; height: 100%; background: #6e9a73; }
  .note { font: .78rem/1.45 var(--font-sans); color: var(--text-muted); margin: .6rem 0 0; }

  .tabs { display: flex; gap: 2rem; border-bottom: 1px solid var(--rule); margin-bottom: .5rem; }
  .tabs button { all: unset; cursor: pointer; font: 600 .82rem var(--font-sans); letter-spacing: .12em; text-transform: uppercase; padding: .5rem 0; border-bottom: 3px solid transparent; color: var(--text-muted); }
  .tabs button.on { color: var(--text); border-bottom-color: var(--gold); }
  .tabs button:focus-visible { outline: 2px solid var(--gold); }
  /* scales with its box until hydrated (client:visible renders at the default width), 1:1 after */
  svg { display: block; overflow: visible; width: 100%; height: auto; }
  .grid { stroke: #ebe6da; }
  .ax { font: 12px var(--font-sans); fill: #6f6a60; }
  .axt { font: 13px var(--font-serif); fill: var(--text-muted); }
  .cutline { stroke: var(--red); stroke-dasharray: 4 4; opacity: .6; }
  .line { fill: none; stroke-linejoin: round; stroke-linecap: round; }
  .line.bg { stroke: #d3cec2; stroke-width: 1.2; }
  .line.hv { stroke: #6f6a60; stroke-width: 2; }
  .line.fg { stroke-width: 2.6; }
  .end { font: 600 13px var(--font-sans); }
  .detail { display: grid; grid-template-columns: repeat(5, auto); gap: .3rem 1.2rem; margin: .75rem 0 0; font: .85rem var(--font-sans); }
  .detail .dh, .detail .wide { grid-column: 1 / -1; }
  .detail dt { font-size: .68rem; letter-spacing: .1em; text-transform: uppercase; color: var(--text-muted); }
  .detail dd { margin: 0; font-weight: 600; }
  .muted { color: var(--text-muted); font-weight: 400; }
  @media (max-width: 1000px) {
    .sb { grid-template-columns: minmax(0, 1fr); }
    .chartcol { border-left: 0; padding-left: 0; }
    .detail { grid-template-columns: repeat(3, auto); }
  }
  @media (max-width: 600px) {
    .form, th.form { display: none; }
    .bar { width: 2.6rem; }
    td, thead th { padding-left: .3rem; padding-right: .3rem; }
  }
</style>
