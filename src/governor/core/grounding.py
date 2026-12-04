"""Flag answer sentences the sources do not support.

A department app's answer is split into sentences. A sentence is supported when
one source sentence shares enough of its content words and contains every number,
date and capitalised name the answer sentence states. This catches the
hallucinations that hurt most in Finance and Legal answers: a changed amount, a
wrong date, a swapped party, a clause that is not in the contract.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

SENT = re.compile(r"(?<=[.!?])\s+")
NUM = re.compile(r"\d[\d.,]*\d|\d")
NAME = re.compile(r"\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)*\b")
WORD = re.compile(r"[a-z]{3,}")
STOP = {"the", "and", "for", "with", "that", "this", "are", "was", "will", "from", "has", "have", "per", "its", "their", "which"}


@dataclass(frozen=True)
class Verdict:
    sentence: str
    supported: bool
    reason: str


def _facts(s: str) -> tuple[set[str], set[str], set[str]]:
    nums = {n.replace(",", "").rstrip(".") for n in NUM.findall(s)}
    names = {n for n in NAME.findall(s) if n.split()[0] not in ("The", "A", "An", "It", "This", "Under", "Each", "If")}
    words = {w for w in WORD.findall(s.lower()) if w not in STOP}
    return nums, names, words


def check(answer: str, sources: list[str], min_overlap: float = 0.5) -> list[Verdict]:
    src_sents = [x for s in sources for x in SENT.split(s) if x.strip()]
    facts = [_facts(x) for x in src_sents]
    out = []
    for sent in (x for x in SENT.split(answer) if x.strip()):
        nums, names, words = _facts(sent)
        best, reason = False, "no source sentence covers it"
        for (snums, snames, swords) in facts:
            if not words:
                best = True
                break
            overlap = len(words & swords) / len(words)
            if overlap < min_overlap:
                continue
            if not nums <= snums:
                reason = "a number is not in the source"
                continue
            if not names <= snames:
                reason = "a name is not in the source"
                continue
            best = True
            break
        out.append(Verdict(sent, best, "" if best else reason))
    return out


def hallucinated(answer: str, sources: list[str]) -> bool:
    return any(not v.supported for v in check(answer, sources))
