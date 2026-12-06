// ui/app/(authenticated)/organization/manage/billing/components/TransactionsTable.tsx

'use client';

import type { BillingTransaction } from '@/shared/api';
import { StatusBadge, Table, TableBody, TableCell, TableContainer, TableHeader, TableHeaderCell, TableRow } from '@/shared/ui';
import { formatDay, formatPrice } from '@/features/billing';

export default function TransactionsTable({ transactions }: { transactions: BillingTransaction[] }) {
  return (
    <section>
      <h2 className="text-lg font-semibold text-primary mb-3">Transactions</h2>
      {transactions.length === 0 ? (
        <p className="text-secondary">No transactions yet.</p>
      ) : (
        <TableContainer>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHeaderCell>Date</TableHeaderCell>
                <TableHeaderCell>Kind</TableHeaderCell>
                <TableHeaderCell>Amount</TableHeaderCell>
                <TableHeaderCell>Status</TableHeaderCell>
                <TableHeaderCell>Receipt</TableHeaderCell>
              </TableRow>
            </TableHeader>
            <TableBody>
              {transactions.map((tx) => (
                <TableRow key={tx.id}>
                  <TableCell>{formatDay(tx.occurred_at)}</TableCell>
                  <TableCell>{tx.kind}</TableCell>
                  <TableCell>{formatPrice(tx.amount_cents, tx.currency)}</TableCell>
                  <TableCell><StatusBadge status={tx.status} /></TableCell>
                  <TableCell>
                    {tx.receipt_url && (
                      <a href={tx.receipt_url} target="_blank" rel="noopener noreferrer" className="text-info hover:underline">
                        Receipt
                      </a>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
    </section>
  );
}
