"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { DensityChart, SimChart } from "@/components/Charts";
import { Logo } from "@/components/Logo";
import { RootCause, SyntheticBadge, VerdictTag } from "@/components/Chrome";
import { api, type RR, type Unit, type UnitDetail, type UnitsResponse } from "@/lib/api";
import { cycleLabel, leakColor, pct, range, verdictColor } from "@/lib/format";
import { useLive } from "@/lib/live";

const TAUS = [0.2, 0.3, 0.4];

export default function ConsolePage() {
  const [tau, setTau] = useState(0.3);
  const [selected, setSelected] = useState("a-12");
  const [detail, setDetail] = useState<UnitDetail | null>(null);
  const live = useLive(() => api.units(tau), [tau]);
  const queue = useLive(() => api.queue(tau, 5), [tau]);
  const rr = useLive(() => api.rr(), []);
  const sim = useLive(() => api.sim(), []);

  useEffect(() => {
    api.unit(selected, tau).then(setDetail).catch(() => setDetail(null));
  }, [selected, tau, live.data]);

  const data = live.data;
  const shops = useMemo(
    () => (data?.units || []).filter((unit) => unit.type === "fair_price_shop").sort((a, b) => b.mean - a.mean),
    [data],
  );

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[240px_1fr]">
      <aside className="flex flex-col border-b border-line bg-surface lg:min-h-screen lg:border-b-0 lg:border-r">
        <Link href="/" className="flex min-h-11 items-center gap-2 px-4 py-4 text-ink no-underline">
          <Logo />
          <span className="display text-lg tracking-[-0.04em]">PeopleScale</span>
        </Link>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-3 lg:flex-col lg:px-3">
          {[
            ["#overview", "Overview"],
            ["#units", "Units"],
            ["#cluster", "Cluster map"],
            ["#queue", "Call queue"],
            ["#model", "Model card"],
          ].map(([href, label]) => (
            <a key={href} href={href} className="flex min-h-11 items-center px-3 text-sm text-secondary no-underline hover:text-ink">
              {label}
            </a>
          ))}
          <Link href="/map" className="flex min-h-11 items-center px-3 text-sm text-secondary no-underline hover:text-ink">District map</Link>
          <Link href="/call" className="flex min-h-11 items-center px-3 text-sm text-secondary no-underline hover:text-ink">Live call</Link>
        </nav>
        <div className="mt-auto p-4">
          <SyntheticBadge />
        </div>
      </aside>

      <main className="px-4 py-6 lg:px-8">
        <header id="overview" className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="eyebrow">Ration pack · NFSA · Demo district · Cycle {data ? cycleLabel(data.cycle) : "…"}</p>
            <h1 className="mt-2 text-4xl">Where is the grain going?</h1>
          </div>
          <div className="flex items-center gap-2" role="group" aria-label="Threshold">
            <span className="eyebrow">τ</span>
            {TAUS.map((value) => (
              <button
                key={value}
                className={value === tau ? "btn btn-saffron" : "btn btn-ghost"}
                onClick={() => setTau(value)}
                aria-pressed={value === tau}
              >
                {pct(value, 0)}
              </button>
            ))}
          </div>
        </header>
        {live.error && <p className="mt-4 text-sm text-saffron">{live.error}</p>}

        <section className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <Kpi label="Calls this cycle" value={data ? String(shops.reduce((sum, shop) => sum + shop.n, 0)) : "…"} />
          <Kpi label="Flagged (P > 0.90)" value={data ? String(shops.filter((s) => s.verdict === "Flag").length) : "…"} tone="saffron" />
          <Kpi label="Uncertain" value={data ? String(shops.filter((s) => s.verdict === "Uncertain").length) : "…"} tone="amber" />
          <Kpi label="Cleared (P < 0.10)" value={data ? String(shops.filter((s) => s.verdict === "Clear").length) : "…"} tone="cyan" />
          <Bribe rr={rr.data} />
        </section>

        <section id="units" className="mt-8 grid gap-4 xl:grid-cols-[1.3fr_0.7fr]">
          <div className="card p-4">
            <h2 className="text-2xl">Units vs threshold</h2>
            <p className="mt-1 text-sm text-secondary">90% credible interval. The white dot is the posterior mean. The line is τ.</p>
            <div className="mt-4 space-y-1 overflow-x-auto">
              {shops.map((shop) => (
                <button
                  key={shop.id}
                  onClick={() => setSelected(shop.id)}
                  className={`grid min-h-11 w-full grid-cols-[88px_64px_1fr_72px_88px] items-center gap-2 border px-2 text-left ${selected === shop.id ? "border-ink" : "border-transparent"} hover:border-line`}
                >
                  <span className="mono text-sm">{shop.code}</span>
                  <span className="mono text-xs text-muted">{shop.depot_id?.toUpperCase()}</span>
                  <Interval shop={shop} tau={tau} />
                  <span className="mono text-xs">{shop.k}/{shop.n}</span>
                  <span className="flex items-center justify-end gap-2">
                    <span className="mono text-xs">{pct(shop.p_above, 0)}</span>
                    <VerdictTag verdict={shop.verdict} />
                  </span>
                </button>
              ))}
            </div>
          </div>
          <Selected detail={detail} tau={tau} />
        </section>

        <section id="cluster" className="card mt-4 p-4">
          <h2 className="text-2xl">Leakage surface</h2>
          <p className="mt-1 text-sm text-secondary">Each hex takes the posterior mean of the nearest ration shop.</p>
          <HexSurface shops={shops} onPick={setSelected} />
          <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
            {["< 15%", "15–30%", "30–45%", "45–60%", "≥ 60%"].map((label, index) => (
              <span key={label} className="mono flex items-center gap-2 text-secondary">
                <span className="inline-block h-3 w-3" style={{ background: ["#5CC8E8", "#9FE0F2", "#F5C76B", "#FFC48A", "#FF9F43"][index] }} />
                {label}
              </span>
            ))}
          </div>
        </section>

        <section id="queue" className="mt-4 grid gap-4 lg:grid-cols-2">
          <div className="card p-4">
            <h2 className="text-2xl">Next calls</h2>
            <p className="mono mt-1 text-xs text-cyan2">{queue.data?.formula || "argmin sqrt(n) * (|mu - tau| + epsilon)"}</p>
            <ol className="mt-3 space-y-2">
              {(queue.data?.calls || []).map((item) => (
                <li key={item.household_id}>
                  <button className="flex min-h-11 w-full items-center justify-between gap-3 border border-line px-3 text-left" onClick={() => setSelected(item.unit_id)}>
                    <span className="mono text-sm">{item.rank}. {item.unit_code} · #{item.household_number}</span>
                    <span className="mono text-xs text-muted">{item.apt_index.toFixed(3)}</span>
                  </button>
                  <p className="px-3 py-1 text-xs text-secondary">{item.reason}</p>
                </li>
              ))}
            </ol>
          </div>
          <LastCall data={data} />
        </section>

        <section className="mt-4 grid gap-4 lg:grid-cols-[0.7fr_1.3fr]">
          <div className="card p-4">
            <h2 className="text-2xl">Excuses heard</h2>
            <ExcuseBars counts={data?.excuse_counts || []} />
          </div>
          <div className="card p-4">
            <h2 className="text-2xl">Router vs uniform</h2>
            {sim.data ? (
              <>
                <p className="mt-1 text-sm text-secondary">{sim.data.headline.text}</p>
                <p className="eyebrow mt-1">{sim.data.label}</p>
                <div className="mt-2 flex gap-4 text-sm">
                  <span className="mono text-cyan">Uniform</span>
                  <span className="mono text-saffron">APT</span>
                </div>
                <SimChart sim={sim.data} />
              </>
            ) : (
              <p className="eyebrow mt-3">Loading simulation…</p>
            )}
          </div>
        </section>

        <section id="model" className="card mt-4 p-4">
          <h2 className="text-2xl">Model card</h2>
          <div className="mt-3 grid gap-4 md:grid-cols-2">
            <p className="text-sm text-secondary">Rules gate. A call is short-changed when the shortfall lower bound is above 10% of entitlement. The lower bound uses the upper end of the received interval. Worked example: {data ? `${data.worked_example.shortfall_pct[0]}–${data.worked_example.shortfall_pct[1]}%` : "…"}.</p>
            <p className="text-sm text-secondary">Depot prior. Method of moments on shop rates, binomial sampling variance removed (Kleinman 1973), floored at Beta(1, 1). Posterior is Beta(α + k, β + n − k). Between-depot share of posterior-mean variance: {data ? pct(data.between_depot_variance_share) : "…"}.</p>
            <p className="text-sm text-secondary">APT router. Locatelli, Gutzeit & Carpentier (2016). Next shop minimises sqrt(n) · (|μ − τ| + 0.02). ε is 0.02. τ on this page is the toggle above.</p>
            <p className="text-sm text-secondary">Randomised response. Forced-yes probability 0.25 (Warner 1965 family). π̂ = (λ̂ − 0.25) / 0.75. The stored bit is not linked to a household.</p>
          </div>
        </section>
      </main>
    </div>
  );
}

