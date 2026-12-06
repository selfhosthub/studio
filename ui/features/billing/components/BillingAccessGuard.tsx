// ui/features/billing/components/BillingAccessGuard.tsx

'use client';

import { useEffect, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { Lock } from 'lucide-react';
import { BILLING_REQUIRED_EVENT } from '@/shared/api';
import { useUser } from '@/entities/user';
import { useBillingAccount } from '../useBillingAccount';
import { BILLING_PATH } from '../format';

export default function BillingAccessGuard({ children }: { children: React.ReactNode }) {
  const { user } = useUser();
  const { overview, reload } = useBillingAccount();
  const router = useRouter();
  const pathname = usePathname();
  const [signalled, setSignalled] = useState(false);

  const role = user?.role;
  const isAdmin = role === 'admin';
  const isMember = role === 'user';

  useEffect(() => {
    const onBillingRequired = () => {
      setSignalled(true);
      void reload();
    };
    window.addEventListener(BILLING_REQUIRED_EVENT, onBillingRequired);
    return () => window.removeEventListener(BILLING_REQUIRED_EVENT, onBillingRequired);
  }, [reload]);

  // An admin's loaded overview wins over the event, so paying clears the lock.
  const adminLocked = isAdmin && (overview ? overview.access.state === 'locked' : signalled);
  const memberLocked = isMember && signalled;
  const redirecting = adminLocked && pathname !== BILLING_PATH;

  useEffect(() => {
    if (redirecting) router.replace(BILLING_PATH);
  }, [redirecting, router]);

  if (memberLocked) {
    return (
      <div className="flex items-center justify-center min-h-[60vh] px-4">
        <div className="card max-w-md w-full p-8 text-center">
          <Lock className="w-8 h-8 text-warning mx-auto mb-4" />
          <h1 className="text-xl font-semibold text-primary mb-2">Your organization needs a plan</h1>
          <p className="text-secondary">
            Access is paused until an administrator of your organization chooses a plan. Contact your admin to continue.
          </p>
        </div>
      </div>
    );
  }

  if (redirecting) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-muted">Opening billing...</p>
      </div>
    );
  }

  return <>{children}</>;
}
