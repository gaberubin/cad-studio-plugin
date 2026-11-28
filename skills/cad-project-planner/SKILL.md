---
name: cad-project-planner
description: >-
  Hierarchical hardware, CAD & CFD project planning workflow inspired by Matt
  Pocock's engineering skills (`grill-with-docs`, design-tree frontier,
  vertical tracer bullets, `GLOSSARY.md`, `ADRs/`, `[AFK]`/`[HITL]` slices).
  Use when proposing a new multi-part engineering project or assembly (e.g., an
  engine, mechanism, drone, enclosure system), building a living `PROJECT_MAP.md`
  with components, couplings, and open unknowns, planning per-component specs
  and vertical slices, and tracking Git-backed versions and experimental trials.
---

# CAD & Engineering Project Planner

Complex hardware (e.g., a combustion engine, gearbox, drone, or ventilated enclosure system) cannot jump straight into a single flat design spec. Subsystems couple tightly, unknowns must be resolved before detailing parts, and real engineering progresses through **versions and experimental trials** (CAD checks, CFD runs, test prints, bench tests).

This skill adapts Matt Pocock's engineering workflows (`grill-with-docs`, design-tree frontier, vertical tracer bullets, `GLOSSARY.md`, `ADRs/`, `[AFK]`/`[HITL]` slicing) to hierarchical mechanical & CFD projects.

## Hybrid Project Hierarchy

```text
<project>/
├── PROJECT_MAP.md          # Living system hub: goals, component tree, couplings, open unknowns, active versions
├── GLOSSARY.md             # Canonical names for parts, datums, parameters, and CFD patches
├── adrs/                   # Engineering Decision Records (ADR-001-*.md) for irreversible trade-offs
├── components/
│   └── <component>/
│       ├── DESIGN_SPEC.md  # Component spec (authored via engineering-design-spec once couplings lock)
│       ├── gdt_scheme.json # Process-calibrated ASME Y14.5-2018 / ISO GPS GD&T scheme (gdt-tolerancing)
│       ├── plan.md         # Component vertical tracer-bullet slices ([AFK] / [HITL]) + Hardware TDD
│       ├── exports/        # .step, .3mf, .stl, .dxf
│       ├── renders/        # Multi-angle inspection PNGs
│       ├── cfd/            # Component-level OpenFOAM cases (when applicable)
│       └── trials/         # TRIAL-001-<slug>/ (hypothesis, params, metrics, plots, Promoted/Rejected verdict)
├── trials/                 # System-level integration trials (full assembly fit, coupled CFD, bench tests)
└── .gitattributes          # Configured for `solidcraft-cli textconv` readable `.sc` Git diffs
```

> **Scaling down:** For a simple single-part quick prototype, you may skip `PROJECT_MAP.md` and go straight to `engineering-design-spec` (Tier 1). For any multi-part assembly, coupled CAD+CFD project, or multi-trial R&D effort, **start here**.

## Step 1: Initialize Project & Build the Living `PROJECT_MAP.md`

When the user proposes a project, immediately scaffold the workspace with the bundled CLI helper:

```bash
python3 ~/.gemini/config/plugins/cad/skills/cad-project-planner/scripts/project_tools.py init <project_dir> --name "<Project Name>"
```

This initializes the directory layout, sets up Git + `solidcraft-cli textconv` diffing (`.gitattributes`), and creates `PROJECT_MAP.md` and `GLOSSARY.md`.

Immediately populate `PROJECT_MAP.md` (see [plan-template.md](./references/plan-template.md)) with what is already known vs unknown:
1. **System Vision & Top-Level Targets**
2. **Component / Subsystem Tree** (e.g., Engine -> Block, Cranktrain, Valvetrain, Intake/Exhaust, Cooling)
3. **Coupling & Interface Matrix** (explicitly map which shared parameters couple multiple components — e.g., `bore_d` couples Piston, Block, Head, Gasket, and Intake CFD)
4. **Open Unknowns & Questions Frontier** (`- [ ] [SYS] ...` and `- [ ] [<component>] ...` checkboxes)
5. **Known Facts, Features & Constraints**
6. **Active Version & Trial Ledger**

## Step 2: Grill the Frontier (`grill-with-docs` Style)

