// ui/widgets/layout/CustomPageView.tsx

'use client';

import type { PublicPage } from '@/shared/api';
import { PageHero } from './PageHero';
import { PageMarkdown } from './PageMarkdown';

// A custom page: its hero when shown, then its markdown body.
export function CustomPageView({ page }: { page: PublicPage }) {
  return (
    <>
      {page.hero.visible && (
        <PageHero headline={page.hero.headline || page.title} subtext={page.hero.subtext} ctaText={page.hero.cta_text} ctaHref={page.hero.cta_link} />
      )}
      <PageMarkdown body={page.body} width={page.width} />
    </>
  );
}
