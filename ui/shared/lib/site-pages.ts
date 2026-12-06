// ui/shared/lib/site-pages.ts

/** Server-side loaders for custom pages, for Server Components. */

import { API_VERSION } from './config';
import { serverFetch } from './page-visibility';
import type { PublicPage, PublicPageSettings } from '@/shared/api';

const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

// A published custom page by its address, or null when there is none or the API is unreachable.
export async function getServerPage(slug: string): Promise<PublicPage | null> {
  if (!SLUG.test(slug)) return null;
  const response = await serverFetch(`${API_VERSION}/public/pages/${slug}`, { cache: 'no-store' });
  return response ? ((await response.json()) as PublicPage) : null;
}

// The custom page chosen as the home page, or null for the default home page.
export async function getServerHomePage(): Promise<PublicPage | null> {
  const response = await serverFetch(`${API_VERSION}/public/page-settings`, { cache: 'no-store' });
  if (!response) return null;
  const { home_slug } = (await response.json()) as PublicPageSettings;
  return home_slug ? getServerPage(home_slug) : null;
}
