"""gov: run the simulated years, keep the held-out run honest, write the README."""
from __future__ import annotations

import argparse
import json
import math
import sys

from governor.paths import REPORTS, eval_contract, governance, world_config


def clean(x):
    if isinstance(x, float):
        return None if math.isinf(x) or math.isnan(x) else round(x, 5)
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    return x


def _dump(name: str, obj: dict) -> None:
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / f"{name}.json").write_text(json.dumps(clean(obj), indent=1, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="gov")
    ap.add_argument("cmd", choices=["dev", "heldout", "report", "check", "serve"])
    a = ap.parse_args(argv)
    if a.cmd in ("dev", "heldout"):
        from governor.lab import lock
        from governor.lab.study import report

        if a.cmd == "heldout" and lock.LOCK.exists():
            sys.exit("held-out already run once (reports/heldout.lock); it is not run again")
        wc = world_config()
        r = report(a.cmd, wc["seeds"][a.cmd], governance(), wc)
        _dump(a.cmd, r)
        if a.cmd == "heldout":
            lock.write()
        print(json.dumps({d: r["summary"][d]["exposure_days"] for d in r["designs"]}))
    elif a.cmd == "report":
        from governor.lab.report import write_all

        write_all()
    elif a.cmd == "check":
        from governor.lab import lock
        from governor.lab.contract import evaluate

        problems = lock.check()
        for split in ("dev", "heldout"):
            p = REPORTS / f"{split}.json"
            if p.exists():
                for r in evaluate(json.loads(p.read_text()), eval_contract()):
                    if not r["passed"]:
                        problems.append(f"{split}: {r['id']} failed ({r['value']})")
        for p in problems:
            print("FAIL", p)
        sys.exit(1 if problems else 0)
    elif a.cmd == "serve":
        import uvicorn

        from governor.api import create_app

        uvicorn.run(create_app(), host="127.0.0.1", port=8760)


if __name__ == "__main__":
    main()
