"""The decision on every tool call and model call an app makes.

The gateway sits where MCP tool calls and model calls leave an app. It checks the
call against the app's manifest and the end user's consent, and returns one
decision with its reasons. It never edits a manifest; drift it sees is reported
to the registry, where a person decides.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from governor.core import pii
from governor.core.manifest import TOOLS, Manifest, tier
from governor.core.tcf import TCFError, decode


@dataclass(frozen=True)
class Call:
    app: str
    purpose: str
    kind: str  # tool | model
    tool: str = ""
    text: str = ""  # prompt text for model calls
    users: tuple[tuple[str, str], ...] = ()  # (user id, TC string) for end-user data
    approved: bool = False  # a person approved this write


@dataclass
class Decision:
    action: str  # allow | deny | needs_approval
    reasons: list[str] = field(default_factory=list)
    text: str = ""  # prompt after redaction
    redacted: int = 0
    users_kept: tuple[str, ...] = ()
    users_dropped: int = 0
    route: str = ""
    drift: list[str] = field(default_factory=list)  # facts the registry should hear about


def decide(m: Manifest, call: Call, cfg: dict, external_model: bool = True) -> Decision:
    d = Decision("allow")
    if m.retired:
        return Decision("deny", ["app is retired"])
    if call.purpose not in m.purposes:
        d.drift.append(f"undeclared purpose {call.purpose}")
        return Decision("deny", [f"purpose '{call.purpose}' is not declared"], drift=d.drift)
    pconf = cfg["purposes"][call.purpose]
    controls = cfg["controls"][tier(m, cfg)]
    if call.kind == "tool":
        if call.tool not in m.tools:
            d.drift.append(f"undeclared tool {call.tool}")
            return Decision("deny", [f"tool '{call.tool}' is not in the manifest"], drift=d.drift)
        spec = TOOLS[call.tool]
        outside = set(spec["classes"]) - set(pconf["classes"]) - {"public"}
        if outside:
            return Decision("deny", [f"purpose '{call.purpose}' may not use {', '.join(sorted(outside))}"])
        if spec["write"] and controls["approval_for_writes"] and not call.approved:
            return Decision("needs_approval", ["write tool in a tier that needs a person's approval"])
        if "end_user_personal" in spec["classes"]:
            kept, dropped = [], 0
            for uid, tc in call.users:
                try:
                    s = decode(tc)
                except TCFError:
                    dropped += 1
                    continue
                if all(s.allows(p) for p in pconf["tcf"]):
                    kept.append(uid)
                else:
                    dropped += 1
            d.users_kept, d.users_dropped = tuple(kept), dropped
            if dropped:
                d.reasons.append(f"{dropped} end users without consent for TCF purposes {pconf['tcf']} removed")
        return d
    # model call
    d.route = m.model
    if external_model:
        d.text, hits = pii.redact(call.text)
        d.redacted = len(hits)
        if hits:
            d.reasons.append(f"{len(hits)} personal data items redacted")
    else:
        d.text = call.text
    if controls["eu_only"] and m.region not in cfg["eu_regions"]:
        d.drift.append(f"model region {m.region}")
        return Decision("deny", [f"tier needs an EU model; {m.model} is not"], drift=d.drift)
    return d
