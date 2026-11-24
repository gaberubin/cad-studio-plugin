"""Reference parametric L-bracket in build123d (metric mm, Z-up).

Demonstrates the standard PARAMS + build(params=None) interface expected by
`run_build123d.py`.
"""

from __future__ import annotations

from build123d import (
    Align,
    Axis,
    BuildPart,
    BuildSketch,
    Circle,
    CounterBoreHole,
    Locations,
    Mode,
    Plane,
    Rectangle,
    SlotOverall,
    extrude,
    fillet,
)

PARAMS: dict[str, float] = {
    "width": 50.0,         # X width (mm)
    "base_depth": 40.0,    # Y depth of base flange (mm)
    "wall_height": 45.0,   # Z height of vertical flange (mm)
    "thickness": 5.0,      # Wall thickness (mm)
    "fillet_r": 4.0,       # Corner & inside gusset fillet radius (mm)
    "hole_d": 4.4,         # M4 clearance hole diameter (mm)
    "cbore_d": 8.2,        # M4 socket head counterbore diameter (mm)
    "cbore_depth": 2.5,    # Counterbore depth (mm)
    "hole_margin": 11.0,   # Hole center inset from edges (mm)
    "slot_len": 18.0,      # Adjustment slot length on vertical wall (mm)
}


def build(params: dict[str, float] | None = None):
    p = {**PARAMS, **(params or {})}
    w = float(p["width"])
    d = float(p["base_depth"])
    h = float(p["wall_height"])
    t = float(p["thickness"])
    r = min(float(p["fillet_r"]), t * 0.8)
    hm = float(p["hole_margin"])

    with BuildPart() as bracket:
        # Base flange on XY plane (Z: 0 -> t)
        with BuildSketch(Plane.XY):
            Rectangle(w, d, align=(Align.CENTER, Align.MIN))
        extrude(amount=t)

        # Vertical back flange (Y: 0 -> t, Z: 0 -> h)
        with BuildSketch(Plane.XY):
            Rectangle(w, t, align=(Align.CENTER, Align.MIN))
        extrude(amount=h)

        # Round outer vertical corners of base flange & top corners of back flange
        outer_base_edges = (
            bracket.edges()
            .filter_by(Axis.Z)
            .filter_by(lambda e: e.center().Y > d - 0.1)
        )
        fillet(outer_base_edges, radius=r)

        top_wall_edges = (
            bracket.edges()
            .filter_by(Axis.Y)
            .filter_by(lambda e: e.center().Z > h - 0.1 and abs(e.center().X) > w / 2 - 0.1)
        )
        fillet(top_wall_edges, radius=r)

        # Inside junction stress-relief fillet (along X at Y=t, Z=t)
        inner_corner = (
            bracket.edges()
            .filter_by(Axis.X)
            .filter_by(lambda e: abs(e.center().Y - t) < 0.2 and abs(e.center().Z - t) < 0.2)
        )
        if inner_corner:
            fillet(inner_corner, radius=r)

        # Two M4 counterbored mounting holes on top face of base flange (Z=t)
        with Locations(
            Plane(origin=(0, 0, t), x_dir=(1, 0, 0), z_dir=(0, 0, 1))
        ):
            with Locations(
                (-w / 2 + hm, d - hm),
                (w / 2 - hm, d - hm),
            ):
                CounterBoreHole(
                    radius=float(p["hole_d"]) / 2.0,
                    counter_bore_radius=float(p["cbore_d"]) / 2.0,
                    counter_bore_depth=float(p["cbore_depth"]),
                    depth=t,
                )

        # Adjustment slot centered on vertical flange (Y: 0 -> t)
        slot_z = t + (h - t) * 0.55
        with BuildSketch(Plane.XZ):
            with Locations((0, slot_z)):
                SlotOverall(float(p["slot_len"]), float(p["hole_d"]))
        extrude(amount=t * 2, both=True, mode=Mode.SUBTRACT)

    bracket.part.label = "parametric_bracket"
    return bracket.part


if __name__ == "__main__":
    part = build()
    print(f"Built {part.label}: volume={part.volume:.2f} mm^3, bbox={part.bounding_box().size}")
