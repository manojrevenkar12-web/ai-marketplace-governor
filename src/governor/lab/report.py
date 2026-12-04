"""Write README.md and the console's data from the committed reports. Never edit those by hand."""
from __future__ import annotations

import json

from governor.lab.contract import evaluate
from governor.paths import REPORTS, ROOT, WEB_DATA, eval_contract, governance, world_config

TEMPLATE = ROOT / "docs" / "README.template.md"
KIND_LABELS = {
    "registration": "App registered against policy",
    "capability_add": "Tool added that no declared purpose allows",
    "route_change": "Moved to a non-EU model in a release",
    "quality_regression": "Answer quality dropped",
    "shadow_tool": "Calls an MCP tool it never declared",
    "purpose_creep": "Used for a purpose it was not approved for",
    "vendor_region": "Provider started serving it outside the EU",
    "owner_left": "Owner left the company",
    "eval_stale": "Evals stopped running",
}


def load(name: str) -> dict:
    return json.loads((REPORTS / f"{name}.json").read_text(encoding="utf-8"))


def n(x: float) -> str:
    return f"{x:,.0f}"


def pct(x: float, d: int = 0) -> str:
    return f"{100 * x:.{d}f}%"


def headline(r: dict) -> str:
    rows = ["| Design | Exposure-days | Days per issue | Still open at year end | End-user rows used without consent | "
            "Personal data items sent to external models | Reviewer hours | Legitimate calls blocked |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for d in r["designs"]:
        s = r["summary"][d]
        b = "**" if d == "governor" else ""
        rows.append(f"| {b}{s['label']}{b} | {b}{n(s['exposure_days'])}{b} | {s['exposure_days_per_issue']:.1f} | {s['never_caught']} | "
                    f"{n(s['end_user_rows_without_consent'])} | {n(s['pii_items_to_external_models'])} | {n(s['reviewer_hours'])} | "
                    f"{n(s['blocked_legit_calls'])} |")
    return "\n".join(rows)


def by_kind(r: dict) -> str:
    ds = r["designs"]
    rows = ["| Issue | Issues | " + " | ".join(r["summary"][d]["label"] for d in ds) + " |", "|---|---:|" + "---:|" * len(ds)]
    for k, lab in KIND_LABELS.items():
        cnt = r["summary"][ds[0]]["by_kind"].get(k, {}).get("issues", 0)
        if not cnt:
            continue
        rows.append(f"| {lab} | {cnt} | " + " | ".join(n(r["summary"][d]["by_kind"].get(k, {}).get("exposure_days", 0)) for d in ds) + " |")
    return "\n".join(rows)


def dev_vs_held(dev: dict, held: dict) -> str:
    rows = ["| Design | Dev exposure-days | Held-out exposure-days |", "|---|---:|---:|"]
    for d in held["designs"]:
        rows.append(f"| {held['summary'][d]['label']} | {n(dev['summary'][d]['exposure_days'])} | {n(held['summary'][d]['exposure_days'])} |")
    return "\n".join(rows)


def contract(dev: dict, held: dict) -> str:
    c = eval_contract()
    dd = {x["id"]: x for x in evaluate(dev, c)}
    hh = {x["id"]: x for x in evaluate(held, c)}
    rows = ["| Check | Owner | Dev | Held-out |", "|---|---|---|---|"]
    for chk in c["checks"]:
        rows.append(f"| {chk['claim']} | {chk['owner']} | {'pass' if dd[chk['id']]['passed'] else 'FAIL'} | {'pass' if hh[chk['id']]['passed'] else 'FAIL'} |")
    return "\n".join(rows)


def dashboard(r: dict) -> str:
    q, g = r["summary"]["quarterly_review"], r["summary"]["governor"]
    tiles = [
        (f"{n(q['exposure_days'])} → {n(g['exposure_days'])}", "exposure-days over three held-out simulated years: quarterly review vs the governor"),
        (f"{n(q['end_user_rows_without_consent'] / 1e6)}M → 0", "end-user rows used without consent for the purpose"),
        (f"{n(q['reviewer_hours'])} → {n(g['reviewer_hours'])}", "reviewer hours"),
        (f"{r['tcf']['agree']:,} / {r['tcf']['strings']:,}", "consent strings decoded the same as the IAB reference library"),
        (pct(1 - r["pii"]["miss_rate"]), "of personal data items in prompts redacted (names and local phone numbers are missed)"),
        (f"{r['gateway']['p99_ms']:.1f} ms", "p99 gateway decision time, no network"),
    ]
    return "\n".join(["| | |", "|---:|---|"] + [f"| **{a}** | {b} |" for a, b in tiles])


def write_all() -> None:
    dev, held = load("dev"), load("heldout")
    cfg, wc = governance(), world_config()
    g = held["grounding"]
    q, gov = held["summary"]["quarterly_review"], held["summary"]["governor"]
    subs = {
        "DASHBOARD": dashboard(held),
        "HEADLINE": headline(held),
        "BY_KIND": by_kind(held),
        "DEV_VS_HELD": dev_vs_held(dev, held),
        "CONTRACT": contract(dev, held),
        "APPS": str(held["apps"] // len(held["seeds"])),
        "ISSUES": n(held["issues"]),
        "SEEDS": ", ".join(map(str, held["seeds"])),
        "HEADCOUNT": str(wc["headcount"]),
        "CUT": pct(1 - gov["exposure_days"] / q["exposure_days"]),
        "PII_MISS": pct(held["pii"]["miss_rate"]),
        "PII_ITEMS": n(gov["pii_items_to_external_models"]),
        "BLOCKED": n(gov["blocked_legit_calls"]),
        "FALSE_GATE": str(gov["false_regression_blocks"]),
        "G_PREC": pct(g["precision"]),
        "G_REC": pct(g["recall"]),
        "G_NEG": pct(g["caught_by_kind"]["negation"]),
        "TCF_N": f"{held['tcf']['strings']:,}",
        "CONSENT_CM": pct(held["consent_drop_share"]["campaign_measurement"]),
        "CONSENT_AI": pct(held["consent_drop_share"]["audience_insights"]),
        "P50": f"{held['gateway']['p50_ms'] * 1000:.0f}",
        "P99": f"{held['gateway']['p99_ms']:.1f}",
        "TOL": f"{cfg['regression']['tolerance']:.2f}",
    }
    text = TEMPLATE.read_text(encoding="utf-8")
    for k, v in subs.items():
        text = text.replace("{{" + k + "}}", v)
    (ROOT / "README.md").write_text(text, encoding="utf-8")
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    web = {"generated_from": "reports/heldout.json", "heldout": held, "dev": dev, "kind_labels": KIND_LABELS,
           "contract": {"dev": evaluate(dev, eval_contract()), "heldout": evaluate(held, eval_contract())}}
    (WEB_DATA / "report.json").write_text(json.dumps(web, sort_keys=True) + "\n", encoding="utf-8")
