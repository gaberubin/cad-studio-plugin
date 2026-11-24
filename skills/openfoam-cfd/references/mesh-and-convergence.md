# CAD-to-CFD Meshing & Convergence Guide

## 1. CAD Geometry Preparation (Before Meshing)
1. **Scale `mm -> m`:** Verify STL extents in metres (`surfaceCheck constant/triSurface/<part>.stl`). A 100 mm bracket must measure `0.100 m`, NOT `100 m`.
2. **Watertightness & Orientation:** Ensure closed, manifold STL with consistent outward normals (`surfaceCheck` reports zero open edges / illegal triangles).
3. **Defeature for CFD:** Suppress cosmetic engravings, knurling, tiny `< 0.5 mm` chamfers, and fastener threads — they force excessive `snappyHexMesh` cell counts without changing bulk flow.
4. **Domain Sizing (External Aero):**
   - Upstream: `3–5 × L`
   - Downstream (wake): `8–12 × L`
   - Sides & Top: `3–5 × W` / `H` (keep blockage ratio $A_{\text{frontal}} / A_{\text{tunnel}} < 3\text{–}5\%$).
5. **Internal Flow Extensions:** Extend inlet and outlet stubs by `3–5 × D_h` straight sections so flow develops cleanly and avoids reverse flow right on the outlet patch.

---

## 2. `checkMesh` Quality Gate Thresholds

Run `checkMesh -allGeometry -allTopology` after every `blockMesh` / `snappyHexMesh`.

| Metric | Good (Target) | Acceptable (Use Non-Ortho Correctors) | Fail (Remesh Before Solving!) |
| :--- | :--- | :--- | :--- |
| **Overall status** | `Mesh OK.` | `Mesh OK.` | Any `Failed N mesh checks.` |
| **Max Non-Orthogonality** | `< 60°` | `60° – 70°` (`nNonOrthogonalCorrectors 2` + `limited 0.5`) | `> 75°` (risk of divergence) |
| **Max Skewness** | `< 2.0` | `2.0 – 4.0` | `> 4.0` |
| **Max Aspect Ratio** | `< 20` (core) / `< 100` (BL) | `< 100` (core) | `> 1000` outside boundary layers |
| **Min Cell Volume** | `> 0` (positive) | `> 0` | `<= 0` (fatal!) |
| **Concave / Severely Warped Cells** | `0` | `0` | Any `> 0` |

### Fast Fixes for Common `snappyHexMesh` Issues
- **Mesh snaps onto wrong side (inside vs outside):** Check `locationInMesh`! For external aero it must lie in the freestream *outside* the solid; for internal flow it must lie cleanly *inside* the fluid channel away from walls.
- **High non-orthogonality / skewness:** Increase `nSmoothPatch` (e.g., `5`), tighten `meshQualityControls` (`maxNonOrtho 65;`, `maxInternalSkewness 4;`), ensure `blockMesh` background cells are near-cubic (aspect ratio `~1`) around the CAD surface.
- **Sharp trailing edges or corners eaten away:** Run `surfaceFeatureExtract` with `includedAngle 150;` and add the resulting `.eMesh` under `castellatedMeshControls.features`.
- **Poor prism layer collapse:** Reduce `nSurfaceLayers` first (e.g., `3` layers), set `relativeSizes true`, `finalLayerThickness 0.4`, `minThickness 0.1`, `featureAngle 130`.

---

## 3. Convergence & Verification Checklist

Never trust raw residuals alone — check ALL FOUR criteria:
1. **Scaled Residuals:** Drop by at least `3–4` orders of magnitude (typically `< 1e-4` for `U`, `k`, `omega`, `T`, and `< 1e-3` to `1e-4` for `p`/`p_rgh`).
2. **Integral Quantity Stability:** Target metrics ($C_d$, $C_l$, $\Delta P$, $T_{\max}$, torque) flatten out with `< 1%` drift over the last `15–20%` of iterations (or steady periodic oscillation in unsteady wake flows, where you report the time-averaged mean + RMS).
3. **Conservation Balance:**
   - Mass flux: $\left|\frac{\dot{m}_{\text{in}} + \dot{m}_{\text{out}}}{\dot{m}_{\text{in}}}\right| < 0.5\%$.
   - Thermal energy (for CHT/buoyant): $\left|\dot{Q}_{\text{in}} - \dot{Q}_{\text{out}}\right| / \dot{Q}_{\text{in}} < 2\%$.
4. **Physical Plausibility & Mesh Independence:**
   - Compare $C_d$ or $\Delta P$ against first-principles hand estimates (e.g., Darcy-Weisbach, bluff-body $C_d$, $Q = \dot{m} c_p \Delta T$).
   - For Tier 2–3 engineering sign-off, run at least one refined mesh (`~1.5×` finer cell size in key regions) to confirm the target metric shifts `< 3–5%`.
