// ui/app/(authenticated)/settings/billing/components/OpenSubscriptionsTable.tsx

'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { CreditCard } from 'lucide-react';
import {
  EmptyState,
  ResourceTable,
  SearchInput,
  StatusBadge,
  type ResourceColumnConfig,
  type SortState,
} from '@/shared/ui';
import {
  listOpenSubscriptions,
  type BillingPlan,
  type OpenSubscription,
  type OpenSubscriptionSort,
} from '@/shared/api';
import { getStoredPageSize } from '@/shared/lib/pagination';
import { listPageSizeKey } from '@/shared/lib/constants';
import { useListPref, oneOf } from '@/shared/hooks/useListPref';
import { errorMessage, formatDay } from '../format';

const PAGE_SIZE_KEY = listPageSizeKey('billing-subscriptions');
const SORT_FIELDS: readonly OpenSubscriptionSort[] = ['organization', 'plan', 'status', 'started_at', 'current_period_end'];
const SORT_ORDERS = ['asc', 'desc'] as const;

const STATUS_FILTERS = [
  { value: '', label: 'All' },
  { value: 'active', label: 'Active' },
  { value: 'trialing', label: 'Trialing' },
  { value: 'past_due', label: 'Past due' },
  { value: 'unpaid', label: 'Unpaid' },
  { value: 'incomplete', label: 'Incomplete' },
  { value: 'inactive', label: 'Inactive' },
];

interface OpenSubscriptionsTableProps {
  plans: BillingPlan[];
  initialPlanId?: string | null;
  initialStatus?: string | null;
}

// Every subscription that has not ended, searched, filtered, sorted and paged on the server.
export function OpenSubscriptionsTable({ plans, initialPlanId, initialStatus }: OpenSubscriptionsTableProps) {
  const planNames = new Map(plans.map((p) => [p.id, p.name]));
  const [rows, setRows] = useState<OpenSubscription[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useListPref<string>(
    'billing-subscriptions',
    'status',
    '',
    oneOf(STATUS_FILTERS.map((f) => f.value)),
    initialStatus ?? undefined
  );
  const [planId, setPlanId] = useState(initialPlanId ?? '');

  const [sortField, setSortField] = useListPref<string>('billing-subscriptions', 'sortField', 'organization', oneOf<string>(SORT_FIELDS));
  const [sortOrder, setSortOrder] = useListPref<'asc' | 'desc'>('billing-subscriptions', 'sortDirection', 'asc', oneOf(SORT_ORDERS));
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(() => getStoredPageSize(PAGE_SIZE_KEY));

  const latest = useRef(0);

  // Only the newest request may update the table, so a slow earlier filter never overwrites a later one
  const load = useCallback(async () => {
    const request = ++latest.current;
    setLoading(true);
    setError(null);
    try {
      const data = await listOpenSubscriptions({
        search: search.trim() || undefined,
        status: status || undefined,
        plan_id: planId || undefined,
        sort_by: sortField as OpenSubscriptionSort,
        sort_order: sortOrder,
        skip: page * pageSize,
        limit: pageSize,
      });
      if (request !== latest.current) return;
      setRows(data.items);
      setTotal(data.total);
    } catch (err) {
      if (request === latest.current) setError(errorMessage(err));
    } finally {
      if (request === latest.current) setLoading(false);
    }
  }, [search, status, planId, sortField, sortOrder, page, pageSize]);

  useEffect(() => {
    void (async () => {
      await load();
    })();
  }, [load]);

  // Any change to what is shown starts again from the first page.
  const refine = <T,>(set: (value: T) => void) => (value: T) => {
    set(value);
    setPage(0);
  };

  const columns: ResourceColumnConfig<OpenSubscription>[] = [
    {
      key: 'organization',
      header: 'Organization',
      sortValue: (s) => s.organization_name,
      render: (s) => (
        <Link href={`/organizations/${s.organization_id}/billing`} className="link text-sm font-medium hover:underline">
          {s.organization_name}
        </Link>
      ),
    },
    { key: 'plan', header: 'Plan', sortValue: (s) => planNames.get(s.plan_id) ?? '', render: (s) => planNames.get(s.plan_id) ?? s.plan_id },
    {
      key: 'status',
      header: 'Status',
      align: 'center',
      sortValue: (s) => s.status,
      render: (s) => (
        <div className="flex flex-col items-center gap-1">
          <StatusBadge status={s.status} />
          {s.cancel_at_period_end && <span className="text-xs text-muted">Ends at period end</span>}
        </div>
      ),
    },
    { key: 'source', header: 'Source', render: (s) => s.source },
    { key: 'started_at', header: 'Started', sortValue: (s) => s.started_at, render: (s) => formatDay(s.started_at) },
    { key: 'current_period_end', header: 'Period end', sortValue: (s) => s.current_period_end ?? '', render: (s) => formatDay(s.current_period_end) },
  ];

  return (
    <div className="card space-y-4">
      <div>
        <h2 className="section-title">Open subscriptions</h2>
        <p className="mt-1 text-sm text-muted">Every subscription that has not ended, across all organizations. Open an organization to manage its billing.</p>
      </div>

      <div className="flex flex-wrap gap-2">
        {STATUS_FILTERS.map((f) => (
          <button
            key={f.value || 'all'}
            type="button"
            className={`filter-pill ${status === f.value ? 'filter-pill-active' : 'filter-pill-inactive'}`}
            onClick={() => refine(setStatus)(f.value)}
          >
            {f.label}
          </button>
        ))}
      </div>

      <ResourceTable
        data={rows}
        getItemId={(s) => s.id}
        columns={columns}
        sort={{
          field: sortField,
          direction: sortOrder,
          server: true,
          onChange: (next: SortState) => {
            setSortField(next.field ?? 'organization');
            setSortOrder(next.direction);
            setPage(0);
          },
        }}
        pagination={{
          itemLabel: 'subscription',
          server: {
            currentPage: page + 1,
            totalCount: total,
            pageSize,
            onPageChange: (p) => setPage(p - 1),
            onPageSizeChange: (size) => {
              setPageSize(size);
              setPage(0);
              localStorage.setItem(PAGE_SIZE_KEY, String(size));
            },
          },
        }}
        toolbar={
          <div className="flex w-full flex-wrap items-center gap-3">
            <SearchInput value={search} onChange={refine(setSearch)} placeholder="Search organizations..." />
            <select
              aria-label="Plan"
              className="form-select w-auto"
              value={planId}
              onChange={(e) => refine(setPlanId)(e.target.value)}
            >
              <option value="">All plans</option>
              {plans.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>
        }
        loading={loading}
        loadingMessage="Loading subscriptions..."
        error={error}
        errorTitle="Error loading subscriptions"
        onRetry={load}
        emptyState={
          <EmptyState
            icon={<CreditCard className="h-12 w-12" />}
            title="No open subscriptions"
            description={search || status || planId ? 'Try adjusting your search or filters.' : undefined}
          />
        }
      />
    </div>
  );
}
