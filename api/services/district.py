"""Live district statistics.

Every request refits the empirical-Bayes priors and recomputes verdicts
from the calls currently in the database. Nothing on this page is a
stored score.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict

from sqlmodel import Session, select

from engines.bandit import EPSILON, rank_units
from engines.bayes import fit_depot_prior, posterior, variance_share
from engines.rr import estimate
from engines.rules import compute_shortfall, is_short_changed, load_packs
from models import Block, Call, Household, RRResponse, Unit

CYCLE = "2026-11"
PACKS = load_packs()

EXCUSE_LABEL = {
    "deferred_stock": "baaki agle mahine",
    "stock_not_arrived": "stock nahi aaya",
    "epos_down": "ePoS band hai",
    "name_missing": "naam list mein nahi",
    "scale_broken": "kaanta kharab hai",
    "none": "poora mila",
    "other": "other",
    "delayed_payment": "payment late hai",
    "muster_missing": "muster par naam nahi",
    "cut": "pension poori nahi mili",
    "not_credited": "pension nahi aayi",
    "agent_kept": "agent ne roka",
    "eggs_missing": "ande nahi mile",
    "meals_missing": "khana nahi mila",
    "not_received": "instalment nahi mili",
    "partial": "adhuri instalment",
}


def excuse_label(excuse: str | None) -> str | None:
    if excuse is None:
        return None
    return EXCUSE_LABEL.get(excuse, excuse)


def _verdict(p: float) -> str:
    if p > 0.90:
        return "Flag"
    if p < 0.10:
        return "Clear"
    return "Uncertain"


def _reading(mean: float, p: float, tau: float, verdict: str, root_cause: str | None, top_excuse: str | None) -> str:
    tau_pct = int(round(tau * 100))
    mean_pct = int(round(mean * 100))
    p_pct = round(p * 100, 1)
    if verdict == "Flag":
        text = (
            f"The posterior mean short-change rate is {mean_pct}%, and the chance it "
            f"is above {tau_pct}% is {p_pct}%. That is past the flag line of 90%."
        )
    elif verdict == "Clear":
        text = (
            f"The chance the short-change rate is above {tau_pct}% is {p_pct}%. "
            f"That is under the clear line of 10%."
        )
    else:
        text = (
            f"The chance the short-change rate is above {tau_pct}% is {p_pct}%, "
            f"between the clear line of 10% and the flag line of 90%."
        )
    if root_cause == "upstream":
        label = excuse_label(top_excuse) or "the same excuse"
        text += f" Other flagged shops on this depot report \"{label}\" too, so the model points upstream."
    elif root_cause == "counter":
        text += " Neighbouring shops in this block are clear, so the model points at this counter."
    return text


def _next_step(unit_type: str, scheme: str, verdict: str, root_cause: str | None, top_excuse: str | None) -> str:
    if root_cause == "upstream":
        return "Audit truck dispatch"
    if root_cause == "counter" or (scheme == "nfsa" and top_excuse == "scale_broken" and verdict == "Flag"):
        return "Surprise weighing-scale inspection"
    if scheme == "mgnrega" and verdict == "Flag":
        return "Muster-roll audit"
    if scheme == "nsap_pension" and verdict == "Flag":
        return "Refer to bank"
    if verdict == "Clear":
        return "Stop calling"
    return "Two more calls"


def _worked_example() -> dict:
    lo, hi = compute_shortfall(20, 20, (12, 13))
    return {
        "members": 4,
        "card_type": "PHH",
        "entitled_kg": 20,
        "logged_kg": 20,
        "received_kg": [12, 13],
        "shortfall": [lo, hi],
        "shortfall_pct": [round(lo * 100), round(hi * 100)],
        "short_changed": is_short_changed(lo, 0.10),
        "threshold": 0.10,
        "note": "Worked example from the rules engine: 4-person PHH, ePoS logged 20 kg, received 12–13 kg.",
    }


def _curve_pair(summary) -> dict:
    lo, hi = summary.credible_interval()
    return {
        "alpha": summary.alpha,
        "beta": summary.beta,
        "mean": summary.mean,
        "ci_low": lo,
        "ci_high": hi,
        "curve": summary.density(),
    }


class District:
    def __init__(self, session: Session, tau: float):
        self.session = session
        self.tau = tau
        self.blocks = {b.id: b for b in session.exec(select(Block)).all()}
        self.units = list(session.exec(select(Unit)).all())
        self.calls = list(session.exec(select(Call).where(Call.status == "completed")).all())
        self.households = {h.id: h for h in session.exec(select(Household)).all()}
        self.by_unit: dict[str, list[Call]] = defaultdict(list)
        for call in self.calls:
            self.by_unit[call.unit_id].append(call)
        self.rows = self._build_rows()

    def _group_key(self, unit: Unit) -> str:
        if unit.depot_id:
            return f"depot:{unit.depot_id}"
        return f"{unit.scheme}:{unit.block_id}"

    def _build_rows(self) -> list[dict]:
        delivery = [u for u in self.units if u.type != "depot"]
        grouped: dict[str, list[Unit]] = defaultdict(list)
        for unit in delivery:
            grouped[self._group_key(unit)].append(unit)

        priors: dict[str, tuple[float, float]] = {}
        for key, members in grouped.items():
            props, counts = [], []
            for unit in members:
                calls = self.by_unit.get(unit.id, [])
                n = len(calls)
                if n == 0:
                    continue
                k = sum(1 for c in calls if c.short_changed)
                props.append(k / n)
                counts.append(n)
            priors[key] = fit_depot_prior(props, counts)

        rows = []
        for unit in delivery:
            calls = self.by_unit.get(unit.id, [])
            n = len(calls)
            k = sum(1 for c in calls if c.short_changed)
            excuse_counts = Counter(c.excuse for c in calls if c.excuse and c.excuse != "none" and c.short_changed)
            top = excuse_counts.most_common(1)[0][0] if excuse_counts else None
            alpha0, beta0 = priors[self._group_key(unit)]
            post = posterior(alpha0, beta0, k, n)
            lo, hi = post.credible_interval()
            p = post.p_above(self.tau)
            verdict = _verdict(p)
            block = self.blocks[unit.block_id]
            rows.append(
                {
                    "id": unit.id,
                    "code": unit.code,
                    "name": unit.name,
                    "type": unit.type,
                    "scheme": unit.scheme,
                    "block_id": unit.block_id,
                    "block_name": block.name,
                    "depot_id": unit.depot_id,
                    "x": unit.x,
                    "y": unit.y,
                    "n": n,
                    "k": k,
                    "alpha0": alpha0,
                    "beta0": beta0,
                    "alpha": post.alpha,
                    "beta": post.beta,
                    "mean": post.mean,
                    "ci_low": lo,
                    "ci_high": hi,
                    "p_above": p,
                    "verdict": verdict,
                    "apt_index": None,
                    "root_cause": None,
                    "top_excuse": top,
                    "top_excuse_label": excuse_label(top),
                    "reading": "",
                    "next_step": "",
                }
            )
        self._attribute(rows)
        for row in rows:
            from engines.bandit import apt_index

            row["apt_index"] = apt_index(row["n"], row["mean"], self.tau, EPSILON)
            row["reading"] = _reading(
                row["mean"], row["p_above"], self.tau, row["verdict"], row["root_cause"], row["top_excuse"]
            )
            row["next_step"] = _next_step(
                row["type"], row["scheme"], row["verdict"], row["root_cause"], row["top_excuse"]
            )
        rows.extend(self._depots(rows))
        return rows

    def _attribute(self, rows: list[dict]) -> None:
        shops = [r for r in rows if r["type"] == "fair_price_shop"]
        flagged_by_depot: dict[str, list[dict]] = defaultdict(list)
        for row in shops:
            if row["verdict"] == "Flag" and row["depot_id"]:
                flagged_by_depot[row["depot_id"]].append(row)
        upstream: dict[str, str] = {}
        for depot_id, flagged in flagged_by_depot.items():
            excuses = [r["top_excuse"] for r in flagged if r["top_excuse"]]
            if len(flagged) >= 3 and excuses:
                excuse, count = Counter(excuses).most_common(1)[0]
                if count >= 3:
                    upstream[depot_id] = excuse
        for row in shops:
            if row["depot_id"] in upstream and row["verdict"] == "Flag" and row["top_excuse"] == upstream[row["depot_id"]]:
                row["root_cause"] = "upstream"
        for row in shops:
            if row["root_cause"] or row["verdict"] != "Flag":
                continue
            peers = [p for p in shops if p["block_id"] == row["block_id"] and p["id"] != row["id"]]
            if peers and all(p["verdict"] == "Clear" for p in peers):
                row["root_cause"] = "counter"
        self._upstream = upstream

    def _depots(self, rows: list[dict]) -> list[dict]:
        depots = []
        for unit in self.units:
            if unit.type != "depot":
                continue
            shops = [r for r in rows if r["depot_id"] == unit.id and r["type"] == "fair_price_shop"]
            n = sum(s["n"] for s in shops)
            k = sum(s["k"] for s in shops)
            post = posterior(1.0, 1.0, k, n) if n else posterior(1.0, 1.0, 0, 0)
            lo, hi = post.credible_interval()
            p = post.p_above(self.tau) if n else 0.0
            verdict = _verdict(p) if n else "Uncertain"
            flagged = [s for s in shops if s["verdict"] == "Flag"]
            root = "upstream" if unit.id in getattr(self, "_upstream", {}) else None
            shared = getattr(self, "_upstream", {}).get(unit.id)
            label = excuse_label(shared) if shared else None
            if root and label:
                reading = (
                    f"{len(flagged)} of {len(shops)} shops supplied by {unit.code} are flagged. "
                    f"They share the excuse \"{label}\", so the model tags this depot upstream."
                )
            elif flagged:
                reading = (
                    f"{len(flagged)} of {len(shops)} shops supplied by {unit.code} are flagged. "
                    "They do not share one excuse, so the model does not tag this depot upstream."
                )
            else:
                reading = (
                    f"0 of {len(shops)} shops supplied by {unit.code} are flagged. "
                    "Nothing in the shop posteriors points at this depot."
                )
            block = self.blocks[unit.block_id]
            depots.append(
                {
                    "id": unit.id,
                    "code": unit.code,
                    "name": unit.name,
                    "type": "depot",
                    "scheme": "nfsa",
                    "block_id": unit.block_id,
                    "block_name": block.name,
                    "depot_id": None,
                    "x": unit.x,
                    "y": unit.y,
                    "n": n,
                    "k": k,
                    "alpha0": 1.0,
                    "beta0": 1.0,
                    "alpha": post.alpha,
                    "beta": post.beta,
                    "mean": post.mean if n else 0.0,
                    "ci_low": lo,
                    "ci_high": hi,
                    "p_above": p,
                    "verdict": verdict,
                    "apt_index": None,
                    "root_cause": root,
                    "top_excuse": shared,
                    "top_excuse_label": label,
                    "reading": reading,
                    "next_step": "Audit truck dispatch" if root else ("Stop calling" if verdict == "Clear" else "Two more calls"),
                    "shop_count": len(shops),
                    "flagged_shop_count": len(flagged),
                    "shop_ids": [s["id"] for s in shops],
                }
            )
        return depots

    def variance(self) -> float:
        groups: dict[str, list[float]] = defaultdict(list)
        for row in self.rows:
            if row["type"] == "fair_price_shop" and row["depot_id"]:
                groups[row["depot_id"]].append(row["mean"])
        return variance_share(groups)

    def excuse_counts(self) -> list[dict]:
        counts: Counter[str] = Counter()
        for call in self.calls:
            unit = next((u for u in self.units if u.id == call.unit_id), None)
            if unit is None or unit.scheme != "nfsa" or not call.excuse or call.excuse == "none":
                continue
            if call.short_changed:
                counts[call.excuse] += 1
        return [
            {"excuse": excuse, "label": excuse_label(excuse), "count": count}
            for excuse, count in counts.most_common()
        ]

    def last_call(self) -> dict | None:
        ration_ids = {u.id for u in self.units if u.scheme == "nfsa" and u.type == "fair_price_shop"}
        ration_calls = [c for c in self.calls if c.unit_id in ration_ids and c.transcript]
        if not ration_calls:
            return None
        call = max(ration_calls, key=lambda c: c.created_at)
        unit = next(u for u in self.units if u.id == call.unit_id)
        household = self.households.get(call.household_id)
        received = None
        if call.received_lo is not None and call.received_hi is not None:
            received = [call.received_lo, call.received_hi]
        shortfall = None
        shortfall_pct = None
        if call.shortfall_lo is not None and call.shortfall_hi is not None:
            shortfall = [call.shortfall_lo, call.shortfall_hi]
            shortfall_pct = [round(call.shortfall_lo * 100, 1), round(call.shortfall_hi * 100, 1)]
        return {
            "call_id": call.id,
            "unit_id": unit.id,
            "unit_code": unit.code,
            "household_number": household.number if household else None,
            "language": call.language,
            "created_at": call.created_at,
            "transcript": call.transcript,
            "excuse": call.excuse,
            "excuse_label": excuse_label(call.excuse),
            "entitled": call.entitled,
            "logged": call.logged,
            "received": received,
            "shortfall": shortfall,
            "shortfall_pct": shortfall_pct,
            "short_changed": call.short_changed,
        }

    def public_units(self) -> list[dict]:
        hidden = {"alpha0", "beta0"}
        published = []
        for row in self.rows:
            item = {key: value for key, value in row.items() if key not in hidden}
            published.append(item)
        return published

    def payload(self) -> dict:
        return {
            "tau": self.tau,
            "cycle": CYCLE,
            "epsilon": EPSILON,
            "between_depot_variance_share": self.variance(),
            "worked_example": _worked_example(),
            "excuse_counts": self.excuse_counts(),
            "last_call": self.last_call(),
            "units": self.public_units(),
        }

    def unit_detail(self, unit_id: str) -> dict | None:
        row = next((r for r in self.rows if r["id"] == unit_id), None)
        if row is None:
            return None
        prior = posterior(row["alpha0"], row["beta0"], 0, 0)
        post = posterior(row["alpha0"], row["beta0"], row["k"], row["n"])
        calls = sorted(self.by_unit.get(unit_id, []), key=lambda c: c.created_at, reverse=True)[:3]
        snippets = []
        for call in calls:
            household = self.households.get(call.household_id)
            snippets.append(
                {
                    "household_number": household.number if household else None,
                    "language": call.language,
                    "created_at": call.created_at,
                    "text": call.transcript,
                    "excuse": call.excuse,
                    "excuse_label": excuse_label(call.excuse),
                    "short_changed": call.short_changed,
                }
            )
        detail = {key: value for key, value in row.items()}
        detail["prior"] = {**_curve_pair(prior), "p_above": prior.p_above(self.tau)}
        detail["posterior"] = {**_curve_pair(post), "p_above": post.p_above(self.tau)}
        detail["snippets"] = snippets
        return detail

    def blocks_payload(self) -> list[dict]:
        payload = []
        for block in self.blocks.values():
            members = [r for r in self.rows if r["block_id"] == block.id and r["type"] != "depot"]
            n = sum(r["n"] for r in members)
            k = sum(r["k"] for r in members)
            flagged = sum(1 for r in members if r["verdict"] == "Flag")
            counts: Counter[str] = Counter()
            for call in self.calls:
                unit = next((u for u in self.units if u.id == call.unit_id), None)
                if unit is None or unit.block_id != block.id or unit.type == "depot":
                    continue
                if call.short_changed and call.excuse and call.excuse != "none":
                    counts[call.excuse] += 1
            top = counts.most_common(1)[0][0] if counts else None
            payload.append(
                {
                    "id": block.id,
                    "name": block.name,
                    "polygon": json.loads(block.polygon_json),
                    "pooled_rate": (k / n) if n else 0.0,
                    "n": n,
                    "k": k,
                    "flagged_count": flagged,
                    "top_issue": top,
                    "top_issue_label": excuse_label(top),
                }
            )
        payload.sort(key=lambda item: item["pooled_rate"], reverse=True)
        return payload

    def queue(self, limit: int = 5) -> dict:
        shops = [r for r in self.rows if r["type"] == "fair_price_shop" and r["scheme"] == "nfsa"]
        ranked = rank_units([(r["id"], r["n"], r["mean"]) for r in shops], self.tau, EPSILON)
        by_id = {r["id"]: r for r in shops}
        called = defaultdict(set)
        for call in self.calls:
            if call.cycle == CYCLE and call.status == "completed":
                called[call.unit_id].add(call.household_id)
        items = []
        for position, ranked_unit in enumerate(ranked, start=1):
            row = by_id[ranked_unit.unit_id]
            pending = [
                h
                for h in self.households.values()
                if h.unit_id == row["id"] and h.id not in called[row["id"]]
            ]
            pending.sort(key=lambda h: h.number)
            if not pending:
                continue
            household = pending[0]
            items.append(
                {
                    "rank": len(items) + 1,
                    "model_rank": position,
                    "household_id": household.id,
                    "household_number": household.number,
                    "unit_id": row["id"],
                    "unit_code": row["code"],
                    "language": household.language,
                    "block_name": row["block_name"],
                    "apt_index": ranked_unit.index,
                    "n": row["n"],
                    "k": row["k"],
                    "mean": row["mean"],
                    "p_above": row["p_above"],
                    "verdict": row["verdict"],
                    "reason": (
                        f"APT index {ranked_unit.index:.3f} = sqrt({row['n']}) * "
                        f"(|{row['mean']:.3f} − {self.tau:.2f}| + {EPSILON}). "
                        f"Rank {len(items) + 1} among ration shops that still have a household to call this cycle."
                    ),
                }
            )
            if len(items) >= limit:
                break
        return {
            "tau": self.tau,
            "epsilon": EPSILON,
            "formula": "argmin sqrt(n) * (|mu - tau| + epsilon)",
            "calls": items,
        }

    def rr(self, scope: str, block_id: str | None) -> dict:
        responses = list(self.session.exec(select(RRResponse)).all())
        if scope == "block":
            if not block_id or block_id not in self.blocks:
                raise KeyError(block_id or "")
            responses = [r for r in responses if r.block_id == block_id]
        yes = sum(1 for r in responses if r.answer == "haan")
        est = estimate(yes, len(responses))
        body = {
            "scope": scope,
            "block_id": block_id if scope == "block" else None,
            "block_name": self.blocks[block_id].name if scope == "block" and block_id else None,
        }
        if est is None:
            body.update({"n": 0, "yes": 0, "lambda": None, "pi": None, "se": None, "ci_low": None, "ci_high": None, "p_forced": 0.25})
        else:
            body.update(est.as_dict())
        return body


def snapshot(session: Session, tau: float) -> District:
    return District(session, tau)
