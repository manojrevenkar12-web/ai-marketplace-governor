# 0002: Enforce at the MCP tool call, not in each app

Most exposure under a review-based process lives at runtime: tools an app calls without declaring them, new
purposes, providers changing region. Only the place every call passes through sees those. The Hub's MCP
endpoint puts the gateway in front of every tool call and reports what it sees to the registry.
