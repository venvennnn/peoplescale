"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { DensityChart, SimChart } from "@/components/Charts";
import { SyntheticBadge, TopBar, VerdictTag } from "@/components/Chrome";
import { DecorativeWave } from "@/components/Waveform";
import { Logo } from "@/components/Logo";
import { api, type SimResults, type UnitDetail, type UnitsResponse } from "@/lib/api";
import { pct } from "@/lib/format";

const FACTS = [
  ["813.5 million", "people get free grain through the PDS", "ICRIER Policy Paper 28 (Das, Roy & Gulati)"],
  ["24.1% → 8.8%", "PDS leakage, 2022-23 to 2023-24", "Ideas for India, HCES-based"],
  ["₹69,108 crore", "estimated yearly loss at the 2022-23 leakage rate", "ICRIER Policy Paper 28"],
  ["99.6%", "of 5.43 lakh fair price shops have ePoS", "Lok Sabha USQ 1676, 30 Jul 2025"],
  ["₹2,27,429 crore", "for PMGKAY in Budget 2026-27", "PRS"],
  ["250–350 million", "keypad-phone users", "Analyst estimates; no official count"],
];

const PACKS = [
  {
    id: "nfsa",
    name: "Ration (NFSA)",
    status: "LIVE",
    claim: "ePoS log, kilograms issued",
    citizen: "What was actually in the bag",
    chain: "Household → fair price shop → depot → block → district",
  },
  {
    id: "mgnrega",
    name: "MGNREGA wages",
    status: "CONFIG",
    claim: "Muster roll, days worked",
    citizen: "Days worked against days paid",
    chain: "Household → gram panchayat → block → district",
    note: "Payment is due within 15 days.",
  },
  {
    id: "nsap",
    name: "NSAP pension",
    status: "CONFIG",
    claim: "Amount credited by the bank",
    citizen: "Amount received in hand",
    chain: "Household → Bank Mitra → block → district",
    note: "The amount is state-specific and stays [STATE_AMOUNT].",
  },
  {
    id: "pmay",
    name: "PMAY-G instalment",
    status: "CONFIG",
    claim: "Instalment released",
    citizen: "Instalment received",
    chain: "Household → gram panchayat → block → district",
  },
  {
    id: "poshan",
    name: "PM POSHAN",
    status: "CONFIG",
    claim: "Meals or eggs on the school register",
    citizen: "What was served that week",
    chain: "Household → school → block → district",
  },
];

