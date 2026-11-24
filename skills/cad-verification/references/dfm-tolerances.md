# DFM & Mechanical Tolerance Reference (Metric mm)

Practical baseline engineering values. Always override with user- or shop-specific specs when given.

## 1. Process Design Rules

| Parameter | FDM (0.4 mm nozzle) | SLA / Resin | 3-Axis CNC Milling | Laser Cutting (CO2/Fiber) | Sheet Metal |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Min structural wall** | `1.6 mm` (min `1.2 mm`, 3 perimeters) | `1.0 mm` (supported) / `1.5 mm` | `0.8 mm` (Al) / `1.5 mm` (plastic) | `>= 1.0 × t` (min `1.5 mm`) | `t >= 0.8 mm` |
| **Min hole diameter** | `2.0 mm` (undersizes ~`0.2 mm`) | `0.8 mm` | `>= 2.0 mm` (depth `<= 4×D`) | `>= 0.5 × t` (min `1.0 mm`) | `>= 1.0 × t` |
| **General tolerance** | `±0.2 mm` (XY), `±0.15 mm` (Z) | `±0.1 mm` | `±0.05–0.12 mm` | `±0.1 mm` (kerf `0.15–0.25 mm`) | `±0.2 mm` |
| **Max overhang (no support)** | `45°` from vertical | `30–45°` (needs supports/drains) | N/A (avoid undercuts) | 2D only | Bend radius `>= 1.0 × t` |
| **Max unsupported bridge** | `10–15 mm` | Avoid flat islands | N/A | N/A | Flange height `>= 4 × t` |
| **Internal pocket corners** | Any (chamfer bottom edge `0.4 mm` vs elephant's foot) | Any (`>= 0.3 mm` fillet) | Fillet `>= endmill_r + 0.5 mm` (typical `>= 2–3 mm`) | Sharp ok (slight beam radius `~0.1 mm`) | Relief cuts at bends (`>= t`) |

## 2. Mating Clearances (Per Side — Double for Total Diametral Gap)

| Fit Type | FDM (0.4 mm nozzle) | SLA / Resin | CNC Machined | Laser-Cut Tab/Slot |
| :--- | :--- | :--- | :--- | :--- |
| **Tight / Press fit** | `0.05 – 0.10 mm` | `0.05 mm` | `0.00 – 0.02 mm` | Subtract `0.5 × kerf` |
| **Snug / Snap / Alignment** | `0.15 – 0.20 mm` | `0.10 – 0.15 mm` | `0.03 – 0.05 mm` | Nominal (`0.00 mm`) |
| **Sliding / Lid / Slip fit** | `0.25 – 0.35 mm` | `0.15 – 0.25 mm` | `0.05 – 0.10 mm` | `+0.05 – 0.10 mm` |
| **Print-in-place hinge/gear** | `0.30 – 0.45 mm` | `0.20 – 0.30 mm` | N/A | N/A |

## 3. ISO Metric Fasteners (M2 – M8, mm)

| Size | Close Clearance | Normal Clearance | FDM Clearance | Tap Drill (Metal) | Direct Plastic Self-Tap | SHCS Head Ø / Depth | Heat-Set Insert Hole Ø (CNC Kitchen / Ruthex) | Min Boss OD |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **M2** | `2.2` | `2.4` | `2.4` | `1.6` | `1.8` | `4.2 / 2.2` | `3.2` (depth `4.0`) | `6.0` |
| **M2.5** | `2.7` | `2.9` | `2.9` | `2.05` | `2.2` | `4.8 / 2.7` | `4.0` (depth `5.0`) | `7.0` |
| **M3** | `3.2` | `3.4` | `3.4` | `2.5` | `2.7` | `5.8 / 3.3` | `4.0` (depth `6.0`) | `7.5` |
| **M4** | `4.3` | `4.5` | `4.6` | `3.3` | `3.6` | `7.4 / 4.3` | `5.6` (depth `8.5`) | `9.5` |
| **M5** | `5.3` | `5.5` | `5.6` | `4.2` | `4.5` | `9.0 / 5.3` | `6.4` (depth `10.0`) | `11.5` |
| **M6** | `6.4` | `6.6` | `6.8` | `5.0` | `5.4` | `10.6 / 6.3` | `8.0` (depth `13.0`) | `14.0` |
| **M8** | `8.4` | `9.0` | `9.0` | `6.8` | `7.2` | `13.6 / 8.3` | `9.6` (depth `13.0`) | `17.5` |

*Countersink (ISO 10642 / DIN 7991 90° flat head):* `M2: 4.4`, `M3: 6.4`, `M4: 8.6`, `M5: 10.6`, `M6: 12.6`, `M8: 16.8 mm` outer diameter.

## 4. Common Mechanical / Electronics Cutouts (With FDM Clearance)

| Feature | Recommended Cutout Size (mm) | Notes |
| :--- | :--- | :--- |
| **USB-C receptacle** | `9.6 × 3.8` (`R 1.8` ends) | Allow `12.5 × 7.0` outer recess for plug boot |
| **Micro-USB** | `8.4 × 3.4` | Allow `11.0 × 6.5` plug boot clearance |
| **RJ45 Ethernet** | `16.4 × 13.8` | Verify latch side orientation |
| **Standard 2.54 mm header** | `N × 2.54 + 0.6` by `3.2` | Single row; `+2.54` per extra row |
| **608 bearing press/snug pocket** | `OD 22.15–22.25`, `ID 7.85` (post), `H 7.0` | `22.0 × 8.0 × 7.0` nominal bearing |

## 5. High-Impact DFM Habits
- **FDM horizontal holes:** Use teardrop top profiles or `45°` roof chamfers on horizontal holes `> 6 mm` to avoid sagging.
- **FDM counterbores facing downward:** Add a `0.2 mm` (1-layer) sacrificial bridge membrane across the step so the upper bore prints cleanly without supports, then drill through.
- **Stress concentrations:** Add fillets (`>= 1.5 mm`) at all load-bearing L-junctions and boss roots; avoid sharp `90°` internal re-entrant corners.
- **Assembly chamfers:** Add `0.5–1.0 mm × 45°` lead-in chamfers on pins, snap tabs, and mating lips.
