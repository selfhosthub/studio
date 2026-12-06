// ui/features/billing/components/BillingStatusBanner.tsx

"use client";

import Link from "next/link";
import { AlertTriangle } from "lucide-react";
import { useBillingAccount } from "../useBillingAccount";
import {
  BILLING_PATH,
  creditsLeft,
  formatDay,
  formatQuotaValue,
  isQuotaAtLimit,
  isQuotaWarning,
  quotaLabel,
  usageName,
} from "../format";

export default function BillingStatusBanner() {
  const { overview } = useBillingAccount();

  if (!overview || !overview.billing_enabled) return null;

  const { access } = overview;
  const inGrace = access.state === "grace" && access.grace_until;
  const credits = creditsLeft(overview);
  const warnings = overview.quotas.filter(
    (usage) => isQuotaWarning(usage) && !(usage.quota === "executions_per_month" && credits > 0),
  );

  if (!inGrace && warnings.length === 0) return null;

  return (
    <div className="bg-warning-subtle border-b border-warning px-4 py-2" role="status">
      <div className="container mx-auto flex flex-col gap-1 text-sm text-warning">
        {inGrace && (
          <div className="flex items-center gap-2">
            <AlertTriangle size={14} className="flex-shrink-0" />
            <span>
              Choose a plan by {formatDay(access.grace_until)}.{" "}
              <Link href={BILLING_PATH} className="font-semibold underline hover:no-underline">
                Open billing
              </Link>
            </span>
          </div>
        )}
        {warnings.map((usage) =>
          usage.quota === "storage_mb" && isQuotaAtLimit(usage) ? (
            <div key={usage.quota} className="flex items-center gap-2">
              <AlertTriangle size={14} className="flex-shrink-0" />
              <span>
                Storage is full: {formatQuotaValue(usage.quota, usage.used)} of{" "}
                {formatQuotaValue(usage.quota, usage.limit)} used. Uploads and new runs are paused
                until you free up space.{" "}
                <Link href="/files" className="font-semibold underline hover:no-underline">
                  Free up space
                </Link>{" "}
                <Link href={BILLING_PATH} className="font-semibold underline hover:no-underline">
                  Buy more storage
                </Link>
              </span>
            </div>
          ) : (
            <div key={usage.quota} className="flex items-center gap-2">
              <AlertTriangle size={14} className="flex-shrink-0" />
              <span>
                {quotaLabel(usage.quota, usageName(overview))} is{" "}
                {isQuotaAtLimit(usage) ? "at" : "near"} its limit:{" "}
                {formatQuotaValue(usage.quota, usage.used)} of{" "}
                {formatQuotaValue(usage.quota, usage.limit)} used.
                {usage.grace_until &&
                  ` Over-limit grace ends ${formatDay(usage.grace_until)}.`}{" "}
                <Link href={BILLING_PATH} className="font-semibold underline hover:no-underline">
                  View usage
                </Link>
              </span>
            </div>
          )
        )}
      </div>
    </div>
  );
}
