# Project Map, Component Plan, Trial, Glossary & ADR Templates

## 1. Living Project Map (`PROJECT_MAP.md`)

```markdown
# Project Map: <Project Name>
- **Status:** Discovery / Planning / Active Development / Released
- **Updated:** YYYY-MM-DD | **System Revision:** `v0.1`
- **Glossary:** [GLOSSARY.md](./GLOSSARY.md) | **Decision Records:** [adrs/](./adrs/)

## 1. System Vision & Top-Level Targets
<What this system/assembly does, headline performance targets, budget/process constraints, and explicit non-goals.>

## 2. Durable System Architecture
- **Coordinate System & Master DRF (3-2-1):** Metric `mm` (CAD) / SI `m` (CFD), Z-up; `DATUM_A` (`<primary seating plane>`), `DATUM_B` (`<secondary face/axis>`), `DATUM_C` (`<tertiary clock/stop>`).
- **GD&T Governing Standard:** `ASME Y14.5-2018` (metric mm, Rule #1 Envelope Principle) *(or `ISO GPS 1101/8015` if requested)*.
- **Manufacturing Strategy:** <e.g., CNC 6061-T6 primary structure + FDM PETG ducts>
- **CFD / Simulation Strategy:** <e.g., OpenFOAM Foundation v14 internal flow + thermal>

## 3. Component / Subsystem Tree & Active Versions

| Component | Path | Engine | CFD | Active Version | Status | Blocked By |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- |
| `<comp_a>` | [components/comp_a/](./components/comp_a/) | SolidCraft | No | `v0.1` | Planning | None |
| `<comp_b>` | [components/comp_b/](./components/comp_b/) | build123d | Yes | `v0.0` | Blocked | `comp_a` (bore datum) |

## 4. Coupling & Interface Matrix
Explicitly list shared parameters & physical boundaries that constrain multiple components:

| Coupling / Parameter | Nominal / Range | Owner Component | Dependent Components | Status |
| :--- | :--- | :--- | :--- | :--- |
| `bore_d` | `TBD (40–50 mm)` | `cylinder_block` | `piston`, `head`, `intake_port` | Open |
| `mount_pitch` | `60 × 60 mm` (4× M5) | `chassis_frame` | `block`, `shroud` | Locked ([ADR-001](./adrs/ADR-001.md)) |

## 5. Open Unknowns & Questions Frontier
Check off items as decisions lock down; add newly discovered unknowns from trials here.

### System-Level Frontier (Resolve Before Component Specs)
- [ ] `[SYS]` Target power / load envelope and operating RPM range?
- [ ] `[SYS]` Cooling strategy: air-cooled fins vs liquid jacket?

### Component-Level Unknowns
- [ ] `[piston]` Ring land width & skirt clearance for chosen alloy/process?
- [ ] `[intake_port]` Max allowable pressure drop ΔP at peak mass flow?

## 6. Known Facts, Features & References
- <Bullet list of verified constraints, COTS hardware specs, datasheets, standards.>

## 7. System Integration Trials Ledger
| Trial | Date | System Rev | Type | Verdict | Key Result & Notes |
| :--- | :--- | :---: | :--- | :---: | :--- |
| [TRIAL-001](./trials/TRIAL-001-fit-check/TRIAL.md) | YYYY-MM-DD | `v0.1` | CAD-Fit | `Promoted` | Full assembly zero interference |
```

---

## 2. Per-Component Vertical-Slice Plan (`components/<part>/plan.md`)

```markdown
# Component Plan: <Component Name>
- **Project Map:** [PROJECT_MAP.md](../../PROJECT_MAP.md)
- **Component Spec:** [DESIGN_SPEC.md](./DESIGN_SPEC.md)
- **CAD Engine:** SolidCraft / build123d | **CFD:** Yes / No | **Active Version:** `v0.1`

## 1. Inherited Interfaces & Durable Decisions
- **Local Datum:** `<aligned with master datum ...>`
- **Locked Coupling Params:** `<bore_d, mount_pitch, ...>`
- **Local CAD/CFD Files:** `<part>.sc` (or `<part>.py`), `exports/`, `renders/`, `cfd/`

## 2. Dependency Graph
```mermaid
flowchart LR
  S1["S1: Tracer Bullet [AFK]"] --> S2["S2: Core Features [AFK]"]
  S1 --> S3["S3: Coarse CFD Baseline [AFK]"]
  S2 --> S4["S4: Fit & Review [HITL]"]
  S3 --> S5["S5: CFD Optimization Trials [AFK]"]
  S4 --> S6["S6: Release Pack [AFK]"]
  S5 --> S6
