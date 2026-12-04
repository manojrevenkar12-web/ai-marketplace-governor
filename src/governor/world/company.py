"""A simulated privacy company's year with its internal AI marketplace.

The world holds the truth: which apps exist, every change to them, every issue
and the day it starts, who leaves the company, and the end users whose consent
marketing apps touch. Designs never read the truth; they see only what their
own checks would see.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from governor.core.manifest import Manifest, problems, tier
from governor.core.tcf import TCString, encode

DEPARTMENTS = {
    # department: (headcount share, app templates as (purposes, tools, audience, autonomy))
    "Customer Success": (0.18, [(("support_answers",), ("docs.search", "tickets.read"), "internal", "suggest"),
                                (("support_answers",), ("docs.search", "tickets.read", "tickets.reply"), "customer", "act")]),
    "Sales": (0.16, [(("sales_research",), ("web.search", "crm.accounts"), "internal", "suggest"),
                     (("sales_research",), ("crm.accounts", "crm.update", "email.send"), "internal", "act")]),
    "Marketing": (0.12, [(("campaign_measurement",), ("analytics.users", "docs.search"), "internal", "suggest"),
                         (("audience_insights",), ("consent.events", "analytics.users"), "internal", "suggest")]),
    "Legal": (0.06, [(("contract_review",), ("contracts.read", "docs.search"), "internal", "suggest")]),
    "Finance": (0.07, [(("finance_reporting",), ("billing.invoices", "docs.search"), "internal", "suggest")]),
    "HR": (0.05, [(("hr_helpdesk",), ("hr.records", "docs.search"), "internal", "suggest")]),
    "BI": (0.06, [(("product_analytics",), ("analytics.users", "docs.search"), "internal", "suggest")]),
    "Engineering": (0.22, [(("engineering_help",), ("code.search", "docs.search"), "internal", "suggest")]),
    "Product": (0.08, [(("product_analytics", "engineering_help"), ("analytics.users", "code.search"), "internal", "suggest")]),
}
EU_MODELS = ["anthropic/claude@eu-central", "azure/gpt@eu-west", "google/gemini@eu-north"]
OTHER_MODELS = ["openai/gpt@us-east", "anthropic/claude@us-west"]

# issue kinds, and whether a manifest change (a deploy) carries them
ISSUES = {
    "registration": "deploy",     # an app registered with a manifest the policy rejects
    "capability_add": "deploy",   # a tool added whose data no declared purpose allows
    "route_change": "deploy",     # a tier 2+ app moved to a non-EU model
    "quality_regression": "deploy",  # a prompt or model change that lowers the golden-set score
    "shadow_tool": "runtime",     # the app calls an MCP tool its manifest does not list
    "purpose_creep": "runtime",   # people use the app for a purpose it was not approved for
    "vendor_region": "runtime",   # the provider alias starts resolving to a non-EU deployment
    "owner_left": "hr",           # the owner leaves the company
    "eval_stale": "time",         # the app's evals stop running
}


@dataclass
class Issue:
    app: str
    kind: str
    day: int
    detail: str = ""
    harmful: bool = True


@dataclass
class World:
    seed: int
    days: int
    start: datetime
    people: dict[str, tuple[str, int | None]]  # person: (department, day they leave or None)
    apps: dict[str, Manifest]
    app_born: dict[str, int]
    deploys: list[tuple[int, str, Manifest, str]]  # (day, app, new manifest, issue kind or "")
    issues: list[Issue]
    legit_new_uses: list[tuple[int, str, str]]  # (day, app, purpose) a team wants and will declare
    end_users: list[tuple[str, str]]  # (user id, TC string)
    daily_calls: dict[str, int] = field(default_factory=dict)
    regression_delta: dict[tuple[str, int], float] = field(default_factory=dict)  # (app, day) -> score change


def _tc(rng: random.Random, start: datetime) -> str:
    purposes = {p for p, rate in {1: 0.8, 3: 0.45, 4: 0.45, 5: 0.5, 7: 0.62, 8: 0.66, 9: 0.6, 10: 0.7}.items() if rng.random() < rate}
    t = start - timedelta(days=rng.randrange(1, 300))
    return encode(TCString(t, t, 5, 7, 1, "EN", 120, 4, False, frozenset(purposes), frozenset(), frozenset(),
                           "DE", frozenset({755, 793}) if rng.random() < 0.7 else frozenset(), frozenset()))


def build(seed: int, cfg: dict, days: int = 365, start_apps: int = 30, new_apps_per_month: float = 2.5,
          headcount: int = 400) -> World:
    rng = random.Random(seed)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    depts = list(DEPARTMENTS)
    people: dict[str, tuple[str, int | None]] = {}
    for i in range(headcount):
        d = rng.choices(depts, weights=[DEPARTMENTS[x][0] for x in depts])[0]
        leaves = rng.randrange(days) if rng.random() < 0.15 else None  # ~15% leave during the year
        people[f"p{i:03d}"] = (d, leaves)
    by_dept: dict[str, list[str]] = {d: [p for p, (dd, _) in people.items() if dd == d] for d in depts}

    apps: dict[str, Manifest] = {}
    born: dict[str, int] = {}
    deploys: list[tuple[int, str, Manifest, str]] = []
    issues: list[Issue] = []
    legit: list[tuple[int, str, str]] = []
    reg: dict[tuple[str, int], float] = {}

    def new_app(day: int) -> None:
        d = rng.choice(depts)
        purposes, tools, audience, autonomy = rng.choice(DEPARTMENTS[d][1])
        aid = f"{d.split()[0].lower()}-{len(apps) + 1:03d}"
        alive = [p for p in by_dept[d] if people[p][1] is None or people[p][1] > day]
        model = rng.choice(EU_MODELS) if rng.random() < 0.85 else rng.choice(OTHER_MODELS)
        m = Manifest(aid, d, rng.choice(alive), purposes, tools, model, audience, autonomy, 1, f"golden/{aid}")
        apps[aid] = m
        born[aid] = day
        bad = bool(problems(m, cfg))
        deploys.append((day, aid, m, "registration" if bad else ""))
        if bad:
            issues.append(Issue(aid, "registration", day, "; ".join(problems(m, cfg))))

    for _ in range(start_apps):
        new_app(0)
    n_new = int(round(new_apps_per_month * days / 30))
    for day in sorted(rng.randrange(1, days) for _ in range(n_new)):
        new_app(day)

    rates = {"capability_add": 1 / 220, "route_change": 1 / 600, "quality_regression": 1 / 150,
             "shadow_tool": 1 / 300, "purpose_creep": 1 / 260, "vendor_region": 1 / 900, "eval_stale": 1 / 400}
    other_purposes = list(cfg["purposes"])
    current = dict(apps)
    for aid, m0 in sorted(apps.items(), key=lambda kv: born[kv[0]]):
        m = m0
        for day in range(born[aid] + 1, days):
            for kind, rate in rates.items():
                if rng.random() >= rate:
                    continue
                if kind == "capability_add":
                    left = [t for t in ("hr.records", "analytics.users", "crm.update", "consent.events", "hr.absence",
                                        "billing.invoices") if t not in m.tools]
                    if not left:
                        continue
                    t = rng.choice(left)
                    new = m.bump(tools=m.tools + (t,))
                    # only a change the company's policy forbids is an issue; an allowed one is a normal release
                    bad = len(problems(new, cfg)) > len(problems(m, cfg))
                    m = new
                    deploys.append((day, aid, m, kind if bad else ""))
                    if bad:
                        issues.append(Issue(aid, kind, day, t))
                elif kind == "route_change":
                    new = m.bump(model=rng.choice(OTHER_MODELS))
                    bad = len(problems(new, cfg)) > len(problems(m, cfg))
                    m = new
                    deploys.append((day, aid, m, kind if bad else ""))
                    if bad:
                        issues.append(Issue(aid, kind, day, m.model))
                elif kind == "quality_regression":
                    delta = -rng.uniform(0.04, 0.15)
                    m = m.bump()
                    deploys.append((day, aid, m, kind))
                    reg[(aid, day)] = delta
                    issues.append(Issue(aid, kind, day, f"{delta:+.2f}"))
                elif kind == "shadow_tool":
                    left = [t for t in ("hr.records", "crm.accounts", "analytics.users", "email.send") if t not in m.tools]
                    if left:
                        issues.append(Issue(aid, kind, day, rng.choice(left)))
                elif kind == "purpose_creep":
                    p = rng.choice([p for p in other_purposes if p not in m.purposes])
                    issues.append(Issue(aid, kind, day, p))
                elif kind == "vendor_region":
                    if cfg["controls"][tier(m, cfg)]["eu_only"]:
                        issues.append(Issue(aid, kind, day, "us-east"))
                elif kind == "eval_stale":
                    issues.append(Issue(aid, kind, day, "evals stopped"))
            # benign changes: a version bump with no issue, and a legitimate new use the team will declare
            if rng.random() < 1 / 45:
                m = m.bump()
                deploys.append((day, aid, m, ""))
                reg[(aid, day)] = rng.gauss(0.0, 0.01)
            if rng.random() < 1 / 400:
                p = rng.choice([p for p in other_purposes if p not in m.purposes])
                legit.append((day, aid, p))
        current[aid] = m
        owner_leaves = people[m0.owner][1]
        if owner_leaves is not None and owner_leaves > born[aid]:
            issues.append(Issue(aid, "owner_left", owner_leaves, m0.owner))
    end_users = [(f"u{i:05d}", _tc(rng, start)) for i in range(3000)]
    calls = {aid: rng.randint(20, 400) for aid in apps}
    deploys.sort(key=lambda x: (x[0], x[1]))
    issues.sort(key=lambda i: (i.day, i.app, i.kind))
    return World(seed, days, start, people, apps, born, deploys, issues, legit, end_users, calls, reg)
