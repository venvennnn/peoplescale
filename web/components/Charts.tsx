"use client";

import { useEffect, useState } from "react";
import type { Point, SimResults } from "@/lib/api";
import { pct } from "@/lib/format";

function pathFrom(points: Point[], width: number, height: number, maxY: number) {
  if (!points.length || maxY <= 0) return "";
  return points
    .map((point, index) => {
      const x = (point.x * width).toFixed(2);
      const y = (height - (point.y / maxY) * (height - 8) - 4).toFixed(2);
      return `${index === 0 ? "M" : "L"}${x} ${y}`;
    })
    .join(" ");
}

export function DensityChart({
  prior,
  posterior,
  tau,
  from,
  height = 140,
}: {
  prior?: Point[];
  posterior: Point[];
  tau: number;
  from?: Point[];
  height?: number;
}) {
  const [shown, setShown] = useState(posterior);
  useEffect(() => {
    if (!from || from.length !== posterior.length) {
      setShown(posterior);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / 800);
      const eased = 1 - (1 - t) ** 3;
      setShown(
        posterior.map((point, index) => ({
          x: point.x,
          y: (from[index]?.y ?? point.y) + (point.y - (from[index]?.y ?? point.y)) * eased,
        })),
      );
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [posterior, from]);

  const width = 320;
  const maxY = Math.max(0.01, ...shown.map((p) => p.y), ...(prior || []).map((p) => p.y));
  const line = pathFrom(shown, width, height, maxY);
  const priorLine = prior ? pathFrom(prior, width, height, maxY) : "";
  const tauX = tau * width;
  const shade = shown.filter((point) => point.x >= tau);
  const shadePath = shade.length
    ? `M${tauX.toFixed(2)} ${height} ` +
      shade
        .map((point) => {
          const x = (point.x * width).toFixed(2);
          const y = (height - (point.y / maxY) * (height - 8) - 4).toFixed(2);
          return `L${x} ${y}`;
        })
        .join(" ") +
      ` L${width} ${height} Z`
    : "";

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full" role="img" aria-label="Prior and posterior density">
      <path d={shadePath} fill="#FF9F43" opacity="0.18" />
      {priorLine && <path d={priorLine} fill="none" stroke="#5CC8E8" strokeDasharray="4 4" strokeWidth="1.5" />}
      <path d={line} fill="none" stroke="#FF9F43" strokeWidth="1.8" />
      <line x1={tauX} x2={tauX} y1={8} y2={height} stroke="#141816" strokeOpacity="0.45" />
      <text x={tauX + 4} y={14} fill="#4E5C55" fontSize="10" fontFamily="JetBrains Mono, monospace">
        τ {pct(tau, 0)}
      </text>
    </svg>
  );
}

export function SimChart({ sim }: { sim: SimResults }) {
  const width = 640;
  const height = 260;
  const pad = { l: 44, r: 16, t: 16, b: 32 };
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;
  const ys = [...sim.uniform, ...sim.apt];
  const min = Math.min(...ys) - 0.02;
  const max = Math.max(...ys) + 0.02;
  const xOf = (budget: number) => pad.l + ((budget - sim.budgets[0]) / (sim.budgets[sim.budgets.length - 1] - sim.budgets[0])) * innerW;
  const yOf = (value: number) => pad.t + (1 - (value - min) / (max - min)) * innerH;
  const line = (series: number[]) =>
    series.map((value, index) => `${index === 0 ? "M" : "L"}${xOf(sim.budgets[index]).toFixed(1)} ${yOf(value).toFixed(1)}`).join(" ");

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full" role="img" aria-label="APT versus uniform accuracy">
      {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
        const value = min + (max - min) * (1 - tick);
        const y = pad.t + tick * innerH;
        return (
          <g key={tick}>
            <line x1={pad.l} x2={width - pad.r} y1={y} y2={y} stroke="#C5D1CB" />
            <text x={4} y={y + 4} fill="#4E5C55" fontSize="10" fontFamily="JetBrains Mono, monospace">
              {pct(value, 0)}
            </text>
          </g>
        );
      })}
      {sim.budgets.filter((_, index) => index % 2 === 0).map((budget) => (
          <text key={budget} x={xOf(budget)} y={height - 8} textAnchor="middle" fill="#4E5C55" fontSize="10" fontFamily="JetBrains Mono, monospace">
          {budget}
        </text>
      ))}
      <path d={line(sim.uniform)} fill="none" stroke="#5CC8E8" strokeWidth="2" />
      <path d={line(sim.apt)} fill="none" stroke="#FF9F43" strokeWidth="2" />
      <circle cx={xOf(sim.headline.apt_budget)} cy={yOf(sim.headline.apt_accuracy)} r="4" fill="#FF9F43" />
      <circle cx={xOf(sim.headline.uniform_budget)} cy={yOf(sim.headline.uniform_accuracy)} r="4" fill="#5CC8E8" />
    </svg>
  );
}