```

## 3. Vertical Tracer-Bullet Slices

### S1 — Tracer Bullet: Master Envelope & Datum Skeleton `[AFK]`
- **Blocked by:** None
- **Skills:** `solidcraft-cad`, `cad-verification`
- **Goal:** Prove datums, outer envelope, parametric rebuild, STEP/STL export, and 4-view render end-to-end.
- **Pre-Build Acceptance Criteria (Hardware TDD):**
  - [ ] Closed solid matching bbox `L × W × H ± 0.05 mm`
  - [ ] Volume within `±2%` of hand calculation
  - [ ] `check_parameters` perturbation (`+15%`) rebuilds with 0 errors
  - [ ] 4-view contact sheet visually inspected (image-reading tool)
- **Artifacts:** `<part>.sc`, `exports/<part>_s1.step`, `renders/<part>_s1_sheet.png`

### S2 — <Next Functional Slice> `[AFK]` / `[HITL]`
- **Blocked by:** S1
- **Skills:** `...`
- **Pre-Build Acceptance Criteria:**
  - [ ] `<measurable check>`
```

---

## 3. Trial Report (`trials/TRIAL-NNN-<slug>/TRIAL.md`)

```markdown
# TRIAL-NNN: <Short Trial Title>
- **Date:** YYYY-MM-DD | **Scope:** `<component_slug>` (or `system`)
- **Base Version:** `v0.1` | **Kind:** `cad` / `cfd` / `thermal` / `print-fit` / `bench`
- **Verdict:** `In-Progress` | `Promoted` | `Rejected` | `Inconclusive`

## 1. Hypothesis & Change Tested
<What changed relative to the base version and what outcome is predicted.>

## 2. Parameter Snapshot
See [params.json](./params.json) (and Git commit `<hash>`).

| Parameter | Base (`v0.1`) | Trial Value | Unit |
| :--- | ---: | ---: | :--- |
| `fillet_r` | 3.0 | 8.0 | mm |

## 3. Quantitative Results vs Spec Targets
| Metric | Spec Target | Measured | Pass? | Source / Artifact |
| :--- | :--- | :--- | :---: | :--- |
| Pressure Drop ΔP | `<= 100 Pa` | `88.4 Pa` | PASS | [monitors.png](./artifacts/monitors.png) |
| Max Non-Ortho | `< 70°` | `54.2°` | PASS | `log.checkMesh` |
| Part Mass | `<= 120 g` | `114.2 g` | PASS | CAD `measure` |

## 4. Visual / Physical Observations
- <Key observations from renders, CFD convergence plots, or physical print/bench test.>

## 5. Verdict, Next Actions & New Unknowns
- **Verdict:** `Promoted` -> tagged `<component>-v0.2` (or `Rejected` — reason documented).
- **New Unknowns Back-Propagated to `PROJECT_MAP.md`:**
  - <e.g., Enlarged fillet reduces boss clearance near M4 bolt #2 — check tool swing.>
```

---

## 4. Glossary (`GLOSSARY.md`) & Decision Records (`adrs/ADR-NNN-*.md`)

- **`GLOSSARY.md`:** Canonical names for every component, datum plane, shared parameter, and OpenFOAM patch (`inlet`, `outlet`, `walls`, `mrfZone`) so CAD, drawings, and CFD never drift.
- **`adrs/ADR-NNN-<slug>.md`:** `Status`, `Context`, `Options Considered` (with pros/cons/numbers), `Decision`, `Consequences`.
- **Optional GitHub Issue Export (`gh issue create`):** Title `[<comp>:S1][AFK] Tracer Bullet: ...`, labels `cad`, `afk`/`hitl`, body containing `Blocked by`, linked `PROJECT_MAP.md` / `DESIGN_SPEC.md`, and the slice's Hardware-TDD acceptance checklist.
