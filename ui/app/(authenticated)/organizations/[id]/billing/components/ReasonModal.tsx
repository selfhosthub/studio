// ui/app/(authenticated)/organizations/[id]/billing/components/ReasonModal.tsx

'use client';

import { useState } from 'react';
import { Modal } from '@/shared/ui';
import { errorMessage } from '@/app/(authenticated)/settings/billing/format';

interface ReasonModalProps {
  title: string;
  confirmLabel: string;
  description?: string;
  danger?: boolean;
  children?: React.ReactNode;
  // Returns a problem with the extra fields, or null when they are fine.
  validate?: () => string | null;
  onSubmit: (reason: string) => Promise<void>;
  onClose: () => void;
}

export function ReasonModal({
  title,
  confirmLabel,
  description,
  danger = false,
  children,
  validate,
  onSubmit,
  onClose,
}: ReasonModalProps) {
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const problem = validate ? validate() : null;
    if (problem) {
      setError(problem);
      return;
    }
    if (!reason.trim()) {
      setError('A reason is required.');
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSubmit(reason.trim());
    } catch (err) {
      setError(errorMessage(err));
      setSaving(false);
    }
  };

  return (
    <Modal isOpen onClose={onClose} title={title} size="sm" dismissOnOutsideClick={false}>
      <form onSubmit={submit} className="space-y-4 p-4">
        {description && <p className="text-sm text-secondary">{description}</p>}
        {children}
        <div>
          <label htmlFor="billing-reason" className="form-label">Reason</label>
          <input id="billing-reason" className="form-input" value={reason} onChange={(e) => setReason(e.target.value)} />
        </div>
        {error && <p className="text-sm text-danger">{error}</p>}
        <div className="flex justify-end gap-3">
          <button type="button" className="btn-cancel" onClick={onClose}>Cancel</button>
          <button type="submit" className={danger ? 'btn-danger' : 'btn-primary'} disabled={saving}>
            {saving ? 'Saving...' : confirmLabel}
          </button>
        </div>
      </form>
    </Modal>
  );
}
