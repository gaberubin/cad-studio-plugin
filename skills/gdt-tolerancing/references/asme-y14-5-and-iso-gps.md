# ASME Y14.5-2018 & ISO GPS Engineering Reference

Concise, rule-accurate GD&T reference for CAD Studio (`ASME Y14.5-2018` default, `ISO 1101` / `ISO 8015` on request).

---

## 1. Fundamental Differences: ASME Y14.5-2018 vs ISO GPS

| Topic | ASME Y14.5-2018 (Default) | ISO GPS (`ISO 1101` / `ISO 8015`) |
| :--- | :--- | :--- |
| **Default Size-Form Coupling** | **Rule #1 (Envelope Principle):** Perfect form at MMC is required automatically for every regular Feature of Size (FOS) unless overridden by `Ⓘ` (Independency) or stock material note. | **Independency Principle (`ISO 8015`):** Size and form are independent by default. Must add `Ⓔ` (Envelope) after a size dimension to enforce perfect form at MMC. |
| **Material Condition Default** | **RFS** (Regardless of Feature Size) for features; **RMB** (Regardless of Material Boundary) for datums — no symbol written. | Same (RFS/RMB default; write `Ⓜ` or `Ⓛ` explicitly when desired). |
| **Projection** | Third-Angle (standard in North America & SolidCraft default) | First-Angle (Europe/Asia) — always show projection symbol |
| **General Tolerance Note** | **General Profile Note** preferred in 2018: e.g., `UNLESS OTHERWISE SPECIFIED: ⌓ 0.4 | A | B | C` (replaces ambiguous `±` title block tolerances for untoleranced surfaces). | `ISO 22081` (modern general geometrical + size spec) or legacy `ISO 2768-mK` (note: `ISO 2768-2` was withdrawn and replaced by `ISO 22081`). |
| **Concentricity & Symmetry** | **REMOVED in ASME Y14.5-2018!** Use **Position (`⌖`)** (for coaxiality/symmetry of FOS) or **Runout (`↗`/`⌰`)** / **Profile (`⌓`)** instead. | Still valid in `ISO 1101` (`◎` coaxiality/concentricity, `⌯` symmetry), though Position/Runout are often preferred for inspectability. |
| **Units (CAD Studio)** | Metric **`mm`** and **`deg`** (ASME Y14.5M metric convention: leading zero omitted for inches, **leading zero INCLUDED for mm**, e.g. `0.25`, not `.25`). | Metric **`mm`** and **`deg`** (leading zero included: `0.25`). |

---

## 2. Active Geometric Characteristics & Legal Rules

| Category | Symbol | Key (`gdt_scheme.json`) | Datums Allowed? | `Ø` Zone? | `Ⓜ`/`Ⓛ` on Feature? | Primary Engineering Use |
| :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| **Form** | `⎯` | `straightness` | **NO** | Axis only | Axis FOS only | Straightness of surface element or derived median line |
| **Form** | `⏥` | `flatness` | **NO** | NO | Center plane only | Primary Datum `A` seating face, sealing/gasket faces |
| **Form** | `○` | `circularity` | **NO** | NO | NO | Bearing seats, sealing O-ring grooves (cross-sectional roundness) |
| **Form** | `⌭` | `cylindricity` | **NO** | NO | NO | Precision shafts, pistons, hydraulic bores (3D form) |
| **Profile** | `⌒` | `profile_line` | Optional | NO | NO | 2D cross-section contour (airfoils, cam lobes) |
| **Profile** | `⌓` | `profile_surface` | Optional | NO | NO | 3D freeform surfaces, sheet metal, housings, **general all-over tolerance** |
| **Orientation** | `∠` | `angularity` | **REQUIRED** | Axis only | FOS only | Angled faces, chamfer/mounting brackets |
| **Orientation** | `⊥` | `perpendicularity` | **REQUIRED** | Axis only | FOS only | Secondary Datum `B` to `A`, bore axes square to mounting flange |
| **Orientation** | `∥` | `parallelism` | **REQUIRED** | Axis only | FOS only | Mating guide rails, parallel faces of spacers/housings |
| **Location** | `⌖` | `position` | **REQUIRED** | Usually YES | **FOS ONLY** | Bolt patterns, dowel pins, coaxial bores, slots, tabs |
| **Runout** | `↗` | `circular_runout` | **REQUIRED** | NO | **NO (RFS only)** | Rotating shafts/pulleys (2D slice per revolution) |
| **Runout** | `⌰` | `total_runout` | **REQUIRED** | NO | **NO (RFS only)** | Precision rotating shafts/spindles (3D entire surface) |

