#!/bin/sh
# Start an agent over your teams' Tessera knowledge base: install tessr, download the knowledge base files into the
# knowledge folder, place the deployment's own trust file beside them, and start `claude -p` with Tessera's MCP server
# serving that folder. Run it as the deployment's start, its arguments the agent's prompt and any further option of
# `claude -p`:
#
#     KB_TRUST=/etc/tessera/trust.toml sh kb-deploy.sh "What do our decisions say about caching?"
#
# It needs Python 3.12 or later as python3, and Claude Code as claude, with its credentials. Fill in the two places
# marked "Fill in": the tessr release and the download.
#
# Environment:
#   KB_TRUST  the trust.toml this deployment holds, which pins each publishing team's key. It is never downloaded
#             with the files: whoever can write the storage would then choose the keys.
#   KB_DIR    the knowledge folder, $HOME/tessera-kb unless set; this script owns it and replaces it at each start.
#   TESSR_DIR where tessr is installed, $HOME/tessr unless set.
set -eu

# Fill in: the tessr release this deployment runs, such as 1.0.0.
TESSR_VERSION=""

# Fill in: copy every *.kb.zip file your agent may read, each with its .kb.manifest.json.sig, from your storage into
# the folder "$1", with your storage's own credentials.
download() {
  echo "fill in download(): copy the knowledge base files and their signatures into $1" >&2
  return 1
}

: "${TESSR_VERSION:?fill in TESSR_VERSION, the tessr release this deployment runs}"
: "${KB_TRUST:?set KB_TRUST to the trust.toml this deployment holds}"
kb="${KB_DIR:-$HOME/tessera-kb}"
tools="${TESSR_DIR:-$HOME/tessr}"

python3 -m venv "$tools"
"$tools/bin/python" -m pip install --quiet --disable-pip-version-check "tessr==$TESSR_VERSION"

rm -rf "$kb"
mkdir -p "$kb"
download "$kb"
cp "$KB_TRUST" "$kb/trust.toml"

# An earlier agent still running may have started an engine while this folder was being filled, and an engine reads its
# folder once: stop it, and the next command starts one that reads the files and the trust placed above.
"$tools/bin/tessr" system engine stop --kb "$kb" >&2

# The parts served and the files left out, with their codes, for the deployment's log.
TESSR_KB_DIR="$kb" "$tools/bin/tessr" status >&2

config="$kb.mcp.json"
"$tools/bin/python" -I -c 'import json, sys
json.dump({"mcpServers": {"tessera": {"command": sys.argv[1],
                                      "args": ["system", "mcp", "--client", "claude-code", "--kb", sys.argv[2]]}}},
          sys.stdout)' "$tools/bin/tessr" "$kb" > "$config"

# The agent's own `tessr` and the plugin's hook read the folder the door serves.
export TESSR_KB_DIR="$kb"
exec claude -p "$@" --mcp-config "$config" --allowedTools mcp__tessera
