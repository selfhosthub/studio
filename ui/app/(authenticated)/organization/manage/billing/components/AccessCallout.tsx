// ui/app/(authenticated)/organization/manage/billing/components/AccessCallout.tsx

'use client';

import type { AccessDecision } from '@/shared/api';
import { formatDay } from '@/features/billing';

export default function AccessCallout({ access }: { access: AccessDecision }) {
  if (access.state === 'locked') {
    return (
      <div className="alert alert-error" role="alert">
        <p className="alert-error-text font-semibold">Your organization is locked.</p>
        <p className="alert-error-text text-sm">Choose a plan below to restore access for everyone.</p>
      </div>
    );
  }

  if (access.state === 'grace') {
    return (
      <div className="alert alert-warning" role="status">
        <p className="alert-warning-text font-semibold">
          {access.grace_until ? `Choose a plan by ${formatDay(access.grace_until)}.` : 'Choose a plan.'}
        </p>
        <p className="alert-warning-text text-sm">Without a plan, your organization is locked when the grace period ends.</p>
      </div>
    );
  }

  if (access.reason === 'exempt') {
    return (
      <div className="alert alert-info" role="status">
        <p className="alert-info-text text-sm">This organization is exempt from billing limits. Its plan and payments still show here.</p>
      </div>
    );
  }

  return null;
}