*ISO GPS only (flagged as `ERROR` under `ASME_Y14_5_2018`):* `concentricity` (`◎`), `symmetry` (`⌯`).

### Non-Negotiable Syntax & Hierarchy Rules (Enforced by `gdt_tools.py lint`)
1. **Form controls never reference datums.** (`flatness`, `circularity`, `cylindricity`, `straightness` with datums → `ERROR`).
2. **Orientation, Location, and Runout ALWAYS require at least one datum** (except coaxial/pattern-locating composite lower segments or ISO special cases — standard single-segment requires >= 1 datum).
3. **Material condition modifiers (`Ⓜ` MMC / `Ⓛ` LMC) apply ONLY to Regular Features of Size (FOS)** (holes, pins, shafts, slots, tabs, opposed parallel faces — NEVER to planar surfaces, profiles, or runout!).
4. **Refinement hierarchy:** Orientation tolerance (`⊥`, `∥`, `∠`) on a feature MUST be strictly tighter than its Location (`⌖` / `⌓`) tolerance to the same datum; Form tolerance (`⏥`, `⌭`) MUST be tighter than Orientation and Size tolerance (under Rule #1).
5. **No duplicate datums** in a single FCF segment (e.g., `| A | A |` → `ERROR`).
6. **Basic dimensions:** Features controlled by Position (`⌖`) or Profile (`⌓`) with datums MUST be located by **Basic Dimensions** (`[50.00]`) from the referenced DRF — never `±` coordinate tolerances on the same locating dimension (avoids double-dimensioning).
7. **Projected Tolerance Zone (`Ⓟ`):** Use on threaded/press-fit holes in **fixed-fastener** assemblies (`T = (H - F)/2`) with projection height `>= max mating part thickness` to prevent fastener tilt interference.

---

## 3. Process-Calibrated GD&T Baseline Table (mm)

Use this table to auto-derive realistic Tier 1–2 GD&T and to catch impossible over-tolerancing (`gdt_tools.py lint` checks FCF values against these baselines):

| Control / Feature | FDM (`0.4 mm` nozzle) | SLA / Resin | 3-Axis CNC Milling | CNC Turning | Laser Cutting | Sheet Metal (Bent) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **General Profile (`⌓ \| t \| A \| B \| C`)** | `0.50 – 0.80` | `0.25 – 0.40` | `0.20 – 0.25` | `0.15 – 0.20` | `0.30` | `0.50 – 0.80` |
| **Tight Achievable Profile (no secondary op)** | `0.30` | `0.15` | `0.05` | `0.03` | `0.15` | `0.25` |
| **Datum `A` Flatness (`⏥`)** | `0.20 – 0.30` | `0.10 – 0.15` | `0.03 – 0.05` | `0.02` | `0.20` (stock) | `0.30 – 0.50` |
| **Perpendicularity (`⊥`)** | `0.25 – 0.40` | `0.15` | `0.03 – 0.05` | `0.02` | `0.15` | `0.40 – 0.60` |
| **Hole Position (`⌖ Øt Ⓜ`) — Fasteners** | `0.40 – 0.60` | `0.20 – 0.30` | `0.10 – 0.25` | `0.05 – 0.10` | `0.20 – 0.30` | `0.30 – 0.50` |
| **Precision Bore / Pin Position (`⌖ Øt`)** | `0.25` (ream/insert) | `0.12` | `0.025 – 0.05` | `0.02` | N/A | N/A |
| **Cylindricity / Circularity (`⌭`/`○`)** | `0.20` | `0.08` | `0.015 – 0.025` | `0.010 – 0.015` | `0.15` | N/A |
| **Total Runout (`⌰`)** | N/A | `0.15` | `0.03 – 0.05` | `0.015 – 0.025` | N/A | N/A |
| **Linear Size Tolerance (standard)** | `±0.20` | `±0.10` | `±0.05 – 0.10` | `±0.025 – 0.05` | `±0.10` | `±0.20 – 0.30` |

> **Hard Minimum Floor:** If an FCF requests a tolerance tighter than the **Tight Achievable** floor above without `"secondary_op": true` (e.g., grinding, reaming, honing, EDM, lapping), `gdt_tools.py lint` raises a `WARNING` so you either relax the tolerance or explicitly call out the secondary operation!

---

## 4. Key Engineering Formulas (Implemented in `gdt_tools.py`)

### Fastener True Position (Zero Interference at MMC)
- **Floating Fastener** (both parts have clearance holes, bolt + nut):
  $$T = H_{\text{MMC}} - F_{\text{MMC}}$$
- **Fixed Fastener** (one part has threaded/press hole, mating part has clearance hole — **add `Ⓟ`** to threaded hole):
  $$T_1 + T_2 = H_{\text{MMC}} - F_{\text{MMC}} \quad \text{(equal split: } T = \frac{H_{\text{MMC}} - F_{\text{MMC}}}{2}\text{)}$$

### Virtual Condition (VC) & Bonus Tolerance
- **Internal FOS (Hole/Slot):**
  - $\text{MMC} = \text{min size}$, $\text{LMC} = \text{max size}$
  - At `Ⓜ`: $\text{VC}_{\text{MMC}} = \text{MMC} - T_{\text{geo}}$ (worst-case smallest mating pin envelope)
  - At `Ⓛ`: $\text{VC}_{\text{LMC}} = \text{LMC} + T_{\text{geo}}$ (worst-case wall-thickness preservation boundary)
  - Bonus tolerance at actual size $S$: $B = S - \text{MMC}$ (at `Ⓜ`) or $\text{LMC} - S$ (at `Ⓛ`)
- **External FOS (Shaft/Pin/Tab):**
  - $\text{MMC} = \text{max size}$, $\text{LMC} = \text{min size}$
  - At `Ⓜ`: $\text{VC}_{\text{MMC}} = \text{MMC} + T_{\text{geo}}$ (worst-case largest mating hole envelope)
  - At `Ⓛ`: $\text{VC}_{\text{LMC}} = \text{LMC} - T_{\text{geo}}$
  - Bonus tolerance at actual size $S$: $B = \text{MMC} - S$ (at `Ⓜ`) or $S - \text{LMC}$ (at `Ⓛ`)

### 1D Tolerance Stack-Up
For a loop of $n$ signed contributors with mean $m_i$ and half-tolerance $t_i$:
- **Nominal Gap:** $G_{\text{nom}} = \sum s_i m_i$
- **Worst-Case (WC):** $T_{\text{WC}} = \sum |t_i|$ (100% assembly guarantee — required for safety-critical/small-batch CNC)
- **Root-Sum-Square (RSS):** $T_{\text{RSS}} = \sqrt{\sum t_i^2}$ (statistical $3\sigma$ assuming centered normal distributions, ~99.73%)
- **Modified RSS (Bender 1.5×):** $T_{\text{MRSS}} = 1.5 \sqrt{\sum t_i^2}$ (accounts for mean shift $C_{pk} \approx 1.0$)
- **Variance Contribution:** $w_i = t_i^2 / \sum t_j^2$ (identifies which 1–2 features actually drive the stack-up!)
