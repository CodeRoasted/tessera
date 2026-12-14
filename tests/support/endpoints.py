"""The doors' allowlists as AC-100 and AC-204 write them, a second producer beside the endpoint table
(`wire.ENDPOINTS`), and the requests no row declares that a door test sends besides the table's rows."""

from __future__ import annotations

MCP_ROWS = (("GET", "/v1/status"), ("GET", "/v1/kinds"), ("POST", "/v1/list"), ("POST", "/v1/find"),
            ("POST", "/v1/validate"),
            ("POST", "/v1/resolve"), ("POST", "/v1/cites"), ("POST", "/v1/citers"), ("POST", "/v1/brief"),
            ("POST", "/v1/check"), ("POST", "/v1/hint"), ("GET", "/v1/door"), ("POST", "/v1/door/admit"),
            ("POST", "/v1/kb/import"))
"""The MCP door's fourteen rows, in the table's order: AC-100's thirteen, `POST /v1/hint` by AC-321, then the
`import` tool's (ADR-30.2.6), which a clone refuses `E-KB-IN-CLONE`."""
HINT_ROWS = (("POST", "/v1/hint"), ("POST", "/v1/session"))
"""The hint door's two rows (AC-204 as amended, AC-560)."""
UNSERVED = ("POST", "/v1/undeclared")
"""A path the engine does not serve."""
WRONG_METHOD = {"mcp": ("POST", "/v1/status"), "hint": ("GET", "/v1/hint")}
"""A served path under a method its row does not declare, on a path the door does name: a gate that read the path
alone would let it through."""
