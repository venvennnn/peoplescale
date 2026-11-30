export type Verdict = "Flag" | "Uncertain" | "Clear";
export type Point = { x: number; y: number };

export type Unit = {
  id: string;
  code: string;
  name: string;
  type: string;
  scheme: string;
  block_id: string;
  block_name: string;
  depot_id: string | null;
  x: number;
  y: number;
  n: number;
  k: number;
  alpha: number;
  beta: number;
  mean: number;
  ci_low: number;
  ci_high: number;
  p_above: number;
  verdict: Verdict;
  apt_index: number | null;
  root_cause: "upstream" | "counter" | null;
  top_excuse: string | null;
  top_excuse_label: string | null;
  reading: string;
  next_step: string;
  shop_count?: number;
  flagged_shop_count?: number;
  shop_ids?: string[];
};

export type Curve = {
  alpha: number;
  beta: number;
  mean: number;
  ci_low: number;
  ci_high: number;
  p_above: number;
  curve: Point[];
};

export type UnitDetail = Unit & {
  prior: Curve;
  posterior: Curve;
  snippets: {
    household_number: number | null;
    language: string;
    created_at: string;
    text: string | null;
    excuse: string | null;
    excuse_label: string | null;
    short_changed: boolean | null;
  }[];
};

export type UnitsResponse = {
  tau: number;
  cycle: string;
  epsilon: number;
  between_depot_variance_share: number;
  worked_example: {
    entitled_kg: number;
    logged_kg: number;
    received_kg: number[];
    shortfall_pct: number[];
    short_changed: boolean;
    note: string;
  };
  excuse_counts: { excuse: string; label: string; count: number }[];
  last_call: {
    unit_code: string;
    household_number: number | null;
    language: string;
    created_at: string;
    transcript: string | null;
    excuse_label: string | null;
    entitled: number | null;
    logged: number | null;
    received: number[] | null;
    shortfall_pct: number[] | null;
    short_changed: boolean | null;
  } | null;
  units: Unit[];
};

export type QueueItem = {
  rank: number;
  previous_rank?: number | null;
  household_id: string;
  household_number: number;
  unit_id: string;
  unit_code: string;
  language: string;
  block_name: string;
  apt_index: number;
  n: number;
  k: number;
  mean: number;
  p_above: number;
  verdict: Verdict;
  reason: string;
};

export type QueueResponse = {
  tau: number;
  epsilon: number;
  formula: string;
  calls: QueueItem[];
};

export type BlockStat = {
  id: string;
  name: string;
  polygon: number[][];
  pooled_rate: number;
  n: number;
  k: number;
  flagged_count: number;
  top_issue: string | null;
  top_issue_label: string | null;
};

export type RR = {
  scope: string;
  n: number;
  yes: number;
  lambda: number | null;
  pi: number | null;
  se: number | null;
  ci_low: number | null;
  ci_high: number | null;
  p_forced: number;
};

export type SimResults = {
  label: string;
  budgets: number[];
  uniform: number[];
  apt: number[];
  headline: {
    apt_budget: number;
    apt_accuracy: number;
    uniform_budget: number;
    uniform_accuracy: number;
    fewer_calls: number;
    text: string;
  };
};

export type ScanResult = {
  status: string;
  clusters: {
    center_id: string;
    member_ids: string[];
    radius: number;
    p_value: number;
    llr: number;
    k: number;
    n: number;
  }[];
  n_perm: number;
};

export type Extraction = {
  card_type: string;
  members: number | null;
  received_kg: number[] | null;
  received_full: boolean | null;
  excuse: string;
  evidence: Record<string, string>;
  confidence: number;
  sources?: Record<string, string>;
};

export type CallDone = {
  rules: {
    entitled: number;
    logged: number;
    received: number[];
    shortfall_pct: number[];
    short_changed: boolean;
    card_type: string;
    members: number;
    excuse: string;
  };
  posterior: {
    prior: Curve;
    before: { mean: number; p_above: number; alpha: number; beta: number; ci: number[]; curve: Point[]; n: number; k: number; verdict: Verdict };
    after: { mean: number; p_above: number; alpha: number; beta: number; ci: number[]; curve: Point[]; n: number; k: number; verdict: Verdict };
  };
  queue: QueueItem[];
  extraction: Extraction;
};

async function getJSON<T>(path: string): Promise<T> {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) throw new Error(`${response.status} ${path}`);
  return response.json();
}

export const api = {
  health: () => getJSON<{ stt: string; llm: string }>("/api/health"),
  units: (tau: number) => getJSON<UnitsResponse>(`/api/units?tau=${tau}`),
  unit: (id: string, tau = 0.3) => getJSON<UnitDetail>(`/api/units/${id}?tau=${tau}`),
  queue: (tau = 0.3, limit = 12) => getJSON<QueueResponse>(`/api/queue?tau=${tau}&limit=${limit}`),
  blocks: (tau = 0.3) => getJSON<BlockStat[]>(`/api/blocks?tau=${tau}`),
  rr: () => getJSON<RR>("/api/rr?scope=district"),
  sim: () => getJSON<SimResults>("/api/sim"),
  scan: () => getJSON<ScanResult>("/api/scan"),
  reset: () => fetch("/api/reset", { method: "POST" }).then((r) => r.json()),
  startCall: (household_id: string, language: string) =>
    fetch("/api/calls", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ household_id, language }),
    }).then(async (r) => {
      if (!r.ok) throw new Error(await r.text());
      return r.json() as Promise<{
        call_id: string;
        unit_code: string;
        household_number: number;
        language: string;
        lines: { step: string; text: string }[];
        listen_for: string;
      }>;
    }),
  answer: (id: string, step: string, transcript: string) =>
    fetch(`/api/calls/${id}/answer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ step, transcript }),
    }).then(async (r) => {
      if (!r.ok) throw new Error(await r.text());
      return r.json() as Promise<{
        extraction?: Extraction;
        highlights?: Record<string, string>;
        rr?: string | null;
        next: { step: string; text: string };
      }>;
    }),
  complete: (id: string, tau = 0.3) =>
    fetch(`/api/calls/${id}/complete?tau=${tau}`, { method: "POST" }).then(async (r) => {
      if (!r.ok) throw new Error(await r.text());
      return r.json() as Promise<CallDone>;
    }),
};

export function useLivePath() {
  return null;
}
