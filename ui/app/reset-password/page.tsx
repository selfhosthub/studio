// ui/app/reset-password/page.tsx

'use client';

import { Suspense, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { resetPassword } from '@/shared/api';
import { AuthCard, NewPasswordForm } from '@/features/account-mail';

function ResetPasswordContent() {
  const token = useSearchParams().get('token') ?? '';
  const [done, setDone] = useState(false);

  if (!token) {
    return (
      <p className="text-secondary">
        This link is incomplete. <Link href="/forgot-password" className="link">Ask for a new one.</Link>
      </p>
    );
  }
  if (done) {
    return (
      <div className="space-y-4">
        <p className="text-secondary">Your password is changed, and every other session is signed out.</p>
        <Link href="/login" className="btn-primary inline-block">Sign in</Link>
      </div>
    );
  }
  return (
    <NewPasswordForm
      submitLabel="Change password"
      busyLabel="Changing..."
      onSubmit={async (password) => {
        await resetPassword(token, password);
        setDone(true);
      }}
    />
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthCard title="Choose a new password">
      <Suspense fallback={null}>
        <ResetPasswordContent />
      </Suspense>
    </AuthCard>
  );
}
