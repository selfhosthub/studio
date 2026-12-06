// ui/app/(authenticated)/organizations/[id]/billing/components/UsageSection.tsx

'use client';

import { useState } from 'react';
import {
  ActionButton,
  EmptyState,
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
} from '@/shared/ui';
import {
  clearQuotaOverride,
  resetOrganizationUsage,
  setQuotaOverride,
  type QuotaName,
  type QuotaUsage,
} from '@/shared/api';
import { useToast } from '@/features/toast';
import { QUOTA_LABELS, formatDay, formatLimit, parseOptionalCount } from '@/app/(authenticated)/settings/billing/format';
import { ReasonModal } from './ReasonModal';

type Dialog = { kind: 'set' | 'clear'; quota: QuotaName } | { kind: 'reset' } | null;

interface UsageSectionProps {
  orgId: string;
  usage: QuotaUsage[];
  onChanged: () => Promise<void>;
}

export function UsageSection({ orgId, usage, onChanged }: UsageSectionProps) {
  const { toast } = useToast();
  const [dialog, setDialog] = useState<Dialog>(null);
  const [value, setValue] = useState('');
  const [resetResult, setResetResult] = useState<string | null>(null);

  const openSet = (quota: QuotaName) => {
    setValue('');
    setDialog({ kind: 'set', quota });
  };

  // Closes the open dialog, toasts and refreshes the quotas.
  const finish = async (title: string) => {
    setDialog(null);
    toast({ title, variant: 'success' });
    await onChanged();
  };

  const submitSet = async (quota: QuotaName, reason: string) => {
    const text = value.trim();
    await setQuotaOverride(orgId, { quota, value: text === '' ? null : Number(text), reason });
    await finish('Override set');
  };

  const submitClear = async (quota: QuotaName, reason: string) => {
    await clearQuotaOverride(orgId, quota, reason);
    await finish('Override cleared');
  };

  const submitReset = async (reason: string) => {
    const { removed } = await resetOrganizationUsage(orgId, reason);
    const message = `Removed ${removed} ${removed === 1 ? 'run' : 'runs'} from the current window.`;
    setResetResult(message);
    await finish(message);
  };

  return (
    <div className="card space-y-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="section-title">Usage</h2>
          <p className="mt-1 text-sm text-muted">Current limits and use. An override replaces the plan limit for this organization.</p>
        </div>
        <button type="button" className="btn-danger" onClick={() => setDialog({ kind: 'reset' })}>
          Reset usage
        </button>
      </div>
      {resetResult && <p className="text-sm text-success">{resetResult}</p>}

      {usage.length === 0 ? (
        <EmptyState title="No usage recorded" />
      ) : (
        <Table>
          <TableHeader>
            <tr>
              <TableHeaderCell>Quota</TableHeaderCell>
              <TableHeaderCell>Limit</TableHeaderCell>
              <TableHeaderCell>Used</TableHeaderCell>
              <TableHeaderCell>Grace until</TableHeaderCell>
              <TableHeaderCell>Override</TableHeaderCell>
            </tr>
          </TableHeader>
          <TableBody>
            {usage.map((u) => (
              <TableRow key={u.quota}>
                <TableCell>{QUOTA_LABELS[u.quota]}</TableCell>
                <TableCell>
                  {formatLimit(u.limit)}
                  {u.overridden && <span className="badge-info ml-2">Override</span>}
                </TableCell>
                <TableCell>{u.used}</TableCell>
                <TableCell>{formatDay(u.grace_until)}</TableCell>
                <TableCell>
                  <div className="flex gap-2">
                    <ActionButton variant="change" onClick={() => openSet(u.quota)}>Set</ActionButton>
                    {u.overridden && (
                      <ActionButton variant="secondary" onClick={() => setDialog({ kind: 'clear', quota: u.quota })}>Clear</ActionButton>
                    )}
                  </div>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}

      {dialog?.kind === 'set' && (
        <ReasonModal
          title={`Set ${QUOTA_LABELS[dialog.quota]} override`}
          confirmLabel="Set override"
          validate={() => (parseOptionalCount(value).ok ? null : 'Value must be a whole number or empty for unlimited.')}
          onSubmit={(reason) => submitSet(dialog.quota, reason)}
          onClose={() => setDialog(null)}
        >
          <div>
            <label htmlFor="override-value" className="form-label">Value</label>
            <input
              id="override-value"
              className="form-input"
              inputMode="numeric"
              value={value}
              onChange={(e) => setValue(e.target.value)}
            />
            <p className="form-helper">Leave empty for unlimited.</p>
          </div>
        </ReasonModal>
      )}

      {dialog?.kind === 'clear' && (
        <ReasonModal
          title={`Clear ${QUOTA_LABELS[dialog.quota]} override`}
          confirmLabel="Clear override"
          description="The plan limit applies again."
          onSubmit={(reason) => submitClear(dialog.quota, reason)}
          onClose={() => setDialog(null)}
        />
      )}

      {dialog?.kind === 'reset' && (
        <ReasonModal
          title="Reset usage"
          confirmLabel="Reset usage"
          description="Removes this organization's runs counted in the current window. Use it to settle a dispute."
          danger
          onSubmit={submitReset}
          onClose={() => setDialog(null)}
        />
      )}
    </div>
  );
}
