"""Check a report against config/evals.yml."""
from __future__ import annotations


def _component(r: dict, path: list[str]) -> float:
    head, field = path
    if head == "tcf" and field == "agree_share":
        return r["tcf"]["agree"] / r["tcf"]["strings"]
    if head == "grounding" and field == "false_flag_share":
        return r["grounding"]["false_flag_rate"]
    return r[head][field]


def evaluate(r: dict, contract: dict) -> list[dict]:
    out = []
    s = r["summary"]
    for c in contract["checks"]:
        if "ratio" in c:
            (a, fa), (b, fb) = c["ratio"]
            v = s[a][fa] / s[b][fb] if s[b][fb] else 0.0
        elif "value" in c:
            v = s[c["value"][0]][c["value"][1]]
        else:
            v = _component(r, c["component"])
        ok = (v <= c["max"]) if "max" in c else (v >= c["min"])
        out.append({"id": c["id"], "owner": c["owner"], "claim": c["claim"], "value": v, "passed": bool(ok)})
    return out
