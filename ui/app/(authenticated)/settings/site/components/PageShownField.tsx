// ui/app/(authenticated)/settings/site/components/PageShownField.tsx

'use client';

import Link from 'next/link';
import { ExternalLink } from 'lucide-react';

interface PageShownFieldProps {
  id: string;
  href: string;
  shown: boolean;
  onChange: (shown: boolean) => void;
}

// Whether a built-in page is live, with a link to open it.
export function PageShownField({ id, href, shown, onChange }: PageShownFieldProps) {
  return (
    <div className="card-section flex items-center justify-between">
      <div>
        <label htmlFor={`page-shown-${id}`} className="text-sm font-medium text-primary">
          Show this page
        </label>
        <p className="text-sm text-muted">When off, {href} and its links are hidden.</p>
      </div>
      <div className="flex items-center gap-4">
        <Link href={href} target="_blank" className="link inline-flex items-center gap-1 text-sm">
          View <ExternalLink size={14} />
        </Link>
        <label className="relative inline-flex cursor-pointer items-center">
          <input
            id={`page-shown-${id}`}
            type="checkbox"
            checked={shown}
            onChange={(e) => onChange(e.target.checked)}
            className="peer sr-only"
          />
          <div className="toggle-switch"></div>
        </label>
      </div>
    </div>
  );
}
