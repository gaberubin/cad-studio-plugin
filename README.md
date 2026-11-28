# CAD Studio Plugin (Multi-Agent)

A modular, end-to-end mechanical engineering, GD&T, CAD, and CFD plugin packaged for **Claude Code**, **VS Code & GitHub Copilot**, **OpenAI Codex CLI**, **Cursor**, **Antigravity**, **Gemini CLI**, and any **Agent Skills** (`npx skills`) compatible client.

Supports structured design specification, vertical-slice project planning, ASME Y14.5-2018 & ISO GPS GD&T engineering, 3D parametric mechanical modeling, assemblies, 2D engineering drawings, flat fabrication (DXF/SVG), OpenFOAM CFD simulation, and mandatory visual/DFM verification.

---

## Supported Agent Clients

| Client / Ecosystem | Native Discovery Files | Skills | SolidCraft MCP | Always-On Rules / Agent |
| :--- | :--- | :---: | :---: | :--- |
| **Claude Code** | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | `skills/` | `.mcp.json` | `hooks/hooks.json` (`SessionStart` injects `rules/AGENTS.md`) |
| **VS Code & GitHub Copilot** | `plugin.json` (Agent Plugins 1.0), `.github/plugin/marketplace.json`, `.github/plugin/plugin.json` | `skills/` | `mcp.json` | `com.github.copilot/rules/cad-studio.instructions.md` & `com.github.copilot/agents/cad-studio.agent.md` |
| **OpenAI Codex CLI** | `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json` | `skills/` | `.mcp.json` / `mcp.json` | `rules/AGENTS.md` |
| **Cursor** | `.cursor-plugin/plugin.json`, `.cursor-plugin/marketplace.json` | `skills/` | `mcp.json` | `.cursor/rules/cad-studio.mdc` (`alwaysApply: true`) |
| **Antigravity** | `plugin.json` | `skills/` | `mcp_config.json` | `rules/AGENTS.md` |
| **Gemini CLI** | `gemini-extension.json` | `skills/` | Embedded in `gemini-extension.json` | `contextFileName: "rules/AGENTS.md"` |
| **Windsurf / OpenCode / Cline / Roo** | Open Agent Skills (`SKILL.md`) | `npx skills add` | Copy `.mcp.json` | Copy `rules/AGENTS.md` |

---

## Installation

### Claude Code
Install directly from GitHub inside Claude Code:
```text
/plugin marketplace add gaberubin/cad-studio-plugin
/plugin install cad@cad-studio
```
Or test locally from a clone:
```bash
claude --plugin-dir /path/to/cad-studio-plugin
```

### GitHub Copilot CLI & VS Code Agent Plugins
**Copilot CLI:**
```bash
copilot plugin install gaberubin/cad-studio-plugin
# Or register as a marketplace:
copilot plugin marketplace add gaberubin/cad-studio-plugin
copilot plugin install cad@cad-studio
```

**VS Code (Agent Plugins):**
1. Open the Chat view → **Agent Customizations** → **Plugins**.
2. Add plugin / marketplace from `https://github.com/gaberubin/cad-studio-plugin` (or point to a local clone).

**VS Code (Standalone `.vscode/mcp.json` without Agent Plugins):**
Run `npx skills add gaberubin/cad-studio-plugin` and add `cad-solidcraft` to `.vscode/mcp.json`:
```json
{
  "servers": {
    "cad-solidcraft": {
      "type": "stdio",
      "command": "solidcraft-cli",
      "args": ["mcp", "--headless", "--compact", "--allow-any-path", "--param-check", "warn"]
    }
  }
}
```

### OpenAI Codex CLI
Register the plugin marketplace from GitHub:
```bash
codex plugin marketplace add gaberubin/cad-studio-plugin
```
Or link the 7 skills locally (`./scripts/install.sh codex`) and add the MCP server to `~/.codex/config.toml`:
```toml
[mcp_servers.cad-solidcraft]
command = "solidcraft-cli"
args = ["mcp", "--headless", "--compact", "--allow-any-path", "--param-check", "warn"]
```

### Cursor
Add `https://github.com/gaberubin/cad-studio-plugin` as a Cursor plugin marketplace (uses `.cursor-plugin/marketplace.json`, `.cursor-plugin/plugin.json`, `.cursor/rules/cad-studio.mdc`, `skills/`, and `mcp.json`).

### Antigravity
Clone directly into your global Antigravity plugins folder:
```bash
git clone https://github.com/gaberubin/cad-studio-plugin.git ~/.gemini/config/plugins/cad
```
Antigravity automatically discovers and activates the plugin, its 7 skills, `rules/AGENTS.md`, and the `cad-solidcraft` MCP server.

### Gemini CLI
```bash
gemini extensions install https://github.com/gaberubin/cad-studio-plugin
```

### Universal Skills Install (Windsurf, OpenCode, Cline, Roo, etc.)
```bash
npx skills add gaberubin/cad-studio-plugin
```
Print MCP configs for any client anytime with `./scripts/install.sh print-mcp --format json|vscode|codex`.

