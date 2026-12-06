// ui/app/(authenticated)/settings/email/components/RecentEmailsTable.tsx

'use client';

import { useState } from 'react';
import { Mail } from 'lucide-react';
import { EmptyState, ResourceTable, StatusBadge, type ResourceColumnConfig } from '@/shared/ui';
import { formatDate } from '@/shared/lib/dateFormatter';
import type { OutboundEmail } from '@/shared/api';

const MAX_TRIES = 3;

// Sent, still retrying, or given up on after the last try.
function statusOf(e: OutboundEmail): { label: string; variant: 'success' | 'warning' | 'error' | 'default' } {
  if (e.status === 'sent') return { label: 'sent', variant: 'success' };
  if (e.status === 'failed') return { label: 'given_up', variant: 'error' };
  return e.attempts > 0 ? { label: 'retrying', variant: 'warning' } : { label: 'queued', variant: 'default' };
}

// How long a message has been failing, from when it was queued to now.
function failingFor(e: OutboundEmail, now: number): string {
  if (e.status === 'sent' || e.attempts === 0 || !e.created_at) return '';
  const minutes = Math.max(1, Math.round((now - new Date(e.created_at).getTime()) / 60000));
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.round(minutes / 60);
  return hours < 48 ? `${hours} h` : `${Math.round(hours / 24)} days`;
}

interface RecentEmailsTableProps {
  emails: OutboundEmail[];
  failing: boolean;
  onFilter: (failing: boolean) => void;
  onRefresh: () => void;
}

export function RecentEmailsTable({ emails, failing, onFilter, onRefresh }: RecentEmailsTableProps) {
  // Read once per mount; Refresh reloads the list and the parent re-renders it
  const [now] = useState(() => Date.now());
  const columns: ResourceColumnConfig<OutboundEmail>[] = [
    { key: 'to_address', header: 'To', render: (e) => e.to_address },
    { key: 'subject', header: 'Subject', render: (e) => e.subject },
    { key: 'kind', header: 'Kind', render: (e) => e.kind },
    {
      key: 'status',
      header: 'Status',
      align: 'center',
      render: (e) => {
        const s = statusOf(e);
        return <StatusBadge status={s.label} variant={s.variant} title={e.last_error ?? undefined} />;
      },
    },
    { key: 'attempts', header: 'Tries', align: 'center', render: (e) => (e.attempts ? `${e.attempts} of ${MAX_TRIES}` : '') },
    { key: 'failing_for', header: 'Failing for', render: (e) => failingFor(e, now) },
    { key: 'created_at', header: 'Queued', render: (e) => (e.created_at ? formatDate(e.created_at) : '') },
  ];

  return (
    <div className="card space-y-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="section-title">Recent email</h2>
          <p className="mt-1 text-sm text-muted">
            The newest messages. A message is tried {MAX_TRIES} times over about half an hour, then given up; its link stops working and super admins are told in the bell. Hover a status for its error.
          </p>
        </div>
        <button type="button" className="btn-secondary" onClick={onRefresh}>Refresh</button>
      </div>
      <div className="flex flex-wrap gap-2">
        {[
          { value: false, label: 'All' },
          { value: true, label: 'Failing' },
        ].map((f) => (
          <button
            key={f.label}
            type="button"
            aria-pressed={failing === f.value}
            className={`filter-pill ${failing === f.value ? 'filter-pill-active' : 'filter-pill-inactive'}`}
            onClick={() => onFilter(f.value)}
          >
            {f.label}
          </button>
        ))}
      </div>
      <ResourceTable
        data={emails}
        getItemId={(e) => e.id}
        columns={columns}
        emptyState={<EmptyState icon={<Mail className="h-12 w-12" />} title={failing ? 'Nothing is failing' : 'No email sent yet'} />}
      />
    </div>
  );
}
