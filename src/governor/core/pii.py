"""Find and redact personal data before a prompt leaves for an external model.

Patterns are paired with checks that cut false positives: IBANs must pass the
mod-97 check, card numbers the Luhn check, and Danish CPR numbers must hold a
real date. Names are not detected (see the README's limits).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

KINDS = ("email", "phone", "iban", "card", "cpr", "ipv4")

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"(?<![\w+])\+(?:45|49|420|351|1|44)[ \-]?\d(?:[ \-]?\d){6,11}\b")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b")
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
CPR = re.compile(r"\b(\d{2})(\d{2})(\d{2})-?(\d{4})\b")
IPV4 = re.compile(r"\b(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}\b")


@dataclass(frozen=True)
class Hit:
    kind: str
    start: int
    end: int


def _iban_ok(s: str) -> bool:
    s = s.replace(" ", "")
    if not 15 <= len(s) <= 34:
        return False
    moved = s[4:] + s[:4]
    digits = "".join(str(int(c, 36)) for c in moved)
    return int(digits) % 97 == 1


def _luhn_ok(s: str) -> bool:
    d = [int(c) for c in s if c.isdigit()]
    if not 13 <= len(d) <= 19:
        return False
    total = 0
    for i, x in enumerate(reversed(d)):
        if i % 2:
            x *= 2
            if x > 9:
                x -= 9
        total += x
    return total % 10 == 0


def _cpr_ok(m: re.Match) -> bool:
    dd, mm, yy = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        date(1900 + yy, mm, dd)
    except ValueError:
        return False
    return True


def find(text: str) -> list[Hit]:
    hits: list[Hit] = []
    taken: list[tuple[int, int]] = []

    def add(kind: str, a: int, b: int) -> None:
        if any(a < y and x < b for x, y in taken):
            return
        taken.append((a, b))
        hits.append(Hit(kind, a, b))

    for m in EMAIL.finditer(text):
        add("email", m.start(), m.end())
    for m in IBAN.finditer(text):
        if _iban_ok(m.group()):
            add("iban", m.start(), m.end())
    for m in CARD.finditer(text):
        if _luhn_ok(m.group()):
            add("card", m.start(), m.end())
    for m in PHONE.finditer(text):
        add("phone", m.start(), m.end())
    for m in CPR.finditer(text):
        if _cpr_ok(m):
            add("cpr", m.start(), m.end())
    for m in IPV4.finditer(text):
        add("ipv4", m.start(), m.end())
    return sorted(hits, key=lambda h: h.start)


def redact(text: str) -> tuple[str, list[Hit]]:
    hits = find(text)
    out, last = [], 0
    for h in hits:
        out.append(text[last : h.start])
        out.append(f"[{h.kind.upper()}]")
        last = h.end
    out.append(text[last:])
    return "".join(out), hits
