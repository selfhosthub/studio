// ui/app/(authenticated)/settings/site/pages.ts

import type { SitePage } from './types';

export const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

export const RESERVED_SLUGS = new Set([
  'about', 'ai-prompts', 'api', 'audio', 'audit', 'auth', 'comfyui', 'compliance', 'contact',
  'dashboard', 'docs', 'files', 'images', 'infrastructure', 'instances', 'login',
  'logout', 'notifications', 'organization', 'organizations', 'pricing', 'privacy', 'providers',
  'register', 'run', 'secrets', 'settings', 'support', 'terms', 'workflows', 'home', 'pages',
  'static', 'public', 'admin', 'forgot-password', 'reset-password', 'verify-email', 'accept-invite', 'unsubscribe',
]);

// A page address from a title: lowercase words joined by hyphens.
export const slugify = (title: string): string =>
  title
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60)
    .replace(/-+$/, '');

// Why an address cannot be used, or null when it can.
export function slugProblem(slug: string, pages: SitePage[], index: number): string | null {
  if (!slug) return 'Give the page an address.';
  if (!SLUG_PATTERN.test(slug)) return 'Use lowercase letters, numbers and single hyphens.';
  if (RESERVED_SLUGS.has(slug)) return 'A built-in page already uses this address.';
  if (pages.some((p, i) => i !== index && p.slug === slug)) return 'Another page already uses this address.';
  return null;
}

// The links a hero button can point at: sign-up, pricing, login and every custom page.
export function heroLinkOptions(pages: SitePage[]): { value: string; label: string }[] {
  return [
    { value: '/register', label: 'Sign up' },
    { value: '/pricing', label: 'Pricing' },
    { value: '/login', label: 'Log in' },
    { value: '/contact', label: 'Contact' },
    ...pages.filter((p) => p.slug).map((p) => ({ value: `/${p.slug}`, label: `Page: ${p.title || p.slug}` })),
  ];
}

export const STARTER_BODY = `# The result your customer wants, in one line

Open with the problem they have today, in their words. Then promise the outcome: ==the one thing that makes this worth paying for==.

::button[See plans and pricing]{href=/pricing}

## What you get

- The first benefit, stated as a result
- The second benefit
- The third benefit

> "A short quote from a happy customer about the result they got."
>
> **Customer name**, their role

## Start today

Say what happens when they sign up, and that they can cancel anytime.

::button[Start your free trial]{href=/register}

P.S. Repeat the main promise in one sentence for the reader who skipped to the end.
`;

export interface PageTemplate {
  id: string;
  label: string;
  body: string;
  hero: SitePage['hero'];
}

// Starting points offered beside Add page
export const PAGE_TEMPLATES: PageTemplate[] = [
  {
    id: 'sales-letter',
    label: 'Sales letter',
    body: STARTER_BODY,
    hero: { visible: true, headline: null, subtext: null, cta_text: 'See pricing', cta_link: '/pricing' },
  },
];

// A new draft page: blank with its title as the hero headline, or filled from a template.
export const newPage = (n: number, template?: PageTemplate): SitePage => ({
  slug: `new-page-${n}`,
  title: 'New page',
  description: null,
  published: false,
  show_in_nav: false,
  hero: template?.hero ?? { visible: true, headline: null, subtext: null, cta_text: null, cta_link: null },
  body: template?.body ?? '',
  width: 'standard',
});

export const MARKDOWN_EXTRAS_HELP =
  'Markdown. Use Insert button for a big button and Highlight for marker-pen text. To color one button, add bg=#rrggbb color=#rrggbb inside its { }.';