function Kpi({ label, value, tone }: { label: string; value: string; tone?: string }) {
  const color = tone === "saffron" ? "text-saffron" : tone === "cyan" ? "text-cyan" : tone === "amber" ? "text-amber" : "text-ink";
  return (
    <div className="card px-4 py-3">
      <p className="eyebrow">{label}</p>
      <p className={`mono mt-2 text-3xl ${color}`}>{value}</p>
    </div>
  );
}

function Bribe({ rr }: { rr: RR | null }) {
  return (
    <div className="card px-4 py-3">
      <p className="eyebrow">Bribe rate, 90% CI</p>
      <p className="mono mt-2 text-3xl text-amber">{rr?.pi == null ? "…" : pct(rr.pi)}</p>
      <p className="mono text-xs text-muted">
        {rr?.ci_low == null || rr.ci_high == null ? "" : `${pct(rr.ci_low)}–${pct(rr.ci_high)} · n = ${rr.n}`}
      </p>
    </div>
  );
}

function Interval({ shop, tau }: { shop: Unit; tau: number }) {
  return (
    <span className="relative block h-3 bg-line">
      <span className="absolute bottom-0 top-0 w-px bg-ink" style={{ left: `${tau * 100}%` }} />
      <span
        className="absolute top-1/2 h-1.5 -translate-y-1/2"
        style={{
          left: `${shop.ci_low * 100}%`,
          width: `${Math.max(1, (shop.ci_high - shop.ci_low) * 100)}%`,
          background: verdictColor(shop.verdict),
        }}
      />
      <span className="absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border border-ink bg-white" style={{ left: `${shop.mean * 100}%` }} />
    </span>
  );
}

