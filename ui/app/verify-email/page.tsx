// ui/app/verify-email/page.tsx

'use client';

import { Suspense, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { verifyEmail } from '@/shared/api';
import { useUser } from '@/entities/user';
import { AuthCard } from '@/features/account-mail';

function VerifyEmailContent() {
  const token = useSearchParams().get('token') ?? '';
  const { signInWithTokens } = useUser();
  const [error, setError] = useState<string | null>(token ? null : 'This link is incomplete.');
  const started = useRef(false);

  // A link is single use, so the confirmation runs once even under a double render.
  useEffect(() => {
    if (!token || started.current) return;
    started.current = true;
    void (async () => {
      try {
        await signInWithTokens(await verifyEmail(token));
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Could not confirm the address.');
      }
    })();
  }, [token, signInWithTokens]);

  if (error) {
    return (
      <div className="space-y-4">
        <div className="alert alert-error alert-error-text">{error}</div>
        <p className="text-secondary">
          Sign in with your email address and password to have a new link sent.{' '}
          <Link href="/login" className="link font-semibold">Sign in</Link>
        </p>
      </div>
    );
  }
  return <p className="text-secondary">Confirming your email address...</p>;
}

export default function VerifyEmailPage() {
  return (
    <AuthCard title="Confirm your email">
      <Suspense fallback={null}>
        <VerifyEmailContent />
      </Suspense>
    </AuthCard>
  );
}
