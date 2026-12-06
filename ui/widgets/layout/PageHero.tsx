// ui/widgets/layout/PageHero.tsx

'use client';

import type { CSSProperties } from 'react';
import Link from 'next/link';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkDirective from 'remark-directive';
import { useBranding } from '@/entities/organization';
import { heroButtonVars } from '@/shared/lib/color';
import { remarkPageExtras } from '@/shared/lib/markdown/page-plugins';

interface PageHeroProps {
  headline: string;
  subtext?: string | null;
  ctaText?: string | null;
  ctaHref?: string | null;
  children?: React.ReactNode;
}

const PLUGINS = [remarkGfm, remarkDirective, remarkPageExtras];


const gradient = (start?: string, end?: string): CSSProperties => ({
  background: `linear-gradient(135deg, ${start || '#2563EB'} 0%, ${end || '#4F46E5'} 100%)`,
});

// A page's opening banner in the brand gradient, with markdown subtext and an optional button.
export function PageHero({ headline, subtext, ctaText, ctaHref, children }: PageHeroProps) {
  const { branding } = useBranding();
  const button = ctaText && ctaHref;
  return (
    <section className="py-16 text-white" style={gradient(branding.heroGradientStart, branding.heroGradientEnd)}>
      <div
        className="container mx-auto px-4 text-center"
        style={heroButtonVars(branding.primaryColor)}
      >
        <h1 className="text-4xl font-bold md:text-5xl">{headline}</h1>
        {subtext && (
          <div className="page-hero-subtext mx-auto mt-4 max-w-3xl text-xl opacity-90">
            <ReactMarkdown remarkPlugins={PLUGINS}>{subtext}</ReactMarkdown>
          </div>
        )}
        {button && (
          <Link href={ctaHref} className="btn-primary mt-8 inline-block px-8 py-4 text-lg font-semibold">
            {ctaText}
          </Link>
        )}
        {children && <div className="mt-4">{children}</div>}
      </div>
    </section>
  );
}
