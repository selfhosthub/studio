// ui/shared/api/core.ts

import { getApiUrl, API_VERSION } from '@/shared/lib/config';
import { STORAGE_KEYS } from '@/shared/lib/constants';
import type { APIError } from '@/shared/types/api';
import { formatErrorDetail } from '@/shared/lib/apiErrorDetail';
import {
  getAuthHeaders,
  getRefreshToken,
  clearAuth,
  refreshAccessToken,
  RefreshResponse,
} from './auth';

export const BILLING_REQUIRED = 'BILLING_REQUIRED';
export const BILLING_REQUIRED_EVENT = 'billing-required';

let isRefreshing = false;
let refreshPromise: Promise<RefreshResponse | null> | null = null;

/**
 * Coalesce concurrent 401s onto a single in-flight refresh attempt.
 */
async function tryRefreshToken(): Promise<boolean> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    return false;
  }

  if (!isRefreshing) {
    isRefreshing = true;
    refreshPromise = refreshAccessToken();
  }

  const tokens = await refreshPromise;
  isRefreshing = false;
  refreshPromise = null;

  return tokens !== null;
}

function failUnauthorized(): never {
  clearAuth();
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('session-expired'));
  }
  throw new Error('Unauthorized');
}

export async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {},
  _isRetry: boolean = false
): Promise<T> {
  const url = `${getApiUrl()}${API_VERSION}${endpoint}`;
  // Let the browser set Content-Type (with boundary) for FormData bodies.
  const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData;
  const headers = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...getAuthHeaders(),
    ...options.headers,
  };

  const response = await fetch(url, {
    ...options,
    headers,
    cache: 'no-store',
  });

  if (!response.ok) {
    if (response.status === 401 && !_isRetry) {
      if (await tryRefreshToken()) {
        return apiRequest<T>(endpoint, options, true);
      }
      failUnauthorized();
    }

    if (response.status === 401) {
      failUnauthorized();
    }

    let errorMessage = `API error: ${response.status}`;
    let errorCode: string | undefined;

    const contentType = response.headers.get('content-type') ?? '';
    if (contentType.includes('application/json')) {
      const error = await response.json() as APIError & { code?: string };
      errorMessage = formatErrorDetail(error.detail) ?? errorMessage;
      errorCode = error.code;
    }

    // An organization locked for want of a plan: the access guard routes it to billing.
    if (response.status === 403 && errorCode === BILLING_REQUIRED && typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent(BILLING_REQUIRED_EVENT));
    }

    const apiError = new Error(errorMessage) as Error & { status: number; code?: string };
    apiError.status = response.status;
    apiError.code = errorCode;
    throw apiError;
  }

  if (response.status === 204 || response.headers.get('content-length') === '0') {
    return undefined as T;
  }

  return response.json();
}

export async function apiFetchBlob(
  url: string,
  options: RequestInit = {},
  _isRetry: boolean = false
): Promise<Blob> {
  const fullUrl = url.startsWith('http') ? url : `${getApiUrl()}${url}`;
  const headers = {
    ...getAuthHeaders(),
    ...options.headers,
  };

  const response = await fetch(fullUrl, {
    ...options,
    headers,
    cache: 'no-store',
  });

  if (response.status === 401 && !_isRetry) {
    if (await tryRefreshToken()) {
      return apiFetchBlob(url, options, true);
    }
    failUnauthorized();
  }

  if (response.status === 401) {
    failUnauthorized();
  }

  if (!response.ok) {
    throw new Error(`Failed to fetch: ${response.status} ${response.statusText}`);
  }

  return response.blob();
}

export async function publicApiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${getApiUrl()}${API_VERSION}${endpoint}`;
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }

  if (response.status === 204 || response.headers.get('content-length') === '0') {
    return undefined as T;
  }

  return response.json();
}

export function getToken(): string | null {
  return localStorage.getItem(STORAGE_KEYS.AUTH_TOKEN);
}
