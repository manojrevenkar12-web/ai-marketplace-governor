"""Run one simulated year under each design and count what each lets through.

Designs:
  quarterly_review   the status quo: a person reviews every app each quarter
  deploy_gate        manifest checks and an eval regression gate on every release,
                     plus the quarterly review for everything a release does not show
  governor           deploy gate + the gateway on every call (undeclared tools and
                     purposes, model region, consent, PII) + the HR feed for owners
                     + evals on a schedule per tier
  governor_no_gateway   ablation: the governor without the gateway
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict
from dataclasses import dataclass

from governor.core import pii
from governor.core.gateway import Call, decide
from governor.core.manifest import TOOLS, Manifest, tier
from governor.core.tcf import decode
from governor.world.company import ISSUES, Issue, World, build
from governor.world.prompts import prompts

DESIGNS = ("quarterly_review", "deploy_gate", "governor_no_gateway", "governor")
LABELS = {
    "quarterly_review": "Quarterly review (status quo)",
    "deploy_gate": "Release checks + quarterly review",
    "governor_no_gateway": "Governor without the gateway",
    "governor": "Governor (release checks, gateway, HR feed, scheduled evals)",
}


@dataclass
class Caught:
    issue: Issue
    day: int | None  # day detected, None if never in the year
    how: str


def regression_gate(rng: random.Random, n: int, base: float, delta: float, tolerance: float) -> bool:
    """Score the golden set before and after a release; block if it got worse by more than the tolerance."""
    u = [rng.random() for _ in range(n)]  # each item's difficulty
    old = [x < base for x in u]
    # most items behave as before; a fifth are answered afresh by the new version
    new = [(x if rng.random() < 0.8 else rng.random()) < base + delta for x in u]
    return (sum(new) - sum(old)) / n < -tolerance


def _review_days(wc: dict, days: int) -> list[int]:
    return list(range(wc["review"]["every_days"], days + 1, wc["review"]["every_days"]))


def detect(world: World, design: str, cfg: dict, wc: dict) -> list[Caught]:
    rng = random.Random(world.seed * 1000 + DESIGNS.index(design))
    reviews = _review_days(wc, world.days)
    tol = cfg["regression"]["tolerance"]
    manifests = _manifest_at(world)
    out = []
    for i in world.issues:
        kind, src = i.kind, ISSUES[i.kind]
        day, how = None, ""
        uses_gate = design != "quarterly_review"
        uses_runtime = design == "governor"
        uses_feeds = design in ("governor", "governor_no_gateway")
        if uses_gate and src == "deploy":
            if kind == "quality_regression":
                if regression_gate(rng, wc["golden_set_items"], wc["golden_base_accuracy"], world.regression_delta[(i.app, i.day)], tol):
                    day, how = i.day, "regression gate on release"
            else:
                day, how = i.day, "manifest check on release"
        if day is None and uses_runtime and src == "runtime":
            day, how = i.day, "gateway on the first call"
        if day is None and uses_feeds and kind == "owner_left":
            day, how = i.day + cfg["drift"]["hr_feed_lag_days"], "HR feed"
        if day is None and uses_feeds and kind == "eval_stale":
            m = manifests(i.app, i.day)
            day, how = i.day + cfg["controls"][tier(m, cfg)]["eval_every_days"], "eval schedule"
        if day is None and uses_feeds and kind == "quality_regression":
            # scheduled evals rerun the golden set on the tier's schedule
            m = manifests(i.app, i.day)
            every = cfg["controls"][tier(m, cfg)]["eval_every_days"]
            nxt = i.day + every
            while nxt < world.days and day is None:
                if regression_gate(rng, wc["golden_set_items"], wc["golden_base_accuracy"], world.regression_delta[(i.app, i.day)], tol):
                    day, how = nxt, "scheduled eval"
                nxt += every
        if day is None and design != "governor":
            for r in reviews:
                if r >= i.day and rng.random() < wc["review"]["catch_rate"][kind]:
                    day, how = r, "quarterly review"
                    break
        if day is not None and day >= world.days:
            day = None
        out.append(Caught(i, day, how))
    return out


def _manifest_at(world: World):
    hist: dict[str, list[tuple[int, Manifest]]] = defaultdict(list)
    for d, aid, m, _ in world.deploys:
        hist[aid].append((d, m))

    def at(aid: str, day: int) -> Manifest:
        cur = hist[aid][0][1]
        for d, m in hist[aid]:
            if d <= day:
                cur = m
        return cur

    return at


def consent_share(world: World, cfg: dict) -> dict[str, float]:
    """For each purpose that touches end users, the share of end users the gateway would drop.
    Computed by really decoding every TC string."""
    decoded = [decode(tc) for _, tc in world.end_users]
    out = {}
    for p, pc in cfg["purposes"].items():
        if pc["tcf"]:
            out[p] = sum(1 for s in decoded if not all(s.allows(x) for x in pc["tcf"])) / len(decoded)
    return out


def pii_rates(world: World, wc: dict) -> dict:
    """Run the real redaction over generated prompts: personal data items per prompt, and the share it misses."""
    rng = random.Random(world.seed + 7)
    ps = prompts(rng, wc["prompts_per_app"] * 20, wc["pii_rate_per_prompt"])
    items = missed = false_hits = 0
    missed_kinds: Counter = Counter()
    for text, kinds in ps:
        _, hits = pii.redact(text)
        found = Counter(h.kind for h in hits)
        for k in kinds:
            items += 1
            want = "phone" if k == "local_phone" else k
            if found[want] > 0:
                found[want] -= 1
            else:
                missed += 1
                missed_kinds[k] += 1
        false_hits += sum(found.values())
    n = len(ps)
    return {"items_per_prompt": items / n, "miss_rate": missed / items if items else 0.0,
            "false_hits_per_prompt": false_hits / n, "missed_kinds": dict(missed_kinds)}


def run_world(world: World, cfg: dict, wc: dict) -> dict:
    fix = wc["fix_days"]
    consent = consent_share(world, cfg)
    piir = pii_rates(world, wc)
    manifests = _manifest_at(world)
    end_user_apps = {aid for aid, m in world.apps.items() if any(p in consent for p in m.purposes)}
    # personal data in prompts: every app's model calls, every day it is alive
    alive_days = {aid: world.days - world.app_born[aid] for aid in world.apps}
    prompt_calls = sum(world.daily_calls[aid] * alive_days[aid] for aid in world.apps)
    eu_user_rows = {aid: world.daily_calls[aid] * wc["end_user_rows_per_call"] * alive_days[aid] for aid in end_user_apps}
    results = {}
    for design in DESIGNS:
        caught = detect(world, design, cfg, wc)
        exposure = 0
        never = 0
        by_kind: dict[str, list[int]] = defaultdict(list)
        hows = Counter()
        for c in caught:
            if c.day is None:
                never += 1
                days = world.days - c.issue.day
            else:
                days = 0 if c.how in ("manifest check on release", "regression gate on release", "gateway on the first call") else (c.day - c.issue.day + fix)
                hows[c.how] += 1
            exposure += days
            by_kind[c.issue.kind].append(days)
        gateway = design == "governor"
        rows_without_consent = 0 if gateway else int(sum(
            eu_user_rows[a] * max(consent[p] for p in world.apps[a].purposes if p in consent) for a in end_user_apps))
        pii_items_out = prompt_calls * piir["items_per_prompt"] * (piir["miss_rate"] if gateway else 1.0)
        # friction: legitimate new uses are blocked until the manifest is updated (one working day)
        blocked_calls = int(sum(world.daily_calls[a] * wc["share_calls_on_new_use"] for _, a, _ in world.legit_new_uses)) if gateway else 0
        false_gate = 0
        if design != "quarterly_review":
            rng = random.Random(world.seed + 99)
            for (_aid, _day), delta in world.regression_delta.items():
                if abs(delta) < 0.03 and regression_gate(rng, wc["golden_set_items"], wc["golden_base_accuracy"], delta, cfg["regression"]["tolerance"]):
                    false_gate += 1
        live_apps = len(world.apps)
        reviewer_hours = (len(_review_days(wc, world.days)) * live_apps * wc["review"]["hours_per_app"]) if design != "governor" else 0.0
        flags = sum(1 for c in caught if c.day is not None) + false_gate
        reviewer_hours += flags * wc["triage_hours_per_flag"]
        results[design] = {
            "issues": len(caught),
            "exposure_days": exposure,
            "never_caught": never,
            "median_days_to_catch": _median([c.day - c.issue.day for c in caught if c.day is not None]),
            "by_kind": {k: {"issues": len(v), "exposure_days": sum(v)} for k, v in sorted(by_kind.items())},
            "how": dict(hows),
            "end_user_rows_without_consent": rows_without_consent,
            "pii_items_to_external_models": int(pii_items_out),
            "blocked_legit_calls": blocked_calls,
            "false_regression_blocks": false_gate,
            "reviewer_hours": reviewer_hours,
        }
    tiers = Counter(tier(manifests(a, world.days), cfg) for a in world.apps)
    return {"seed": world.seed, "apps": len(world.apps), "issues": len(world.issues), "tiers": dict(tiers),
            "consent_drop_share": consent, "pii": piir, "designs": results,
            "issue_kinds": dict(Counter(i.kind for i in world.issues))}


def _median(xs: list[int]) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    return float(xs[len(xs) // 2])


def run(seeds: list[int], cfg: dict, wc: dict) -> list[dict]:
    return [run_world(build(s, cfg, wc["days"], wc["start_apps"], wc["new_apps_per_month"], wc["headcount"]), cfg, wc) for s in seeds]


def summarise(runs: list[dict]) -> dict:
    out = {}
    for d in DESIGNS:
        rs = [r["designs"][d] for r in runs]
        tot = {k: sum(x[k] for x in rs) for k in ("issues", "exposure_days", "never_caught", "end_user_rows_without_consent",
                                                   "pii_items_to_external_models", "blocked_legit_calls", "false_regression_blocks")}
        tot["reviewer_hours"] = sum(x["reviewer_hours"] for x in rs)
        tot["label"] = LABELS[d]
        kinds: dict[str, dict] = defaultdict(lambda: {"issues": 0, "exposure_days": 0})
        for x in rs:
            for k, v in x["by_kind"].items():
                kinds[k]["issues"] += v["issues"]
                kinds[k]["exposure_days"] += v["exposure_days"]
        tot["by_kind"] = dict(kinds)
        tot["exposure_days_per_issue"] = tot["exposure_days"] / tot["issues"] if tot["issues"] else 0.0
        out[d] = tot
    return out


def gateway_probe(cfg: dict, n: int = 2000) -> dict:
    """Time real gateway decisions on a mix of calls (no network involved)."""
    import time

    w = build(5, cfg, 30, 20, 0, 200)
    rng = random.Random(3)
    ms = list(w.apps.values())
    ps = prompts(rng, 200, 0.4)
    times = []
    actions = Counter()
    for k in range(n):
        m = rng.choice(ms)
        if k % 2:
            call = Call(m.app, m.purposes[0], "model", text=rng.choice(ps)[0])
        else:
            t = rng.choice(m.tools)
            users = tuple(rng.sample(w.end_users, 20)) if "end_user_personal" in TOOLS[t]["classes"] else ()
            call = Call(m.app, m.purposes[0], "tool", tool=t, users=users)
        t0 = time.perf_counter()
        d = decide(m, call, cfg)
        times.append((time.perf_counter() - t0) * 1000)
        actions[d.action] += 1
    times.sort()
    return {"calls": n, "p50_ms": times[n // 2], "p99_ms": times[int(n * 0.99)], "actions": dict(actions)}
