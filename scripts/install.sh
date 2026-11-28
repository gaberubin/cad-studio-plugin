#!/usr/bin/env bash
# CAD Studio multi-agent installer & MCP config helper.
# Supports: claude, copilot, vscode, codex, cursor, gemini, antigravity, skills, print-mcp
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_SLUG="gaberubin/cad-studio-plugin"
REPO_URL="https://github.com/${REPO_SLUG}.git"

usage() {
  cat <<'EOF'
CAD Studio Multi-Agent Installer

Usage:
  ./scripts/install.sh <target> [options]

Targets:
  antigravity   Symlink this repo into ~/.gemini/config/plugins/cad
  claude        Print / run Claude Code plugin install commands (or launch --plugin-dir)
  copilot       Install via GitHub Copilot CLI (or print commands)
  vscode        Print VS Code Agent Plugins & .vscode/mcp.json setup
  codex         Install skills into ~/.agents/skills and print ~/.codex/config.toml MCP snippet
  cursor        Print Cursor plugin marketplace / local plugin setup
  gemini        Install as a Gemini CLI extension
  skills        Install all 7 portable skills via `npx skills add`
  print-mcp     Print MCP config snippet (--format json|vscode|codex)

Options:
  --format <json|vscode|codex>   Output format for print-mcp (default: json)
  --help                         Show this help message
EOF
}

print_mcp() {
  local fmt="${1:-json}"
  case "${fmt}" in
    json)
      cat "${PLUGIN_ROOT}/.mcp.json"
      ;;
    vscode)
      cat <<'EOF'
{
  "servers": {
    "cad-solidcraft": {
      "type": "stdio",
      "command": "solidcraft-cli",
      "args": [
        "mcp",
        "--headless",
        "--compact",
        "--allow-any-path",
        "--param-check",
        "warn"
      ]
    }
  }
}
EOF
      ;;
    codex)
      cat <<'EOF'
[mcp_servers.cad-solidcraft]
command = "solidcraft-cli"
args = ["mcp", "--headless", "--compact", "--allow-any-path", "--param-check", "warn"]
EOF
      ;;
    *)
      echo "Unknown format: ${fmt} (expected json, vscode, or codex)" >&2
      exit 1
      ;;
  esac
}

if [[ $# -lt 1 ]]; then
  usage
  exit 1
fi

TARGET="$1"
shift

case "${TARGET}" in
  --help|-h)
    usage
    ;;
  antigravity)
    DEST="${HOME}/.gemini/config/plugins/cad"
    mkdir -p "$(dirname "${DEST}")"
    if [[ "$(realpath "${PLUGIN_ROOT}")" == "$(realpath -m "${DEST}")" ]]; then
      echo "Already installed at ${DEST}."
    elif [[ -e "${DEST}" ]]; then
      echo "Destination already exists: ${DEST}. Remove or move it first." >&2
      exit 1
    else
      ln -s "${PLUGIN_ROOT}" "${DEST}"
      echo "Linked ${DEST} -> ${PLUGIN_ROOT}"
    fi
    ;;
  claude)
    cat <<EOF
Claude Code installation options:

1. From GitHub (inside Claude Code):
   /plugin marketplace add ${REPO_SLUG}
   /plugin install cad@cad-studio

2. Local development / testing from this checkout:
   claude --plugin-dir "${PLUGIN_ROOT}"
EOF
    ;;
  copilot)
    if command -v copilot >/dev/null 2>&1; then
      echo "Installing via Copilot CLI..."
      copilot plugin marketplace add "${REPO_SLUG}" || true
      copilot plugin install cad@cad-studio
    else
      cat <<EOF
GitHub Copilot CLI not found on PATH. Run these commands once installed:
  copilot plugin install ${REPO_SLUG}
  # Or via marketplace:
  copilot plugin marketplace add ${REPO_SLUG}
  copilot plugin install cad@cad-studio
EOF
    fi
    ;;
  vscode)
    cat <<EOF
VS Code Agent Plugins setup:

Option A — Native VS Code Agent Plugin (recommended):
  1. Open Chat -> Agent Customizations -> Plugins
  2. Add marketplace or plugin from GitHub: https://github.com/${REPO_SLUG}
     (or add local folder: ${PLUGIN_ROOT})

Option B — Standalone workspace MCP (.vscode/mcp.json) + skills:
  npx skills add ${REPO_SLUG}
  And add to .vscode/mcp.json:

EOF
    print_mcp vscode
    ;;
  codex)
    DEST_SKILLS="${HOME}/.agents/skills"
    mkdir -p "${DEST_SKILLS}"
    for skill_dir in "${PLUGIN_ROOT}"/skills/*; do
      [[ -d "${skill_dir}" ]] || continue
      name="$(basename "${skill_dir}")"
      ln -sfn "${skill_dir}" "${DEST_SKILLS}/${name}"
    done
    echo "Linked 7 CAD Studio skills into ${DEST_SKILLS}/"
    echo ""
    echo "Also add the SolidCraft MCP server to ~/.codex/config.toml:"
    echo ""
    print_mcp codex
    echo ""
    echo "Or install directly as a Codex plugin:"
    echo "  codex plugin marketplace add ${REPO_SLUG}"
    ;;
  cursor)
    cat <<EOF
Cursor Plugin setup:
  Add GitHub marketplace: https://github.com/${REPO_SLUG}
  (uses .cursor-plugin/marketplace.json, .cursor-plugin/plugin.json, .cursor/rules/cad-studio.mdc, skills/, and mcp.json)
EOF
    ;;
  gemini)
    if command -v gemini >/dev/null 2>&1; then
      gemini extensions install "${REPO_URL}"
    else
      echo "Gemini CLI not found on PATH. Run:"
      echo "  gemini extensions install ${REPO_URL}"
    fi
    ;;
  skills)
    npx skills add "${REPO_SLUG}"
    ;;
  print-mcp)
    FMT="json"
    while [[ $# -gt 0 ]]; do
      case "$1" in
        --format)
          FMT="$2"
          shift 2
          ;;
        *)
          echo "Unknown argument: $1" >&2
          exit 1
          ;;
      esac
    done
    print_mcp "${FMT}"
    ;;
  *)
    echo "Unknown target: ${TARGET}" >&2
    usage
    exit 1
    ;;
esac
