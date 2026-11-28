# `gdt_scheme.json` Schema & Example

Every CAD Studio part stores its machine-readable GD&T specification in `gdt_scheme.json` alongside `DESIGN_SPEC.md` and the CAD source (`.sc` or `.py`). Both `gdt_tools.py` and `render_gdt_sheet.py` consume this exact file.

---

## Top-Level Fields

| Field | Required | Values / Notes |
| :--- | :---: | :--- |
| `schema_version` | Yes | `"1.0"` |
| `part_name` | Yes | Human-readable part title |
| `part_number` | Optional | Drawing / part ID (e.g., `"BRK-1001"`) |
| `revision` | Optional | e.g., `"A"` or `"0.1"` |
| `standard` | Yes | `"ASME_Y14_5_2018"` (default) or `"ISO_GPS_1101"` |
| `units` | Yes | `"mm"` (default) or `"in"` |
| `projection` | Yes | `"third_angle"` (ASME/SolidCraft default) or `"first_angle"` |
| `rigor_tier` | Yes | `1`, `2`, or `3` |
| `governance` | Yes | `"agent_derived"` (Tier 1), `"collaborative"` (Tier 2), or `"human_approved"` (Tier 3) |
| `process` | Yes | `"fdm"`, `"sla"`, `"cnc_mill"`, `"cnc_turn"`, `"laser"`, `"sheet_metal"` |
| `material` | Optional | e.g., `"6061-T6 Aluminum"` or `"PETG (FDM 0.4 mm nozzle)"` |
| `nominal_mode` | Yes | `"mean_of_tolerance"` (FDM/SLA/laser/direct-CAM) or `"basic_nominal"` (drawing-controlled CNC/sheet metal) |
| `rule1_envelope` | Optional | `true` for ASME Y14.5-2018 default; `false` for ISO 8015 Independency |
| `general_tolerance` | Yes | Object: `{"type": "profile_surface", "value": 0.25, "datums": ["A", "B", "C"], "note": "UNLESS OTHERWISE SPECIFIED: ALL SURFACES PROFILE 0.25 | A | B | C"}` (or ISO `{"type": "iso_22081", ...}` / `"iso_2768_mK"`) |
| `datums` | Yes | List of datum definitions (`A`, `B`, `C`, ...) with feature description, 3D alignment plane/axis, DOF constrained, and optional drawing anchor |
| `features` | Yes | List of controlled features with `id`, `name`, `feature_type` (`"plane"`, `"hole"`, `"pin"`, `"slot"`, `"tab"`, `"cylinder"`, `"surface"`), `is_fos` (bool), optional `size` (`nominal`, `tol_plus`, `tol_minus`, `qty`, `iso_fit`), and `fcfs` list |
| `stackups` | Optional | List of 1D tolerance stack-up loops with `name`, `target_min`, `target_max`, and `contributors` |
| `notes` | Optional | General engineering drawing notes (surface finish, break edges, thread spec, heat treat) |

---

## Complete Example (`gdt_scheme.json`)

