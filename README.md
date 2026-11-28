# CAD Studio Plugin for Antigravity

A modular, end-to-end engineering, CAD, and CFD plugin for Antigravity agents supporting structured design specification, vertical-slice project planning, 3D mechanical modeling, assemblies, 2D drawings, flat fabrication (DXF/SVG), and OpenFOAM CFD simulation.

## Architecture

| Component | Purpose |
| :--- | :--- |
| `mcp_config.json` | Connects Antigravity to `solidcraft-cli` MCP (`cad-solidcraft`) in headless compact mode |
| `rules/AGENTS.md` | Always-on workflow routing, unit & GD&T conventions (`mm` CAD / ASME Y14.5-2018 primary & ISO GPS / SI `m` CFD), deliverables, and mandatory verification gate |
| `skills/engineering-design-spec/` | Adaptive 3-tier engineering spec workflow (Quick Prototype, Standard Engineering, Formal/Systems) outputting `DESIGN_SPEC.md` |
| `skills/gdt-tolerancing/` | Full-lifecycle GD&T workflow (**ASME Y14.5-2018** primary + **ISO GPS** on request): process-calibrated `gdt_scheme.json`, tier-scaled human governance, pure-Python `gdt_tools.py` (rule linter, fastener true-position, ISO 286 fits, Virtual Condition, WC/RSS/Monte Carlo stack-ups), and `render_gdt_sheet.py` (font-independent vector SVG FCF/Datum overlays onto SolidCraft drawings + standalone GD&T Control Sheets) |
| `skills/cad-project-planner/` | Hierarchical CAD/CFD project lifecycle inspired by Matt Pocock (`PROJECT_MAP.md`, `GLOSSARY.md`, `adrs/`, `components/<part>/`, Git-backed revisions + `solidcraft-cli textconv`, `trials/TRIAL-NNN/`, vertical tracer-bullet slices `[AFK]`/`[HITL]`, `project_tools.py` CLI, optional GitHub issues) |
| `skills/solidcraft-cad/` | Primary CAD workflow using SolidCraft MCP + CLI (parts, assemblies, sheet metal, drawings, STEP/3MF/STL/DXF/GLB) |
| `skills/build123d-cad/` | Code-first Python B-Rep CAD workflow via `uv` + `build123d` (parametric scripts, algorithmic geometry, 2D SVG/DXF) |
| `skills/openfoam-cfd/` | OpenFOAM CFD workflow (external aero, internal flow, thermal/convection, multiphase VOF, rotating MRF/AMI) supporting native **OpenFOAM Foundation v11–v14 (`foamRun`)** & **OpenCFD (`v23xx`/`v24xx`)** plus Docker/Podman fallback, auto `mm -> m` STL scaffolding, and convergence/flow plotting |
| `skills/cad-verification/` | Cross-engine geometry checks, DFM/tolerance tables, multi-angle contact sheets, and zero-CDN interactive 3D HTML viewer |

The modular per-engine layout makes adding future engines (e.g., **FreeCAD** or **CalculiX FEA**) a single drop-in skill folder.

## Prerequisites

- **SolidCraft** (`solidcraft-cli` on `PATH`, tested with `0.47.0`) for `solidcraft-cad`
- **`uv`** (`https://docs.astral.sh/uv/`) for `build123d-cad` and verification/CFD plotting scripts (dependencies install automatically via PEP 723 inline script metadata)
- **OpenFOAM** (for `openfoam-cfd`): native OpenFOAM Foundation (`/opt/openfoam14`, tested!) or OpenCFD (`/usr/lib/openfoam/openfoam*`), **or** `docker` / `podman` fallback (`opencfd/openfoam-default`)

## Switching SolidCraft to Live Desktop Bridge Mode

By default, `mcp_config.json` runs SolidCraft headlessly (`--headless --compact --allow-any-path --param-check warn`) so it always works without the desktop GUI open.

To watch the agent model live inside an open SolidCraft desktop window instead, add a live bridge server in `mcp_config.json`:

```json
{
  "mcpServers": {
    "cad-solidcraft": {
      "command": "solidcraft-cli",
      "args": ["mcp", "--headless", "--compact", "--allow-any-path", "--param-check", "warn"]
    },
    "cad-solidcraft-live": {
      "command": "solidcraft-cli",
      "args": ["mcp", "--connect", "127.0.0.1:7878", "--compact"]
    }
  }
}
```

Ensure SolidCraft Desktop is open with its local AI control bridge enabled in **Preferences > AI** before using the live server.

## Installation (Antigravity)

Clone directly into your global Antigravity plugins folder:

```bash
git clone https://github.com/gaberubin/cad-studio-plugin.git ~/.gemini/config/plugins/cad
```

Antigravity automatically discovers and activates the plugin, its 7 skills, rules, and the `cad-solidcraft` MCP server.
