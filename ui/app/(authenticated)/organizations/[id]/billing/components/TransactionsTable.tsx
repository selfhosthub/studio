// ui/app/(authenticated)/organizations/[id]/billing/components/TransactionsTable.tsx

'use client';

import {
  EmptyState,
  StatusBadge,
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
} from '@/shared/ui';
import type { BillingTransaction } from '@/shared/api';
import { formatDay, formatPrice } from '@/app/(authenticated)/settings/billing/format';

export function TransactionsTable({ transactions }: { transactions: BillingTransaction[] }) {
  return (
    <div className="card space-y-4">
      <h2 className="section-title">Transactions</h2>
      {transactions.length === 0 ? (
        <EmptyState title="No transactions" />
      ) : (
        <Table>
          <TableHeader>
            <tr>
              <TableHeaderCell>Date</TableHeaderCell>
              <TableHeaderCell>Kind</TableHeaderCell>
              <TableHeaderCell>Provider</TableHeaderCell>
              <TableHeaderCell>Amount</TableHeaderCell>
              <TableHeaderCell>Status</TableHeaderCell>
              <TableHeaderCell>Reason</TableHeaderCell>
              <TableHeaderCell>Receipt</TableHeaderCell>
            </tr>
          </TableHeader>
          <TableBody>
            {transactions.map((t) => (
              <TableRow key={t.id}>
                <TableCell>{formatDay(t.occurred_at)}</TableCell>
                <TableCell>{t.kind}</TableCell>
                <TableCell>{t.provider}</TableCell>
                <TableCell>{formatPrice(t.amount_cents, t.currency)}</TableCell>
                <TableCell><StatusBadge status={t.status} /></TableCell>
                <TableCell>{t.reason}</TableCell>
                <TableCell>
                  {t.receipt_url && (
                    <a href={t.receipt_url} target="_blank" rel="noopener noreferrer" className="link">
                      Receipt
                    </a>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
