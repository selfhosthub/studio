// ui/app/[slug]/page.tsx

export const dynamic = 'force-dynamic';

import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { PublicFooter, PublicNavbar } from '@/widgets/layout';
import { CustomPageView } from '@/widgets/layout/CustomPageView';
import { getServerPage } from '@/shared/lib/site-pages';

interface Params {
  params: Promise<{ slug: string }>;
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const page = await getServerPage((await params).slug);
  return page ? { title: page.title, description: page.description ?? undefined } : {};
}

export default async function CustomPage({ params }: Params) {
  const page = await getServerPage((await params).slug);
  if (!page) notFound();
  return (
    <main className="flex min-h-screen flex-col bg-card">
      <PublicNavbar />
      <div className="flex-grow">
        <CustomPageView page={page} />
      </div>
      <PublicFooter />
    </main>
  );
}