```json
{
  "schema_version": "1.0",
  "part_name": "Servo Mounting Bracket",
  "part_number": "SMB-0100",
  "revision": "A",
  "standard": "ASME_Y14_5_2018",
  "units": "mm",
  "projection": "third_angle",
  "rigor_tier": 2,
  "governance": "collaborative",
  "process": "cnc_mill",
  "material": "6061-T6 Aluminum",
  "nominal_mode": "basic_nominal",
  "rule1_envelope": true,
  "general_tolerance": {
    "type": "profile_surface",
    "value": 0.25,
    "datums": ["A", "B", "C"],
    "note": "UNLESS OTHERWISE SPECIFIED: PROFILE OF ALL SURFACES 0.25 RELATIVE TO A|B|C; LINEAR DIMS ARE BASIC; BREAK ALL SHARP EDGES 0.3 MAX."
  },
  "datums": [
    {
      "label": "A",
      "precedence": 1,
      "feature": "Bottom mounting flange face",
      "feature_type": "plane",
      "is_fos": false,
      "cad_ref": "DATUM_A (Z = 0.00 plane)",
      "dof_constrained": "Z, Rx, Ry (3 DOF)",
      "overlay": {
        "anchor_mm": [110, 120],
        "symbol_mm": [110, 102]
      }
    },
    {
      "label": "B",
      "precedence": 2,
      "feature": "Primary pilot bore (Ø22 H7)",
      "feature_type": "hole",
      "is_fos": true,
      "cad_ref": "DATUM_B (Axis X=0, Y=0)",
      "dof_constrained": "X, Y (2 DOF)",
      "overlay": {
        "anchor_mm": [145, 165],
        "symbol_mm": [175, 185]
      }
    },
    {
      "label": "C",
      "precedence": 3,
      "feature": "Clocking dowel hole (Ø6 H7)",
      "feature_type": "hole",
      "is_fos": true,
      "cad_ref": "DATUM_C (Axis X=40, Y=0)",
      "dof_constrained": "Rz (1 DOF)",
      "overlay": {
        "anchor_mm": [185, 165],
        "symbol_mm": [215, 185]
      }
    }
  ],
  "features": [
    {
      "id": "F1",
      "name": "Mounting Flange Face (Datum A)",
      "feature_type": "plane",
      "is_fos": false,
      "basic_dims": [],
      "fcfs": [
        {
          "characteristic": "flatness",
          "tolerance": 0.05,
          "diameter_zone": false,
          "modifier": null,
          "datums": [],
          "overlay": {
            "anchor_mm": [125, 120],
            "box_mm": [135, 100]
          }
        }
      ]
    },
    {
      "id": "F2",
      "name": "Primary Pilot Bore (Datum B)",
      "feature_type": "hole",
      "is_fos": true,
      "size": {
        "qty": 1,
        "nominal": 22.0,
        "tol_plus": 0.021,
        "tol_minus": 0.0,
        "iso_fit": "H7",
        "prefix": "Ø"
      },
      "basic_dims": ["X=0.00", "Y=0.00"],
      "fcfs": [
        {
          "characteristic": "perpendicularity",
          "tolerance": 0.03,
          "diameter_zone": true,
          "modifier": "MMC",
          "datums": [{"label": "A", "modifier": null}],
          "overlay": {
            "anchor_mm": [145, 165],
            "box_mm": [180, 165]
          }
        }
      ]
    },
    {
      "id": "F3",
      "name": "4× M4 Clearance Mounting Holes",
      "feature_type": "hole",
      "is_fos": true,
      "size": {
        "qty": 4,
        "nominal": 4.5,
        "tol_plus": 0.10,
        "tol_minus": 0.05,
        "prefix": "Ø"
      },
      "basic_dims": ["PCD 50.00", "4× 90°"],
      "fcfs": [
        {
          "characteristic": "position",
          "tolerance": 0.20,
          "diameter_zone": true,
          "modifier": "MMC",
          "datums": [
            {"label": "A", "modifier": null},
            {"label": "B", "modifier": "MMB"},
            {"label": "C", "modifier": "MMB"}
          ],
          "overlay": {
            "anchor_mm": [170, 145],
            "box_mm": [220, 145]
          }
        }
      ]
    }
  ],
  "stackups": [
    {
      "id": "SU-01",
      "name": "Servo Shaft Axial Clearance to Backplate",
      "units": "mm",
      "target_min": 0.20,
      "target_max": 1.50,
      "contributors": [
        {"name": "Housing Pocket Depth", "sign": 1, "nominal": 25.00, "tol": 0.10, "distribution": "normal"},
        {"name": "Bearing Seat Step", "sign": -1, "nominal": 7.00, "tol": 0.05, "distribution": "normal"},
        {"name": "Servo Flange Thickness", "sign": -1, "nominal": 17.20, "tol": 0.15, "distribution": "normal"}
      ]
    }
  ],
  "notes": [
    "INTERPRET DRAWING PER ASME Y14.5-2018 (METRIC MM, RULE #1 ENVELOPE PRINCIPLE).",
    "SURFACE TEXTURE Ra 3.2 µm ALL MACHINED SURFACES UNLESS OTHERWISE SPECIFIED.",
    "REMOVE ALL BURRS AND BREAK SHARP EDGES 0.3 mm MAX."
  ]
}
```
