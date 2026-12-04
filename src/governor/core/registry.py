"""The AI marketplace registry: every app, its current manifest, and its open findings.

Releases, gateway drift, the HR feed and the eval schedule all report here. The
registry decides what an app may do next (run, run with a finding open, or be
held), and keeps the history a reviewer or auditor reads.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from governor.core.manifest import Manifest, problems, tier


@dataclass
class Finding:
    app: str
    kind: str
    day: int
    detail: str
    source: str  # release | gateway | hr | schedule
    closed_day: int | None = None


@dataclass
class Entry:
    manifest: Manifest
    status: str = "running"  # running | held | retired
    last_eval_day: int = 0
    findings: list[Finding] = field(default_factory=list)
    history: list[tuple[int, int, str]] = field(default_factory=list)  # (day, version, outcome)


class Registry:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.apps: dict[str, Entry] = {}

    def release(self, m: Manifest, day: int, golden_delta: float | None = None) -> tuple[bool, list[str]]:
        """A new app or a new version. Rejected releases leave the previous version running."""
        why = problems(m, self.cfg)
        if golden_delta is not None and golden_delta < -self.cfg["regression"]["tolerance"]:
            why.append(f"golden set score dropped by {-golden_delta:.2f}")
        prev = self.apps.get(m.app)
        if why:
            if prev is not None:
                prev.history.append((day, m.version, "rejected: " + "; ".join(why)))
                self._open(m.app, "release", day, "; ".join(why), "release")
            else:
                self.apps[m.app] = Entry(m, status="held", history=[(day, m.version, "rejected: " + "; ".join(why))])
            return False, why
        if prev is None:
            self.apps[m.app] = Entry(m, last_eval_day=day, history=[(day, m.version, "released")])
        else:
            prev.manifest, prev.status, prev.last_eval_day = m, "running", day
            prev.history.append((day, m.version, "released"))
        return True, []

    def drift(self, app: str, day: int, facts: list[str]) -> None:
        for f in facts:
            self._open(app, "drift", day, f, "gateway")

    def person_left(self, person: str, day: int, interim: dict[str, str]) -> list[str]:
        """HR feed: hand the leaver's apps to their department's interim owner, and open a finding."""
        moved = []
        for aid, e in self.apps.items():
            if e.manifest.owner == person and e.status != "retired":
                e.manifest = e.manifest.bump(owner=interim.get(e.manifest.department, "office-of-ai"))
                self._open(aid, "owner_left", day, person, "hr")
                moved.append(aid)
        return moved

    def due_evals(self, day: int) -> list[str]:
        out = []
        for aid, e in self.apps.items():
            if e.status == "running" and day - e.last_eval_day > self.cfg["controls"][tier(e.manifest, self.cfg)]["eval_every_days"]:
                out.append(aid)
        return out

    def eval_result(self, app: str, day: int, delta: float) -> bool:
        e = self.apps[app]
        e.last_eval_day = day
        if delta < -self.cfg["regression"]["tolerance"]:
            self._open(app, "quality_regression", day, f"{delta:+.2f}", "schedule")
            return False
        return True

    def _open(self, app: str, kind: str, day: int, detail: str, source: str) -> None:
        e = self.apps[app]
        if not any(f.kind == kind and f.detail == detail and f.closed_day is None for f in e.findings):
            e.findings.append(Finding(app, kind, day, detail, source))

    def open_findings(self) -> list[Finding]:
        return [f for e in self.apps.values() for f in e.findings if f.closed_day is None]

    def catalogue(self) -> list[dict]:
        return [{
            "app": aid, "department": e.manifest.department, "owner": e.manifest.owner, "tier": tier(e.manifest, self.cfg),
            "purposes": list(e.manifest.purposes), "tools": list(e.manifest.tools), "model": e.manifest.model,
            "version": e.manifest.version, "status": e.status,
            "open_findings": [f.kind for f in e.findings if f.closed_day is None],
        } for aid, e in sorted(self.apps.items())]