---

## Architecture

| Component | Purpose |
| :--- | :--- |
| `mcp_config.json` / `mcp.json` / `.mcp.json` | Connects your agent client to `solidcraft-cli` MCP (`cad-solidcraft`) in headless compact mode |
| `rules/AGENTS.md` | Canonical always-on workflow routing, unit & GD&T conventions (`mm` CAD / ASME Y14.5-2018 primary & ISO GPS / SI `m` CFD), deliverables, and mandatory verification gate (mirrored to Cursor `.mdc`, Copilot `.instructions.md`, and Claude Code `SessionStart` hook) |
| `skills/engineering-design-spec/` | Adaptive 3-tier engineering spec workflow (Quick Prototype, Standard Engineering, Formal/Systems) outputting `DESIGN_SPEC.md` |
| `skills/gdt-tolerancing/` | Full-lifecycle GD&T workflow (**ASME Y14.5-2018** primary + **ISO GPS** on request): process-calibrated `gdt_scheme.json`, tier-scaled human governance, pure-Python `gdt_tools.py` (rule linter, fastener true-position, ISO 286 fits, Virtual Condition, WC/RSS/Monte Carlo stack-ups), and `render_gdt_sheet.py` (font-independent vector SVG FCF/Datum overlays onto SolidCraft drawings + standalone GD&T Control Sheets) |
| `skills/cad-project-planner/` | Hierarchical CAD/CFD project lifecycle (`PROJECT_MAP.md`, `GLOSSARY.md`, `adrs/`, `components/<part>/`, Git-backed revisions + `solidcraft-cli textconv`, `trials/TRIAL-NNN/`, vertical tracer-bullet slices `[AFK]`/`[HITL]`, `project_tools.py` CLI, optional GitHub issues) |
| `skills/solidcraft-cad/` | Primary CAD workflow using SolidCraft MCP + CLI (parts, assemblies, sheet metal, drawings, STEP/3MF/STL/DXF/GLB) |
| `skills/build123d-cad/` | Code-first Python B-Rep CAD workflow via `uv` + `build123d` (parametric scripts, algorithmic geometry, 2D SVG/DXF) |
| `skills/openfoam-cfd/` | OpenFOAM CFD workflow (external aero, internal flow, thermal/convection, multiphase VOF, rotating MRF/AMI) supporting native **OpenFOAM Foundation v11–v14 (`foamRun`)** & **OpenCFD (`v23xx`/`v24xx`)** plus Docker/Podman fallback, auto `mm -> m` STL scaffolding, and convergence/flow plotting |
| `skills/cad-verification/` | Cross-engine geometry checks, DFM/tolerance tables, multi-angle contact sheets, and zero-CDN interactive 3D HTML viewer |

The modular per-engine layout makes adding future engines (e.g., **FreeCAD** or **CalculiX FEA**) a single drop-in skill folder.

---

## Prerequisites

- **SolidCraft** (`solidcraft-cli` on `PATH`, tested with `0.47.0`) for `solidcraft-cad`
- **Python 3.10+** for GD&T, project planner, inspection, and OpenFOAM scaffolding scripts
- **`uv`** (`https://docs.astral.sh/uv/`) for `build123d-cad` and verification/CFD plotting scripts (dependencies install automatically via PEP 723 inline script metadata)
- **OpenFOAM** (for `openfoam-cfd`): native OpenFOAM Foundation (`/opt/openfoam14`, tested) or OpenCFD (`/usr/lib/openfoam/openfoam*`), **or** `docker` / `podman` fallback (`opencfd/openfoam-default`)

## Switching SolidCraft to Live Desktop Bridge Mode

By default, the MCP configs run SolidCraft headlessly (`--headless --compact --allow-any-path --param-check warn`) so it always works without the desktop GUI open.

To watch the agent model live inside an open SolidCraft desktop window instead, add a live bridge server to your client's MCP config (`mcp_config.json`, `mcp.json`, or `.mcp.json`):

```json
{
  "mcpServers": {
    "cad-solidcraft": {
      "type": "stdio",
      "command": "solidcraft-cli",
      "args": ["mcp", "--headless", "--compact", "--allow-any-path", "--param-check", "warn"]
    },
    "cad-solidcraft-live": {
      "type": "stdio",
      "command": "solidcraft-cli",
      "args": ["mcp", "--connect", "127.0.0.1:7878", "--compact"]
    }
  }
}
```

Ensure SolidCraft Desktop is open with its local AI control bridge enabled in **Preferences > AI** before using the live server.

---

## Development & Cross-Agent Validation

Whenever you edit `rules/AGENTS.md`, skills, or manifests, run the bundled validator (and `--sync-rules` to keep Cursor and Copilot rule mirrors aligned with `rules/AGENTS.md`):

```bash
python3 scripts/validate_plugin.py --sync-rules
```
