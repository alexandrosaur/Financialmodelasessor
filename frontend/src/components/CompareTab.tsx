// Compare tab: overlay multiple stocks' close prices on one chart.
// Each line gets a distinct color and highlights (thickens) on hover while the
// others dim (requirement #2 & #3). Absolute price, shared Y axis.

import React, { useState } from 'react';
import { api, ApiError } from '../services/api';
import type { CompareResponse } from '../types';
import Chart, { type ChartSeries, colorFor } from './Chart';
import DateRangePicker from './DateRangePicker';
import MultiStockInput from './MultiStockInput';

const CompareTab: React.FC = () => {
  const [symbols, setSymbols] = useState<string[]>(['AAPL', 'MSFT', 'GOOGL']);
  const [start, setStart] = useState('2010-01-01');
  const [end, setEnd] = useState('2020-12-31');
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const load = async () => {
    if (symbols.length === 0) {
      setError('Add at least one symbol.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const res = await api.compare(symbols, start, end);
      setResult(res);
      const total = Object.values(res.series).reduce((n, s) => n + s.data.length, 0);
      if (total === 0) {
        setError('No data returned for the selected symbols/range.');
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Failed to compare stocks.');
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  // Build a unified date axis across all symbols (they may have different
  // trading-day sets, e.g. international listings).
  const allDates = React.useMemo(() => {
    if (!result) return [];
    const set = new Set<string>();
    Object.values(result.series).forEach((s) => s.data.forEach((p) => set.add(p.date)));
    return Array.from(set).sort();
  }, [result]);

  const series: ChartSeries[] = React.useMemo(() => {
    if (!result) return [];
    return Object.entries(result.series).map(([sym, s], i) => {
      // Map each date to this symbol's close (null where missing).
      const byDate = new Map(s.data.map((p) => [p.date, p.close]));
      return {
        id: sym,
        label: `${sym}${s.info?.name ? ' — ' + s.info.name : ''}`,
        data: allDates.map((d) => byDate.get(d) ?? null),
        color: colorFor(i),
      };
    });
  }, [result, allDates]);

  return (
    <div>
      <div className="panel">
        <h2 className="panel-title">Compare Stocks</h2>
        <p style={{ color: 'var(--text-dim)', marginTop: 0, fontSize: '13px' }}>
          Overlay multiple stocks' closing prices. Hover a line to highlight it;
          others fade. Toggle lines via the legend.
        </p>
        <div className="control-row">
          <MultiStockInput symbols={symbols} onChange={setSymbols} />
          <DateRangePicker
            start={start}
            end={end}
            onStartChange={setStart}
            onEndChange={setEnd}
          />
          <button className="btn" onClick={load} disabled={loading}>
            {loading ? 'Loading…' : 'Compare'}
          </button>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      {loading && <div className="loading">Fetching data…</div>}

      {!loading && result && series.length > 0 && (
        <Chart
          labels={allDates}
          series={series}
          title="Closing Price Comparison"
          yLabel="Price ($)"
          unit="$"
        />
      )}

      {!loading && !result && !error && (
        <div className="empty-state">
          Add several symbols and click <strong>Compare</strong>.
        </div>
      )}
    </div>
  );
};

export default CompareTab;
