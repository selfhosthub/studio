// ui/widgets/layout/NavPageLinks.tsx

'use client';

import Link from 'next/link';
import { usePageSettings } from '@/entities/site-content';

// Navbar links to the custom pages marked to show in the navbar.
export default function NavPageLinks() {
  const pages = usePageSettings().pages.filter((p) => p.show_in_nav);
  if (pages.length === 0) return null;
  return (
    <div className="hidden items-center gap-4 md:flex">
      {pages.map((p) => (
        <Link key={p.slug} href={`/${p.slug}`} className="font-medium text-secondary transition-colors hover:text-primary">
          {p.title}
        </Link>
      ))}
    </div>
  );
}
