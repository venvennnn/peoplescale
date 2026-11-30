# PeopleScale

Every scheme has a receipt. We call the receiver.

PeopleScale is a voice-first social audit for Indian welfare schemes. An auditor places a short call, the spoken answer becomes a numeric interval, a deterministic rules gate compares that interval with the official claim, and a Bayesian model of the delivery unit updates. A thresholding bandit chooses the next household. Auditors see the result on a console and a district map. Results are shown per unit, never per person.

This repository is a prototype for Build for Bharat 2026 (public infrastructure and civic services). The district, the households, and the call history are synthetic. Public statistics on the landing page are sourced in the copy.

An ePoS machine proves a thumb was pressed. PeopleScale proves the bag was full.

## Run it

Zero API keys is a supported mode. Speech uses the browser Web Speech API. Extraction uses the Hindi / Hinglish rule parser. Add keys to `.env` and the same screens use Sarvam and an LLM.

### Docker

No `.env` file and no API keys are required.

```bash
docker compose up --build
```

- Web: http://localhost:3000 (this is the app)
- API: http://localhost:8000/api/health

Health with no keys is `{"stt":"browser","llm":"rules"}`. To use Sarvam, Gemini, or OpenAI, copy `.env.example` to `.env`, fill the keys you have, and run the same command again.

### Without Docker

```bash
cd api
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --port 8000

cd web
pnpm install
pnpm dev
```

`pnpm dev` serves the UI on port 3000 and rewrites `/api/*` to `http://127.0.0.1:8000`. Override the rewrite target with `API_INTERNAL_URL` before `pnpm build` (the Docker image sets `http://api:8000`).

```bash
cd api && python3 -m pytest -q
```

## The live flow

1. Open `/call`. The household at the top of the APT queue is preselected. The queue on this page is ranked at τ = 30%.
2. Press **Start call**. The handset is labelled “Browser demo of the phone call”. It is not a PSTN call. Production would use the Exotel adapter in `api/telephony/adapter.py`, which is a stub with TODOs.
3. The agent speaks the Hindi greeting and the ration question (browser `speechSynthesis`, or Sarvam Bulbul when `SARVAM_API_KEY` is set).
4. Answer by microphone, or press **Type the answer instead**. The demo sentence is:

   `Chaar logon ka card hai, par dealer ne sirf barah-terah kilo diya aur bola baaki agle mahine.`

5. The pipeline shows the transcript, the extraction, the rules strip (entitled 20 kg, logged 20 kg, received 12–13 kg, shortfall 35–40%), the posterior moving, and the re-ranked queue.
6. The randomised-response question is asked once. Only `haan` or `nahi` is stored, with no household id.
7. `/console` and `/map` poll every 2 seconds and also listen on `GET /api/stream`.

Tamil and Kannada are in the language selector and have spoken scripts. The keyless parser reads Hindi and Hinglish. With `GEMINI_API_KEY` or `OPENAI_API_KEY`, extraction uses that model for every language.

## Architecture

```mermaid
flowchart LR
  subgraph browser [Browser]
    Call["/call handset"]
    Console["/console"]
    Map["/map"]
  end
  subgraph web [Next.js :3000]
    Rewrite["/api rewrite"]
  end
  subgraph api [FastAPI :8000]
    Calls["call pipeline"]
    Engines["rules, bayes, bandit, rr, scan"]
    Voice["Sarvam proxy"]
    DB[(SQLite)]
  end
  Call --> Rewrite --> Calls
  Console --> Rewrite
  Map --> Rewrite
  Calls --> Engines
  Calls --> DB
  Voice --> Calls
```

Keys stay in the API process. The browser posts audio to `/api/voice/stt` and text to `/api/voice/tts`.

| Path | What it is |
| --- | --- |
| `GET /api/health` | `stt`: `sarvam` or `browser`. `llm`: `gemini`, `openai`, or `rules`. |
| `GET /api/units?tau=` | Unit posteriors, verdicts, APT index, root cause. |
| `GET /api/queue?tau=` | Next households, smallest APT index first. |
| `GET /api/blocks` | Block pooled rate, flagged count, top issue. |
| `GET /api/rr?scope=district` | Randomised-response estimate. No household id. |
| `GET /api/sim` | `api/sim/results.json`. |
| `GET /api/scan` | Kulldorff cluster, or `status: roadmap` when the scan cannot run. |
| `POST /api/calls` then `/answer` then `/complete` | The call. |
| `GET /api/stream` | SSE: `unit_updated`, `queue_updated`, `rr_updated`. |
| `POST /api/reset` | Drop and reseed the synthetic district. |

## Models

**E1, speech to an interval** (`api/engines/extract.py`). The model extracts a card type, a member count, a received-kilogram interval, an excuse, and a quote for each field. It does not compute a shortfall. Quotes that are not substrings of the transcript are dropped. Vague quantities stay intervals: “barah-terah” is [12, 13], “lagbhag 15” is [14, 16]. If the utterance does not name the card, the call pipeline fills `card_type` from the ration-card register and records `sources.card_type = ration_card_register`.

