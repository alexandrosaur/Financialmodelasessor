// Explore tab: pick any combination of raw/derived/fundamental metrics for a
// single stock and plot them on a multi-axis chart (requirement #4).
// The metric list comes from /api/metrics (the backend catalog).

import React, { useEffect, useMemo, useState } from 'react';
import { api, ApiError } from '../services/api';
import type { FullStockResponse, MetricDef } from '../types';
import Chart, { type ChartSeries } from './Chart';
import DateRangePicker from './DateRangePicker';

// Metrics that carry text values (sector, currency) can't be plotted — exclude.
const PLOTTABLE = (m: MetricDef) => m.axis !== 'text';

const ExploreTab: React.FC = () => {
  const [symbol, setSymbol] = useState('AAPL');
  const [draft, setDraft] = useState('AAPL');
  const [start, setStart] = useState('2010-01-01');
  const [end, setEnd] = useState('2020-12-31');
  const [metrics, setMetrics] = useState<MetricDef[]>([]);
  const [selected, setSelected] = useState<string[]>(['close', 'daily_return']);
  const [data, setData] = useState<FullStockResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api.getMetrics().then(setMetrics).catch(() => {});
  }, []);

  // Group metrics by category for the multi-select UI.
  const grouped = useMemo(() => {
    const map = new Map<string, MetricDef[]>();
    metrics.filter(PLOTTABLE).forEach((m) => {
      const list = map.get(m.category) ?? [];
      list.push(m);
      map.set(m.category, list);
    });
    return Array.from(map.entries());
  }, [metrics]);

  const toggle = (key: string) => {
    setSelected((s) =>
      s.includes(key) ? s.filter((k) => k !== key) : [...s, key],
    );
  };

  const load = async () => {
    const clean = draft.trim().toUpperCase();
    if (!clean) {
      setError('Enter a symbol.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const res = await api.getStockFull(clean, start, end);
      setSymbol(clean);
      setData(res);
      if (res.data.length === 0) {
        setError(`No data for ${clean} in the selected range.`);
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Failed to load data.');
      setData(null);
    } finally {
      setLoading(false);
    }
  };

  const labels = data?.data.map((p) => String(p.date)) ?? [];

  // Decide whether we need a secondary axis: if selected metrics mix percent
  // with price/currency/count, plot percent metrics on a right-hand axis.
  const axisIdFor = (axis: string): string => {
    if (!selected.length) return 'y';
    const hasMixed =
      selected.some((k) => metricAxis(k, metrics) === 'percent') &&
      selected.some((k) => metricAxis(k, metrics) !== 'percent');
    if (!hasMixed) return 'y';
    return axis === 'percent' ? 'y1' : 'y';
  };

  const series: ChartSeries[] = selected.map((key) => {
    const def = metrics.find((m) => m.key === key);
    return {
      id: key,
      label: def?.label ?? key,
      data: data?.data.map((p) => numOrNull(p[key])) ?? [],
      yAxisId: axisIdFor(def?.axis ?? 'price'),
    };
  });

  const unitFor = (axis: string): string => {
    if (axis === 'percent') return '%';
    if (axis === 'price' || axis === 'currency') return '$';
    return '';
  };
  // Pick the dominant unit for tooltip formatting.
  const firstAxis = selected.length
    ? metrics.find((m) => m.key === selected[0])?.axis ?? 'price'
    : 'price';

  return (
    <div>
      <div className="panel">
        <h2 className="panel-title">Metric Explorer</h2>
        <p style={{ color: 'var(--text-dim)', marginTop: 0, fontSize: '13px' }}>
          Plot any combination of metrics for a single stock — price, volume,
          returns, technicals, or fundamentals. Percent-based metrics auto-route
          to a secondary axis.
        </p>
        <div className="control-row">
          <div className="field select-grow">
            <label>Symbol</label>
            <input
              className="input"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load()}
              placeholder="e.g. AAPL"
            />
          </div>
          <DateRangePicker
            start={start}
            end={end}
            onStartChange={setStart}
            onEndChange={setEnd}
          />
          <button className="btn" onClick={load} disabled={loading}>
            {loading ? 'Loading…' : 'Load'}
          </button>
        </div>

        <div style={{ marginTop: '16px' }}>
          <div className="palette-label">Metrics</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', marginTop: '8px' }}>
            {grouped.map(([category, items]) => (
              <div className="palette-group" key={category}>
                <span style={{ fontSize: '12px', color: 'var(--text-dim)' }}>{category}</span>
                <div className="palette-items">
                  {items.map((m) => (
                    <button
                      key={m.key}
                      type="button"
                      className="palette-btn"
                      style={{
                        borderColor: selected.includes(m.key) ? 'var(--accent)' : 'var(--border)',
                        color: selected.includes(m.key) ? '#93c5fd' : 'var(--text)',
                        background: selected.includes(m.key) ? 'rgba(59,130,246,0.1)' : 'var(--panel-2)',
                      }}
                      onClick={() => toggle(m.key)}
                      title={m.description}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      {loading && <div className="loading">Fetching data…</div>}

      {!loading && data && series.length > 0 && (
        <Chart
          labels={labels}
          series={series}
          title={`${symbol} — Custom Metrics`}
          yLabel={unitFor(firstAxis) === '$' ? 'Price ($)' : firstAxis === 'percent' ? '%' : ''}
          unit={unitFor(firstAxis)}
          secondaryAxis={
            series.some((s) => s.yAxisId === 'y1')
              ? { id: 'y1', label: 'Percent (%)', position: 'right' }
              : undefined
          }
        />
      )}

      {!loading && !data && !error && (
        <div className="empty-state">
          Pick metrics and a symbol, then click <strong>Load</strong>.
        </div>
      )}
    </div>
  );
};

function numOrNull(value: unknown): number | null {
  if (value === null || value === undefined) return null;
  const n = Number(value);
  return isFinite(n) ? n : null;
}

function metricAxis(key: string, metrics: MetricDef[]): string {
  return metrics.find((m) => m.key === key)?.axis ?? 'price';
}

export default ExploreTab;
