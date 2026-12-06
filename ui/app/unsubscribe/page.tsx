// ui/app/unsubscribe/page.tsx

'use client';

import { Suspense, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { unsubscribeFromEmail } from '@/shared/api';
import { AuthCard } from '@/features/account-mail';

function UnsubscribeContent() {
  const token = useSearchParams().get('token') ?? '';
  const [state, setState] = useState<'working' | 'done' | 'failed'>(token ? 'working' : 'failed');
  const started = useRef(false);

  // Runs once; the link is safe to open again, so a repeat is harmless but not needed.
  useEffect(() => {
    if (!token || started.current) return;
    started.current = true;
    unsubscribeFromEmail(token).then(
      () => setState('done'),
      () => setState('failed'),
    );
  }, [token]);

  if (state === 'working') return <p className="text-secondary">Unsubscribing...</p>;
  if (state === 'failed') {
    return (
      <p className="text-secondary">
        This unsubscribe link is not valid. Sign in and choose which emails you get under{' '}
        <Link href="/settings/notifications" className="link font-semibold">Settings, then Notifications</Link>.
      </p>
    );
  }
  return (
    <div className="space-y-4">
      <p className="text-secondary">You will get no more notification email. Account email, such as password resets, still arrives.</p>
      <p className="text-secondary">
        Changed your mind? Sign in and turn notifications back on under{' '}
        <Link href="/settings/notifications" className="link font-semibold">Settings, then Notifications</Link>.
      </p>
    </div>
  );
}

export default function UnsubscribePage() {
  return (
    <AuthCard title="Unsubscribed">
      <Suspense fallback={null}>
        <UnsubscribeContent />
      </Suspense>
    </AuthCard>
  );
}
