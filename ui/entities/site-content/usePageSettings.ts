// ui/entities/site-content/usePageSettings.ts

'use client';

import { useEffect, useState } from 'react';
import { getPublicPageSettings, type PublicPageSettings } from '@/shared/api';

const EMPTY: PublicPageSettings = { pages: [], button_color: null, button_text_color: null, home_slug: null };
let cached: Promise<PublicPageSettings> | null = null;

// Navbar pages and page button colors, fetched once per page load.
export function usePageSettings(): PublicPageSettings {
  const [settings, setSettings] = useState<PublicPageSettings>(EMPTY);
  useEffect(() => {
    let active = true;
    cached ??= getPublicPageSettings().catch(() => EMPTY);
    cached.then((s) => active && setSettings(s));
    return () => {
      active = false;
    };
  }, []);
  return settings;
}
