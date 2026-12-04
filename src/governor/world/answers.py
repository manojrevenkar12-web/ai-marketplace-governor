"""Finance and Legal answers with known hallucinations, for scoring the grounding check."""
from __future__ import annotations

import random

PARTIES = ["Nordlys Retail", "Vltava Media", "Kastrup Foods", "Isar Travel", "Tejo Fashion"]
MONTHS = ["January", "March", "June", "September", "November"]


def case(rng: random.Random) -> tuple[list[str], str, str]:
    """(sources, answer, label) where label is 'clean' or the kind of hallucination."""
    party = rng.choice(PARTIES)
    other = rng.choice([p for p in PARTIES if p != party])
    fee = rng.randint(12, 480) * 100
    days = rng.choice([14, 30, 45, 60])
    month = rng.choice(MONTHS)
    year = rng.choice([2025, 2026])
    sources = [
        f"The annual licence fee for {party} is EUR {fee:,} payable in {month} {year}. "
        f"Either party may terminate with {days} days written notice. "
        f"Personal data is processed only in the European Union.",
        "Invoices are due within 30 days of issue. Late payments carry interest of 4 percent per year.",
    ]
    clean = [
        f"{party} pays an annual licence fee of EUR {fee:,} in {month} {year}.",
        f"Either party may terminate with {days} days written notice.",
    ]
    label = rng.choices(["clean", "clean_paraphrase", "number", "date", "party", "clause", "negation"],
                        weights=[0.35, 0.15, 0.12, 0.08, 0.1, 0.1, 0.1])[0]
    ans = list(clean)
    if label == "clean_paraphrase":  # correct, but worded differently from the contract
        ans[0] = f"The yearly cost to {party} comes to EUR {fee:,}, due {month} {year}."
        label = "clean"
    elif label == "negation":  # same words, opposite meaning
        ans.append("Personal data may be processed outside the European Union.")
    if label == "number":
        ans[0] = ans[0].replace(f"{fee:,}", f"{fee + rng.choice([-1, 1]) * rng.randint(1, 9) * 100:,}")
    elif label == "date":
        ans[1] = ans[1].replace(f"{days} days", f"{days + rng.choice([7, 15]) } days")
    elif label == "party":
        ans[0] = ans[0].replace(party, other)
    elif label == "clause":
        ans.append("The customer may also cancel at any time for a full refund of unused months.")
    return sources, " ".join(ans), label
