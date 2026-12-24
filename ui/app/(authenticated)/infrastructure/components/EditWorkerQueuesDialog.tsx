// ui/app/(authenticated)/infrastructure/components/EditWorkerQueuesDialog.tsx

'use client';

import { useState } from 'react';
import { Modal } from '@/shared/ui';

export interface EditableWorker {
  worker_id: string;
  name?: string;
  enrollment_queues?: string[];
  enrollment_requested_queues?: string[];
}

// The queues a super admin may grant: what the worker announced, else what it holds
export function grantableQueues(worker: EditableWorker): string[] {
  const announced = worker.enrollment_requested_queues ?? [];
  return announced.length ? announced : worker.enrollment_queues ?? [];
}

interface EditWorkerQueuesDialogProps {
  worker: EditableWorker | null;
  onClose: () => void;
  // Resolves true once saved, which closes the dialog
  onSave: (workerId: string, queues: string[]) => Promise<boolean>;
}

export function EditWorkerQueuesDialog({ worker, onClose, onSave }: EditWorkerQueuesDialogProps) {
  const [granted, setGranted] = useState<string[]>([]);
  const [shownFor, setShownFor] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Starts from the worker's current grant each time the dialog opens on a worker
  const workerId = worker?.worker_id ?? null;
  if (workerId !== shownFor) {
    setShownFor(workerId);
    setGranted(worker?.enrollment_queues ?? []);
  }

  const close = () => {
    if (!busy) onClose();
  };

  const toggle = (queue: string) => {
    setGranted((current) =>
      current.includes(queue) ? current.filter((q) => q !== queue) : [...current, queue]
    );
  };

  const save = async () => {
    if (!worker) return;
    setBusy(true);
    try {
      const options = grantableQueues(worker);
      if (await onSave(worker.worker_id, options.filter((q) => granted.includes(q)))) onClose();
    } finally {
      setBusy(false);
    }
  };

  const options = worker ? grantableQueues(worker) : [];
  const selected = options.filter((q) => granted.includes(q));

  return (
    <Modal isOpen={worker !== null} onClose={close} title="Edit queues" size="sm">
      {worker && (
        <div className="p-6">
          <fieldset>
            <legend className="text-sm text-secondary mb-3">
              Choose which of the queues {worker.name || worker.worker_id.substring(0, 8)} announced it
              may take jobs from.
            </legend>
            {options.map((queue) => (
              <label key={queue} className="flex items-center gap-2 text-sm text-primary mb-2">
                <input
                  type="checkbox"
                  className="form-checkbox"
                  checked={granted.includes(queue)}
                  onChange={() => toggle(queue)}
                />
                {queue}
              </label>
            ))}
          </fieldset>
          <p className="mt-3 text-xs text-muted">
            The worker picks up the change within a minute, on its next heartbeat.
          </p>
          {selected.length === 0 && (
            <p className="mt-2 text-xs text-warning">Tick at least one queue.</p>
          )}

          <div className="mt-6 flex justify-end gap-3">
            <button type="button" className="btn-cancel" disabled={busy} onClick={close}>
              Cancel
            </button>
            <button
              type="button"
              className="btn-primary disabled:opacity-50 disabled:cursor-not-allowed"
              disabled={busy || selected.length === 0}
              onClick={() => void save()}
            >
              {busy ? 'Saving...' : 'Save'}
            </button>
          </div>
        </div>
      )}
    </Modal>
  );
}
