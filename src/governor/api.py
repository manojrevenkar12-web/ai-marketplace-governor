"""HTTP API of the gateway and registry: what department apps and the console call."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from governor.core.gateway import Call, decide
from governor.core.registry import Registry
from governor.paths import governance, world_config
from governor.world.company import build


class CallIn(BaseModel):
    app: str
    purpose: str
    kind: str = "tool"
    tool: str = ""
    text: str = ""
    users: list[tuple[str, str]] = []
    approved: bool = False


def create_app(seed: int = 1) -> FastAPI:
    cfg, wc = governance(), world_config()
    world = build(seed, cfg, 30, wc["start_apps"], 0, wc["headcount"])
    reg = Registry(cfg)
    for day, _aid, m, _ in world.deploys:
        reg.release(m, day)
    api = FastAPI(title="ai-marketplace-governor")

    @api.get("/v1/apps")
    def apps() -> list[dict]:
        return reg.catalogue()

    @api.post("/v1/decide")
    def post_decide(c: CallIn) -> dict:
        e = reg.apps.get(c.app)
        if e is None:
            raise HTTPException(404, f"unknown app {c.app}")
        d = decide(e.manifest, Call(c.app, c.purpose, c.kind, c.tool, c.text, tuple(map(tuple, c.users)), c.approved), cfg)
        if d.drift:
            reg.drift(c.app, 0, d.drift)
        return {"action": d.action, "reasons": d.reasons, "text": d.text, "redacted": d.redacted,
                "users_kept": list(d.users_kept), "users_dropped": d.users_dropped}

    @api.get("/v1/findings")
    def findings() -> list[dict]:
        return [f.__dict__ for f in reg.open_findings()]

    return api
