#!/usr/bin/env bash
# Injects CAD Studio's always-on engineering rules (rules/AGENTS.md) into
# Claude Code sessions via the official SessionStart hookSpecificOutput schema.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT:-${PLUGIN_ROOT:-$(cd "${SCRIPT_DIR}/.." && pwd)}}"
RULES_FILE="${PLUGIN_ROOT}/rules/AGENTS.md"

if [[ ! -f "${RULES_FILE}" ]]; then
  exit 0
fi

python3 - "${RULES_FILE}" "${PLUGIN_ROOT}" <<'PY'
import json
import sys
from pathlib import Path

rules_path = Path(sys.argv[1])
plugin_root = sys.argv[2]
content = rules_path.read_text(encoding="utf-8").strip()

preamble = (
    f"CAD Studio plugin root: `{plugin_root}`\n"
    "Resolve skill-relative script paths (`scripts/...` and `../<skill>/scripts/...`) "
    f"from `{plugin_root}/skills/<skill>/`.\n\n"
)

payload = {
    "hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": preamble + content,
    }
}
print(json.dumps(payload))
PY
