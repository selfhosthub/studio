// ui/shared/api/email.ts

import { apiRequest, publicApiRequest } from './core';

export type SmtpSecurity = 'starttls' | 'tls' | 'none';
export type EmailStatus = 'pending' | 'sent' | 'failed';

export interface EmailSettings {
  enabled: boolean;
  configured: boolean;
  smtp_host: string | null;
  smtp_port: number;
  smtp_security: SmtpSecurity;
  smtp_username: string | null;
  password_set: boolean;
  from_name: string | null;
  from_address: string | null;
  reply_to: string | null;
  digest_weekday: number;
  digest_hour: number;
  turnstile_site_key: string | null;
  turnstile_secret_set: boolean;
  contact_to_super_admins: boolean;
}

export interface EmailSettingsUpdate {
  enabled?: boolean;
  smtp_host?: string;
  smtp_port?: number;
  smtp_security?: SmtpSecurity;
  smtp_username?: string;
  smtp_password?: string;
  from_name?: string;
  from_address?: string;
  reply_to?: string;
  digest_weekday?: number;
  digest_hour?: number;
  turnstile_site_key?: string;
  turnstile_secret?: string;
  contact_to_super_admins?: boolean;
}

export interface OutboundEmail {
  id: string;
  to_address: string;
  subject: string;
  kind: string;
  status: EmailStatus;
  attempts: number;
  last_error: string | null;
  created_at: string | null;
  sent_at: string | null;
}

export const getEmailSettings = () => apiRequest<EmailSettings>('/email/settings');

export const updateEmailSettings = (update: EmailSettingsUpdate) =>
  apiRequest<EmailSettings>('/email/settings', { method: 'PATCH', body: JSON.stringify(update) });

export const sendTestEmail = (to: string) =>
  apiRequest<OutboundEmail>('/email/test', { method: 'POST', body: JSON.stringify({ to }) });

export const listOutboundEmails = (limit = 50, failing = false) =>
  apiRequest<OutboundEmail[]>(`/email/outbox?limit=${limit}${failing ? '&failing=true' : ''}`);

export type EmailKind =
  | 'run_failed'
  | 'run_needs_action'
  | 'run_completed'
  | 'run_activity'
  | 'workflow_message'
  | 'billing'
  | 'other';
export type EmailMode = 'off' | 'immediate' | 'weekly';

export interface EmailPreferences {
  email_enabled: boolean;
  unsubscribed: boolean;
  kinds: { kind: EmailKind; mode: EmailMode }[];
}

export const getEmailPreferences = () => apiRequest<EmailPreferences>('/email/preferences');

export const updateEmailPreferences = (update: { unsubscribed?: boolean; kinds?: { kind: EmailKind; mode: EmailMode }[] }) =>
  apiRequest<EmailPreferences>('/email/preferences', { method: 'PUT', body: JSON.stringify(update) });

export const unsubscribeFromEmail = (token: string) =>
  publicApiRequest<{ message: string }>(`/email/unsubscribe?token=${encodeURIComponent(token)}`, { method: 'POST' });
