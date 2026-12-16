// @ts-check
import { defineConfig } from 'astro/config';

import svelte from '@astrojs/svelte';

// https://astro.build/config
export default defineConfig({
  site: 'https://fantasy-football-site.mewuzhere12.workers.dev',
  integrations: [svelte()]
});