function Selected({ detail, tau }: { detail: UnitDetail | null; tau: number }) {
  if (!detail) return <div className="card p-4"><p className="eyebrow">Loading unit…</p></div>;
  return (
    <div className="card p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-2xl">{detail.code}</h2>
        <VerdictTag verdict={detail.verdict} />
        <RootCause cause={detail.root_cause} />
      </div>
      <p className="mt-2 text-sm text-secondary">{detail.reading}</p>
      <div className="mt-3">
        <DensityChart prior={detail.prior.curve} posterior={detail.posterior.curve} tau={tau} />
        <p className="mono mt-1 text-xs text-muted">Dashed cyan is the depot prior. Saffron is the posterior. Shaded area is above τ.</p>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <Stat k="Beta" v={`${detail.alpha.toFixed(2)}, ${detail.beta.toFixed(2)}`} />
        <Stat k="Mean" v={pct(detail.mean)} />
        <Stat k="90% CI" v={`${pct(detail.ci_low)}–${pct(detail.ci_high)}`} />
        <Stat k="P(θ > τ)" v={pct(detail.p_above)} />
        <Stat k="APT index" v={detail.apt_index == null ? "—" : detail.apt_index.toFixed(3)} />
        <Stat k="k / n" v={`${detail.k} / ${detail.n}`} />
      </dl>
    </div>
  );
}

function Stat({ k, v }: { k: string; v: string }) {
  return (
    <div>
      <dt className="eyebrow">{k}</dt>
      <dd className="mono">{v}</dd>
    </div>
  );
}

