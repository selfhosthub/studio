// ui/app/(authenticated)/settings/site/components/PagesTab.tsx

'use client';

import { useState } from 'react';
import Link from 'next/link';
import { ChevronDown, ChevronUp, ExternalLink } from 'lucide-react';
import { ActionButton } from '@/shared/ui';
import { MarkdownEditor } from '@/shared/ui/MarkdownEditor';
import { PAGE_WIDTHS, type PageButtonColors, type PageWidth, type SitePage } from '../types';
import { PageButtonsField } from './PageButtonsField';
import { MARKDOWN_EXTRAS_HELP, PAGE_TEMPLATES, heroLinkOptions, newPage, slugProblem, slugify, type PageTemplate } from '../pages';

interface PagesTabProps {
  pages: SitePage[];
  setPages: (update: (prev: SitePage[]) => SitePage[]) => void;
  confirmRemove: (title: string) => Promise<boolean>;
  buttons: PageButtonColors;
  setButtons: (value: PageButtonColors) => void;
  homeSlug: string | null;
  setHomeSlug: (slug: string | null) => void;
}

export function PagesTab({ pages, setPages, confirmRemove, buttons, setButtons, homeSlug, setHomeSlug }: PagesTabProps) {
  const [open, setOpen] = useState<number | null>(null);
  const [slugTouched, setSlugTouched] = useState<Set<number>>(new Set());

  const update = (index: number, patch: Partial<SitePage>) => {
    if (patch.slug !== undefined && pages[index]?.slug === homeSlug) setHomeSlug(patch.slug);
    setPages((prev) => prev.map((p, i) => (i === index ? { ...p, ...patch } : p)));
  };
  const updateHero = (index: number, patch: Partial<SitePage['hero']>) =>
    setPages((prev) => prev.map((p, i) => (i === index ? { ...p, hero: { ...p.hero, ...patch } } : p)));

  const setTitle = (index: number, title: string) =>
    update(index, slugTouched.has(index) ? { title } : { title, slug: slugify(title) });

  const add = (template?: PageTemplate) => {
    setPages((prev) => [...prev, newPage(prev.length + 1, template)]);
    setOpen(pages.length);
  };

  const move = (index: number, by: -1 | 1) =>
    setPages((prev) => {
      const next = [...prev];
      [next[index], next[index + by]] = [next[index + by], next[index]];
      return next;
    });

  const remove = async (index: number) => {
    if (!(await confirmRemove('Delete page?'))) return;
    if (pages[index]?.slug === homeSlug) setHomeSlug(null);
    setPages((prev) => prev.filter((_, i) => i !== index));
    setOpen(null);
  };

  const links = heroLinkOptions(pages);

  return (
    <div className="space-y-8">
      <div>
        <h3 className="section-title">Pages</h3>
        <p className="mt-1 text-sm text-muted">
          Every public page in one place. Add your own, such as a sales letter for one service, and show it in the navbar.
        </p>
      </div>

      <div className="max-w-xl">
        <label htmlFor="home-page-shows" className="form-label">Home page shows</label>
        <select
          id="home-page-shows"
          className="form-select w-full"
          value={homeSlug ?? ''}
          onChange={(e) => setHomeSlug(e.target.value || null)}
        >
          <option value="">The default home page (hero, body, feature blocks, testimonials)</option>
          {pages
            .filter((p) => p.slug)
            .map((p) => (
              <option key={p.slug} value={p.slug}>
                {p.title || p.slug}
                {p.published ? '' : ' (draft, shows once published)'}
              </option>
            ))}
        </select>
      </div>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h4 className="text-sm font-semibold text-primary">Your pages</h4>
          <div className="flex items-center gap-2">
            <select
              aria-label="Add from a template"
              className="form-select w-auto py-1 text-sm"
              value=""
              onChange={(e) => add(PAGE_TEMPLATES.find((t) => t.id === e.target.value))}
            >
              <option value="" disabled>
                Add from a template
              </option>
              {PAGE_TEMPLATES.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.label}
                </option>
              ))}
            </select>
            <button type="button" className="btn-primary-sm" onClick={() => add()}>
              Add page
            </button>
          </div>
        </div>
        {pages.length === 0 && <p className="text-sm text-muted">No pages yet. Add a blank page or start from a template.</p>}
        {pages.map((page, index) => {
          const problem = slugProblem(page.slug, pages, index);
          const isOpen = open === index;
          return (
            <div key={index} className="rounded-lg border border-primary">
              <div className="flex items-center gap-3 px-4 py-3">
                <button
                  type="button"
                  className="flex-1 text-left"
                  aria-expanded={isOpen}
                  onClick={() => setOpen(isOpen ? null : index)}
                >
                  <span className="font-medium text-primary">{page.title || 'Untitled'}</span>{' '}
                  <span className="text-sm text-muted">/{page.slug}</span>
                </button>
                <span className={page.published ? 'badge-success' : 'badge-default'}>{page.published ? 'Published' : 'Draft'}</span>
                {page.show_in_nav && <span className="badge-info">In navbar</span>}
                <button type="button" className="btn-icon" aria-label={`Move ${page.title} up`} disabled={index === 0} onClick={() => move(index, -1)}>
                  <ChevronUp size={16} />
                </button>
                <button
                  type="button"
                  className="btn-icon"
                  aria-label={`Move ${page.title} down`}
                  disabled={index === pages.length - 1}
                  onClick={() => move(index, 1)}
                >
                  <ChevronDown size={16} />
                </button>
                <ActionButton variant="change" onClick={() => setOpen(isOpen ? null : index)}>
                  {isOpen ? 'Close' : 'Edit'}
                </ActionButton>
              </div>

              {isOpen && (
                <div className="space-y-6 border-t border-primary p-4">
                  <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                    <div>
                      <label htmlFor={`page-title-${index}`} className="form-label">Title</label>
                      <input id={`page-title-${index}`} className="form-input" maxLength={80} value={page.title} onChange={(e) => setTitle(index, e.target.value)} />
                    </div>
                    <div>
                      <label htmlFor={`page-slug-${index}`} className="form-label">Address</label>
                      <input
                        id={`page-slug-${index}`}
                        className="form-input"
                        maxLength={60}
                        value={page.slug}
                        onChange={(e) => {
                          setSlugTouched((prev) => new Set(prev).add(index));
                          update(index, { slug: e.target.value.toLowerCase() });
                        }}
                      />
                      {problem ? <p className="form-helper text-danger">{problem}</p> : <p className="form-helper">Shown at /{page.slug}</p>}
                    </div>
                    <div className="md:col-span-2">
                      <label htmlFor={`page-description-${index}`} className="form-label">Description</label>
                      <input
                        id={`page-description-${index}`}
                        className="form-input"
                        maxLength={300}
                        value={page.description ?? ''}
                        onChange={(e) => update(index, { description: e.target.value || null })}
                      />
                      <p className="form-helper">Shown in search results and link previews.</p>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-6">
                    <label className="flex items-center gap-2 text-sm text-primary">
                      <input type="checkbox" className="form-checkbox" checked={page.published} onChange={(e) => update(index, { published: e.target.checked })} />
                      Published
                    </label>
                    <label className="flex items-center gap-2 text-sm text-primary">
                      <input type="checkbox" className="form-checkbox" checked={page.show_in_nav} onChange={(e) => update(index, { show_in_nav: e.target.checked })} />
                      Show in navbar
                    </label>
                    <label className="flex items-center gap-2 text-sm text-primary">
                      <input type="checkbox" className="form-checkbox" checked={page.hero.visible} onChange={(e) => updateHero(index, { visible: e.target.checked })} />
                      Show a hero banner
                    </label>
                  </div>

                  {page.hero.visible && (
                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                      <div className="md:col-span-2">
                        <label htmlFor={`page-hero-headline-${index}`} className="form-label">Hero headline</label>
                        <input
                          id={`page-hero-headline-${index}`}
                          className="form-input"
                          placeholder={page.title}
                          value={page.hero.headline ?? ''}
                          onChange={(e) => updateHero(index, { headline: e.target.value || null })}
                        />
                      </div>
                      <div className="md:col-span-2">
                        <label htmlFor={`page-hero-subtext-${index}`} className="form-label">Hero subtext (Markdown)</label>
                        <MarkdownEditor
                          id={`page-hero-subtext-${index}`}
                          value={page.hero.subtext ?? ''}
                          onChange={(subtext) => updateHero(index, { subtext: subtext || null })}
                          rows={4}
                          pageExtras
                        />
                      </div>
                      <div>
                        <label htmlFor={`page-hero-cta-text-${index}`} className="form-label">Hero button text</label>
                        <input
                          id={`page-hero-cta-text-${index}`}
                          className="form-input"
                          value={page.hero.cta_text ?? ''}
                          onChange={(e) => updateHero(index, { cta_text: e.target.value || null })}
                        />
                      </div>
                      <div>
                        <label htmlFor={`page-hero-cta-link-${index}`} className="form-label">Hero button goes to</label>
                        <select
                          id={`page-hero-cta-link-${index}`}
                          className="form-select w-full"
                          value={page.hero.cta_link ?? ''}
                          onChange={(e) => updateHero(index, { cta_link: e.target.value || null })}
                        >
                          <option value="">No button</option>
                          {links.map((l) => (
                            <option key={l.value} value={l.value}>{l.label}</option>
                          ))}
                        </select>
                      </div>
                    </div>
                  )}

                  <div className="max-w-sm">
                    <label htmlFor={`page-width-${index}`} className="form-label">Text width</label>
                    <select
                      id={`page-width-${index}`}
                      className="form-select w-full"
                      value={page.width ?? 'standard'}
                      onChange={(e) => update(index, { width: e.target.value as PageWidth })}
                    >
                      {PAGE_WIDTHS.map((w) => (
                        <option key={w.value} value={w.value}>{w.label}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label htmlFor={`page-body-${index}`} className="form-label">Body</label>
                    <MarkdownEditor id={`page-body-${index}`} value={page.body} onChange={(body) => update(index, { body })} rows={18} pageExtras />
                    <p className="form-helper">{MARKDOWN_EXTRAS_HELP}</p>
                  </div>

                  <div className="flex items-center justify-between">
                    {page.published && !problem ? (
                      <Link href={`/${page.slug}`} target="_blank" className="inline-flex items-center gap-1 text-sm text-info hover:underline">
                        View page <ExternalLink size={14} />
                      </Link>
                    ) : (
                      <span className="text-sm text-muted">Publish and save to view it.</span>
                    )}
                    <button type="button" className="btn-danger text-sm" onClick={() => remove(index)}>
                      Delete page
                    </button>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </section>

      <PageButtonsField value={buttons} onChange={setButtons} />
    </div>
  );
}
