import { getCollection, type CollectionEntry } from "astro:content";

/** All issues, oldest first. */
export async function getIssues(): Promise<CollectionEntry<"newsletters">[]> {
  const all = await getCollection("newsletters");
  return all.sort((a, b) => a.data.season - b.data.season || a.data.week - b.data.week);
}
