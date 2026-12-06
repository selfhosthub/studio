// ui/app/(authenticated)/settings/site/components/SiteSectionNav.tsx

'use client';

import { SITE_TAB_GROUPS, type TabId } from '../types';

interface SiteSectionNavProps {
  active: TabId;
  onSelect: (tab: TabId) => void;
  /** Title of the custom page that replaces the home page, which hides the default home sections. */
  customHome: string | null;
}

// Grouped section list beside the editor, and a select on small screens.
export function SiteSectionNav({ active, onSelect, customHome }: SiteSectionNavProps) {
  return (
    <>
      <select
        aria-label="Section"
        className="form-select md:hidden"
        value={active}
        onChange={(e) => onSelect(e.target.value as TabId)}
      >
        {SITE_TAB_GROUPS.filter((g) => !(g.home && customHome)).map((g) => (
          <optgroup key={g.label} label={g.label}>
            {g.tabs.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
      <nav aria-label="Site content sections" className="hidden space-y-5 md:block">
        {SITE_TAB_GROUPS.map((g) => (
          <div key={g.label}>
            <h3 className="subnav-heading">{g.label}</h3>
            <ul className="mt-1 space-y-0.5">
              {g.home && customHome && (
                <li>
                  <button type="button" className="subnav-item" onClick={() => onSelect('pages')}>
                    Shows {customHome}
                  </button>
                </li>
              )}
              {!(g.home && customHome) && g.tabs.map((t) => (
                <li key={t.id}>
                  <button
                    type="button"
                    aria-current={active === t.id ? 'page' : undefined}
                    className={active === t.id ? 'subnav-item subnav-item-active' : 'subnav-item'}
                    onClick={() => onSelect(t.id)}
                  >
                    {t.label}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
    </>
  );
}
