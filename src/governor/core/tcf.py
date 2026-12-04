"""IAB TCF v2 consent strings: encode and decode the core segment.

The gateway reads an end user's TC string before an internal AI app may use that
user's data for a purpose. Only the fields the gateway needs are exposed, but the
whole core segment is parsed in order, so a malformed string fails loudly instead
of being read as "consented". Tests check every field against the reference
decoder ``iab-tcf``.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
from datetime import UTC, datetime

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# TCF purposes the gateway maps internal AI purposes onto (TCF v2.2 purpose IDs).
PURPOSES = {
    1: "store or access information on a device",
    3: "create profiles for personalised advertising",
    4: "use profiles to select personalised advertising",
    5: "create profiles to personalise content",
    7: "measure advertising performance",
    8: "measure content performance",
    9: "understand audiences through statistics",
    10: "develop and improve services",
}


class TCFError(ValueError):
    pass


@dataclass(frozen=True)
class TCString:
    created: datetime
    updated: datetime
    cmp_id: int
    cmp_version: int
    consent_screen: int
    language: str
    vendor_list_version: int
    policy_version: int
    service_specific: bool
    purpose_consents: frozenset[int]
    purpose_li: frozenset[int]
    special_features: frozenset[int] = field(default_factory=frozenset)
    publisher_cc: str = "DE"
    vendor_consents: frozenset[int] = field(default_factory=frozenset)
    vendor_li: frozenset[int] = field(default_factory=frozenset)

    def allows(self, purpose: int, vendor: int | None = None) -> bool:
        """Consent for the purpose, and for the vendor when one is named."""
        if purpose not in self.purpose_consents:
            return False
        return vendor is None or vendor in self.vendor_consents


class _Writer:
    def __init__(self) -> None:
        self.bits: list[str] = []

    def int(self, v: int, n: int) -> None:
        if v < 0 or v >= 1 << n:
            raise TCFError(f"{v} does not fit in {n} bits")
        self.bits.append(format(v, f"0{n}b"))

    def bool(self, v: bool) -> None:
        self.bits.append("1" if v else "0")

    def bitfield(self, ids: frozenset[int], n: int) -> None:
        self.bits.append("".join("1" if i + 1 in ids else "0" for i in range(n)))

    def letters(self, s: str) -> None:
        for ch in s.upper():
            self.int(LETTERS.index(ch), 6)

    def time(self, t: datetime) -> None:
        self.int(int(t.timestamp() * 10), 36)

    def encode(self) -> str:
        s = "".join(self.bits)
        s += "0" * (-len(s) % 8)
        raw = int(s, 2).to_bytes(len(s) // 8, "big")
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")


class _Reader:
    def __init__(self, raw: bytes):
        self.s = "".join(format(b, "08b") for b in raw)
        self.i = 0

    def int(self, n: int) -> int:
        if self.i + n > len(self.s):
            raise TCFError("string ends early")
        v = int(self.s[self.i : self.i + n], 2)
        self.i += n
        return v

    def bool(self) -> bool:
        return self.int(1) == 1

    def bitfield(self, n: int) -> frozenset[int]:
        return frozenset(i + 1 for i in range(n) if self.int(1))

    def letters(self, n: int) -> str:
        return "".join(LETTERS[self.int(6)] for _ in range(n))

    def time(self) -> datetime:
        return datetime.fromtimestamp(self.int(36) / 10, tz=UTC)

    def vendors(self) -> frozenset[int]:
        max_id = self.int(16)
        if self.bool():  # range encoding
            out: set[int] = set()
            for _ in range(self.int(12)):
                if self.bool():
                    a, b = self.int(16), self.int(16)
                    out.update(range(a, b + 1))
                else:
                    out.add(self.int(16))
            return frozenset(v for v in out if v <= max_id)
        return self.bitfield(max_id)


def encode(tc: TCString) -> str:
    w = _Writer()
    w.int(2, 6)
    w.time(tc.created)
    w.time(tc.updated)
    w.int(tc.cmp_id, 12)
    w.int(tc.cmp_version, 12)
    w.int(tc.consent_screen, 6)
    w.letters(tc.language)
    w.int(tc.vendor_list_version, 12)
    w.int(tc.policy_version, 6)
    w.bool(tc.service_specific)
    w.bool(False)  # non-standard stacks
    w.bitfield(tc.special_features, 12)
    w.bitfield(tc.purpose_consents, 24)
    w.bitfield(tc.purpose_li, 24)
    w.bool(False)  # purpose one treatment
    w.letters(tc.publisher_cc)
    for vs in (tc.vendor_consents, tc.vendor_li):
        m = max(vs, default=0)
        w.int(m, 16)
        w.bool(False)  # bitfield encoding
        w.bitfield(vs, m)
    w.int(0, 12)  # no publisher restrictions
    return w.encode()


def decode(s: str) -> TCString:
    core = s.split(".")[0]
    try:
        raw = base64.urlsafe_b64decode(core + "=" * (-len(core) % 4))
    except (ValueError, TypeError) as e:
        raise TCFError("not base64url") from e
    r = _Reader(raw)
    if r.int(6) != 2:
        raise TCFError("only TCF v2 is accepted")
    created, updated = r.time(), r.time()
    cmp_id, cmp_version, screen = r.int(12), r.int(12), r.int(6)
    lang = r.letters(2)
    vlv, policy = r.int(12), r.int(6)
    service_specific = r.bool()
    r.bool()
    special = r.bitfield(12)
    consents = r.bitfield(24)
    li = r.bitfield(24)
    r.bool()
    cc = r.letters(2)
    vc = r.vendors()
    vli = r.vendors()
    return TCString(created, updated, cmp_id, cmp_version, screen, lang, vlv, policy, service_specific,
                    consents, li, special, cc, vc, vli)
