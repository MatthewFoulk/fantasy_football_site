import { getCollection, type CollectionEntry } from "astro:content";
import type { ImageMetadata } from "astro";

const art = import.meta.glob<ImageMetadata>("../assets/newsletters/**/*.{png,jpg,jpeg,webp}", { eager: true, import: "default" });

/** The issue's own hero illustration, if it has one yet (not the placeholder). */
export function heroOf(issue: CollectionEntry<"newsletters">): ImageMetadata | undefined {
  const file = issue.data.hero?.file;
  return file ? art[`../assets/newsletters/${issue.id}/${file}`] : undefined;
}

/** All issues, oldest first. */
export async function getIssues(): Promise<CollectionEntry<"newsletters">[]> {
  const all = await getCollection("newsletters");
  return all.sort((a, b) => a.data.season - b.data.season || a.data.week - b.data.week);
}
