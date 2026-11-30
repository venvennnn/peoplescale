"use client";

import { FormEvent, useEffect, useRef, useState, type ReactNode } from "react";
import { DensityChart } from "@/components/Charts";
import { RootCause, SyntheticBadge, TopBar, VerdictTag } from "@/components/Chrome";
import { Waveform } from "@/components/Waveform";
import { api, type CallDone, type Extraction, type QueueItem } from "@/lib/api";
import { bcp47, LANGS, pct, range } from "@/lib/format";
import { createVoice, openAnalyser, watchSilence, type VoiceStack } from "@/lib/voice";

type Bubble = { role: "agent" | "citizen"; text: string };
type Phase = "idle" | "speaking" | "listening" | "thinking" | "done";

function highlight(text: string, quotes: string[]) {
  const spans = quotes
    .map((quote) => {
      const start = text.indexOf(quote);
      return start >= 0 ? { start, end: start + quote.length } : null;
    })
    .filter((span): span is { start: number; end: number } => Boolean(span))
    .sort((a, b) => a.start - b.start);
  const merged: { start: number; end: number }[] = [];
  for (const span of spans) {
    const last = merged[merged.length - 1];
    if (last && span.start <= last.end) last.end = Math.max(last.end, span.end);
    else merged.push({ ...span });
  }
  const nodes = [];
  let cursor = 0;
  merged.forEach((span, index) => {
    if (span.start > cursor) nodes.push(<span key={`t-${index}`}>{text.slice(cursor, span.start)}</span>);
    nodes.push(
      <mark key={`m-${index}`} className="bg-transparent text-saffron2">
        {text.slice(span.start, span.end)}
      </mark>,
    );
    cursor = span.end;
  });
  if (cursor < text.length) nodes.push(<span key="end">{text.slice(cursor)}</span>);
  return nodes;
}

