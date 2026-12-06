// ui/shared/api/setup.ts

import { apiRequest } from './core';

export type SetupItemKey = 'public_addresses' | 'email' | 'bot_protection' | 'billing' | 'signups';

export interface SetupChecklist {
  items: { key: SetupItemKey; done: boolean; skipped: boolean; skippable: boolean }[];
  hidden: boolean;
  complete: boolean;
}

export const getSetupChecklist = () => apiRequest<SetupChecklist>('/setup/checklist');

export const updateSetupChecklist = (update: { skip?: SetupItemKey; unskip?: SetupItemKey; hidden?: boolean }) =>
  apiRequest<SetupChecklist>('/setup/checklist', { method: 'PATCH', body: JSON.stringify(update) });
