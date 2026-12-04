"""Registry, MCP hub, API, the simulation and the committed reports."""
import json
import logging
import subprocess
import sys

import anyio
import pytest
from fastapi.testclient import TestClient
from mcp.client.client import Client

from governor.core.mcp_hub import server
from governor.core.registry import Registry
from governor.lab import lock
from governor.lab.contract import evaluate
from governor.lab.sim import DESIGNS, run
from governor.paths import REPORTS, ROOT, eval_contract, governance, world_config
from tests.test_core import app, tc

CFG = governance()


def test_registry_rejects_bad_releases_and_keeps_the_old_version():
    r = Registry(CFG)
    assert r.release(app(), 0) == (True, [])
    ok, why = r.release(app(version=2, tools=("analytics.users", "hr.records")), 5)
    assert not ok and r.apps["mkt-001"].manifest.version == 1 and r.open_findings()[0].kind == "release"
    ok, why = r.release(app(version=3), 6, golden_delta=-0.08)
    assert not ok and "golden set" in why[-1]


def test_hr_feed_hands_apps_to_an_interim_owner():
    r = Registry(CFG)
    r.release(app(), 0)
    assert r.person_left("p001", 40, {"Marketing": "p050"}) == ["mkt-001"]
    assert r.apps["mkt-001"].manifest.owner == "p050"
    assert r.due_evals(20) == [] and r.due_evals(31) == ["mkt-001"]


def test_mcp_hub_filters_consent_and_refuses_undeclared_tools():
    logging.getLogger("mcp").setLevel(logging.CRITICAL)
    r = Registry(CFG)
    r.release(app(), 0)
    consent = {"u1": tc({7, 9}), "u2": tc({7})}
    srv = server(r, {"analytics.users": lambda ids: [{"user": u} for u in ids], "hr.records": lambda ids: []}, consent, CFG)

    async def go():
        async with Client(srv) as c:
            ok = await c.call_tool("use_tool", {"app": "mkt-001", "purpose": "campaign_measurement", "tool": "analytics.users", "user_ids": ["u1", "u2"]})
            bad = await c.call_tool("use_tool", {"app": "mkt-001", "purpose": "campaign_measurement", "tool": "hr.records"})
            return json.loads(ok.content[0].text), bad.is_error

    ok, bad = anyio.run(go)
    assert ok["rows"] == [{"user": "u1"}] and bad
    assert r.open_findings()[0].detail == "undeclared tool hr.records"


def test_api_decides_and_lists_apps():
    c = TestClient(__import__("governor.api", fromlist=["create_app"]).create_app())
    apps = c.get("/v1/apps").json()
    assert len(apps) >= 30
    a = apps[0]
    r = c.post("/v1/decide", json={"app": a["app"], "purpose": a["purposes"][0], "kind": "model", "text": "call +45 20 30 40 50"}).json()
    assert r["action"] in ("allow", "deny")
    assert c.post("/v1/decide", json={"app": "nope", "purpose": "x"}).status_code == 404


def test_simulation_is_deterministic_and_the_governor_cuts_exposure():
    wc = world_config()
    a, b = run([7], CFG, wc), run([7], CFG, wc)
    assert a == b
    d = a[0]["designs"]
    assert set(d) == set(DESIGNS)
    assert d["governor"]["exposure_days"] < d["deploy_gate"]["exposure_days"] < d["quarterly_review"]["exposure_days"]
    assert d["governor"]["end_user_rows_without_consent"] == 0 < d["quarterly_review"]["end_user_rows_without_consent"]


@pytest.mark.parametrize("split", ["dev", "heldout"])
def test_contract_holds(split):
    p = REPORTS / f"{split}.json"
    if not p.exists():
        pytest.skip("no report yet")
    for r in evaluate(json.loads(p.read_text()), eval_contract()):
        assert r["passed"], r


def test_heldout_lock_is_intact():
    assert lock.check() == []


def test_readme_is_generated_not_edited():
    if not (ROOT / "README.md").exists():
        pytest.skip("no README yet")
    before = (ROOT / "README.md").read_text()
    subprocess.run([sys.executable, "-m", "governor.cli", "report"], cwd=ROOT, check=True, env={"PYTHONPATH": str(ROOT / "src")})
    assert (ROOT / "README.md").read_text() == before
