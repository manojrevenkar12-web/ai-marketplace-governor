from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
REPORTS = ROOT / "reports"
WEB_DATA = ROOT / "web" / "public" / "data"


def governance() -> dict:
    return yaml.safe_load((CONFIG / "governance.yml").read_text(encoding="utf-8"))


def world_config() -> dict:
    return yaml.safe_load((CONFIG / "world.yml").read_text(encoding="utf-8"))


def eval_contract() -> dict:
    return yaml.safe_load((CONFIG / "evals.yml").read_text(encoding="utf-8"))
