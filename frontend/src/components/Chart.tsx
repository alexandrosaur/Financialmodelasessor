// Reusable multi-series Chart.js line chart.
//
// Used by all four tabs. Features:
//   * Distinct auto-assigned colors per series (requirement #3).
//   * On hover, the focused line thickens while the others dim (requirement #3).
//   * Interactive legend to toggle series.
//   * Optional multi-Y-axis support for mixed-unit metrics (Explore tab).

import React, { useMemo, useState, useRef } from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler,
  type ChartData,
  type ChartOptions,
  type ScriptableContext,
} from 'chart.js';
import { Line } from 'react-chartjs-2';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler,
);

/** A high-contrast palette that stays legible on a dark background. */
export const PALETTE = [
  '#3b82f6', // blue
  '#10b981', // emerald
  '#f59e0b', // amber
  '#ef4444', // red
  '#8b5cf6', // violet
  '#06b6d4', // cyan
  '#ec4899', // pink
  '#84cc16', // lime
  '#f97316', // orange
  '#14b8a6', // teal
  '#a855f7', // purple
  '#eab308', // yellow
];

export function colorFor(index: number): string {
  return PALETTE[index % PALETTE.length];
}

export interface ChartSeries {
  /** Unique id for this series. */
  id: string;
  /** Human label shown in the legend/tooltip. */
  label: string;
  /** Y values aligned to ``labels``. null = gap. */
  data: (number | null)[];
  /** Optional explicit color; otherwise auto-assigned from the palette. */
  color?: string;
  /** Y-axis id ('y' default, 'y1' for secondary). */
  yAxisId?: string;
  /** Fill area under the line (default false). */
  fill?: boolean;
}

export interface ChartProps {
  labels: string[];
  series: ChartSeries[];
  title?: string;
  /** Label + formatter for the primary Y axis. */
  yLabel?: string;
  /** Secondary axis config (for mixed-unit charts). */
  secondaryAxis?: { id: string; label: string; position: 'left' | 'right' };
  /** Unit string appended to tooltip values ($, %, etc.). */
  unit?: string;
  height?: number;
}

const Chart: React.FC<ChartProps> = ({
  labels,
  series,
  title,
  yLabel,
  secondaryAxis,
  unit = '',
  height = 420,
}) => {
  // Track which dataset index is hovered to drive the dim/thicken effect.
  const [hovered, setHovered] = useState<number | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  // Datasets use scriptable colors/widths that respond to hover state so the
  // focused line thickens while the others fade (requirement #3).
  const data: ChartData<'line'> = useMemo(() => {
    return {
      labels,
      datasets: series.map((s, i) => {
        const color = s.color ?? colorFor(i);
        return {
          label: s.label,
          data: s.data,
          borderColor: (ctx: ScriptableContext<'line'>) => {
            if (hovered === null) return color;
            return hovered === ctx.datasetIndex ? color : color + '55';
          },
          backgroundColor: color + '18',
          borderWidth: (ctx: ScriptableContext<'line'>) => {
            if (hovered === null) return 2;
            return ctx.datasetIndex === hovered ? 3.5 : 1;
          },
          tension: 0.15,
          pointRadius: 0,
          pointHoverRadius: 5,
          pointHoverBackgroundColor: color,
          pointHoverBorderColor: '#fff',
          pointHoverBorderWidth: 2,
          fill: s.fill ?? false,
          yAxisID: s.yAxisId ?? 'y',
        };
      }),
    };
  }, [labels, series, hovered]);

  const options: ChartOptions<'line'> = useMemo(() => {
    const scales: ChartOptions<'line'>['scales'] = {
      x: {
        grid: { color: 'rgba(255,255,255,0.05)' },
        ticks: {
          color: '#94a3b8',
          maxTicksLimit: 12,
          maxRotation: 0,
          font: { size: 11 },
        },
      },
      y: {
        position: 'left',
        grid: { color: 'rgba(255,255,255,0.05)' },
        ticks: {
          color: '#94a3b8',
          font: { size: 11 },
          callback: (value) => formatTick(Number(value), unit),
        },
        title: yLabel
          ? { display: true, text: yLabel, color: '#94a3b8', font: { size: 12 } }
          : undefined,
      },
    };
    if (secondaryAxis) {
      scales[secondaryAxis.id] = {
        position: secondaryAxis.position,
        grid: { drawOnChartArea: false },
        ticks: {
          color: '#94a3b8',
          font: { size: 11 },
        },
        title: {
          display: true,
          text: secondaryAxis.label,
          color: '#94a3b8',
          font: { size: 12 },
        },
      };
    }
    return {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { intersect: false, mode: 'index' },
      onHover: (_evt, elements) => {
        const next = elements.length ? elements[0].datasetIndex : null;
        setHovered(next);
      },
      onLeave: () => setHovered(null),
      plugins: {
        legend: {
          position: 'top',
          labels: { color: '#e2e8f0', font: { size: 12 }, usePointStyle: true, pointStyle: 'circle' },
        },
        title: title
          ? { display: true, text: title, color: '#e2e8f0', font: { size: 15, weight: 'bold' } }
          : undefined,
        tooltip: {
          backgroundColor: '#1a2029',
          borderColor: '#2d3748',
          borderWidth: 1,
          titleColor: '#e2e8f0',
          bodyColor: '#e2e8f0',
          callbacks: {
            label: (ctx) => {
              const val = ctx.parsed.y;
              if (val === null || val === undefined) return `${ctx.dataset.label}: n/a`;
              return `${ctx.dataset.label}: ${formatValue(val, unit)}`;
            },
          },
        },
      },
      scales,
    };
  }, [title, yLabel, secondaryAxis, unit]);

  return (
    <div
      className="chart-container"
      ref={containerRef}
      onMouseLeave={() => setHovered(null)}
    >
      <div className="chart-canvas-wrap" style={{ height }}>
        <Line data={data} options={options} />
      </div>
    </div>
  );
};

function formatTick(value: number, unit: string): string {
  if (!isFinite(value)) return '';
  if (Math.abs(value) >= 1e12) return (value / 1e12).toFixed(1) + 'T';
  if (Math.abs(value) >= 1e9) return (value / 1e9).toFixed(1) + 'B';
  if (Math.abs(value) >= 1e6) return (value / 1e6).toFixed(1) + 'M';
  if (Math.abs(value) >= 1e3) return (value / 1e3).toFixed(1) + 'K';
  return unit === '%' ? value.toFixed(1) : value.toFixed(2);
}

function formatValue(value: number, unit: string): string {
  const base = formatTick(value, unit);
  if (unit === '$') return '$' + base;
  if (unit === '%') return base + '%';
  return base;
}

export default Chart;
