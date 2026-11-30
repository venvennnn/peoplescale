export function pct(value: number, digits = 1): string {
  return `${(value * 100).toFixed(digits)}%`;
}

export function num(value: number, digits = 1): string {
  if (Number.isInteger(value)) return String(value);
  return value.toFixed(digits);
}

export function range(pair: number[] | null | undefined, suffix = ""): string {
  if (!pair || pair.length < 2) return "—";
  const a = num(pair[0]);
  const b = num(pair[1]);
  return a === b ? `${a}${suffix}` : `${a}–${b}${suffix}`;
}

export function leakColor(mean: number): string {
  if (mean < 0.15) return "#5CC8E8";
  if (mean < 0.3) return "#9FE0F2";
  if (mean < 0.45) return "#F5C76B";
  if (mean < 0.6) return "#FFC48A";
  return "#FF9F43";
}

export function verdictColor(verdict: string): string {
  if (verdict === "Flag") return "#FF9F43";
  if (verdict === "Clear") return "#5CC8E8";
  return "#F5C76B";
}

export function dateLabel(iso: string): string {
  const day = iso.slice(0, 10);
  return day || iso;
}

export function cycleLabel(cycle: string): string {
  const [year, month] = cycle.split("-");
  const names = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
  const index = Number(month) - 1;
  return `${names[index] || month} ${year}`;
}

export const LANGS = [
  { id: "hi", label: "Hindi", bcp47: "hi-IN" },
  { id: "ta", label: "Tamil", bcp47: "ta-IN" },
  { id: "kn", label: "Kannada", bcp47: "kn-IN" },
] as const;

export function bcp47(id: string): string {
  return LANGS.find((item) => item.id === id)?.bcp47 || "hi-IN";
}
