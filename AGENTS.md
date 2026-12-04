# AGENTS.md

Rules for anyone, person or agent, changing this repository.

## What this is

The governance layer of an internal AI marketplace: app manifests, tiers and controls derived from them, a
gateway on every tool and model call (purpose, consent, PII, region), a registry fed by releases, the gateway,
the HR feed and scheduled evals. A simulated company measures what each design lets through.

## Invariants

1. **Code decides the tier.** Tiers and controls come from the manifest and `config/governance.yml`; nobody types a tier.
2. **The gateway decides, it never edits.** It returns allow, deny or needs-approval with reasons, and reports drift to the
   registry. Manifests change only through a release.
3. **No consent, no row.** An end user whose TC string does not grant every TCF purpose the internal purpose needs is
   removed before data reaches the app. A string that does not decode counts as no consent.
4. **Personal data is redacted before external models**, and tier 2+ apps run in EU regions only.
5. **Held-out runs once.** `gov heldout` refuses to run when `reports/heldout.lock` exists; CI fails if the held-out
   report or any decision file changes after it.
6. **Reports are generated.** `README.md` and `web/public/data/report.json` come from `gov report`; never edit them.
7. **Settings live in config**; the eval contract is `config/evals.yml`, one owner per check.
8. **Designs never read the truth.** `world/` holds the truth; `lab/sim.py` gives each design only what its checks would see.

## Commands

```bash
pip install -e ".[dev]"
pytest -q && ruff check .
gov dev && gov report && gov check
gov serve
cd web && npm ci && npm test && npm run build
```