export default function LandingPage() {
  const [district, setDistrict] = useState<UnitsResponse | null>(null);
  const [unit, setUnit] = useState<UnitDetail | null>(null);
  const [sim, setSim] = useState<SimResults | null>(null);

  useEffect(() => {
    api.units(0.3).then(setDistrict).catch(() => setDistrict(null));
    api.unit("a-12", 0.3).then(setUnit).catch(() => setUnit(null));
    api.sim().then(setSim).catch(() => setSim(null));
  }, []);

  const fewer = sim ? Math.round(sim.headline.fewer_calls * 100) : null;
  const example = district?.worked_example;

  return (
    <div>
      <TopBar />
      <section className="grid-bg border-b border-line">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 lg:grid-cols-[1.15fr_0.85fr] lg:py-24">
          <div>
            <p className="eyebrow flex items-center gap-2">
              <span className="inline-block h-2 w-2 rounded-full bg-saffron" />
              Voice-first social audit · Built for Bharat
            </p>
            <h1 className="mt-4 text-[clamp(40px,7vw,76px)] tracking-[-0.045em]">
              Every scheme has a receipt.
              <span className="mt-2 block text-saffron">We call the receiver.</span>
            </h1>
            <p className="mt-6 max-w-xl text-lg text-secondary">
              PeopleScale makes a 30-second phone call to a welfare beneficiary, in their own language, and weighs what they say against the government&apos;s record. A Bayesian model learns where the leakage is, and decides who to call next.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/call" className="btn btn-saffron">Try a live call</Link>
              <a href="#math" className="btn btn-ghost">How the math works</a>
            </div>
          </div>
          <article className="card p-5">
            <p className="eyebrow">Anatomy of one call</p>
            <SyntheticBadge className="mt-3" />
            <DecorativeWave />
            <p className="mt-3 text-sm leading-relaxed text-secondary">
              <mark className="bg-transparent text-saffron2">Chaar logon</mark> ka card hai, par dealer ne sirf{" "}
              <mark className="bg-transparent text-saffron2">barah-terah kilo</mark> diya aur bola baaki{" "}
              <mark className="bg-transparent text-saffron2">agle mahine</mark>.
            </p>
            <pre className="mono mt-4 overflow-x-auto border border-line p-3 text-xs leading-relaxed text-cyan2">
{`{
  "members": 4,
  "received_kg": [12, 13],
  "excuse": "deferred_stock"
}`}
            </pre>
            <div className="mt-4 grid grid-cols-2 gap-px bg-line sm:grid-cols-4">
              {[
                ["Entitled", example ? `${example.entitled_kg} kg` : "…"],
                ["ePoS logged", example ? `${example.logged_kg} kg` : "…"],
                ["Received", example ? `${example.received_kg[0]}–${example.received_kg[1]} kg` : "…"],
                ["Shortfall", example ? `${example.shortfall_pct[0]}–${example.shortfall_pct[1]}%` : "…"],
              ].map(([label, value]) => (
                <div key={label} className="bg-bg px-3 py-3">
                  <p className="eyebrow">{label}</p>
                  <p className="mono mt-1 text-sm text-ink">{value}</p>
                </div>
              ))}
            </div>
            <div className="mt-4">
              <p className="mono text-xs text-secondary">
                P(unit leaks above 30%){" "}
                {unit ? `prior ${pct(unit.prior.p_above)} → posterior ${pct(unit.posterior.p_above)}` : "…"}
                <span className="ml-2 text-muted">Unit A-12, live model</span>
              </p>
              {unit ? (
                <DensityChart prior={unit.prior.curve} posterior={unit.posterior.curve} tau={0.3} height={108} />
              ) : (
                <p className="eyebrow">Loading unit A-12…</p>
              )}
              {unit && (
                <p className="mt-2 flex items-center gap-2 text-sm text-secondary">
                  <VerdictTag verdict={unit.verdict} />
                  <span>n = {unit.n}, k = {unit.k}</span>
                </p>
              )}
            </div>
          </article>
        </div>
      </section>

      <section className="bg-saffron text-onsaffron">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 md:grid-cols-[1.4fr_1fr_1fr] md:items-center">
          <p className="display text-2xl tracking-[-0.03em] md:text-3xl">
            An ePoS machine proves a thumb was pressed. PeopleScale proves the bag was full.
          </p>
          <p>
            <span className="mono block text-2xl">813.5M</span>
            <span className="mt-1 block text-sm">people get free grain through the PDS. ICRIER Policy Paper 28 (Das, Roy & Gulati).</span>
          </p>
          <p>
            <span className="mono block text-2xl">24.1% → 8.8%</span>
            <span className="mt-1 block text-sm">PDS leakage, 2022-23 to 2023-24. Ideas for India, HCES-based.</span>
          </p>
        </div>
      </section>

      <section className="border-b border-line">
        <div className="mx-auto max-w-6xl px-4 py-8">
          <p className="eyebrow">Public record, each figure with its source</p>
          <dl className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FACTS.map(([figure, what, source]) => (
              <div key={figure} className="border border-line p-4">
                <dt className="mono text-lg text-ink">{figure}</dt>
                <dd className="mt-1 text-sm text-secondary">{what}</dd>
                <dd className="mono mt-2 text-[11px] uppercase tracking-[0.08em] text-muted">{source}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section id="math" className="border-b border-line">
        <div className="mx-auto max-w-6xl px-4 py-16">
          <p className="eyebrow">The math</p>
          <h2 className="mt-3 max-w-3xl text-4xl md:text-5xl">
            {fewer === null ? "Loading the simulation…" : `Same accuracy with ${fewer}% fewer calls.`}
          </h2>
          {sim && (
            <>
              <p className="mt-3 max-w-2xl text-secondary">{sim.headline.text}</p>
              <p className="eyebrow mt-2">{sim.label}</p>
              <div className="card mt-6 p-4">
                <div className="mb-3 flex gap-4 text-sm">
                  <span className="mono text-cyan">Uniform</span>
                  <span className="mono text-saffron">APT</span>
                </div>
                <SimChart sim={sim} />
              </div>
            </>
          )}
          <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <article className="card p-4">
              <p className="eyebrow">E1 · Speech to an interval</p>
              <svg viewBox="0 0 220 64" className="mt-4 h-16 w-full" aria-hidden="true">
                <line x1="10" x2="210" y1="40" y2="40" stroke="#23302B" />
                <path d="M92 28 h36 v24 h-36 z" fill="none" stroke="#FF9F43" />
                <text x="96" y="22" fill="#FFC48A" fontSize="11" fontFamily="JetBrains Mono, monospace">12–13 kg</text>
              </svg>
              <p className="mt-2 text-sm text-secondary">Vague speech stays an interval. The model does not invent a point.</p>
            </article>
            <article className="card p-4">
              <p className="eyebrow">E2 · Depot partial pooling</p>
              <svg viewBox="0 0 220 80" className="mt-3 h-20 w-full" aria-hidden="true">
                <rect x="86" y="6" width="48" height="20" fill="none" stroke="#5CC8E8" />
                <text x="94" y="20" fill="#9FE0F2" fontSize="11" fontFamily="JetBrains Mono, monospace">GD-2</text>
                <path d="M110 26 V40 M50 40 H170" stroke="#23302B" />
                <rect x="28" y="48" width="44" height="18" fill="none" stroke="#FF9F43" />
                <rect x="88" y="48" width="44" height="18" fill="none" stroke="#FF9F43" />
                <rect x="148" y="48" width="44" height="18" fill="none" stroke="#FF9F43" />
              </svg>
              <p className="mt-2 text-sm text-secondary">Shops under one depot share a Beta prior, fit from the shops themselves.</p>
            </article>
            <article className="card p-4">
              <p className="eyebrow">E4 · Randomised response</p>
              <div className="mono mt-4 grid grid-cols-6 gap-1 text-[10px] text-muted">
                {["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].map((month) => (
                  <span key={month} className={["Jan", "Feb", "Mar"].includes(month) ? "border border-saffron px-1 py-1 text-saffron" : "border border-line px-1 py-1"}>
                    {month}
                  </span>
                ))}
              </div>
              <p className="mono mt-3 text-xs text-cyan2">π̂ = (λ̂ − 0.25) / 0.75</p>
            </article>
            <article className="card p-4">
              <p className="eyebrow">E5 · Spatial scan</p>
              <svg viewBox="0 0 220 80" className="mt-3 h-20 w-full" aria-hidden="true">
                {[[30, 30], [58, 24], [46, 50], [120, 36], [150, 58], [180, 28]].map(([x, y]) => (
                  <polygon key={`${x}-${y}`} points={`${x},${y - 10} ${x + 10},${y - 4} ${x + 10},${y + 8} ${x},${y + 14} ${x - 10},${y + 8} ${x - 10},${y - 4}`} fill="none" stroke="#9FE0F2" />
                ))}
                <circle cx="46" cy="36" r="28" fill="none" stroke="#FF9F43" strokeDasharray="3 3" />
              </svg>
              <p className="mt-2 text-sm text-secondary">Bernoulli Kulldorff scan. A cluster is drawn only when p &lt; 0.05.</p>
            </article>
          </div>
        </div>
      </section>

      <section id="packs" className="border-b border-line">
        <div className="mx-auto max-w-6xl px-4 py-16">
          <p className="eyebrow">Scheme packs</p>
          <h2 className="mt-3 text-4xl">One call shape. Five schemes.</h2>
          <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-5">
            {PACKS.map((pack) => (
              <article key={pack.id} className="card flex flex-col p-4">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-lg">{pack.name}</h3>
                  <span className={`mono text-[11px] tracking-[0.12em] ${pack.status === "LIVE" ? "text-cyan" : "text-muted"}`}>{pack.status}</span>
                </div>
                <p className="mono mt-4 text-[11px] uppercase tracking-[0.1em] text-muted">Claim</p>
                <p className="text-sm text-secondary">{pack.claim}</p>
                <p className="mono mt-3 text-[11px] uppercase tracking-[0.1em] text-muted">Citizen says</p>
                <p className="text-sm text-saffron2">{pack.citizen}</p>
                <p className="mono mt-3 text-[11px] uppercase tracking-[0.1em] text-muted">Chain</p>
                <p className="text-sm text-secondary">{pack.chain}</p>
                {pack.note && <p className="mt-3 text-xs text-muted">{pack.note}</p>}
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="safety" className="border-b border-line">
        <div className="mx-auto max-w-6xl px-4 py-16">
          <p className="eyebrow">Caller safety</p>
          <h2 className="mt-3 max-w-3xl text-4xl md:text-5xl">
            If the dealer learns who complained, that family loses its ration. So no answer ever points to anyone.
          </h2>
          <ol className="mt-8 grid gap-4 md:grid-cols-3">
            {[
              ["01", "Unit aggregates only", "An auditor sees a shop, a depot, a panchayat. A transcript on screen shows a household number, never a name or a phone number."],
              ["02", "The sensitive question is masked", "A January–March birthday forces a “haan”. One yes is not evidence about that person, and the API stores the bit without the household."],
              ["03", "The dealer is not the audience", "The next step is a check of the shop, the truck, or the register. There is no list of who was called."],
            ].map(([n, title, body]) => (
              <li key={n} className="card p-4">
                <p className="mono text-saffron">{n}</p>
                <h3 className="mt-2 text-xl">{title}</h3>
                <p className="mt-2 text-sm text-secondary">{body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="grid-bg">
        <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-4 py-20">
          <h2 className="text-5xl">Weigh a district.</h2>
          <Link href="/console" className="btn btn-saffron">Open the console</Link>
        </div>
      </section>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-3 px-4 py-6 text-sm text-muted">
          <Logo size={20} />
          <p>Build for Bharat 2026 · Public infrastructure & civic services · Prototype. Synthetic data is labelled; public statistics are sourced.</p>
        </div>
      </footer>
    </div>
  );
}
