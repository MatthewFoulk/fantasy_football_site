// Links between the Scorebook and the newsletter: the issue for a week, and the
// playoff odds it quoted (ESPN's, copied from the app), keyed by team id.
import { getIssues } from "./issues";
import { getSeason } from "./data";

export async function issueFor(season: number, week: number) {
  const issue = (await getIssues()).find((i) => i.data.season === season && i.data.week === week);
  if (!issue) return undefined;
  const q = issue.data.playoff_odds;
  const byOwner = new Map(getSeason(season).teams.map((t) => [t.owner_key, t.team_id]));
  return {
    href: `/times/${issue.id}/`,
    headline: issue.data.headline,
    odds: q ? new Map(Object.entries(q).flatMap(([owner, pct]) => (byOwner.has(owner) ? [[byOwner.get(owner)!, pct / 100]] : []))) : undefined,
  };
}
