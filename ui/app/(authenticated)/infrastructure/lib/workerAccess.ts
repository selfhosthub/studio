// ui/app/(authenticated)/infrastructure/lib/workerAccess.ts

/** The workers list fields that say how a worker was admitted. */
export interface WorkerAccessFields {
  worker_id: string;
  name?: string;
  enrollment_id?: string | null;
  enrollment_label?: string | null;
  enrollment_revoked?: boolean;
}

export type WorkerAccess = 'deployment' | 'enrolled' | 'revoked';

/** How a worker was admitted: bundled with the deployment, or on its own credential, live or revoked. */
export function workerAccess(worker: WorkerAccessFields): WorkerAccess {
  if (!worker.enrollment_id) return 'deployment';
  return worker.enrollment_revoked ? 'revoked' : 'enrolled';
}

/** The name shown for a worker: its name, or the start of its id. */
export function workerDisplayName(worker: WorkerAccessFields): string {
  return worker.name || worker.worker_id.substring(0, 8);
}

/** The other workers registered with the same credential. */
export function credentialPeers<T extends WorkerAccessFields>(worker: WorkerAccessFields, workers: T[]): T[] {
  if (!worker.enrollment_id) return [];
  return workers.filter((w) => w.enrollment_id === worker.enrollment_id && w.worker_id !== worker.worker_id);
}

/** Confirm text for Deregister: what removing the row does for this kind of worker. */
export function deregisterMessage(workerName: string, worker?: WorkerAccessFields): string {
  const question = `Remove "${workerName}" from the list?`;
  if (!worker) return question;
  switch (workerAccess(worker)) {
    case 'deployment':
      return `${question} It runs inside the deployment and registers again on its next heartbeat. Stop its service to remove it for good.`;
    case 'enrolled':
      return `${question} Its credential still works, so a running worker registers again on its next heartbeat. Use Revoke access to cut it off.`;
    case 'revoked':
      return `${question} Its access is revoked.`;
  }
}

/** Confirm text for Revoke access: the credential, and every other worker it covers. */
export function revokeAccessMessage(workerName: string, worker: WorkerAccessFields, workers: WorkerAccessFields[]): string {
  const message = `Revoke access for "${workerName}"? Its credential "${worker.enrollment_label}" stops working at once. A worker outside the deployment registers again only after you approve a new request.`;
  const peers = credentialPeers(worker, workers);
  if (peers.length === 0) return message;
  return `${message} This also cuts off ${peers.map(workerDisplayName).join(', ')}, registered with the same credential.`;
}
