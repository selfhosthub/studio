// ui/app/page.tsx

export const dynamic = 'force-dynamic';

import { PublicNavbar, PublicFooter } from '@/widgets/layout';
import HomeContent from '@/widgets/layout/HomeContent';
import { getServerHomePage } from '@/shared/lib/site-pages';

export default async function Home() {
  const homePage = await getServerHomePage();
  return (
    <main className="flex flex-col bg-card">
      <PublicNavbar />
      <div className="min-h-[calc(100dvh-3rem)]">
        <HomeContent homePage={homePage} />
      </div>
      <PublicFooter />
    </main>
  );
}