**Rules** (`api/engines/rules.py`). NFSA: PHH is 5 kg per person, AAY is 35 kg per household. Shortfall lower bound uses the upper end of the received interval. A call is short-changed when that lower bound is above 10% of entitlement. The 4-person PHH case, logged 20 kg, received [12, 13], is 35%–40%. MGNREGA, NSAP, PMAY-G, and PM POSHAN packs load and validate. The NSAP amount is the placeholder `[STATE_AMOUNT]` and is not invented. Only NFSA is wired into the live call.

**E2, beta-binomial with empirical-Bayes depot priors** (`api/engines/bayes.py`). θ is the share of households short-changed. For each depot, Beta(α, β) is fit by the method of moments after subtracting binomial sampling variance (Kleinman, JASA 1973), with a weak Beta(1, 1) mix and a floor α, β ≥ 1. The shop posterior is Beta(α + k, β + n − k). The 90% central interval uses `scipy.stats.beta.ppf`. Verdicts: Flag if P(θ > τ) > 0.90, Clear if P(θ > τ) < 0.10, otherwise Uncertain (Gelman et al., Bayesian Data Analysis, ch. 5). Three or more flagged shops on one depot that share a top excuse are tagged upstream. A flagged shop whose same-block neighbours are all Clear is tagged counter. Today the interval is binarised at the 10% shortfall rule. The full interval-censored likelihood is described as next work in `binarise_shortfall`.

**E3, APT** (`api/engines/bandit.py`). Locatelli, Gutzeit and Carpentier, ICML 2016. Next ration shop minimises `sqrt(n) * (|μ − τ| + 0.02)`. Inside that shop, the next household is the one not yet called this cycle. τ on the console is 20%, 30%, or 40%.

**E4, randomised response** (`api/engines/rr.py`). Forced-response design in the Warner (1965) family. Forced-yes probability 0.25. π̂ = (λ̂ − 0.25) / 0.75, with a 90% interval π̂ ± 1.645·SE, clipped to [0, 1].

**E5, spatial scan** (`api/engines/scan.py`). Bernoulli Kulldorff scan (Kulldorff 1997). Circular windows up to 30% of the call population, log-likelihood ratio, p-value from 199 Monte Carlo permutations. A cluster with p < 0.05 is drawn on the map. The 30% cap can leave a shop out of the circle even when the root-cause tag still says upstream. The map draws the circle the scan returned.

**Simulation** (`api/sim/simulate_router.py`). 200 synthetic units, θ ~ Beta(2, 6), τ = 0.30, prior Beta(2, 6), one warm-up call, budgets 200…2000, 30 seeds, uniform against APT. The checked-in `results.json` matches the reference run: APT at 1,200 calls (80.2%) beats uniform at 2,000 (79.3%), which is 40% fewer calls. The chart is labelled “Simulation, synthetic units”. Regenerate with `python3 -m sim.simulate_router` from `api/`.

## What is real, and what is synthetic

Synthetic, and badged on every page that shows it:

- The five blocks, two depots, shops, panchayats, Bank Mitra points, schools, and households.
- Phone numbers, which are stored only as hashes and are not returned by the API.
- Seeded call history, including the Market Town “stock nahi aaya” pattern and the FPS-221 broken-scale pattern.
- MGNREGA day counts and school egg counts in the seed. They are not a national norm.
- The router simulation.

Computed live from that synthetic history by the models above: posteriors, verdicts, the APT queue, the bribe-rate estimate, the scan.

Real figures, each shown with its source on the landing page:

- 813.5 million people get free grain through the PDS. ICRIER Policy Paper 28 (Das, Roy & Gulati).
- PDS leakage 24.1% (2022-23) to 8.8% (2023-24). Ideas for India, HCES-based.
- ₹69,108 crore estimated yearly loss at the 2022-23 leakage rate. ICRIER Policy Paper 28.
- 99.6% of 5.43 lakh fair price shops have ePoS. Lok Sabha USQ 1676, 30 July 2025.
- ₹2,27,429 crore for PMGKAY in Budget 2026-27. PRS.
- 250–350 million keypad-phone users. Analyst estimates; there is no official count.

## Voice providers

`GET /api/health` reports `stt: sarvam` only when `SARVAM_API_KEY` is set. The current Sarvam speech-to-text model is Saaras v4 (`saaras:v4`, `mode=transcribe`) at `POST https://api.sarvam.ai/speech-to-text`. Saarika v2.5 is deprecated. Text-to-speech is Bulbul v4 Flash (`bulbul:v4-flash`). Hindi speaker `ritu_hi_conversation`, Tamil `gokul_ta_narration`, Kannada `chaitra_kn_conversation`.
