// ui/shared/lib/branding-cache.ts

'use server';

import { updateTag } from 'next/cache';

// Expires the cached branding so public pages show a save at once.
export async function refreshPublicBranding(): Promise<void> {
  updateTag('branding');
}
