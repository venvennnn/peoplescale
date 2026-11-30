import Link from "next/link";
import { Logo } from "./Logo";

export function SyntheticBadge({ className = "" }: { className?: string }) {
  return (
    <p className={`badge-synthetic ${className}`}>
      Synthetic demo data · verdicts computed live by the real models.
    </p>
  );
}

export function TopBar({ cta = "console" }: { cta?: "console" | "call" | "none" }) {
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-bg/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2">
        <Link href="/" className="flex min-h-11 items-center gap-2 text-ink no-underline">
          <Logo />
          <span className="display text-lg tracking-[-0.04em]">PeopleScale</span>
        </Link>
        <nav className="flex w-full flex-wrap items-center gap-1 text-sm text-secondary lg:w-auto lg:flex-1 lg:justify-end">
          <Link className="flex min-h-11 items-center px-2 no-underline hover:text-ink" href="/#math">The math</Link>
          <Link className="flex min-h-11 items-center px-2 no-underline hover:text-ink" href="/#packs">Scheme packs</Link>
          <Link className="flex min-h-11 items-center px-2 no-underline hover:text-ink" href="/#safety">Caller safety</Link>
          <Link className="flex min-h-11 items-center px-2 no-underline hover:text-ink" href="/map">District map</Link>
          <Link className="flex min-h-11 items-center px-2 no-underline hover:text-ink" href="/call">Call</Link>
          <Link className="flex min-h-11 items-center px-2 no-underline hover:text-ink" href="/console">Console</Link>
        </nav>
        {cta === "console" && (
          <Link href="/console" className="btn btn-saffron">Open the console</Link>
        )}
        {cta === "call" && (
          <Link href="/call" className="btn btn-saffron">Try a live call</Link>
        )}
      </div>
    </header>
  );
}

export function VerdictTag({ verdict }: { verdict: string }) {
  const tone =
    verdict === "Flag"
      ? "border-saffron text-saffron"
      : verdict === "Clear"
        ? "border-cyan text-cyan"
        : "border-amber text-amber";
  return (
    <span className={`inline-flex min-h-7 items-center border px-2 font-mono text-[11px] uppercase tracking-[0.12em] ${tone}`}>
      {verdict}
    </span>
  );
}

export function RootCause({ cause }: { cause: string | null }) {
  if (!cause) return null;
  const label = cause === "upstream" ? "Upstream" : "Counter";
  return (
    <span className="inline-flex min-h-7 items-center border border-line px-2 font-mono text-[11px] uppercase tracking-[0.12em] text-secondary">
      {label}
    </span>
  );
}
