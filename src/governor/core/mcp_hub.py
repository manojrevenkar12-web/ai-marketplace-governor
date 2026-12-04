"""The AI Hub's MCP endpoint with the gateway in front of every tool.

Apps and Claude connectors call ``use_tool`` instead of reaching a backend MCP
server directly. The gateway decides; only an allowed call reaches the backend,
and end users without consent for the purpose are removed before any row comes
back. Drift the gateway sees is reported to the registry.
"""
from __future__ import annotations

from collections.abc import Callable

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from governor.core.gateway import Call, decide
from governor.core.registry import Registry


def server(registry: Registry, backends: dict[str, Callable[..., list[dict]]], consent: dict[str, str],
           cfg: dict, today: Callable[[], int] = lambda: 0) -> MCPServer:
    s = MCPServer("ai_hub")

    @s.tool()
    def catalogue() -> list[dict]:
        """Apps in the internal AI marketplace: tier, purposes, tools, model, open findings."""
        return registry.catalogue()

    @s.tool()
    def use_tool(app: str, purpose: str, tool: str, user_ids: list[str] | None = None, approved: bool = False) -> dict:
        """Call a Hub tool on behalf of an app, for a declared purpose."""
        e = registry.apps.get(app)
        if e is None or e.status != "running":
            raise ToolError(f"app '{app}' is not running in the marketplace")
        users = tuple((u, consent.get(u, "")) for u in (user_ids or []))
        d = decide(e.manifest, Call(app, purpose, "tool", tool=tool, users=users, approved=approved), cfg)
        if d.drift:
            registry.drift(app, today(), d.drift)
        if d.action != "allow":
            raise ToolError(f"{d.action}: {'; '.join(d.reasons)}")
        rows = backends[tool](list(d.users_kept)) if users else backends[tool]([])
        return {"rows": rows, "notes": d.reasons}

    return s