Walk down the design tree systematically using `ask_question` (always offering a concrete recommended default):
- **Resolve system-level couplings FIRST** before diving into individual component specs.
- Only ask questions currently on the **frontier** (whose prerequisites are already settled).
- **Update docs live as answers lock down:**
  - Check off resolved unknowns in `PROJECT_MAP.md` and record the locked decision.
  - Add newly uncovered downstream unknowns to the appropriate component's queue.
  - Record canonical terms/datums/patch names in `GLOSSARY.md`.
  - Write an `adrs/ADR-NNN-<slug>.md` whenever locking an irreversible trade-off (e.g., manufacturing process, cooling architecture, material system, fastener standard).

## Step 3: Plan Components & Decompose Into Vertical Tracer-Bullet Slices

Once a component's upstream couplings in `PROJECT_MAP.md` are resolved:
1. Register the component folder:
   ```bash
   python3 ~/.gemini/config/plugins/cad/skills/cad-project-planner/scripts/project_tools.py add-component <project_dir> <component_slug> --engine solidcraft --cfd
   ```
2. Activate `engineering-design-spec` and `gdt-tolerancing` to author `components/<slug>/DESIGN_SPEC.md` and `components/<slug>/gdt_scheme.json` at the appropriate rigor tier (Tier 1 / 2 / 3), inheriting locked master datums (`DATUM_A`/`B`/`C`) and interface tolerances from `PROJECT_MAP.md`.
3. Write `components/<slug>/plan.md` using **vertical tracer-bullet slices** (consult [slicing-patterns.md](./references/slicing-patterns.md)):
   - **Never slice horizontally** (don't detail every sub-feature across all parts before proving mating datums, parametric rebuild, or CFD feasibility).
   - **Slice 1 is always a Tracer Bullet:** Minimal outer envelope + master datums + parametric check + STEP/STL export + 4-view render (and coarse `blockMesh`/`checkMesh` if CFD applies).
   - **Hardware TDD:** Every slice declares pre-build numeric acceptance criteria (bbox, volume/mass, hole coordinates, clearances, `checkMesh` limits, $\Delta P$ / $C_d$ / $T_{\max}$) *before* modeling.
   - **Explicit `Blocked by` & Mode Tags:** Tag every slice **`[AFK]`** (agent executes and verifies autonomously) or **`[HITL]`** (requires human review, ergonomics/aesthetic judgment, or physical fit test).
4. *(Optional)* Export slices to GitHub Issues via `gh issue create` when the user wants tracked issues for multi-session or team collaboration.

## Step 4: Execute Slices Through the Version & Trial Loop

Real hardware design iterates through experiments. Track every meaningful CAD/CFD/physical test cleanly:

1. **Create a trial folder before testing an idea or variant:**
   ```bash
   python3 ~/.gemini/config/plugins/cad/skills/cad-project-planner/scripts/project_tools.py new-trial <project_dir> \
     --component <component_slug> \
     --slug intake-fillet-r8 \
     --version v0.2 \
     --kind cfd \
     --hypothesis "Increasing intake elbow fillet to 8 mm reduces ΔP below 100 Pa"
   ```
   *(Omit `--component` for system-level integration trials in root `trials/`.)*
2. **Execute & Verify:** Run `solidcraft-cad` / `build123d-cad` -> `openfoam-cfd` -> `cad-verification`. Save parameter snapshot (`params.json`), renders, and CFD convergence plots into `trials/TRIAL-NNN-<slug>/artifacts/`.
3. **Record Verdict & Back-Propagate Learnings:**
   - Fill out `TRIAL.md` comparing measured metrics vs `DESIGN_SPEC.md` targets.
   - Mark the verdict explicitly:
     - **`Promoted`:** Merge changes into the main component model, commit in Git, tag `<component>-v0.X` (or `v0.X` for system releases), and update the Active Version Ledger in `PROJECT_MAP.md`.
     - **`Rejected`:** Keep the trial folder as institutional memory (so dead ends aren't repeated!), revert working geometry if needed, and log *why* it failed.
     - **`Inconclusive`:** Add newly discovered unknowns/questions back into `PROJECT_MAP.md`'s Open Unknowns Frontier!

## Step 5: Inspect Project Status Anytime

Run the status dashboard at the start of any new session to see components, versions, open unknowns, and trial outcomes in one glance:

```bash
python3 ~/.gemini/config/plugins/cad/skills/cad-project-planner/scripts/project_tools.py status <project_dir>
```
