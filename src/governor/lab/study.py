"""One split's report: the designs over the simulated years, and the real components measured."""
from __future__ import annotations

import random
from collections import Counter
from datetime import UTC, datetime, timedelta

from governor.core.grounding import hallucinated
from governor.core.tcf import TCString, decode, encode
from governor.lab.sim import DESIGNS, LABELS, gateway_probe, run, summarise
from governor.world.answers import case


def _text(x) -> str:
    return x.decode() if isinstance(x, bytes) else str(x)


def tcf_agreement(n: int = 2000, seed: int = 0) -> dict:
    """Encode random consent strings, decode them with ours and with the reference library (iab-tcf)."""
    import iab_tcf

    rng = random.Random(seed)
    same = 0
    for _ in range(n):
        t = datetime(2025, 1, 1, tzinfo=UTC) + timedelta(seconds=rng.randrange(10**7))
        tc = TCString(t, t, rng.randrange(1, 4000), rng.randrange(1, 50), rng.randrange(1, 9), rng.choice(["EN", "DE", "DA", "CS"]),
                      rng.randrange(1, 300), 4, rng.random() < 0.5,
                      frozenset(p for p in range(1, 25) if rng.random() < 0.5), frozenset(p for p in range(1, 25) if rng.random() < 0.3),
                      frozenset(p for p in range(1, 13) if rng.random() < 0.2), rng.choice(["DE", "DK", "CZ"]),
                      frozenset(v for v in range(1, rng.randrange(2, 900)) if rng.random() < 0.3), frozenset())
        s = encode(tc)
        ours = decode(s)
        ref = iab_tcf.decode_v2(s)
        ref_p = frozenset(k for k, v in ref.purposes_consent.items() if v)
        ref_v = frozenset(k for k, v in ref.consented_vendors.items() if v)
        same += (ours.purpose_consents == ref_p == tc.purpose_consents and ours.vendor_consents == ref_v == tc.vendor_consents
                 and ours.cmp_id == ref.cmp_id and ours.language == _text(ref.consent_language))
    return {"strings": n, "agree": same}


def grounding_scores(n: int = 2000, seed: int = 1) -> dict:
    rng = random.Random(seed)
    by = Counter()
    tp = fp = fn = tn = 0
    for _ in range(n):
        s, a, label = case(rng)
        h = hallucinated(a, s)
        by[(label, h)] += 1
        if label == "clean":
            fp += h
            tn += not h
        else:
            tp += h
            fn += not h
    caught = {lab: by[(lab, True)] / max(1, by[(lab, True)] + by[(lab, False)]) for lab in ("number", "date", "party", "clause", "negation")}
    return {"answers": n, "precision": tp / max(1, tp + fp), "recall": tp / max(1, tp + fn),
            "false_flag_rate": fp / max(1, fp + tn), "caught_by_kind": caught}


def report(split: str, seeds: list[int], cfg: dict, wc: dict) -> dict:
    runs = run(seeds, cfg, wc)
    summary = summarise(runs)
    pii = {"items_per_prompt": sum(r["pii"]["items_per_prompt"] for r in runs) / len(runs),
           "miss_rate": sum(r["pii"]["miss_rate"] for r in runs) / len(runs),
           "false_hits_per_prompt": sum(r["pii"]["false_hits_per_prompt"] for r in runs) / len(runs),
           "missed_kinds": dict(sum((Counter(r["pii"]["missed_kinds"]) for r in runs), Counter()))}
    return {
        "split": split,
        "seeds": seeds,
        "apps": sum(r["apps"] for r in runs),
        "issues": sum(r["issues"] for r in runs),
        "issue_kinds": dict(sum((Counter(r["issue_kinds"]) for r in runs), Counter())),
        "tiers": dict(sum((Counter({str(k): v for k, v in r["tiers"].items()}) for r in runs), Counter())),
        "labels": LABELS,
        "designs": list(DESIGNS),
        "summary": summary,
        "per_seed": [{"seed": r["seed"], **{d: {k: r["designs"][d][k] for k in ("exposure_days", "never_caught", "issues")} for d in DESIGNS}} for r in runs],
        "consent_drop_share": runs[0]["consent_drop_share"],
        "pii": pii,
        "grounding": grounding_scores(),
        "tcf": tcf_agreement(),
        "gateway": gateway_probe(cfg),
    }
