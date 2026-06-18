// Single Stock tab: pick a symbol + date range, see OHLC/AdjClose lines.
// This is the original feature, now wired to the real date range.

import React, { useState } from 'react';
import { api, ApiError } from '../services/api';
import type { PricePoint } from '../types';
import Chart, { type ChartSeries } from './Chart';
import DateRangePicker from './DateRangePicker';

const SingleStockTab: React.FC = () => {
  const [symbol, setSymbol] = useState('AAPL');
  const [draft, setDraft] = useState('AAPL');
  const [start, setStart] = useState('2010-01-01');
  const [end, setEnd] = useState('2020-12-31');
  const [data, setData] = useState<PricePoint[]>([]);
  const [activeSeries, setActiveSeries] = useState<Record<string, boolean>>({
    close: true,
    adj_close: true,
    open: false,
    high: false,
    low: false,
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const seriesOptions: { key: keyof typeof activeSeries; label: string }[] = [
    { key: 'close', label: 'Close' },
    { key: 'adj_close', label: 'Adj. Close' },
    { key: 'open', label: 'Open' },
    { key: 'high', label: 'High' },
    { key: 'low', label: 'Low' },
  ];

  const load = async () => {
    const clean = draft.trim().toUpperCase();
    if (!clean) {
      setError('Please enter a stock symbol');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const res = await api.getStock(clean, start, end);
      setSymbol(clean);
      setData(res.data);
      if (res.data.length === 0) {
        setError(`No data for ${clean} in the selected range.`);
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Failed to load stock data.');
      setData([]);
    } finally {
      setLoading(false);
    }
  };

  const labels = data.map((p) => p.date);
  const series: ChartSeries[] = seriesOptions
    .filter((opt) => activeSeries[opt.key])
    .map((opt) => ({
      id: opt.key,
      label: opt.label,
      data: data.map((p) => p[opt.key as keyof PricePoint] as number | null),
      fill: opt.key === 'close',
    }));

  return (
    <div>
      <div className="panel">
        <h2 className="panel-title">Single Stock Chart</h2>
        <div className="control-row">
          <div className="field select-grow">
            <label>Symbol</label>
            <input
              className="input"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load()}
              placeholder="e.g. AAPL, TSLA, GOOGL"
            />
          </div>
          <DateRangePicker
            start={start}
            end={end}
            onStartChange={setStart}
            onEndChange={setEnd}
          />
          <button className="btn" onClick={load} disabled={loading}>
            {loading ? 'Loading…' : 'Load Chart'}
          </button>
        </div>

        <div style={{ marginTop: '16px', display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          {seriesOptions.map((opt) => (
            <label
              key={opt.key}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                cursor: 'pointer',
                color: activeSeries[opt.key] ? 'var(--text)' : 'var(--text-dim)',
                fontSize: '13px',
              }}
            >
              <input
                type="checkbox"
                checked={activeSeries[opt.key]}
                onChange={(e) =>
                  setActiveSeries((s) => ({ ...s, [opt.key]: e.target.checked }))
                }
              />
              {opt.label}
            </label>
          ))}
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      {loading && <div className="loading">Fetching data…</div>}

      {!loading && data.length > 0 && (
        <>
          <div className="info-banner">
            Showing {data.length} trading days for{' '}
            <strong>{symbol}</strong> ({start} → {end}).
          </div>
          <Chart
            labels={labels}
            series={series}
            title={`${symbol} — Price History`}
            yLabel="Price ($)"
            unit="$"
          />
        </>
      )}

      {!loading && data.length === 0 && !error && (
        <div className="empty-state">
          Enter a symbol and date range, then click <strong>Load Chart</strong>.
          <br />
          <span style={{ fontSize: '13px' }}>
            Try: AAPL, TSLA, GOOGL, MSFT, AMZN
          </span>
        </div>
      )}
    </div>
  );
};

export default SingleStockTab;
