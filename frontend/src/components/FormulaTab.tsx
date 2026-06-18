// Formula tab: build an expression visually (fields + operators + numbers),
// evaluate it against a stock's full series on the backend, and graph the
// resulting line. Examples: close / forward_eps (forward P/E over time),
// volume * close (approx daily turnover).

import React, { useEffect, useMemo, useState } from 'react';
import { api, ApiError } from '../services/api';
import type { FormulaResponse, FormulaToken, MetricDef } from '../types';
import Chart, { type ChartSeries } from './Chart';
import DateRangePicker from './DateRangePicker';

const FormulaTab: React.FC = () => {
  const [symbol, setSymbol] = useState('AAPL');
  const [draft, setDraft] = useState('AAPL');
  const [start, setStart] = useState('2010-01-01');
  const [end, setEnd] = useState('2020-12-31');
  const [metrics, setMetrics] = useState<MetricDef[]>([]);
  const [tokens, setTokens] = useState<FormulaToken[]>([
    { type: 'field', value: 'close' },
    { type: 'op', value: '/' },
    { type: 'field', value: 'forward_eps' },
  ]);
  const [numDraft, setNumDraft] = useState('');
  const [result, setResult] = useState<FormulaResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api.getMetrics().then((m) => setMetrics(m.filter((x) => x.axis !== 'text'))).catch(() => {});
  }, []);

  const grouped = useMemo(() => {
    const map = new Map<string, MetricDef[]>();
    metrics.forEach((m) => {
      const list = map.get(m.category) ?? [];
      list.push(m);
      map.set(m.category, list);
    });
    return Array.from(map.entries());
  }, [metrics]);

  const addField = (key: string) =>
    setTokens((t) => [...t, { type: 'field', value: key }]);
  const addOp = (value: '+' | '-' | '*' | '/') =>
    setTokens((t) => [...t, { type: 'op', value }]);
  const addParen = (which: 'lparen' | 'rparen') =>
    setTokens((t) => [...t, which === 'lparen' ? { type: 'lparen' } : { type: 'rparen' }]);
  const addNum = () => {
    const n = parseFloat(numDraft);
    if (!isNaN(n)) {
      setTokens((t) => [...t, { type: 'num', value: n }]);
      setNumDraft('');
    }
  };
  const removeAt = (idx: number) =>
    setTokens((t) => t.filter((_, i) => i !== idx));
  const clearAll = () => setTokens([]);

  const evaluate = async () => {
    const clean = draft.trim().toUpperCase();
    if (!clean) {
      setError('Enter a symbol.');
      return;
    }
    if (tokens.length === 0) {
      setError('Build a formula first.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const res = await api.evaluateFormula(clean, start, end, tokens);
      setSymbol(clean);
      setResult(res);
      if (res.points.length === 0) {
        setError('Formula produced no data points for this range.');
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Failed to evaluate formula.');
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  // Readable preview of the formula (e.g. "close / forward_eps").
  const preview = tokens
    .map((t) => {
      switch (t.type) {
        case 'num': return String(t.value);
        case 'field': {
          const def = metrics.find((m) => m.key === t.value);
          return def ? `${t.value}` : t.value;
        }
        case 'op': return t.value;
        case 'lparen': return '(';
        case 'rparen': return ')';
      }
    })
    .join(' ');

  const series: ChartSeries[] = result
    ? [
        {
          id: 'formula',
          label: preview || 'formula',
          data: result.points.map((p) => p.value),
          fill: true,
        },
      ]
    : [];

  return (
    <div>
      <div className="panel">
        <h2 className="panel-title">Formula Builder</h2>
        <p style={{ color: 'var(--text-dim)', marginTop: 0, fontSize: '13px' }}>
          Compose a custom metric from fields and arithmetic. Evaluated safely
          server-side (no code execution). Try{' '}
          <code style={{ color: '#93c5fd' }}>close / forward_eps</code> to chart
          forward P/E, or{' '}
          <code style={{ color: '#93c5fd' }}>volume * close</code> for daily
          turnover.
        </p>
        <div className="control-row">
          <div className="field select-grow">
            <label>Symbol</label>
            <input
              className="input"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && evaluate()}
              placeholder="e.g. AAPL"
            />
          </div>
          <DateRangePicker
            start={start}
            end={end}
            onStartChange={setStart}
            onEndChange={setEnd}
          />
          <button className="btn" onClick={evaluate} disabled={loading}>
            {loading ? 'Evaluating…' : 'Evaluate'}
          </button>
        </div>
      </div>

      <div className="panel">
        <h3 className="panel-title" style={{ fontSize: '14px' }}>Expression</h3>
        <div className="token-strip">
          {tokens.length === 0 && (
            <span style={{ color: 'var(--text-dim)' }}>
              Click fields and operators below to build your formula…
            </span>
          )}
          {tokens.map((t, i) => (
            <span key={i} className={`token token-${t.type === 'lparen' || t.type === 'rparen' ? 'paren' : t.type}`}>
              {t.type === 'num' || t.type === 'field' || t.type === 'op'
                ? t.value
                : t.type === 'lparen'
                  ? '('
                  : ')'}
              <button
                type="button"
                className="token-remove"
                onClick={() => removeAt(i)}
                aria-label="Remove token"
              >
                ×
              </button>
            </span>
          ))}
        </div>
        <div className="palette">
          {/* Operators & parens */}
          <div className="palette-group">
            <span className="palette-label">Operators</span>
            <div className="palette-items">
              {(['+', '-', '*', '/'] as const).map((op) => (
                <button
                  key={op}
                  className="palette-btn token-op"
                  onClick={() => addOp(op)}
                  style={{ borderColor: 'var(--orange)', color: 'var(--orange)' }}
                >
                  {op}
                </button>
              ))}
              <button className="palette-btn" onClick={() => addParen('lparen')}>(</button>
              <button className="palette-btn" onClick={() => addParen('rparen')}>)</button>
              <button className="palette-btn" onClick={clearAll}>clear</button>
            </div>
          </div>
          {/* Number input */}
          <div className="palette-group">
            <span className="palette-label">Number</span>
            <div className="palette-items">
              <input
                className="input"
                type="number"
                value={numDraft}
                onChange={(e) => setNumDraft(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && addNum()}
                placeholder="0"
                style={{ width: '90px' }}
              />
              <button className="palette-btn token-num" style={{ borderColor: 'var(--green)', color: '#6ee7b7' }} onClick={addNum}>
                add #
              </button>
            </div>
          </div>
          {/* Fields by category */}
          {grouped.map(([category, items]) => (
            <div className="palette-group" key={category}>
              <span className="palette-label">{category}</span>
              <div className="palette-items">
                {items.map((m) => (
                  <button
                    key={m.key}
                    className="palette-btn token-field"
                    title={m.description}
                    onClick={() => addField(m.key)}
                    style={{ borderColor: 'var(--accent)', color: '#93c5fd' }}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      {loading && <div className="loading">Evaluating formula…</div>}

      {!loading && result && result.points.length > 0 && (
        <>
          <Chart
            labels={result.points.map((p) => p.date)}
            series={series}
            title={`${symbol} — ${preview}`}
          />
          {result.stats.count ? (
            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-label">Latest</div>
                <div className="stat-value">{fmt(result.stats.latest)}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Mean</div>
                <div className="stat-value">{fmt(result.stats.mean)}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Min</div>
                <div className="stat-value">{fmt(result.stats.min)}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Max</div>
                <div className="stat-value">{fmt(result.stats.max)}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Points</div>
                <div className="stat-value">{result.stats.count}</div>
              </div>
            </div>
          ) : null}
        </>
      )}

      {!loading && !result && !error && (
        <div className="empty-state">
          Build a formula above and click <strong>Evaluate</strong>.
        </div>
      )}
    </div>
  );
};

function fmt(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  if (Math.abs(value) >= 1e9) return (value / 1e9).toFixed(2) + 'B';
  if (Math.abs(value) >= 1e6) return (value / 1e6).toFixed(2) + 'M';
  if (Math.abs(value) >= 1e3) return (value / 1e3).toFixed(2) + 'K';
  return value.toFixed(2);
}

export default FormulaTab;
