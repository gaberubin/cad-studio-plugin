---
name: engineering-design-spec
description: >-
  Collaborative engineering design specification workflow. Use when the user
  wants to define requirements, sizing, loads, materials, tolerances, CFD/thermal
  targets, or a `DESIGN_SPEC.md` before modeling in CAD or simulating in
  OpenFOAM. Adapts rigor from quick 1-page prototype notes up to formal
  systems-engineering specifications with REQ-IDs and verification matrices.
---

# Engineering Design Specification Workflow

Work with the user to turn an idea or problem statement into an unambiguous, buildable `DESIGN_SPEC.md` that hands off cleanly to `solidcraft-cad`, `build123d-cad`, `openfoam-cfd`, and `cad-verification`.

## Step 1: Check Scope & Select Rigor Tier First (Mandatory)

- **Multi-part assembly check:** If the user is proposing a multi-part or coupled hardware system (e.g., an engine, gearbox, drone, multi-module assembly) that does not yet have a `PROJECT_MAP.md`, activate `cad-project-planner` first to map components, couplings, and system-level unknowns, then return here to author `components/<part>/DESIGN_SPEC.md` per component.
- **Rigor tier:** Never force heavyweight bureaucracy on a weekend print, and never under-specify a safety-critical or high-performance assembly. **As your first step**, confirm the appropriate rigor tier by asking the user (via your interactive question tool or a concise multiple-choice prompt, unless the user already made it explicit):

| Tier | Best For | Interview Depth | Spec Output (`DESIGN_SPEC.md`) |
| :--- | :--- | :--- | :--- |
| **Tier 1 — Quick Prototype** | Pet projects, jigs, brackets, quick 3D-print iterations | 2–4 rapid questions (agent derives full process-calibrated GD&T `[AFK]`) | Concise 1-page spec: goal, key envelope/mating dims, process/tolerances, agent-derived GD&T summary + `gdt_scheme.json`, parameter table, 2–3 sanity checks |
| **Tier 2 — Standard Engineering** | Functional mechanisms, enclosures, ducts, assemblies, light CFD/thermal validation | Structured domain walkthrough + collaborative DRF & critical FCF/stack-up sign-off | Full engineering spec: functional goals, envelope & interfaces, 3-2-1 DRF & FCF register (`gdt_scheme.json`), key 1D stack-ups, loads/environment/CFD targets, materials/DFM, parameter table, verification plan |
| **Tier 3 — Formal / Systems** | Production hardware, multi-subsystem products, safety-critical or compliance-driven designs | Thorough branch-by-branch requirements, `[HITL]` GD&T & risk review | Formal spec: numbered `REQ-xxx` IDs (must/should/may + rationale), Interface Control Document (`ICD`), human-approved ASME Y14.5-2018 / ISO GPS `gdt_scheme.json` + WC/RSS/MC stack-ups & inspection plan, load cases & factors of safety, FMEA/risk register, parameter table, `REQ -> Verification` traceability matrix |

Read the matching template in [spec-templates.md](./references/spec-templates.md).

## Step 2: Gather Requirements Iteratively

Ask the user (via your interactive question tool or concise prompts with concrete recommended defaults) to walk through only the branches relevant to the chosen tier and project:
1. **Problem & Functional Intent:** What does it do? What defines success vs failure?
2. **Envelope & Mating Interfaces:** Bounding box limits, mounting patterns, off-the-shelf hardware (PCBs, motors, bearings, connectors, fasteners, pipes/ducts), keep-out zones, datum/origin convention.
3. **Loads, Environment & Physics (Tier 2–3, or when applicable):**
   - Structural: forces, torques, static vs fatigue, shock/vibration, target safety factor.
   - Fluid / CFD: medium (air/water/etc.), flow rate or freestream velocity, target $\Delta P$, drag/lift limits, operating temperature/pressure.
   - Thermal: heat load (W), ambient temp, max component temp, passive vs forced cooling.
   - Environmental: UV, moisture/IP rating, chemicals, operating temp range.
4. **Manufacturing Process, Materials, GD&T & Cost:** FDM/SLA/CNC/laser/sheet-metal/injection molding, material choice, batch size, assembly & serviceability constraints. Activate `gdt-tolerancing` to define the process-calibrated 3-2-1 Datum Reference Frame (`A|B|C`), Feature Control Frames, general profile note, and fit/fastener/stack-up math (Tier 1: agent-derived `[AFK]`; Tier 2: collaborative review of DRF & critical interfaces; Tier 3: full `[HITL]` GD&T branch walkthrough). Cross-check against `../cad-verification/references/dfm-tolerances.md`.
5. **Engineering Sanity Calculations:** Before locking dimensions, perform quick first-principles sizing checks (see [engineering-checklist.md](./references/engineering-checklist.md)) and validate tolerances via `../gdt-tolerancing/scripts/gdt_tools.py` (`lint`, `fastener`, `fit`, `vc`, `stackup`) — flag infeasible requests early (e.g., wall too thin for load, thermal dissipation impossible with natural convection, Reynolds regime mismatch, impossible CNC undercuts, tolerances tighter than process floor) and propose concrete trade-offs.

## Step 3: Author `DESIGN_SPEC.md` & `gdt_scheme.json`

Write `DESIGN_SPEC.md` and `gdt_scheme.json` in the project workspace using the chosen tier template from [spec-templates.md](./references/spec-templates.md) and `gdt_tools.py markdown gdt_scheme.json`. Always include:
- **Explicit units & GD&T standard** (`mm` / `deg` for CAD, `ASME Y14.5-2018` default or `ISO GPS` on request; SI `m`, `kg`, `s`, `K`, `Pa`, `W` for physics/CFD).
- **Validated GD&T Block:** 3-2-1 Datum Reference Frame (`A|B|C`), process-calibrated FCF register, general profile note, 3D nominal sizing mode (`mean_of_tolerance` vs `basic_nominal`), and 1D stack-up results verified with `gdt_tools.py lint` (0 errors).
- **Named Parameter Table:** Every driving dimension (`param_name`, nominal value, range/tolerance, unit, linked requirement) so CAD tools (`set_parameter` in SolidCraft or `PARAMS` in `build123d`) can directly consume it.
- **Explicit Assumptions & Open Questions (TBDs):** Never hide guesses — mark assumed values clearly as `[ASSUMED]` so the user can sign off or override.
- **Measurable Acceptance Criteria:** Concrete numeric pass/fail checks (dimensions, clearance, mass, max $\Delta P$, max $T$, drag $C_d$, DFM rules) that `cad-verification` and `openfoam-cfd` will verify.

## Step 4: Review, Sign-Off & Handoff

1. Present a crisp summary of the spec, highlighting any `[ASSUMED]` values, engineering calculation findings, and open trade-offs.
2. Once the user approves (or requests revisions and signs off), hand off cleanly:
   - **CAD modeling:** Activate `solidcraft-cad` (default) or `build123d-cad` and populate the exact named parameters from `DESIGN_SPEC.md`.
   - **CFD / thermal validation (if in spec):** Activate `openfoam-cfd` using the spec's fluid properties, boundary conditions, and pass/fail targets.
   - **Final sign-off:** Activate `cad-verification` and check off every acceptance criterion in `DESIGN_SPEC.md`, updating status/measured values in the spec if the user wants a closed-loop record.