export default function CallPage() {
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [selected, setSelected] = useState("");
  const [lang, setLang] = useState("hi");
  const [phase, setPhase] = useState<Phase>("idle");
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [partial, setPartial] = useState("");
  const [quotes, setQuotes] = useState<string[]>([]);
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const [done, setDone] = useState<CallDone | null>(null);
  const [typedOpen, setTypedOpen] = useState(false);
  const [typed, setTyped] = useState("");
  const [note, setNote] = useState("");
  const [seconds, setSeconds] = useState(0);
  const [provider, setProvider] = useState("browser");
  const [handset, setHandset] = useState<{ code: string; number: number } | null>(null);
  const [hearing, setHearing] = useState(false);
  const [analyser, setAnalyser] = useState<AnalyserNode | null>(null);
  const [error, setError] = useState("");
  const callId = useRef("");
  const typedWait = useRef<((text: string) => void) | null>(null);
  const stopRef = useRef<(() => void) | null>(null);
  const closeMic = useRef<(() => void) | null>(null);
  const abortRef = useRef(false);
  const cancelListen = useRef<((text: string, force: boolean) => void) | null>(null);
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.queue(0.3, 12).then((body) => {
      setQueue(body.calls);
      if (body.calls[0]) setSelected(body.calls[0].household_id);
    }).catch((err: unknown) => setError(err instanceof Error ? err.message : "Queue unavailable"));
  }, []);

  useEffect(() => {
    if (phase === "idle" || phase === "done") return;
    const timer = window.setInterval(() => setSeconds((value) => value + 1), 1000);
    return () => window.clearInterval(timer);
  }, [phase]);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight });
  }, [bubbles, partial]);

  const current = queue.find((item) => item.household_id === selected) || queue[0];
  const shown = phase !== "idle" && handset ? handset : current ? { code: current.unit_code, number: current.household_number } : null;

  function push(role: Bubble["role"], text: string) {
    setBubbles((items) => [...items, { role, text }]);
  }

  async function speak(voice: VoiceStack, text: string) {
    setPhase("speaking");
    try {
      await voice.tts.speak(text, bcp47(lang));
    } catch {
      setNote("Voice playback failed. The line is on screen.");
    }
  }

  function releaseMic() {
    stopRef.current?.();
    stopRef.current = null;
    closeMic.current?.();
    closeMic.current = null;
    setAnalyser(null);
  }

  async function capture(voice: VoiceStack): Promise<string> {
    setPhase("listening");
    setHearing(true);
    setPartial("");
    return new Promise((resolve) => {
      let settled = false;
      const finish = (text: string, force = false) => {
        const clean = text.trim();
        if (settled) return;
        if (!force && !clean) {
          setTypedOpen(true);
          setNote("Nothing came through. Type the answer instead.");
          return;
        }
        settled = true;
        setHearing(false);
        releaseMic();
        voice.stt.stop();
        setPartial("");
        typedWait.current = null;
        cancelListen.current = null;
        resolve(clean);
      };
      cancelListen.current = finish;
      typedWait.current = (text) => finish(text, true);
      voice.stt
        .start(bcp47(lang), setPartial)
        .then((text) => finish(text))
        .catch(() => {
          setHearing(false);
          setTypedOpen(true);
          setNote("This browser has no microphone path. Type the answer instead.");
        });
      openAnalyser()
        .then((mic) => {
          if (!mic || settled) {
            mic?.close();
            return;
          }
          setAnalyser(mic.analyser);
          closeMic.current = mic.close;
          const cancel = watchSilence(mic.analyser, () => voice.stt.stop());
          const previous = stopRef.current;
          stopRef.current = () => {
            cancel();
            previous?.();
          };
        })
        .catch(() => setNote("Microphone blocked. Type the answer instead."));
    });
  }

  async function run() {
    if (!current || phase !== "idle" && phase !== "done") return;
    abortRef.current = false;
    setHandset({ code: current.unit_code, number: current.household_number });
    setError("");
    setDone(null);
    setExtraction(null);
    setQuotes([]);
    setBubbles([]);
    setSeconds(0);
    setNote("");
    try {
      const voice = await createVoice();
      setProvider(voice.provider);
      const started = await api.startCall(current.household_id, lang);
      if (abortRef.current) return;
      callId.current = started.call_id;
      let step = started.listen_for;
      for (const line of started.lines) {
        push("agent", line.text);
        await speak(voice, line.text);
        if (abortRef.current) return;
      }
      while (!abortRef.current) {
        const transcript = await capture(voice);
        if (abortRef.current || !transcript) return;
        setNote("");
        push("citizen", transcript);
        setPhase("thinking");
        const response = await api.answer(callId.current, step, transcript);
        if (response.highlights) setQuotes(Object.values(response.highlights));
        if (response.extraction) setExtraction(response.extraction);
        if (response.next.step === "confirm") {
          push("agent", response.next.text);
          await speak(voice, response.next.text);
          const result = await api.complete(callId.current, 0.3);
          setDone(result);
          setPhase("done");
          api.queue(0.3, 12).then((body) => {
            setQueue(body.calls);
            setSelected((id) => (body.calls.some((item) => item.household_id === id) ? id : body.calls[0]?.household_id || id));
          }).catch(() => undefined);
          return;
        }
        push("agent", response.next.text);
        await speak(voice, response.next.text);
        step = response.next.step;
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "The call stopped");
      setPhase("idle");
    }
  }

  function hangUp() {
    abortRef.current = true;
    setHearing(false);
    cancelListen.current?.("", true);
    releaseMic();
    if (typeof window !== "undefined") window.speechSynthesis?.cancel();
    setPhase("idle");
  }

  function submitTyped(event: FormEvent) {
    event.preventDefault();
    const text = typed.trim();
    if (!text || !typedWait.current) return;
    typedWait.current(text);
    setTyped("");
    setTypedOpen(false);
  }

  const mm = String(Math.floor(seconds / 60)).padStart(2, "0");
  const ss = String(seconds % 60).padStart(2, "0");
  const stepState = (n: number): "Waiting" | "Live" | "Done" => {
    if (n === 1) return bubbles.some((b) => b.role === "citizen") ? "Done" : phase === "listening" ? "Live" : "Waiting";
    if (n === 2) return extraction ? "Done" : phase === "thinking" ? "Live" : "Waiting";
    if (n === 3) return done ? "Done" : "Waiting";
    if (n === 4) return done ? "Done" : "Waiting";
    return done ? "Done" : "Waiting";
  };

  return (
    <div className="min-h-screen">
      <TopBar cta="none" />
      <main className="mx-auto max-w-6xl px-4 py-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="eyebrow">Browser demo of the phone call</p>
            <h1 className="mt-2 text-3xl">Call the receiver</h1>
          </div>
          <SyntheticBadge />
        </div>
        <div className="mt-4 flex flex-wrap items-end gap-3">
          <label className="block min-w-[260px] flex-1">
            <span className="eyebrow">Queued household</span>
            <select
              className="mt-1 min-h-11 w-full border border-line bg-surface px-3 text-ink"
              value={selected}
              onChange={(event) => setSelected(event.target.value)}
              disabled={phase !== "idle" && phase !== "done"}
            >
              {queue.map((item) => (
                <option key={item.household_id} value={item.household_id}>
                  {item.rank}. {item.unit_code} · Household #{item.household_number} · {item.language.toUpperCase()} · APT {item.apt_index.toFixed(3)}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="eyebrow">Language</span>
            <select
              className="mt-1 min-h-11 border border-line bg-surface px-3 text-ink"
              value={lang}
              onChange={(event) => setLang(event.target.value)}
              disabled={phase !== "idle" && phase !== "done"}
            >
              {LANGS.map((item) => (
                <option key={item.id} value={item.id}>{item.label}</option>
              ))}
            </select>
          </label>
          <button className="btn btn-saffron" onClick={run} disabled={!current || (phase !== "idle" && phase !== "done")}>
            Start call
          </button>
        </div>
        <p className="mono mt-2 text-xs text-muted">Queue ranked at τ = 30%. Voice path: {provider}. Hindi is the complete script.</p>
        {lang !== "hi" && (
          <p className="mt-2 text-sm text-secondary">The keyless parser reads Hindi and Hinglish. Tamil and Kannada are spoken; extraction uses the LLM when a key is set.</p>
        )}
        {error && <p className="mt-3 text-sm text-saffron">{error}</p>}

        <div className="mt-6 grid items-start gap-6 lg:grid-cols-[340px_1fr]">
          <section className="handset p-4" aria-label="Phone">
            <p className="eyebrow text-center">Browser demo of the phone call</p>
            <p className="mono mt-3 text-center text-sm">
              {shown
                ? `Unit ${shown.code} · Household #${shown.number} · ${LANGS.find((item) => item.id === lang)?.label}`
                : "Loading queue…"}
            </p>
            <p className="mono mt-1 text-center text-2xl">{mm}:{ss}</p>
            <Waveform analyser={analyser} active={phase === "listening"} />
            <div ref={scroller} className="mt-2 h-72 space-y-2 overflow-y-auto pr-1">
              {bubbles.map((bubble, index) => (
                <p key={`${bubble.role}-${index}`} className={`max-w-[95%] px-3 py-2 text-sm ${bubble.role === "agent" ? "border border-line text-secondary" : "ml-auto border border-saffron/40 text-ink"}`}>
                  <span className="eyebrow block">{bubble.role === "agent" ? "Agent" : "Citizen"}</span>
                  {bubble.role === "citizen" ? highlight(bubble.text, quotes) : bubble.text}
                </p>
              ))}
              {partial && <p className="ml-auto max-w-[95%] px-3 py-2 text-sm text-muted">{partial}</p>}
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <button
                className="btn btn-saffron min-w-11 flex-1"
                onClick={() => {
                  if (phase === "listening") stopRef.current?.();
                }}
                disabled={phase !== "listening"}
                aria-label="Push to talk, stop on silence"
              >
                {hearing ? "Listening…" : "Mic"}
              </button>
              <button className="btn btn-ghost" onClick={() => setTypedOpen(true)} disabled={phase === "idle"}>
                Type the answer instead
              </button>
              <button className="btn btn-danger" onClick={hangUp} disabled={phase === "idle" || phase === "done"}>
                Hang up
              </button>
            </div>
            {typedOpen && (
              <form onSubmit={submitTyped} className="mt-3 flex gap-2">
                <label className="sr-only" htmlFor="typed-answer">Type the answer</label>
                <input
                  id="typed-answer"
                  value={typed}
                  onChange={(event) => setTyped(event.target.value)}
                  className="min-h-11 flex-1 border border-line bg-bg px-3 text-ink"
                  placeholder="Type what the citizen said"
                />
                <button className="btn btn-saffron" type="submit">Send</button>
              </form>
            )}
            {note && <p className="mt-2 text-xs text-secondary">{note}</p>}
          </section>

          <section className="space-y-3" aria-label="Live pipeline">
            <Pipeline n={1} title="Transcript" state={stepState(1)}>
              {bubbles.filter((b) => b.role === "citizen").map((bubble, index) => (
                <p key={index} className="text-sm">{highlight(bubble.text, quotes)}</p>
              ))}
            </Pipeline>
            <Pipeline n={2} title="Extraction" state={stepState(2)}>
              {extraction && (
                <>
                  <pre className="mono overflow-x-auto text-xs leading-relaxed text-cyan2">{JSON.stringify({
                    card_type: extraction.card_type,
                    members: extraction.members,
                    received_kg: extraction.received_kg,
                    received_full: extraction.received_full,
                    excuse: extraction.excuse,
                    evidence: extraction.evidence,
                    confidence: extraction.confidence,
                    sources: extraction.sources,
                  }, null, 2)}</pre>
                  {extraction.sources?.card_type === "ration_card_register" && (
                    <p className="mt-2 text-xs text-secondary">Card type is taken from the ration-card register when the call does not name it.</p>
                  )}
                </>
              )}
            </Pipeline>
            <Pipeline n={3} title="Rules" state={stepState(3)}>
              {done && (
                <div className="grid grid-cols-2 gap-px bg-line sm:grid-cols-4">
                  {[
                    ["Entitled", `${done.rules.entitled} kg`],
                    ["Logged", `${done.rules.logged} kg`],
                    ["Received", `${range(done.rules.received)} kg`],
                    ["Shortfall", range(done.rules.shortfall_pct, "%")],
                  ].map(([label, value]) => (
                    <div key={label} className="bg-bg px-3 py-3">
                      <p className="eyebrow">{label}</p>
                      <p className="mono mt-1 text-sm">{value}</p>
                    </div>
                  ))}
                </div>
              )}
              {done && (
                <p className="mt-3 text-sm text-secondary">
                  Short-changed: {done.rules.short_changed ? "true" : "false"}. Lower bound must clear 10% of entitlement.
                </p>
              )}
            </Pipeline>
            <Pipeline n={4} title="Posterior" state={stepState(4)}>
              {done && (
                <>
                  <DensityChart
                    prior={done.posterior.prior.curve}
                    posterior={done.posterior.after.curve}
                    from={done.posterior.before.curve}
                    tau={0.3}
                  />
                  <p className="mono mt-2 text-sm">
                    P(θ &gt; 30%) {pct(done.posterior.before.p_above)} → {pct(done.posterior.after.p_above)}
                  </p>
                  <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-secondary">
                    <VerdictTag verdict={done.posterior.after.verdict} />
                    <span className="mono">k/n {done.posterior.before.k}/{done.posterior.before.n} → {done.posterior.after.k}/{done.posterior.after.n}</span>
                  </p>
                </>
              )}
            </Pipeline>
            <Pipeline n={5} title="Queue re-ranked" state={stepState(5)}>
              {done && (
                <ol className="space-y-2">
                  {done.queue.map((item) => (
                    <li key={item.household_id} className="flex flex-wrap items-baseline justify-between gap-2 border border-line px-3 py-2">
                      <span className="mono text-sm">{item.rank}. {item.unit_code} · #{item.household_number}</span>
                      <span className="mono text-xs text-muted">
                        APT {item.apt_index.toFixed(3)}
                        {item.previous_rank ? ` · was ${item.previous_rank}` : ""}
                      </span>
                    </li>
                  ))}
                </ol>
              )}
            </Pipeline>
          </section>
        </div>
      </main>
    </div>
  );
}

function Pipeline({ n, title, state, children }: { n: number; title: string; state: string; children?: ReactNode }) {
  return (
    <section className="card">
      <header className="flex items-center gap-3 px-4 py-3">
        <span className="mono text-saffron">{n}</span>
        <h2 className="text-lg">{title}</h2>
        <span className="eyebrow ml-auto">{state}</span>
      </header>
      {children && <div className="px-4 pb-4">{children}</div>}
    </section>
  );
}
