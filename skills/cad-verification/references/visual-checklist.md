# Visual & Geometric Inspection Checklist

Visually inspect rendered multi-angle PNGs (using your image-reading tool, e.g., `Read` / `read_file`) against every applicable item before handing files back.

## 1. Macro Geometry & Orientation
- [ ] Overall silhouette matches user intent from **Iso, Front, Top, and Right** views.
- [ ] Correct **Z-up** orientation and logical datum/origin placement (e.g., flat base sitting on `Z = 0` for 3D printing).
- [ ] Proportions look physically plausible (no accidentally swapped `X/Y/Z` or radius vs diameter mistakes — a classic `2×` error!).

## 2. Boolean & Topology Integrity
- [ ] **No floating bodies** or disconnected fragments (unless intentionally multi-part assembly).
- [ ] **Every cutout actually breaks through** the intended wall (check front/right/section views for thin leftover skins or missed cuts).
- [ ] **No unintended self-intersections** or overlapping parts in assemblies.
- [ ] Fillets and chamfers are smooth and didn't pinch adjacent walls or holes.

## 3. Internal Features & Assemblies (Use Section / Translucent Views)
- [ ] Internal standoffs, ribs, bosses, and snap hooks attach cleanly to the enclosure wall with adequate root thickness.
- [ ] Fasteners, PCBs, connectors, or mating halves have visible clearance and tool access (screwdriver/wrench clearance around counterbores and nuts).
- [ ] Moving joints/hinges/gears have visible running clearance and clear range of motion.

## 4. Manufacturability (DFM)
- [ ] No paper-thin slivers left between holes and edges (keep edge-to-hole wall `>= 1.5 × hole_d` or `>= 2 mm`).
- [ ] Flat resting face exists for 3D printing without needless supports.
- [ ] 2D DXF/SVG profiles consist of closed, non-overlapping contours with no stray construction lines.

## 5. 2D Engineering Drawings & GD&T Overlays (When Applicable)
- [ ] Orthographic views are properly aligned (Third-Angle for ASME Y14.5-2018; First-Angle if ISO GPS requested) and scaled cleanly within the title block border.
- [ ] Overall dimensions, basic dimensions (`[50.00]`), hole callouts, Datum Feature triangles (`A`/`B`/`C`), and boxed Feature Control Frames are crisp and readable with zero overlapping text/leaders.
- [ ] Governing standard note (Rule #1 / ISO 8015) and General Profile note are visible on the sheet.
- [ ] `drawing.check` / `solidcraft-cli check` and `gdt_tools.py lint gdt_scheme.json` report zero unresolved errors.
