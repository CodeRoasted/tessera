"""The door's bounds over a knowledge folder (ADR-30.2.7): the trust file's `[mcp]` table sets them as
`.tessera/registries.toml`'s table of that name does for a clone (UGD-6), with the same keys and ranges, and without it
the door's defaults hold. `kb` reads the table's keys and reads no configuration; its values are held here to the
ranges the configuration's published schema declares, by the validator a clone's `[mcp]` table meets."""

from __future__ import annotations

from ..config.config import MCP_MAX_BYTES, MCP_MAX_CALLS_PER_MINUTE, MCP_MAX_RESULTS, McpPolicy, SchemaValidator, \
    load_schema
from ..kb.refusal import refused
from ..kb.trust import Trust


def mcp_policy(trust: Trust, location: str, client: str) -> McpPolicy:
    """The MCP door's policy over the knowledge folder whose trust file, read from `location`, is `trust`: it admits
    `client`, the client that started the door, and bounds its answers by the trust file's `[mcp]` values, the door's
    defaults for the keys it leaves out. A value the configuration's schema refuses is refused `E-KB-TRUST`, naming the
    key, the schema's own words for why."""
    schema = load_schema()
    node = schema["$defs"]["registries"]["properties"]["mcp"]["properties"]
    # No `[mcp]` bound's schema node states a `format`, the one check that reads a clone; so no clone's context.
    validator = SchemaValidator(schema, location, None)  # type: ignore[arg-type]
    for key, value in trust.mcp.items():
        for defect in validator.validate(node[key], value, ("mcp", key)):
            raise refused("E-KB-TRUST", location, f"mcp.{key}: {defect.message}", defect.expected, defect.found,
                          defect.next)
    return McpPolicy((client,), trust.mcp.get("max_results", MCP_MAX_RESULTS),
                     trust.mcp.get("max_bytes", MCP_MAX_BYTES),
                     trust.mcp.get("max_calls_per_minute", MCP_MAX_CALLS_PER_MINUTE))
