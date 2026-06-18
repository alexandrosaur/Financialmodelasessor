// Shared types for the Financial Dashboard frontend.

/** A single day's OHLCV data point (basic stock endpoint). */
export interface PricePoint {
  date: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number | null;
  adj_close: number | null;
  volume: number | null;
}

export interface StockResponse {
  symbol: string;
  start: string;
  end: string;
  data: PricePoint[];
}

/** Full-series data point: OHLCV + fundamentals + derived metrics. */
export type FullPoint = Record<string, number | string | null>;

export interface FullStockResponse {
  symbol: string;
  start: string;
  end: string;
  info: CompanyInfo;
  data: FullPoint[];
}

export interface CompanyInfo {
  symbol?: string;
  name?: string;
  sector?: string;
  industry?: string;
  currency?: string;
}

export interface SearchResult {
  symbol: string;
  name: string;
  exchange: string;
  currency: string;
  type: string;
}

/** Metric catalog entry returned by /api/metrics. */
export interface MetricDef {
  key: string;
  label: string;
  description: string;
  unit: string;
  axis: 'price' | 'percent' | 'count' | 'ratio' | 'currency' | 'text';
  category: string;
}

/** One point in a compare-series (close price per date). */
export interface ComparePoint {
  date: string;
  close: number | null;
}

export interface CompareSeries {
  info: { symbol: string; name: string | null };
  data: ComparePoint[];
}

export interface CompareResponse {
  start: string;
  end: string;
  series: Record<string, CompareSeries>;
}

/** Formula token sent to the backend evaluator. */
export type FormulaToken =
  | { type: 'num'; value: number }
  | { type: 'field'; value: string }
  | { type: 'op'; value: '+' | '-' | '*' | '/' }
  | { type: 'lparen' }
  | { type: 'rparen' };

export interface FormulaPoint {
  date: string;
  value: number | null;
}

export interface FormulaStats {
  count?: number;
  min?: number | null;
  max?: number | null;
  mean?: number | null;
  latest?: number | null;
}

export interface FormulaResponse {
  symbol: string;
  start: string;
  end: string;
  points: FormulaPoint[];
  stats: FormulaStats;
}

/** Search history entry. */
export interface SearchHistoryEntry {
  symbol: string;
  search_date: string;
}
