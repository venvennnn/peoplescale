"use client";

import { useEffect, useState } from "react";
import { RootCause, SyntheticBadge, TopBar, VerdictTag } from "@/components/Chrome";
import { api, type BlockStat, type ScanResult, type Unit, type UnitDetail } from "@/lib/api";
import { dateLabel, leakColor, pct, verdictColor } from "@/lib/format";
import { useLive } from "@/lib/live";

const FILTERS: { id: string; label: string }[] = [
  { id: "all", label: "All" },
  { id: "fair_price_shop", label: "Ration shop" },
  { id: "depot", label: "Godown" },
  { id: "gram_panchayat", label: "Panchayat" },
  { id: "bank_mitra", label: "Bank Mitra" },
  { id: "school", label: "School" },
];

export default function MapPage() {
  const tau = 0.3;
  const live = useLive(() => api.units(tau), [tau]);
  const blocks = useLive(() => api.blocks(tau), [tau]);
  const scan = useLive(() => api.scan(), []);
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState<string | null>("gd-2");
  const [blockId, setBlockId] = useState<string | null>(null);
  const [detail, setDetail] = useState<UnitDetail | null>(null);

  useEffect(() => {
    if (!selected) {
      setDetail(null);
      return;
    }
    api.unit(selected, tau).then(setDetail).catch(() => setDetail(null));
  }, [selected, live.data]);

  const units = live.data?.units || [];
  const visible = units.filter((unit) => filter === "all" || unit.type === filter);
  const selectedUnit = units.find((unit) => unit.id === selected) || null;

  return (
    <div className="min-h-screen">
      <TopBar cta="none" />
      <main className="mx-auto max-w-6xl px-4 py-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="eyebrow">Demo district · τ = 30%</p>
            <h1 className="mt-2 text-4xl">District map</h1>
          </div>
          <SyntheticBadge />
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          {FILTERS.map((item) => {
            const count = item.id === "all" ? units.length : units.filter((unit) => unit.type === item.id).length;
            return (
              <button
                key={item.id}
                className={filter === item.id ? "btn btn-saffron" : "btn btn-ghost"}
                onClick={() => setFilter(item.id)}
                aria-pressed={filter === item.id}
              >
                {item.label} <span className="mono text-xs">{count}</span>
              </button>
            );
          })}
        </div>
        {live.error && <p className="mt-3 text-sm text-saffron">{live.error}</p>}

        <div className="mt-4 grid items-start gap-4 lg:grid-cols-[1.4fr_0.6fr]">
          <div className="card relative">
            <DistrictSvg
              blocks={blocks.data || []}
              units={units}
              outlined={blockId}
              selected={selected}
              scan={scan.data}
            />
            <div className="pointer-events-none absolute inset-0">
              {visible.map((unit) => (
                <button
                  key={unit.id}
                  className="pointer-events-auto absolute flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center bg-transparent"
                  style={{ left: `${(unit.x / 900) * 100}%`, top: `${(unit.y / 640) * 100}%` }}
                  onClick={() => {
                    setSelected(unit.id);
                    setBlockId(unit.block_id);
                  }}
                  aria-label={`${unit.code}, ${unit.verdict}`}
                  aria-pressed={selected === unit.id}
                >
                  <Marker unit={unit} active={selected === unit.id} />
                </button>
              ))}
            </div>
          </div>
          <Side unit={selectedUnit} detail={detail} />
        </div>

        <section className="mt-6">
          <h2 className="text-3xl">Which part of the district hurts most?</h2>
          <ol className="mt-4 space-y-2">
            {(blocks.data || []).map((block, index) => (
              <li key={block.id}>
                <button
                  className={`flex min-h-11 w-full flex-wrap items-center gap-x-4 gap-y-1 border px-3 py-2 text-left ${blockId === block.id ? "border-ink" : "border-line"}`}
                  onClick={() => setBlockId(block.id)}
                >
                  <span className="mono w-6 text-muted">{index + 1}</span>
                  <span className="w-36">{block.name}</span>
                  <span className="block h-2 min-w-[120px] flex-1 bg-bg">
                    <span className="block h-2" style={{ width: `${Math.min(100, block.pooled_rate * 100)}%`, background: leakColor(block.pooled_rate) }} />
                  </span>
                  <span className="mono w-40 whitespace-nowrap text-sm">{pct(block.pooled_rate, 0)} · {block.flagged_count} flagged</span>
                  <span className="min-w-[140px] flex-1 text-sm text-secondary">{block.top_issue_label || "No shared excuse"}</span>
                </button>
              </li>
            ))}
          </ol>
        </section>
        {scan.data && (
          <p className="mono mt-4 text-xs text-muted">
            Spatial scan: {scan.data.status}
            {scan.data.clusters[0] ? ` · p = ${scan.data.clusters[0].p_value.toFixed(3)} · ${scan.data.clusters[0].member_ids.length} shops` : ""}
            {scan.data.status === "roadmap" ? " · Roadmap" : ""}
          </p>
        )}
      </main>
    </div>
  );
}

