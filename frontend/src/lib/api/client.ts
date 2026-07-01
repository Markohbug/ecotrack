const BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000';

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(detail);
    this.name = 'ApiError';
  }
}

function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('token');
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  opts?: { skipAuth?: boolean },
): Promise<T> {
  const headers: Record<string, string> = {};

  if (!opts?.skipAuth) {
    const token = getToken();
    if (token) headers['Authorization'] = `Bearer ${token}`;
  }

  let fetchBody: BodyInit | undefined;
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    fetchBody = JSON.stringify(body);
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: fetchBody,
  });

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const err = await res.json();
      detail = err.detail || err.error || detail;
    } catch {
      // ignore parse failures
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  get: <T>(path: string, opts?: { skipAuth?: boolean }) =>
    request<T>('GET', path, undefined, opts),

  post: <T>(path: string, body?: unknown, opts?: { skipAuth?: boolean }) =>
    request<T>('POST', path, body, opts),

  put: <T>(path: string, body?: unknown) =>
    request<T>('PUT', path, body),

  del: <T>(path: string) =>
    request<T>('DELETE', path),
};

/* ------------------------------------------------------------------ */
/*  202 Accepted polling helper                                       */
/* ------------------------------------------------------------------ */
export interface PollResult<T> {
  status: 'pending' | 'complete' | 'error';
  data: T | null;
  error: string | null;
}

export async function pollUntilComplete<T>(
  fetchFn: () => Promise<T>,
  isComplete: (data: T) => boolean,
  options?: { maxRetries?: number; baseMs?: number },
): Promise<PollResult<T>> {
  const maxRetries = options?.maxRetries ?? 15;
  const baseMs = options?.baseMs ?? 1000;

  for (let attempt = 0; attempt < maxRetries; attempt++) {
    try {
      const data = await fetchFn();
      if (isComplete(data)) {
        return { status: 'complete', data, error: null };
      }
    } catch (err) {
      return {
        status: 'error',
        data: null,
        error: err instanceof ApiError ? err.detail : 'Polling failed',
      };
    }
    await new Promise((r) => setTimeout(r, baseMs * Math.pow(1.5, attempt)));
  }

  return { status: 'error', data: null, error: 'Polling timed out' };
}
