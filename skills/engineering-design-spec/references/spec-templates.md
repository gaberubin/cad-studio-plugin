# Engineering Design Specification Templates

Choose the template matching the rigor tier selected in Step 1. Keep CAD dimensions in `mm` / `deg` and physics/CFD values in SI (`m`, `kg`, `s`, `K`, `Pa`, `W`).

---

## Tier 1 — Quick Prototype Template

```markdown
# Design Spec: <Project Name> (Quick Prototype)
- **Revision:** v0.1 | **Date:** YYYY-MM-DD | **Target CAD Engine:** SolidCraft / build123d

## 1. Goal
<1–3 sentences describing what this part does and how it will be used.>

## 2. Key Dimensions & Mating Parts
- **Overall envelope:** `<L> × <W> × <H> mm` (Z-up)
- **Mating hardware / interfaces:** <e.g., M3 screws, 608 bearing, 60×40 mm PCB>
- **Critical clearances:** <e.g., +0.25 mm slip fit for FDM>

## 3. Fabrication & Material
- **Process:** <e.g., FDM 0.4 mm nozzle, 0.2 mm layer height>
- **Material:** <e.g., PETG / PLA / 6061-T6 Al / 3 mm acrylic>
- **Print / machining orientation:** <e.g., flat base on Z=0, no supports>

## 4. GD&T Scheme (`[AGENT-DERIVED]` — `gdt_scheme.json`)
- **Standard:** `ASME Y14.5-2018` (metric mm, Rule #1) | **3D Nominal Mode:** `mean_of_tolerance` (FDM/SLA/laser) or `basic_nominal` (CNC)
- **Datum Reference Frame:** `A`: `<primary seating plane, Z=0>` | `B`: `<secondary face/bore>` | `C`: `<tertiary stop/clock>`
- **General Profile & Key FCFs:** `<paste concise output from gdt_tools.py markdown gdt_scheme.json>`

## 5. Driving Parameters
| Parameter | Value | Unit | Notes |
| :--- | ---: | :--- | :--- |
| `length` | 60.0 | mm | Overall X (basic from Datum B) |
| `wall_t` | 2.4 | mm | 6 perimeters @ 0.4 mm |

## 6. Quick Acceptance Checks
- [ ] Watertight solid matching envelope and mating clearances
- [ ] `gdt_tools.py lint gdt_scheme.json` passes with 0 errors
- [ ] Parametric rebuild passes with key parameter perturbed ±15%
- [ ] Multi-angle visual check confirms no missed cuts or floating geometry
```

---

## Tier 2 — Standard Engineering Template

```markdown
# Engineering Design Specification: <Project Name>
- **Revision:** v0.1 | **Date:** YYYY-MM-DD | **Owner:** <User>
- **Target CAD Engine:** SolidCraft / build123d | **CFD Required:** Yes / No

## 1. Purpose & Scope
<Problem statement, primary function, intended use case, and explicit non-goals.>

## 2. Functional & Performance Requirements
- **Primary functions:** <Bullet list of concrete behaviors>
- **Target performance:** <e.g., mass < 150 g, pressure drop < 50 Pa at 25 CFM, max surface temp < 65 °C>
- **Assumptions (`[ASSUMED]`):** <List every assumed value explicitly for sign-off>

## 3. Dimensional Envelope, GD&T & Mating Interfaces
- **Standard & Projection:** `ASME Y14.5-2018` (metric mm, Rule #1, third-angle) *(or `ISO GPS 1101/8015`)* | **3D Nominal Mode:** `basic_nominal` / `mean_of_tolerance`
- **Datum Reference Frame (3-2-1):** `DATUM_A` (`Z=0` primary seating face), `DATUM_B` (`<secondary>`), `DATUM_C` (`<tertiary>`)
- **Max envelope:** `<L> × <W> × <H> mm`
- **GD&T Register & Critical Stack-Ups:** Linked to [gdt_scheme.json](./gdt_scheme.json) *(generated via `gdt_tools.py markdown gdt_scheme.json`)*
- **Interfaces & COTS components:**
  | Interface | Mating Part / Standard | Critical Dimensions (mm) | Fit / FCF / Tolerance |
  | :--- | :--- | :--- | :--- |
  | Mount holes | ISO M4 SHCS | 4× Ø4.5 ±0.05 thru | `[⌖ \| Ø0.25 Ⓜ \| A \| B \| C]` |

## 4. Loads, Environment & Physics Targets
- **Mechanical loads:** <Force/torque magnitudes, directions, safety factor>
- **Fluid / CFD conditions (if applicable):** <Fluid, inlet velocity or flow rate, outlet BC, turbulence regime, Re estimate, target Cd/Cl/ΔP>
- **Thermal conditions (if applicable):** <Heat sources (W), ambient °C, max allowable °C, convection mode>
- **Environment:** <Operating temp range, moisture/dust, UV/chemical exposure>

## 5. Materials, Manufacturing & DFM Strategy
- **Material(s):** <Grade and key properties>
- **Manufacturing process(es):** <FDM / SLA / 3-axis CNC / laser / sheet metal>
- **DFM constraints:** <Min wall, fillets, draft/overhang limits, tool access, assembly sequence>

## 6. Parametric Model Driver Table
| Parameter | Nominal | Range | Unit | Rationale |
| :--- | ---: | :--- | :--- | :--- |
| `wall_t` | 3.0 | 2.0–5.0 | mm | Stiffness + FDM 0.4 mm nozzle |

## 7. Deliverables & Verification Plan
- **Deliverables:** `<name>.sc` / `.py`, `exports/<name>.step`, `exports/<name>.3mf`, `renders/<name>_sheet.png`, (optional `cfd/` report)
- **Verification Checklist:**
  - [ ] Quantitative geometry check (bbox, volume/mass, hole locations)
  - [ ] Parametric sweep check (rebuild clean across parameter range)
  - [ ] Multi-angle & section visual inspection
  - [ ] DFM & tolerance audit
  - [ ] CFD / thermal acceptance criteria met (if applicable)
```

