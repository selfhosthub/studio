// ui/app/(authenticated)/settings/site/types.ts

export interface Testimonial {
  name: string;
  title: string;
  feedback: string;
  avatar_url?: string;
}

export interface FeatureBlock {
  id: string;
  title: string;
  description: string;
  thumbnail: string;
  media_type: 'image' | 'video';
  workflow_id?: string | null;
  sort_order: number;
  icon?: string | null;
  visible?: boolean;
}

export interface HeroConfig {
  visible: boolean;
  headline: string | null;
  subtext: string | null;
  cta_text: string | null;
  cta_link: string | null;
}

export interface SiteContent {
  id: string;
  page_id: string;
  content: Record<string, any>;
  updated_at: string;
}

export type TabId =
  | 'pages'
  | 'hero'
  | 'features'
  | 'testimonials'
  | 'about'
  | 'contact'
  | 'support'
  | 'docs'
  | 'privacy'
  | 'terms'
  | 'visibility'
  | 'compliance'
  | 'disclosures';

export interface SiteTabGroup {
  label: string;
  /** Sections that edit the default home page, hidden while a custom page replaces it. */
  home?: boolean;
  tabs: { id: TabId; label: string }[];
}

export const SITE_TAB_GROUPS: SiteTabGroup[] = [
  {
    label: 'Site',
    tabs: [{ id: 'pages', label: 'Pages' }],
  },
  {
    label: 'Home page',
    home: true,
    tabs: [
      { id: 'hero', label: 'Hero' },
      { id: 'features', label: 'Feature Blocks' },
      { id: 'testimonials', label: 'Testimonials' },
    ],
  },
  {
    label: 'Built-in pages',
    tabs: [
      { id: 'about', label: 'About' },
      { id: 'contact', label: 'Contact' },
      { id: 'support', label: 'Support' },
      { id: 'docs', label: 'Documentation' },
      { id: 'privacy', label: 'Privacy Policy' },
      { id: 'terms', label: 'Terms of Service' },
    ],
  },
  {
    label: 'Compliance',
    tabs: [
      { id: 'compliance', label: 'Subscription Compliance' },
      { id: 'disclosures', label: 'Disclosures' },
    ],
  },
];

// Every section with its full name, for messages outside the grouped list
export const SITE_TABS = [
  ...SITE_TAB_GROUPS.flatMap((g) => g.tabs.map((t) => ({ ...t, label: g.home ? `Home: ${t.label}` : t.label }))),
  { id: 'visibility' as TabId, label: 'Page visibility' },
];

export interface SitePageHero {
  visible: boolean;
  headline: string | null;
  subtext: string | null;
  cta_text: string | null;
  cta_link: string | null;
}

export interface PageButtonColors {
  button_color: string | null;
  button_text_color: string | null;
}

export interface SitePage {
  slug: string;
  title: string;
  description: string | null;
  published: boolean;
  show_in_nav: boolean;
  hero: SitePageHero;
  body: string;
  width?: PageWidth;
}

export type PageWidth = 'narrow' | 'standard' | 'wide';

export const PAGE_WIDTHS: { value: PageWidth; label: string }[] = [
  { value: 'narrow', label: 'Narrow (680px, a classic letter)' },
  { value: 'standard', label: 'Standard (800px)' },
  { value: 'wide', label: 'Wide (1024px, for images and tables)' },
];

export interface PageVisibility {
  about: boolean;
  compliance: boolean;
  contact: boolean;
  docs: boolean;
  privacy: boolean;
  support: boolean;
  terms: boolean;
}

export interface DisclosureBlock {
  key: string;
  title: string;
  enabled: boolean;
  content: string;
}

export interface ComplianceSettings {
  rosca_enabled: boolean;
  trial_disclosure: string;
  recurring_disclosure: string;
  one_time_disclosure: string;
  cancellation_instructions: string;
  consent_checkbox_text: string;
  registration_disclosure: string;
}
