"""The door's bounds over a knowledge folder (ADR-30.2.7): the trust file's `[mcp]` values are held to the ranges a
clone's `[mcp]` table meets, read from the configuration's published schema, refused `E-KB-TRUST` naming the key; the
policy admits the client that started the door, and the door's defaults hold for every key the table leaves out."""

from __future__ import annotations

import pytest

from tessr.config.config import MCP_MAX_BYTES, MCP_MAX_CALLS_PER_MINUTE, MCP_MAX_RESULTS, McpPolicy, load_schema
from tessr.engine.kbtrust import mcp_policy
from tessr.foundation.errors import TesseraError
from tessr.kb.trust import MCP, load

LOCATION = "kb/trust.toml"


def trust(mcp: str):
    return load(f"schema = 1\n\n[mcp]\n{mcp}".encode(), LOCATION)


def test_the_tables_keys_are_the_configurations_mcp_keys_but_clients_and_none_reads_a_clone():
    node = load_schema()["$defs"]["registries"]["properties"]["mcp"]["properties"]
    assert set(node) - {"clients"} == set(MCP), (sorted(node), MCP)
    assert all("format" not in node[key] for key in MCP), {key: node[key] for key in MCP}


def test_the_policy_admits_the_client_with_the_tables_bounds_and_the_defaults_for_the_rest():
    assert mcp_policy(trust("max_results = 50\nmax_bytes = 65536\n"), LOCATION, "claude-code") == \
        McpPolicy(("claude-code",), 50, 65536, MCP_MAX_CALLS_PER_MINUTE)
    assert mcp_policy(load(b"schema = 1\n", LOCATION), LOCATION, "codex") == \
        McpPolicy(("codex",), MCP_MAX_RESULTS, MCP_MAX_BYTES, MCP_MAX_CALLS_PER_MINUTE)


@pytest.mark.parametrize(("mcp", "said", "expected"), [
    ("max_results = 1001\n", "mcp.max_results: value too large", "an integer <= 1000"),
    ("max_results = 0\n", "mcp.max_results: value too small", "an integer >= 1"),
    ("max_bytes = 4095\n", "mcp.max_bytes: value too small", "an integer >= 4096"),
    ("max_bytes = 1048577\n", "mcp.max_bytes: value too large", "an integer <= 1048576"),
    ("max_calls_per_minute = 6001\n", "mcp.max_calls_per_minute: value too large", "an integer <= 6000"),
    ('max_results = "50"\n', "mcp.max_results: wrong type", None),
])
def test_a_value_the_configurations_schema_refuses_is_refused_e_kb_trust_naming_the_key(mcp, said, expected):
    with pytest.raises(TesseraError) as raised:
        mcp_policy(trust(mcp), LOCATION, "claude-code")
    error = raised.value.to_json()
    assert (error["code"], error["location"], error["message"]) == ("E-KB-TRUST", LOCATION, said), error
    if expected is not None:
        assert error["expected"] == expected, error
