// ui/app/(authenticated)/organizations/[id]/billing/components/OverrideHistoryTable.tsx

'use client';

import {
  EmptyState,
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
} from '@/shared/ui';
import type { QuotaOverrideRecord } from '@/shared/api';
import { QUOTA_LABELS, formatDay, formatLimit } from '@/app/(authenticated)/settings/billing/format';

export function OverrideHistoryTable({ history }: { history: QuotaOverrideRecord[] }) {
  return (
    <div className="card space-y-4">
      <h2 className="section-title">Override history</h2>
      {history.length === 0 ? (
        <EmptyState title="No overrides yet" />
      ) : (
        <Table>
          <TableHeader>
            <tr>
              <TableHeaderCell>Date</TableHeaderCell>
              <TableHeaderCell>Quota</TableHeaderCell>
              <TableHeaderCell>Old</TableHeaderCell>
              <TableHeaderCell>New</TableHeaderCell>
              <TableHeaderCell>Reason</TableHeaderCell>
            </tr>
          </TableHeader>
          <TableBody>
            {history.map((h) => (
              <TableRow key={h.id}>
                <TableCell>{formatDay(h.created_at)}</TableCell>
                <TableCell>{QUOTA_LABELS[h.quota]}</TableCell>
                <TableCell>{formatLimit(h.old_value)}</TableCell>
                <TableCell>{formatLimit(h.new_value)}</TableCell>
                <TableCell>{h.reason}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