function DistrictSvg({
  blocks,
  units,
  outlined,
  selected,
  scan,
}: {
  blocks: BlockStat[];
  units: Unit[];
  outlined: string | null;
  selected: string | null;
  scan: ScanResult | null;
}) {
  const shops = units.filter((unit) => unit.type === "fair_price_shop" && unit.depot_id);
  const cluster = scan?.clusters[0];
  const center = cluster ? units.find((unit) => unit.id === cluster.center_id) : null;
  return (
    <svg viewBox="0 0 900 640" className="block h-auto w-full" role="img" aria-label="Stylised district">
      {blocks.map((block) => (
        <polygon
          key={block.id}
          points={block.polygon.map((point) => point.join(",")).join(" ")}
          fill={leakColor(block.pooled_rate)}
          fillOpacity="0.22"
          stroke={outlined === block.id ? "#141816" : "#C5D1CB"}
          strokeWidth={outlined === block.id ? 3 : 1.2}
        />
      ))}
      <path d="M20 250 C 140 230, 220 310, 340 300 S 420 430, 520 470 S 700 560, 880 590" fill="none" stroke="#5CC8E8" strokeOpacity="0.35" strokeWidth="10" />
      <path d="M90 90 H820 M180 190 V560 M500 40 V600 M700 150 V500" fill="none" stroke="#C5D1CB" strokeWidth="3" />
      {shops.map((shop) => {
        const depot = units.find((unit) => unit.id === shop.depot_id);
        if (!depot) return null;
        const hot = selected === shop.id || selected === depot.id;
        return (
          <line
            key={`${depot.id}-${shop.id}`}
            x1={depot.x}
            y1={depot.y}
            x2={shop.x}
            y2={shop.y}
            stroke={hot ? "#C45E00" : "#3AA8C4"}
            strokeDasharray="6 5"
            strokeOpacity={hot ? 0.95 : 0.35}
            strokeWidth={hot ? 2 : 1.2}
          />
        );
      })}
      {center && cluster && (
        <g>
          <circle cx={center.x} cy={center.y} r={cluster.radius} fill="none" stroke="#FF9F43" strokeDasharray="7 5" />
          <rect x={center.x + 6} y={center.y - cluster.radius - 22} width="118" height="18" fill="#FFFFFF" />
          <text x={center.x + 8} y={center.y - cluster.radius - 8} fill="#9A4308" fontSize="14" fontFamily="JetBrains Mono, monospace">
            Scan p {cluster.p_value.toFixed(3)}
          </text>
        </g>
      )}
    </svg>
  );
}

function Marker({ unit, active }: { unit: Unit; active: boolean }) {
  const color = verdictColor(unit.verdict);
  return (
    <span className="relative flex h-7 w-7 items-center justify-center">
      {unit.verdict === "Flag" && <span className="pulse-ring absolute inset-[-6px] rounded-full border border-saffron" />}
      <Icon type={unit.type} color={color} active={active} />
    </span>
  );
}

