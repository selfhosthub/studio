// ui/app/(authenticated)/organization/manage/billing/components/UsageTable.tsx

'use client';

import type { AccountOverview } from '@/shared/api';
import { Table, TableBody, TableCell, TableContainer, TableHeader, TableHeaderCell, TableRow } from '@/shared/ui';
import { formatCount, formatDay, formatQuotaValue, isQuotaWarning, quotaLabel, usageName } from '@/features/billing';

export default function UsageTable({ overview }: { overview: AccountOverview }) {
  const name = usageName(overview);
  const windowText =
    overview.window_start && overview.window_end
      ? `${formatDay(overview.window_start)} to ${formatDay(overview.window_end)}`
      : '';

  return (
    <section>
      <h2 className="text-lg font-semibold text-primary mb-3">Usage</h2>
      <TableContainer>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHeaderCell>Quota</TableHeaderCell>
              <TableHeaderCell>Used</TableHeaderCell>
              <TableHeaderCell>Limit</TableHeaderCell>
              <TableHeaderCell>Window</TableHeaderCell>
              <TableHeaderCell>Grace until</TableHeaderCell>
            </TableRow>
          </TableHeader>
          <TableBody>
            {overview.quotas.map((usage) => (
              <TableRow key={usage.quota}>
                <TableCell>{quotaLabel(usage.quota, usageName(overview))}</TableCell>
                <TableCell className={isQuotaWarning(usage) ? 'text-warning font-semibold' : ''}>
                  {formatQuotaValue(usage.quota, usage.used)}
                </TableCell>
                <TableCell>{formatQuotaValue(usage.quota, usage.limit)}</TableCell>
                <TableCell>{usage.quota === 'executions_per_month' ? windowText : ''}</TableCell>
                <TableCell>{formatDay(usage.grace_until)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      {(overview.run_credits ?? []).length > 0 && (
        <div className="mt-6">
          <h3 className="text-sm font-semibold text-primary mb-1">Extra {name.many}</h3>
          <p className="text-sm text-muted mb-3">
            Used after this period&apos;s {name.many} run out, the ones that expire soonest first.
          </p>
          <TableContainer>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHeaderCell>From</TableHeaderCell>
                  <TableHeaderCell>Left</TableHeaderCell>
                  <TableHeaderCell>Expires</TableHeaderCell>
                </TableRow>
              </TableHeader>
              <TableBody>
                {(overview.run_credits ?? []).map((credit, i) => (
                  <TableRow key={`${credit.kind}-${i}`}>
                    <TableCell>{credit.kind === 'pack' ? 'Pack' : 'Carried over'}</TableCell>
                    <TableCell>
                      {formatCount(credit.remaining)} of {formatCount(credit.runs)}
                    </TableCell>
                    <TableCell>{credit.expires_at ? formatDay(credit.expires_at) : 'Never'}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </div>
      )}
    </section>
  );
}