function LastCall({ data }: { data: UnitsResponse | null }) {
  const call = data?.last_call;
  return (
    <div className="card p-4">
      <h2 className="text-2xl">Last call</h2>
      {!call && <p className="eyebrow mt-3">No completed ration call yet.</p>}
      {call && (
        <>
          <p className="mono mt-2 text-xs text-muted">
            {call.unit_code} · Household #{call.household_number} · {call.language.toUpperCase()} · {call.created_at.slice(0, 10)}
          </p>
          <p className="mt-2 text-sm text-secondary">{call.transcript}</p>
          <p className="mono mt-3 text-sm">
            Entitled {call.entitled ?? "—"} · Logged {call.logged ?? "—"} · Received {range(call.received)} · Shortfall {range(call.shortfall_pct, "%")}
          </p>
          <p className="mt-1 text-sm text-secondary">
            {call.short_changed ? "Short-changed" : "Not short-changed"}
            {call.excuse_label ? ` · ${call.excuse_label}` : ""}
          </p>
        </>
      )}
    </div>
  );
}

function ExcuseBars({ counts }: { counts: { label: string; count: number }[] }) {
  const max = Math.max(1, ...counts.map((item) => item.count));
  if (!counts.length) return <p className="eyebrow mt-3">No short-change excuses yet.</p>;
  return (
    <ul className="mt-3 space-y-2">
      {counts.map((item) => (
        <li key={item.label}>
          <div className="flex justify-between text-sm">
            <span>{item.label}</span>
            <span className="mono">{item.count}</span>
          </div>
          <div className="mt-1 h-2 bg-line">
            <div className="h-2 bg-saffron" style={{ width: `${(item.count / max) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function HexSurface({ shops, onPick }: { shops: Unit[]; onPick: (id: string) => void }) {
  const cols = 14;
  const rows = 8;
  const size = 16;
  const width = size * Math.sqrt(3);
  const cells = [];
  for (let row = 0; row < rows; row += 1) {
    for (let col = 0; col < cols; col += 1) {
      const cx = 28 + col * width + (row % 2 ? width / 2 : 0);
      const cy = 22 + row * size * 1.5;
      const x = ((col + 0.5) / cols) * 900;
      const y = ((row + 0.5) / rows) * 640;
      let nearest = shops[0];
      let best = Infinity;
      for (const shop of shops) {
        const d = (shop.x - x) ** 2 + (shop.y - y) ** 2;
        if (d < best) {
          best = d;
          nearest = shop;
        }
      }
      if (!nearest) continue;
      cells.push({ cx, cy, nearest });
    }
  }
  const points = (cx: number, cy: number) =>
    [0, 60, 120, 180, 240, 300]
      .map((deg) => {
        const rad = (Math.PI / 180) * deg;
        return `${(cx + size * Math.cos(rad)).toFixed(1)},${(cy + size * Math.sin(rad)).toFixed(1)}`;
      })
      .join(" ");
  const upstream = cells.filter((cell) => cell.nearest.root_cause === "upstream");
  const counter = cells.filter((cell) => cell.nearest.code === "FPS-221");

  return (
    <svg viewBox="0 0 460 220" className="mt-3 h-auto w-full" role="img" aria-label="Hex leakage surface">
      {cells.map((cell) => (
        <polygon
          key={`${cell.cx}-${cell.cy}`}
          points={points(cell.cx, cell.cy)}
          fill={leakColor(cell.nearest.mean)}
          fillOpacity="0.85"
          stroke="#0B0E0D"
          strokeWidth="1"
          className="cursor-pointer"
          onClick={() => onPick(cell.nearest.id)}
        >
          <title>{cell.nearest.code}</title>
        </polygon>
      ))}
      {upstream.length > 0 && <Callout cells={upstream} label="Upstream" />}
      {counter.length > 0 && <Callout cells={counter} label="Counter" />}
    </svg>
  );
}

function Callout({ cells, label }: { cells: { cx: number; cy: number }[]; label: string }) {
  const minX = Math.min(...cells.map((c) => c.cx)) - 14;
  const maxX = Math.max(...cells.map((c) => c.cx)) + 14;
  const minY = Math.min(...cells.map((c) => c.cy)) - 14;
  const maxY = Math.max(...cells.map((c) => c.cy)) + 14;
  return (
    <g>
      <rect x={minX} y={minY} width={maxX - minX} height={maxY - minY} fill="none" stroke="#141816" strokeDasharray="4 3" />
      <text x={minX} y={minY - 4} fill="#141816" fontSize="11" fontFamily="JetBrains Mono, monospace">{label}</text>
    </g>
  );
}
