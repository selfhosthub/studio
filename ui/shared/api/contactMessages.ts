// ui/shared/api/contactMessages.ts

import { apiRequest } from './core';

export interface ContactMessage {
  id: string;
  name: string;
  email: string;
  company: string | null;
  subject: string;
  message: string;
  read_at: string | null;
  created_at: string | null;
}

export interface ContactMessagePage {
  items: ContactMessage[];
  total: number;
  skip: number;
  limit: number;
}

export const listContactMessages = (skip: number, limit: number) =>
  apiRequest<ContactMessagePage>(`/contact-messages?skip=${skip}&limit=${limit}`);

export const getUnreadContactMessageCount = () =>
  apiRequest<{ unread: number }>('/contact-messages/unread-count');

export const markContactMessageRead = (id: string) =>
  apiRequest<ContactMessage>(`/contact-messages/${id}/read`, { method: 'POST' });

export const deleteContactMessage = (id: string) =>
  apiRequest<void>(`/contact-messages/${id}`, { method: 'DELETE' });
