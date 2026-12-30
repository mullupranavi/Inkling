"use client";

import { useState } from "react";

/**
 * Small, dependency-free SVG charts for the metrics page.
 * Each chart shows ONE measure in ONE colour (no legends needed), has a hover tooltip,
 * recessive gridlines, and a table view for screen readers and exact numbers.
 */

const W = 560;
const H = 180;
const PAD = { l: 34, r: 8, t: 12, b: 26 };

function niceMax(v: number) {
  if (v <= 5) return 5;
  const p = 10 ** Math.floor(Math.log10(v));
  return Math.ceil(v / p) * p;
}

function shortDate(iso: string) {
  return new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

export function BarChart({ title, values, days, color, unit, format = (v) => String(v) }: {
  title: string;
  values: number[];
  days: string[];
  color: string;
  unit: string;
  format?: (v: number) => string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const max = niceMax(Math.max(...values, 0));
  const iw = W - PAD.l - PAD.r;
  const ih = H - PAD.t - PAD.b;
  const step = iw / values.length;
  const bw = Math.max(4, step - 2); // 2px surface gap between bars
  const y = (v: number) => PAD.t + ih - (v / max) * ih;
  const ticks = [0, max / 2, max];
  const total = values.reduce((a, b) => a + b, 0);

  return (
    <figure className="rounded-[14px] border-2 border-ink bg-white p-4">
      <figcaption className="flex items-baseline justify-between gap-3">
        <span className="font-extrabold">{title}</span>
        <span className="text-sm text-ink-soft">{format(total)} {total === 1 ? unit.replace(/s$/, "") : unit} in {values.length} days</span>
      </figcaption>
      <div className="relative mt-2">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`${title}: ${format(total)} ${unit} over ${values.length} days`}
          onMouseLeave={() => setHover(null)}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PAD.l} x2={W - PAD.r} y1={y(t)} y2={y(t)} stroke="#13203B" strokeOpacity={t === 0 ? 0.5 : 0.1} />
              <text x={PAD.l - 6} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#46536E">{format(t)}</text>
            </g>
          ))}
          {values.map((v, i) => {
            const x = PAD.l + i * step + (step - bw) / 2;
            const h = Math.max(0, y(0) - y(v));
            const r = Math.min(4, bw / 2, h);
            return (
              <g key={i}>
                {/* Hit target is the full column, bigger than the bar. */}
                <rect x={PAD.l + i * step} y={PAD.t} width={step} height={ih} fill="transparent" onMouseEnter={() => setHover(i)} />
                {v > 0 && (
                  <path
                    d={`M${x},${y(0)} V${y(v) + r} Q${x},${y(v)} ${x + r},${y(v)} H${x + bw - r} Q${x + bw},${y(v)} ${x + bw},${y(v) + r} V${y(0)} Z`}
                    fill={color}
                    opacity={hover === null || hover === i ? 1 : 0.45}
                    pointerEvents="none"
                  />
                )}
              </g>
            );
          })}
          {[0, Math.floor(values.length / 2), values.length - 1].map((i) => (
            <text key={i} x={PAD.l + i * step + step / 2} y={H - 8} textAnchor="middle" fontSize="11" fill="#46536E">{shortDate(days[i])}</text>
          ))}
        </svg>
        {hover !== null && (
          <div
            className="pointer-events-none absolute -translate-x-1/2 -translate-y-full rounded-lg border-2 border-ink bg-white px-2.5 py-1 text-sm shadow-[2px_2px_0_0_#13203B]"
            style={{ left: `${((PAD.l + hover * step + step / 2) / W) * 100}%`, top: `${(y(values[hover]) / H) * 100}%` }}
            role="status"
          >
            <span className="font-bold tabular-nums">{format(values[hover])}</span> {unit}
            <span className="block text-xs text-ink-soft">{shortDate(days[hover])}</span>
          </div>
        )}
      </div>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer font-semibold text-ink-soft">Show as table</summary>
        <table className="mt-2 w-full text-left tabular-nums">
          <thead><tr><th className="py-1">Day</th><th className="py-1 text-right">{unit}</th></tr></thead>
          <tbody>
            {values.map((v, i) => (
              <tr key={i} className="border-t border-ink/10"><td className="py-0.5">{shortDate(days[i])}</td><td className="py-0.5 text-right">{format(v)}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

/** Horizontal bars for a few named parts of a whole, labelled directly (one hue). */
export function SplitBars({ title, parts, color }: { title: string; parts: { label: string; value: number }[]; color: string }) {
  const max = Math.max(1, ...parts.map((p) => p.value));
  const total = parts.reduce((a, p) => a + p.value, 0);
  return (
    <figure className="rounded-[14px] border-2 border-ink bg-white p-4">
      <figcaption className="flex items-baseline justify-between gap-3">
        <span className="font-extrabold">{title}</span>
        <span className="text-sm text-ink-soft">{total} total</span>
      </figcaption>
      <ul className="mt-3 space-y-2.5">
        {parts.map((p) => (
          <li key={p.label} className="grid grid-cols-[6.5rem_1fr_2.5rem] items-center gap-3 text-sm">
            <span className="font-semibold">{p.label}</span>
            <span className="h-3.5 rounded-full bg-paper" title={`${p.label}: ${p.value}`}>
              <span className="block h-full rounded-full" style={{ width: `${(p.value / max) * 100}%`, background: color, minWidth: p.value ? 6 : 0 }} />
            </span>
            <span className="text-right font-bold tabular-nums">{p.value}</span>
          </li>
        ))}
      </ul>
    </figure>
  );
}