function Icon({ type, color, active }: { type: string; color: string; active: boolean }) {
  const stroke = active ? "#141816" : color;
  if (type === "depot") {
    return <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><rect x="2" y="2" width="18" height="18" rx="4" fill="#FFFFFF" stroke={stroke} strokeWidth="1.6" /></svg>;
  }
  if (type === "gram_panchayat") {
    return <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><path d="M11 2 L20 19 H2 Z" fill="#FFFFFF" stroke={stroke} strokeWidth="1.6" /></svg>;
  }
  if (type === "bank_mitra") {
    return <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><path d="M11 2 L20 11 L11 20 L2 11 Z" fill="#FFFFFF" stroke={stroke} strokeWidth="1.6" /></svg>;
  }
  if (type === "school") {
    return <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><rect x="3" y="3" width="16" height="16" fill="#FFFFFF" stroke={stroke} strokeWidth="1.6" /></svg>;
  }
  return <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true"><circle cx="11" cy="11" r="8" fill="#FFFFFF" stroke={stroke} strokeWidth="1.6" /></svg>;
}

function Side({ unit, detail }: { unit: Unit | null; detail: UnitDetail | null }) {
  if (!unit || !detail) {
    return (
      <aside className="card p-4">
        <p className="eyebrow">Select a marker</p>
      </aside>
    );
  }
  return (
    <aside className="card p-4">
      <p className="eyebrow">{labelType(unit.type)} · {unit.block_name} · {schemeLabel(unit.scheme)}</p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <h2 className="text-2xl">{unit.code}</h2>
        <VerdictTag verdict={unit.verdict} />
        <RootCause cause={unit.root_cause} />
      </div>
      <dl className="mt-4 grid grid-cols-3 gap-2">
        <Cell k="Calls" v={String(unit.n)} />
        <Cell k="Reported short" v={String(unit.k)} />
        <Cell k="P(leaks > 30%)" v={pct(unit.p_above, 0)} />
      </dl>
      <div className="relative mt-4 h-3 bg-line">
        <span className="absolute bottom-0 top-0 w-px bg-ink" style={{ left: "30%" }} />
        <span className="absolute top-1/2 h-2 -translate-y-1/2" style={{ left: `${unit.ci_low * 100}%`, width: `${Math.max(1, (unit.ci_high - unit.ci_low) * 100)}%`, background: verdictColor(unit.verdict) }} />
      </div>
      <p className="mono mt-1 text-[11px] text-muted">90% interval against the 30% line</p>
      <h3 className="mt-4 text-lg">What the model concludes</h3>
      <p className="text-sm text-secondary">{unit.reading}</p>
      <h3 className="mt-4 text-lg">Next step</h3>
      <p className="text-sm text-saffron2">{unit.next_step}</p>
      <h3 className="mt-4 text-lg">What people said</h3>
      <ul className="mt-2 space-y-2">
        {detail.snippets.length === 0 && <li className="text-sm text-muted">No call transcript on this unit.</li>}
        {detail.snippets.map((snippet, index) => (
          <li key={index} className="border border-line px-3 py-2">
            <p className="mono text-[11px] text-muted">
              Household #{snippet.household_number} · {dateLabel(snippet.created_at)} · {snippet.language.toUpperCase()}
            </p>
            <p className="mt-1 text-sm text-secondary">{snippet.text}</p>
          </li>
        ))}
      </ul>
    </aside>
  );
}

function Cell({ k, v }: { k: string; v: string }) {
  return (
    <div>
      <p className="eyebrow">{k}</p>
      <p className="mono text-lg">{v}</p>
    </div>
  );
}

function labelType(type: string): string {
  if (type === "fair_price_shop") return "Ration shop";
  if (type === "depot") return "Godown";
  if (type === "gram_panchayat") return "Panchayat";
  if (type === "bank_mitra") return "Bank Mitra";
  return "School";
}

function schemeLabel(scheme: string): string {
  if (scheme === "nfsa") return "NFSA";
  if (scheme === "mgnrega") return "MGNREGA";
  if (scheme === "nsap_pension") return "NSAP";
  if (scheme === "pmay") return "PMAY";
  return "PM POSHAN";
}
