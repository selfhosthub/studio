// ui/widgets/layout/PageMarkdown.tsx

'use client';

import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkDirective from 'remark-directive';
import { useBranding } from '@/entities/organization';
import { usePageSettings } from '@/entities/site-content';
import { pageButtonVars } from '@/shared/lib/color';
import type { PageWidth } from '@/shared/api';
import { remarkPageExtras } from '@/shared/lib/markdown/page-plugins';

const PLUGINS = [remarkGfm, remarkDirective, remarkPageExtras];

const WIDTH_CLASS: Record<PageWidth, string> = { narrow: 'page-letter-narrow', standard: '', wide: 'page-letter-wide' };

// Page markdown as prose, with buttons in the page button colors.
export function PageProse({ body, className = '' }: { body: string; className?: string }) {
  const { branding } = useBranding();
  const style = usePageSettings();
  return (
    <div className={`page-letter ${className} prose prose-lg dark:prose-invert prose-semantic-lg`} style={pageButtonVars(branding.primaryColor, style.button_color, style.button_text_color)}>
      <ReactMarkdown remarkPlugins={PLUGINS}>{body}</ReactMarkdown>
    </div>
  );
}

// Renders a public page's markdown in one readable column.
export function PageMarkdown({ body, width = 'standard' }: { body: string; width?: PageWidth }) {
  if (!body.trim()) return null;
  return (
    <section className="py-16">
      <PageProse body={body} className={`${WIDTH_CLASS[width] ?? ''} mx-auto px-4`} />
    </section>
  );
}
