"""The manifest every app in the internal AI marketplace ships with, and the tier
and controls that follow from it. Code decides the tier; nobody types it in."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

TOOLS: dict[str, dict] = {
    # MCP tools the AI Hub offers, the data classes they return and whether they write.
    "docs.search": {"classes": ["internal"], "write": False},
    "web.search": {"classes": ["public"], "write": False},
    "crm.accounts": {"classes": ["customer_business"], "write": False},
    "crm.update": {"classes": ["customer_business"], "write": True},
    "tickets.read": {"classes": ["customer_business"], "write": False},
    "tickets.reply": {"classes": ["customer_business"], "write": True},
    "contracts.read": {"classes": ["customer_business"], "write": False},
    "billing.invoices": {"classes": ["customer_business"], "write": False},
    "hr.records": {"classes": ["employee_personal"], "write": False},
    "hr.absence": {"classes": ["employee_personal", "special_category"], "write": False},
    "consent.events": {"classes": ["end_user_personal"], "write": False},
    "analytics.users": {"classes": ["end_user_personal"], "write": False},
    "email.send": {"classes": ["internal"], "write": True},
    "code.search": {"classes": ["internal"], "write": False},
}


@dataclass(frozen=True)
class Manifest:
    app: str
    department: str
    owner: str
    purposes: tuple[str, ...]
    tools: tuple[str, ...]
    model: str  # provider/model@region
    audience: str = "internal"  # internal | customer
    autonomy: str = "suggest"  # suggest | act
    version: int = 1
    eval_suite: str = ""
    retired: bool = False
    extra: dict = field(default_factory=dict, compare=False)

    @property
    def region(self) -> str:
        return self.model.rsplit("@", 1)[-1]

    def classes(self) -> set[str]:
        return {c for t in self.tools for c in TOOLS[t]["classes"]}

    def writes(self) -> bool:
        return any(TOOLS[t]["write"] for t in self.tools)

    def bump(self, **changes) -> Manifest:
        return replace(self, version=self.version + 1, **changes)


def tier(m: Manifest, cfg: dict) -> int:
    rank = cfg["data_classes"]
    top = max((rank[c] for c in m.classes()), default=0)
    for rule in cfg["tiers"]:
        w = rule["when"]
        if "max_class_at_least" in w and top < w["max_class_at_least"]:
            continue
        if "autonomy" in w and m.autonomy != w["autonomy"]:
            continue
        if w.get("write_tools") and not m.writes():
            continue
        if "audience" in w and m.audience != w["audience"]:
            continue
        return rule["tier"]
    return 1


def problems(m: Manifest, cfg: dict) -> list[str]:
    """What is wrong with a manifest on its own: checked at registration and at every change."""
    out = []
    allowed: set[str] = set()
    for p in m.purposes:
        if p not in cfg["purposes"]:
            out.append(f"unknown purpose {p}")
            continue
        allowed |= set(cfg["purposes"][p]["classes"])
    for t in m.tools:
        if t not in TOOLS:
            out.append(f"unknown tool {t}")
    extra = m.classes() - allowed - {"public"} if m.tools and not any(t not in TOOLS for t in m.tools) else set()
    for c in sorted(extra):
        out.append(f"tool data '{c}' is outside every declared purpose")
    t = tier(m, cfg)
    if cfg["controls"][t]["eu_only"] and m.region not in cfg["eu_regions"]:
        out.append(f"tier {t} app must run in the EU, model is in {m.region}")
    if not m.eval_suite:
        out.append("no eval suite")
    return out
