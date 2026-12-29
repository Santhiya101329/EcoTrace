function resolveApiBase(): string {
  const raw = ((import.meta.env.VITE_API_BASE_URL as string) || '').trim().replace(/\/+$/, '');
  if (!raw) return '/api';
  if (/^https?:\/\//i.test(raw) && !raw.endsWith('/api')) {
    return `${raw}/api`;
  }
  return raw;
}

const API_BASE = resolveApiBase();

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function extractErrorMessage(errBody: any, fallback: string): string {
  if (!errBody || typeof errBody !== 'object') return fallback;
  const raw = errBody.detail ?? errBody.message;
  if (typeof raw === 'string' && raw.trim()) return raw.trim();
  if (Array.isArray(raw) && raw.length > 0) {
    const msgs = raw
      .map((item) => (typeof item === 'string' ? item : item?.msg || ''))
      .filter(Boolean);
    if (msgs.length > 0) return msgs.join('; ');
  }
  return fallback;
}

export function getStoredToken(): string | null {
  return localStorage.getItem('ecotrace_access_token');
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem('ecotrace_access_token', token);
  } else {
    localStorage.removeItem('ecotrace_access_token');
  }
}

export interface ApiRequestOptions extends RequestInit {
  timeoutMs?: number;
}

async function fetchWithTimeout(
  url: string,
  init: RequestInit,
  timeoutMs: number
): Promise<Response> {
  if (typeof AbortController === 'undefined') {
    return fetch(url, init);
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, {
      ...init,
      signal: init.signal || controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {}
): Promise<T> {
  const { timeoutMs = 25000, ...fetchOptions } = options;
  const method = (fetchOptions.method || 'GET').toUpperCase();
  const isIdempotentRead = method === 'GET' || method === 'HEAD';
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(fetchOptions.headers as Record<string, string>),
  };

  if (!(fetchOptions.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  let response: Response;
  const maxAttempts = isIdempotentRead ? 2 : 1;
  let lastError: unknown = null;

  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    try {
      response = await fetchWithTimeout(
        `${API_BASE}${path}`,
        { ...fetchOptions, headers },
        timeoutMs
      );
      if (isIdempotentRead && attempt < maxAttempts && [502, 503, 504].includes(response.status)) {
        await new Promise((r) => setTimeout(r, 900));
        continue;
      }
      break;
    } catch (err: any) {
      lastError = err;
      if (isIdempotentRead && attempt < maxAttempts && err?.name !== 'AbortError') {
        await new Promise((r) => setTimeout(r, 900));
        continue;
      }
      if (err?.name === 'AbortError') {
        throw new ApiError(
          'Request timed out while waiting for the EcoTrace server. Render free-tier instances may take a few seconds to wake up — please retry.',
          408
        );
      }
      throw new ApiError(
        'Unable to reach the EcoTrace backend service right now. Please check your connection or retry in a few seconds.',
        0
      );
    }
  }

  // @ts-expect-error loop guarantees response or thrown error
  if (!response) {
    throw lastError instanceof Error
      ? lastError
      : new ApiError('Unable to reach the EcoTrace backend service.', 0);
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      detail = extractErrorMessage(errBody, detail);
    } catch {
      // Keep HTTP status fallback
    }
    if (response.status === 401 && token && !path.startsWith('/auth/')) {
      setStoredToken(null);
      window.dispatchEvent(new CustomEvent('ecotrace:unauthorized'));
    }
    throw new ApiError(detail, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}
