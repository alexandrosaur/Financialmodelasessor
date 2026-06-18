// API client for the Financial Dashboard.
//
// The base URL is resolved at runtime so the same build works in dev (frontend
// on :3000 talks to the API on :8000 via the webpack proxy) and in production
// (FastAPI serves the frontend, so the API is same-origin and we use the
// current host).

import type {
  CompareResponse,
  FormulaResponse,
  FormulaToken,
  FullStockResponse,
  MetricDef,
  SearchResult,
  StockResponse,
} from '../types';

// In dev the webpack dev server proxies /api -> http://localhost:8000, so we
// use a relative base. In production the frontend is served by the API itself,
// so a relative base is correct there too.
const API_BASE = '';

class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = 'ApiError';
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });

  let body: unknown = null;
  const text = await response.text();
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }

  if (!response.ok) {
    const message =
      typeof body === 'object' && body !== null && 'detail' in body
        ? String((body as { detail: unknown }).detail)
        : typeof body === 'string'
          ? body
          : response.statusText;
    throw new ApiError(response.status, message);
  }
  return body as T;
}

/** Build a query string from an object, skipping null/undefined values. */
function qs(params: Record<string, string | undefined>): string {
  const parts = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== '')
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v as string)}`);
  return parts.length ? `?${parts.join('&')}` : '';
}

// --------------------------------------------------------------------------- //
// Endpoints
// --------------------------------------------------------------------------- //
export const api = {
  health: () => request<{ status: string }>('/api/health'),

  getMetrics: () =>
    request<{ metrics: MetricDef[] }>('/api/metrics').then((r) => r.metrics),

  search: (query: string) =>
    request<SearchResult>(`/api/search${qs({ q: query })}`),

  getStock: (symbol: string, start: string, end: string) =>
    request<StockResponse>(
      `/api/stock/${encodeURIComponent(symbol)}${qs({ start, end })}`,
    ),

  getStockFull: (symbol: string, start: string, end: string) =>
    request<FullStockResponse>(
      `/api/stock/${encodeURIComponent(symbol)}/full${qs({ start, end })}`,
    ),

  getStockInfo: (symbol: string) =>
    request<Record<string, unknown>>(
      `/api/stock/${encodeURIComponent(symbol)}/info`,
    ),

  compare: (symbols: string[], start: string, end: string) =>
    request<CompareResponse>('/api/compare', {
      method: 'POST',
      body: JSON.stringify({ symbols, start, end }),
    }),

  evaluateFormula: (
    symbol: string,
    start: string,
    end: string,
    expression: FormulaToken[],
  ) =>
    request<FormulaResponse>('/api/formula/evaluate', {
      method: 'POST',
      body: JSON.stringify({ symbol, start, end, expression }),
    }),
};

export { ApiError };