---

## Tier 3 — Formal / Systems Engineering Template

```markdown
# Formal Engineering Specification: <System / Assembly Name>
- **Document ID:** SPEC-<SHORT>-001 | **Revision:** 0.1 (Draft) | **Date:** YYYY-MM-DD
- **Rigor Tier:** Tier 3 (Formal / Systems Engineering)
- **CAD / CAE Stack:** SolidCraft / build123d / OpenFOAM

## 1. Executive Summary & System Context
<Mission objective, system boundary, operating lifecycle, and out-of-scope items.>

## 2. Requirements Register
Priority: **MUST** (mandatory), **SHOULD** (target), **MAY** (stretch).
Verification Method: **A** (Analysis/Hand Calc), **I** (Inspection/CAD), **S** (Simulation/CFD/FEA), **T** (Physical Test).

| ID | Category | Priority | Requirement Statement | Target / Metric | Rationale | Method |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| REQ-001 | Envelope | MUST | External dimensions shall not exceed housing bay | `<= 120 × 80 × 45 mm` | Fits enclosure | I |
| REQ-002 | Structural | MUST | Bracket shall withstand vertical static load without yield | `F = 150 N`, `FoS >= 2.0` | Peak shock load | A, T |
| REQ-003 | Fluid/CFD | MUST | Internal duct pressure drop shall remain within fan curve | `ΔP <= 35 Pa` at `0.015 m³/s` | Fan stall margin | S |
| REQ-004 | DFM | MUST | Part shall be manufacturable without secondary machining | Min wall `>= 2.0 mm` | Cost target | I |

## 3. Interface Control Document (ICD) & GD&T Architecture (`[HITL]` Sign-Off)
- **Governing Standard:** `ASME Y14.5-2018` (metric mm, Rule #1 Envelope Principle) *(or `ISO GPS 1101/8015`)*
- **Master GD&T File:** [gdt_scheme.json](./gdt_scheme.json) *(paste full DRF, FCF Register, and WC/RSS/MC Stack-Up tables via `gdt_tools.py markdown gdt_scheme.json`)*
- **Inspection & Metrology Intent:** `<CMM datum simulation / functional GO-NOGO gage / Virtual Condition audit>`

| ICD ID | Subsystem A | Subsystem B | Type (Mech/Fluid/Elec/Thermal) | Geometry / Datum / Spec | FCF / Tolerance / Clearance |
| :--- | :--- | :--- | :--- | :--- | :--- |
| ICD-01 | Housing | Mounting Frame | Mechanical | 4× M4 on `[50 × 50 mm]` basic | `[⌖ \| Ø0.20 Ⓜ \| A \| B \| C]` |

## 4. Load Cases, Physics & Operating Environment
- **Load Cases:** Table of LC-1, LC-2 (normal, peak, fault) with vectors, boundary conditions, and required Factor of Safety.
- **CFD / Thermal Boundary Conditions:** Exact SI fluid properties ($\rho$, $\nu$, $c_p$, $k$), inlet/outlet profiles, heat fluxes, ambient limits.
- **Environmental Envelope:** Temperature, humidity/IP rating, corrosion, UV, vibration, service life.

## 5. First-Principles Sizing & Trade Study Summary
<Concise summary of analytical hand calculations (stress, deflection, Reynolds number, thermal resistance, mass budget) justifying baseline geometry and material selection.>

## 6. Parametric Architecture Table
| Parameter | Nominal | Min | Max | Unit | Linked REQ / ICD |
| :--- | ---: | ---: | ---: | :--- | :--- |
| `duct_d` | 40.0 | 32.0 | 48.0 | mm | REQ-003, ICD-02 |

## 7. Risk Register & FMEA (Preliminary)
| Risk ID | Failure Mode | Potential Cause | Severity (1–5) | Likelihood (1–5) | Mitigation |
| :--- | :--- | :--- | :---: | :---: | :--- |
| R-01 | Flow separation / high ΔP | Abrupt turn radius `< 1.5D` | 4 | 3 | Parametric sweep R/D >= 1.5 + OpenFOAM verification |

## 8. Verification & Traceability Matrix
| REQ ID | Verification Artifact / Test | Pass Criteria | Measured Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| REQ-001 | CAD `measure` bbox | `<= 120 × 80 × 45 mm` | TBD | Pending |
| REQ-003 | OpenFOAM `simpleFoam` ΔP | `<= 35 Pa` (converged) | TBD | Pending |

## 9. Assumptions, TBDs & Revision History
- `[ASSUMED]` items awaiting sign-off
- Revision log
```
