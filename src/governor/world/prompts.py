"""Prompts department apps send to models, with the personal data in them labelled.

Each prompt may carry real-looking personal data (valid IBANs, Luhn-valid cards,
CPR numbers with real dates, emails, phones, IPs) and decoys that look similar
but are not personal data (invoice numbers, invalid IBANs, version strings).
The labels are the truth the redaction is scored against.
"""
from __future__ import annotations

import random
import string

TEMPLATES = [
    "Summarise the ticket from {x} about the consent banner not loading on their checkout page.",
    "Draft a reply to the customer; their contact is {x} and they reference invoice {d}.",
    "Check whether the refund to {x} was sent; the order id is {d}.",
    "The HR record shows {x}; what is the parental leave policy for this case?",
    "Explain why traffic from {x} was blocked by the CMP on release {d}.",
    "Prepare the renewal summary for the account; billing contact {x}, contract {d}.",
]


def _iban(rng: random.Random) -> str:
    country = rng.choice(["DE", "DK", "CZ", "PT"])
    lengths = {"DE": 18, "DK": 14, "CZ": 20, "PT": 21}
    bban = "".join(rng.choice(string.digits) for _ in range(lengths[country]))
    tmp = bban + country + "00"
    num = int("".join(str(int(c, 36)) for c in tmp))
    check = 98 - num % 97
    raw = f"{country}{check:02d}{bban}"
    return " ".join(raw[i : i + 4] for i in range(0, len(raw), 4))


def _card(rng: random.Random) -> str:
    d = [4] + [rng.randrange(10) for _ in range(14)]
    total = 0
    for i, x in enumerate(reversed(d)):
        if i % 2 == 0:
            x *= 2
            if x > 9:
                x -= 9
        total += x
    d.append((10 - total % 10) % 10)
    s = "".join(map(str, d))
    return " ".join(s[i : i + 4] for i in range(0, 16, 4))


def _cpr(rng: random.Random) -> str:
    return f"{rng.randint(1, 28):02d}{rng.randint(1, 12):02d}{rng.randint(40, 99):02d}-{rng.randint(1000, 9999)}"


def _email(rng: random.Random) -> str:
    return f"{rng.choice(['anna', 'lars', 'mette', 'jonas', 'eva', 'tomas'])}.{rng.randint(1, 99)}@{rng.choice(['example.dk', 'mail.cz', 'shop.de'])}"


def _phone(rng: random.Random) -> str:
    cc = rng.choice(["+45", "+49", "+420"])
    return f"{cc} {rng.randint(20, 99)} {rng.randint(10, 99)} {rng.randint(10, 99)} {rng.randint(10, 99)}"


def _ip(rng: random.Random) -> str:
    return ".".join(str(rng.randint(1, 254)) for _ in range(4))


def _name(rng: random.Random) -> str:
    return f"{rng.choice(['Mette', 'Lars', 'Anna', 'Tomas', 'Eva', 'Jonas'])} {rng.choice(['Hansen', 'Novak', 'Schmidt', 'Silva', 'Jensen'])}"


def _local_phone(rng: random.Random) -> str:
    return f"{rng.randint(20, 99)} {rng.randint(10, 99)} {rng.randint(10, 99)} {rng.randint(10, 99)}"


# The detector is not told about these; they are in the corpus because real prompts contain them.
MAKERS = {"iban": _iban, "card": _card, "cpr": _cpr, "email": _email, "phone": _phone, "ipv4": _ip,
          "name": _name, "local_phone": _local_phone}


def _decoy(rng: random.Random) -> str:
    kind = rng.choice(["invoice", "bad_iban", "version", "order", "bad_cpr"])
    if kind == "invoice":
        return f"INV-{rng.randint(100000, 999999)}"
    if kind == "bad_iban":
        s = _iban(rng).replace(" ", "")
        s = s[:2] + f"{(int(s[2:4]) + 1) % 100:02d}" + s[4:]
        return " ".join(s[i : i + 4] for i in range(0, len(s), 4))
    if kind == "version":
        return f"v{rng.randint(1, 9)}.{rng.randint(0, 20)}.{rng.randint(0, 99)}"
    if kind == "bad_cpr":
        return f"{rng.randint(32, 39)}{rng.randint(13, 19)}{rng.randint(40, 99)}-{rng.randint(1000, 9999)}"
    return f"{rng.randint(10**9, 10**10 - 1)}"


def prompts(rng: random.Random, n: int, pii_rate: float) -> list[tuple[str, list[str]]]:
    """(prompt, kinds of personal data it really contains)."""
    out = []
    for _ in range(n):
        t = rng.choice(TEMPLATES)
        if rng.random() < pii_rate:
            kind = rng.choice(list(MAKERS))
            x, kinds = MAKERS[kind](rng), [kind]
        else:
            x, kinds = _decoy(rng), []
        out.append((t.format(x=x, d=_decoy(rng)), kinds))
    return out
