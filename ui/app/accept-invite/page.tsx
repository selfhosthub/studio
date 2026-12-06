// ui/app/accept-invite/page.tsx

'use client';

import { Suspense } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { acceptInvite } from '@/shared/api';
import { useUser } from '@/entities/user';
import { AuthCard, NewPasswordForm } from '@/features/account-mail';

function AcceptInviteContent() {
  const token = useSearchParams().get('token') ?? '';
  const { signInWithTokens } = useUser();

  if (!token) {
    return (
      <p className="text-secondary">
        This link is incomplete. Ask the person who invited you to send it again, or <Link href="/login" className="link">sign in</Link>.
      </p>
    );
  }
  return (
    <div className="space-y-6">
      <p className="text-secondary">Choose a password to finish setting up your account.</p>
      <NewPasswordForm
        submitLabel="Set password and sign in"
        busyLabel="Setting up..."
        onSubmit={async (password) => {
          await signInWithTokens(await acceptInvite(token, password), '/dashboard');
        }}
      />
    </div>
  );
}

export default function AcceptInvitePage() {
  return (
    <AuthCard title="Welcome">
      <Suspense fallback={null}>
        <AcceptInviteContent />
      </Suspense>
    </AuthCard>
  );
}
