// ui/features/account-mail/AuthCard.tsx

'use client';

import { ReactNode } from 'react';
import { Navbar } from '@/widgets/layout';

/** The narrow centered card the account mail pages share. */
export function AuthCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <Navbar />
      <div className="min-h-screen bg-card px-4 py-16">
        <div className="mx-auto max-w-md">
          <h1 className="mb-6 text-3xl font-bold text-primary">{title}</h1>
          {children}
        </div>
      </div>
    </>
  );
}
