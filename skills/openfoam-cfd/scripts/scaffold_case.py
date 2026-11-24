#!/usr/bin/env python3
"""Scaffold a clean, SI-scaled OpenFOAM case directly from a CAD STL file.

Supports both OpenFOAM Foundation (v11-v14: `foamRun`, `surfaceFeatures`,
`physicalProperties`, `momentumTransport`, `fvModels`) and OpenCFD (`v23xx`/`v24xx`:
`simpleFoam`/`buoyantSimpleFoam`/`interFoam`, `surfaceFeatureExtract`,
`transportProperties`, `turbulenceProperties`).

Automatically converts CAD STL geometry from mm -> m (unless `--units m`), computes
bounding box, Reynolds number, turbulence inlet parameters (k, omega), and writes
valid OpenFOAM dictionaries (`0/`, `constant/`, `system/`, `Allrun`, `Allclean`).
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import re
import shutil
import struct
import sys
from pathlib import Path

FLUIDS = {
    "air": {"rho": 1.204, "nu": 1.516e-5, "mu": 1.825e-5, "cp": 1007.0, "Pr": 0.713, "molWeight": 28.96},
    "water": {"rho": 998.2, "nu": 1.004e-6, "mu": 1.002e-3, "cp": 4184.0, "Pr": 6.99, "molWeight": 18.015},
}


def auto_detect_flavor() -> str:
    for pat in ("/opt/openfoam*/etc/bashrc", "/usr/lib/openfoam/openfoam*/etc/bashrc"):
        matches = sorted(glob.glob(pat), reverse=True)
        if matches:
            p = Path(matches[0])
            root = p.parent.parent
            if list(root.glob("platforms/*/bin/foamRun")) and not list(root.glob("platforms/*/bin/simpleFoam")):
                return "foundation"
            text = p.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"WM_PROJECT_VERSION=([^\s;\"']+)", text)
            if m and m.group(1).isdigit() and int(m.group(1)) >= 11:
                return "foundation"
            return "opencfd"
    if shutil.which("foamRun") and not shutil.which("simpleFoam"):
        return "foundation"
    # Check dpkg marker when running inside a sandbox where /opt isn't mounted
    if list(Path("/usr/share/doc").glob("openfoam1[1-9]*")):
        return "foundation"
    return "opencfd"


def read_and_scale_stl(src: Path, dst: Path, scale: float, solid_name: str) -> dict:
    """Read binary or ASCII STL, scale coordinates by `scale`, write binary STL, return SI bbox."""
    raw = src.read_bytes()
    is_binary = False
    tri_count = 0
    if len(raw) >= 84:
        tri_count = struct.unpack("<I", raw[80:84])[0]
        if 84 + tri_count * 50 == len(raw) and tri_count > 0:
            is_binary = True

    tris = []
    if is_binary:
        off = 84
        for _ in range(tri_count):
            vals = struct.unpack_from("<12f", raw, off)
            off += 50
            n = (vals[0], vals[1], vals[2])
            v0 = (vals[3] * scale, vals[4] * scale, vals[5] * scale)
            v1 = (vals[6] * scale, vals[7] * scale, vals[8] * scale)
            v2 = (vals[9] * scale, vals[10] * scale, vals[11] * scale)
            tris.append((n, v0, v1, v2))
    else:
        text = raw.decode("utf-8", errors="ignore")
        cur_n = (0.0, 0.0, 0.0)
        verts = []
        for line in text.splitlines():
            parts = line.strip().split()
            if not parts:
                continue
            head = parts[0].lower()
            if head == "facet" and len(parts) >= 5 and parts[1].lower() == "normal":
                cur_n = (float(parts[2]), float(parts[3]), float(parts[4]))
                verts = []
            elif head == "vertex" and len(parts) >= 4:
                verts.append((float(parts[1]) * scale, float(parts[2]) * scale, float(parts[3]) * scale))
            elif head == "endfacet" and len(verts) == 3:
                tris.append((cur_n, verts[0], verts[1], verts[2]))
                verts = []

    if not tris:
        raise RuntimeError(f"No triangles parsed from STL: {src}")

    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    for _, v0, v1, v2 in tris:
        for x, y, z in (v0, v1, v2):
            if x < min_x: min_x = x
            if y < min_y: min_y = y
            if z < min_z: min_z = z
            if x > max_x: max_x = x
            if y > max_y: max_y = y
            if z > max_z: max_z = z

    dst.parent.mkdir(parents=True, exist_ok=True)
    header = f"OpenFOAM SI STL ({solid_name})".encode("ascii")[:80].ljust(80, b"\x00")
    out = bytearray(header)
    out.extend(struct.pack("<I", len(tris)))
    for n, v0, v1, v2 in tris:
        out.extend(struct.pack("<12fH", *n, *v0, *v1, *v2, 0))
    dst.write_bytes(bytes(out))

    sx, sy, sz = max_x - min_x, max_y - min_y, max_z - min_z
    return {
        "triangles": len(tris),
        "min_m": [min_x, min_y, min_z],
        "max_m": [max_x, max_y, max_z],
        "size_m": [sx, sy, sz],
        "center_m": [(min_x + max_x) / 2.0, (min_y + max_y) / 2.0, (min_z + max_z) / 2.0],
        "frontal_area_m2": max(sy * sz, 1e-9),
    }


def foam_header(cls: str, obj: str, location: str | None = None) -> str:
    loc_line = f'    location    "{location}";\n' if location else ""
    return (
        "FoamFile\n"
        "{\n"
        "    version     2.0;\n"
        "    format      ascii;\n"
        f"    class       {cls};\n"
        f"{loc_line}"
        f"    object      {obj};\n"
        "}\n\n"
    )


def write_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Scaffold an SI-scaled OpenFOAM case from a CAD STL.")
    parser.add_argument("stl", type=Path, help="Input CAD STL file")
    parser.add_argument("--case-dir", type=Path, required=True, help="Target OpenFOAM case directory")
    parser.add_argument(
        "--type",
        choices=["external-aero", "internal-flow", "thermal-convection", "rotating-mrf", "multiphase-vof"],
        default="external-aero",
        help="CFD analysis preset",
    )
    parser.add_argument("--flavor", choices=["auto", "foundation", "opencfd"], default="auto", help="OpenFOAM flavor")
    parser.add_argument("--units", choices=["mm", "m"], default="mm", help="Input STL units (default: mm -> scaled ×0.001)")
    parser.add_argument("--fluid", choices=["air", "water"], default="air")
    parser.add_argument("--velocity", type=float, default=10.0, help="Inlet/freestream velocity along +X (m/s)")
    parser.add_argument("--turbulence-intensity", type=float, default=0.03, help="Inlet turbulence intensity (fraction)")
    parser.add_argument("--temp-in", type=float, default=298.15, help="Inlet/ambient temperature in K (thermal-convection)")
    parser.add_argument("--wall-temp", type=float, default=343.15, help="Heated body temperature in K (thermal-convection)")
    parser.add_argument("--rpm", type=float, default=1500.0, help="Rotation speed in RPM (rotating-mrf)")
    parser.add_argument("--end-time", type=float, default=None, help="Iterations (steady) or seconds (transient)")
    parser.add_argument("--n-procs", type=int, default=4, help="Parallel decomposition count")
    args = parser.parse_args()

    src_stl = args.stl.resolve()
    if not src_stl.exists():
        print(f"Error: STL not found: {src_stl}", file=sys.stderr)
        return 1

    flavor = auto_detect_flavor() if args.flavor == "auto" else args.flavor
    is_foundation = flavor == "foundation"

    case = args.case_dir.resolve()
    solid_name = src_stl.stem
    scale = 0.001 if args.units == "mm" else 1.0
    # Foundation v11+ looks in constant/geometry/ (and falls back to triSurface); OpenCFD uses constant/triSurface/
    stl_subdir = "geometry" if is_foundation else "triSurface"
    dst_stl = case / "constant" / stl_subdir / f"{solid_name}.stl"
    bbox = read_and_scale_stl(src_stl, dst_stl, scale, solid_name)

    fluid = FLUIDS[args.fluid]
    sx, sy, sz = bbox["size_m"]
    L_char = max(sx, sy, sz, 1e-4)
    U = max(abs(args.velocity), 1e-3)
    Re = U * L_char / fluid["nu"]
    turbulent = Re > 2300.0
    intensity = args.turbulence_intensity
    k_in = 1.5 * (U * intensity) ** 2
    length_scale = max(0.07 * L_char, 1e-4)
    omega_in = math.sqrt(k_in) / (0.09 ** 0.25 * length_scale)
    nut_in = k_in / max(omega_in, 1e-9)

    min_x, min_y, min_z = bbox["min_m"]
    max_x, max_y, max_z = bbox["max_m"]
    cx, cy, cz = bbox["center_m"]

    if args.type == "internal-flow":
        pad = 0.05 * L_char
        dmin = (min_x - pad, min_y - pad, min_z - pad)
        dmax = (max_x + pad, max_y + pad, max_z + pad)
        loc_in_mesh = (cx, cy, cz)
        nx, ny, nz = 40, 24, 24
    else:
        dmin = (min_x - 3.0 * sx, min_y - 3.0 * max(sy, L_char * 0.5), min_z - 3.0 * max(sz, L_char * 0.5))
        dmax = (max_x + 8.0 * sx, max_y + 3.0 * max(sy, L_char * 0.5), max_z + 3.0 * max(sz, L_char * 0.5))
        loc_in_mesh = (dmin[0] + 0.15 * (dmax[0] - dmin[0]), cy, dmax[2] - 0.15 * (dmax[2] - dmin[2]))
        base_cell = max(L_char / 4.0, 1e-4)
        nx = max(24, min(80, int(round((dmax[0] - dmin[0]) / base_cell))))
        ny = max(16, min(50, int(round((dmax[1] - dmin[1]) / base_cell))))
        nz = max(16, min(50, int(round((dmax[2] - dmin[2]) / base_cell))))

    if is_foundation:
        solver_module_map = {
            "external-aero": "incompressibleFluid",
            "internal-flow": "incompressibleFluid",
            "thermal-convection": "fluid",
            "rotating-mrf": "incompressibleFluid",
            "multiphase-vof": "incompressibleVoF",
        }
        app_name = "foamRun"
        solver_module = solver_module_map[args.type]
        run_cmd = "foamRun"
    else:
        solver_map = {
            "external-aero": "simpleFoam",
            "internal-flow": "simpleFoam",
            "thermal-convection": "buoyantSimpleFoam",
            "rotating-mrf": "simpleFoam",
            "multiphase-vof": "interFoam",
        }
        app_name = solver_map[args.type]
        solver_module = None
        run_cmd = app_name

    is_transient = args.type == "multiphase-vof"
    end_time = args.end_time if args.end_time is not None else (2.0 if is_transient else 500)
    delta_t = 0.001 if is_transient else 1
    write_interval = 0.2 if is_transient else 100

    # --- system/blockMeshDict ---
    x0, y0, z0 = dmin
    x1, y1, z1 = dmax
    block_mesh = foam_header("dictionary", "blockMeshDict") + f"""scale 1;

vertices
(
    ({x0:.6g} {y0:.6g} {z0:.6g})
    ({x1:.6g} {y0:.6g} {z0:.6g})
    ({x1:.6g} {y1:.6g} {z0:.6g})
    ({x0:.6g} {y1:.6g} {z0:.6g})
    ({x0:.6g} {y0:.6g} {z1:.6g})
    ({x1:.6g} {y0:.6g} {z1:.6g})
    ({x1:.6g} {y1:.6g} {z1:.6g})
    ({x0:.6g} {y1:.6g} {z1:.6g})
);

blocks
(
    hex (0 1 2 3 4 5 6 7) ({nx} {ny} {nz}) simpleGrading (1 1 1)
);

boundary
(
    inlet
    {{
        type patch;
        faces ((0 4 7 3));
    }}
    outlet
    {{
        type patch;
        faces ((1 2 6 5));
    }}
    sides
    {{
        type patch;
        faces
        (
            (0 1 5 4)
            (2 3 7 6)
            (0 3 2 1)
            (4 5 6 7)
        );
    }}
);
"""
    write_file(case / "system" / "blockMeshDict", block_mesh)

    # --- Feature extraction dict ---
    if is_foundation:
        sfe = foam_header("dictionary", "surfaceFeaturesDict") + f"""surfaces ("{solid_name}.stl");
includedAngle   150;
"""
        write_file(case / "system" / "surfaceFeaturesDict", sfe)
        feature_cmd = "surfaceFeatures"
    else:
        sfe = foam_header("dictionary", "surfaceFeatureExtractDict") + f"""{solid_name}.stl
{{
    extractionMethod    extractFromSurface;
    includedAngle       150;
    writeObj            no;
}}
"""
        write_file(case / "system" / "surfaceFeatureExtractDict", sfe)
        feature_cmd = "surfaceFeatureExtract"

    # --- system/snappyHexMeshDict ---
    wake_max_x = min(dmax[0], max_x + 4.0 * sx)
    wake_pad = 0.75 * max(sy, sz)
    if is_foundation:
        stl_geom_block = f"""    {solid_name}
    {{
        type triSurface;
        file "{solid_name}.stl";
    }}"""
        box_type = "box"
        region_level_line = "            level 2;"
        loc_keyword = "insidePoint"
        medial_key = "minMedianAxisAngle"
    else:
        stl_geom_block = f"""    {solid_name}.stl
    {{
        type triSurfaceMesh;
        name {solid_name};
    }}"""
        box_type = "searchableBox"
        region_level_line = "            levels ((1E15 2));"
        loc_keyword = "locationInMesh"
        medial_key = "minMedialAxisAngle"

    snappy = foam_header("dictionary", "snappyHexMeshDict") + f"""castellatedMesh true;
snap            true;
addLayers       true;

geometry
{{
{stl_geom_block}
    refinementBox
    {{
        type {box_type};
        min ({min_x - 0.5 * sx:.6g} {min_y - wake_pad:.6g} {min_z - wake_pad:.6g});
        max ({wake_max_x:.6g} {max_y + wake_pad:.6g} {max_z + wake_pad:.6g});
    }}
}};

castellatedMeshControls
{{
    maxLocalCells 500000;
    maxGlobalCells 2000000;
    minRefinementCells 10;
    maxLoadUnbalance 0.10;
    nCellsBetweenLevels 3;

    features
    (
        {{
            file "{solid_name}.eMesh";
            level 3;
        }}
    );

    refinementSurfaces
    {{
        {solid_name}
        {{
            level (2 3);
            patchInfo {{ type wall; }}
        }}
    }}

    resolveFeatureAngle 30;

    refinementRegions
    {{
        refinementBox
        {{
            mode inside;
{region_level_line}
        }}
    }}

    {loc_keyword} ({loc_in_mesh[0]:.6g} {loc_in_mesh[1]:.6g} {loc_in_mesh[2]:.6g});
    allowFreeStandingZoneFaces true;
}}

snapControls
{{
    nSmoothPatch 4;
    tolerance 2.0;
    nSolveIter 40;
    nRelaxIter 5;
    nFeatureSnapIter 10;
    implicitFeatureSnap false;
    explicitFeatureSnap true;
    multiRegionFeatureSnap false;
}}

addLayersControls
{{
    relativeSizes true;
    layers
    {{
        "{solid_name}.*"
        {{
            nSurfaceLayers 3;
        }}
    }}
    expansionRatio 1.2;
    finalLayerThickness 0.4;
    minThickness 0.1;
    nGrow 0;
    featureAngle 130;
    slipFeatureAngle 30;
    nRelaxIter 5;
    nSmoothSurfaceNormals 1;
    nSmoothNormals 3;
    nSmoothThickness 10;
    maxFaceThicknessRatio 0.5;
    maxThicknessToMedialRatio 0.3;
    {medial_key} 90;
    nBufferCellsNoExtrude 0;
    nLayerIter 50;
}}

meshQualityControls
{{
    maxNonOrtho 65;
    maxBoundarySkewness 20;
    maxInternalSkewness 4;
    maxConcave 80;
    minVol 1e-13;
    minTetQuality 1e-15;
    minArea -1;
    minTwist 0.02;
    minDeterminant 0.001;
    minFaceWeight 0.02;
    minVolRatio 0.01;
    minTriangleTwist -1;
    nSmoothScale 4;
    errorReduction 0.75;
}}

writeFlags (scalarLevels layerSets layerFields);
mergeTolerance 1e-6;
"""
    write_file(case / "system" / "snappyHexMeshDict", snappy)

    # --- system/decomposeParDict ---
    decomp = foam_header("dictionary", "decomposeParDict") + f"""numberOfSubdomains {args.n_procs};
method          scotch;
"""
    write_file(case / "system" / "decomposeParDict", decomp)

    # --- system/controlDict ---
    p_field = "p_rgh" if args.type in {"thermal-convection", "multiphase-vof"} else "p"
    rho_entry = (
        f"rho             rhoInf;\n        rhoInf          {fluid['rho']};"
        if args.type in {"external-aero", "internal-flow", "rotating-mrf"}
        else "rho             rho;"
    )
    forces_lib = '("libforces.so")' if is_foundation else "(forces)"
    field_lib = '("libfieldFunctionObjects.so")' if is_foundation else "(fieldFunctionObjects)"
    patch_selector = (
        f"select          patch;\n        patch           inlet;"
        if is_foundation
        else "regionType      patch;\n        name            inlet;"
    )
    patch_selector_out = (
        f"select          patch;\n        patch           outlet;"
        if is_foundation
        else "regionType      patch;\n        name            outlet;"
    )

    if args.type in {"external-aero", "rotating-mrf"}:
        extra_fn = f"""    forceCoeffs
    {{
        type            forceCoeffs;
        libs            {forces_lib};
        writeControl    timeStep;
        writeInterval   1;
        patches         ({solid_name});
        {rho_entry}
        liftDir         (0 0 1);
        dragDir         (1 0 0);
        CofR            ({cx:.6g} {cy:.6g} {cz:.6g});
        pitchAxis       (0 1 0);
        magUInf         {U:.6g};
        lRef            {L_char:.6g};
        Aref            {bbox['frontal_area_m2']:.6g};
    }}
"""
    else:
        fields_mon = "(p_rgh T)" if args.type == "thermal-convection" else f"({p_field})"
        extra_fn = f"""    inletMonitor
    {{
        type            surfaceFieldValue;
        libs            {field_lib};
        writeControl    timeStep;
        writeInterval   1;
        writeFields     false;
        {patch_selector}
        operation       areaAverage;
        fields          {fields_mon};
    }}
    outletMonitor
    {{
        type            surfaceFieldValue;
        libs            {field_lib};
        writeControl    timeStep;
        writeInterval   1;
        writeFields     false;
        {patch_selector_out}
        operation       areaAverage;
        fields          {fields_mon};
    }}
"""

    time_ctrl = (
        "adjustTimeStep  yes;\nmaxCo           0.5;\nmaxAlphaCo      0.5;\nmaxDeltaT       0.05;\n"
        if is_transient
        else ""
    )
    solver_line = f"solver          {solver_module};\n" if solver_module else ""
    control_dict = foam_header("dictionary", "controlDict") + f"""application     {app_name};
{solver_line}startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         {end_time};
deltaT          {delta_t};
writeControl    {"adjustableRunTime" if is_transient else "timeStep"};
writeInterval   {write_interval};
purgeWrite      3;
writeFormat     ascii;
writePrecision  7;
writeCompression off;
timeFormat      general;
timePrecision   6;
runTimeModifiable true;
{time_ctrl}
functions
{{
{extra_fn}
    massFlowInlet
    {{
        type            surfaceFieldValue;
        libs            {field_lib};
        writeControl    timeStep;
        writeInterval   5;
        writeFields     false;
        {patch_selector}
        operation       sum;
        fields          (phi);
    }}
    massFlowOutlet
    {{
        type            surfaceFieldValue;
        libs            {field_lib};
        writeControl    timeStep;
        writeInterval   5;
        writeFields     false;
        {patch_selector_out}
        operation       sum;
        fields          (phi);
    }}
}}
"""
    write_file(case / "system" / "controlDict", control_dict)

    # --- system/fvSchemes & fvSolution ---
    ddt_scheme = "Euler" if is_transient else "steadyState"
    div_extra = ""
    if args.type == "thermal-convection":
        div_extra = "    div(phi,h)      bounded Gauss upwind;\n    div(phi,K)      bounded Gauss linear;\n"
    elif args.type == "multiphase-vof":
        div_extra = (
            "    div(rhoPhi,U)   Gauss linearUpwind grad(U);\n"
            "    div(phi,alpha)  Gauss vanLeer;\n"
            "    div(phirb,alpha) Gauss linear;\n"
        )
    fv_schemes = foam_header("dictionary", "fvSchemes") + f"""ddtSchemes
{{
    default         {ddt_scheme};
}}
gradSchemes
{{
    default         cellLimited Gauss linear 1;
}}
divSchemes
{{
    default         none;
    div(phi,U)      bounded Gauss linearUpwind grad(U);
    div(phi,k)      bounded Gauss upwind;
    div(phi,omega)  bounded Gauss upwind;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
    div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;
{div_extra}}}
laplacianSchemes
{{
    default         Gauss linear limited 0.5;
}}
interpolationSchemes
{{
    default         linear;
}}
snGradSchemes
{{
    default         limited 0.5;
}}
wallDist
{{
    method          meshWave;
}}
"""
    write_file(case / "system" / "fvSchemes", fv_schemes)

    if is_transient:
        fv_solution = foam_header("dictionary", "fvSolution") + """solvers
{
    "alpha.water.*"
    {
        nAlphaCorr      2;
        nAlphaSubCycles 1;
        cAlpha          1;
        MULESCorr       yes;
        nLimiterIter    5;
        solver          smoothSolver;
        smoother        symGaussSeidel;
        tolerance       1e-8;
        relTol          0;
    }
    p_rgh
    {
        solver          PCG;
        preconditioner  DIC;
        tolerance       1e-7;
        relTol          0.01;
    }
    p_rghFinal
    {
        $p_rgh;
        relTol          0;
    }
    "(U|k|omega).*"
    {
        solver          smoothSolver;
        smoother        symGaussSeidel;
        tolerance       1e-7;
        relTol          0.1;
    }
}
PIMPLE
{
    momentumPredictor   no;
    nOuterCorrectors    1;
    nCorrectors         3;
    nNonOrthogonalCorrectors 1;
}
"""
    else:
        p_key = "p_rgh" if args.type == "thermal-convection" else "p"
        extra_relax = "        h               0.7;\n" if args.type == "thermal-convection" else ""
        fv_solution = foam_header("dictionary", "fvSolution") + f"""solvers
{{
    {p_key}
    {{
        solver          GAMG;
        smoother        GaussSeidel;
        tolerance       1e-6;
        relTol          0.01;
    }}
    "(U|k|omega|h).*"
    {{
        solver          smoothSolver;
        smoother        symGaussSeidel;
        tolerance       1e-7;
        relTol          0.1;
    }}
}}
SIMPLE
{{
    nNonOrthogonalCorrectors 2;
    consistent      yes;
    residualControl
    {{
        {p_key}         1e-4;
        U               1e-4;
        "(k|omega|h)"   1e-4;
    }}
}}
relaxationFactors
{{
    fields
    {{
        {p_key}         0.3;
    }}
    equations
    {{
        U               0.7;
        k               0.7;
        omega           0.7;
{extra_relax}    }}
}}
"""
    write_file(case / "system" / "fvSolution", fv_solution)

    # --- constant/* (flavor-aware) ---
    turb_file = "momentumTransport" if is_foundation else "turbulenceProperties"
    turb_model_key = "model" if is_foundation else "RASModel"
    turb_props = foam_header("dictionary", turb_file) + (
        f"""simulationType  RAS;
RAS
{{
    {turb_model_key}        kOmegaSST;
    turbulence      on;
    printCoeffs     on;
}}
"""
        if turbulent
        else "simulationType  laminar;\n"
    )
    write_file(case / "constant" / turb_file, turb_props)

    if args.type == "thermal-convection":
        thermo_file = "physicalProperties" if is_foundation else "thermophysicalProperties"
        thermo = foam_header("dictionary", thermo_file) + f"""thermoType
{{
    type            heRhoThermo;
    mixture         pureMixture;
    transport       const;
    thermo          hConst;
    equationOfState perfectGas;
    specie          specie;
    energy          sensibleEnthalpy;
}}
mixture
{{
    specie          {{ molWeight {fluid['molWeight']}; }}
    thermodynamics  {{ Cp {fluid['cp']}; Hf 0; }}
    transport       {{ mu {fluid['mu']}; Pr {fluid['Pr']}; }}
}}
"""
        write_file(case / "constant" / thermo_file, thermo)
        write_file(
            case / "constant" / "g",
            foam_header("uniformDimensionedVectorField", "g", "constant")
            + "dimensions      [0 1 -2 0 0 0 0];\nvalue           (0 0 -9.81);\n",
        )
    elif args.type == "multiphase-vof":
        if is_foundation:
            write_file(
                case / "constant" / "phaseProperties",
                foam_header("dictionary", "phaseProperties")
                + "phases (water air);\nsigma           0.072;\n",
            )
            write_file(
                case / "constant" / "physicalProperties.water",
                foam_header("dictionary", "physicalProperties.water")
                + "viscosityModel  constant;\nnu              1.004e-06;\nrho             998.2;\n",
            )
            write_file(
                case / "constant" / "physicalProperties.air",
                foam_header("dictionary", "physicalProperties.air")
                + "viscosityModel  constant;\nnu              1.516e-05;\nrho             1.204;\n",
            )
        else:
            tp_vof = foam_header("dictionary", "transportProperties") + """phases (water air);
water
{
    transportModel  Newtonian;
    nu              1.004e-06;
    rho             998.2;
}
air
{
    transportModel  Newtonian;
    nu              1.516e-05;
    rho             1.204;
}
sigma           0.072;
"""
            write_file(case / "constant" / "transportProperties", tp_vof)
        write_file(
            case / "constant" / "g",
            foam_header("uniformDimensionedVectorField", "g", "constant")
            + "dimensions      [0 1 -2 0 0 0 0];\nvalue           (0 0 -9.81);\n",
        )
        z_mid = 0.5 * (z0 + z1)
        set_fields = foam_header("dictionary", "setFieldsDict") + f"""defaultFieldValues
(
    volScalarFieldValue alpha.water 0
);
regions
(
    boxToCell
    {{
        box ({x0 - 1:.6g} {y0 - 1:.6g} {z0 - 1:.6g}) ({x1 + 1:.6g} {y1 + 1:.6g} {z_mid:.6g});
        fieldValues
        (
            volScalarFieldValue alpha.water 1
        );
    }}
);
"""
        write_file(case / "system" / "setFieldsDict", set_fields)
    else:
        if is_foundation:
            pp = foam_header("dictionary", "physicalProperties") + f"""viscosityModel  constant;
nu              [0 2 -1 0 0 0 0] {fluid['nu']};
"""
            write_file(case / "constant" / "physicalProperties", pp)
        else:
            tp = foam_header("dictionary", "transportProperties") + f"""transportModel  Newtonian;
nu              [0 2 -1 0 0 0 0] {fluid['nu']};
"""
            write_file(case / "constant" / "transportProperties", tp)

    if args.type == "rotating-mrf":
        omega_rad = args.rpm * 2.0 * math.pi / 60.0
        mrf = foam_header("dictionary", "MRFProperties") + f"""MRF1
{{
    cellZone        mrfZone;
    active          true;
    nonRotatingPatches (inlet outlet sides);
    origin          ({cx:.6g} {cy:.6g} {cz:.6g});
    axis            (1 0 0);
    omega           {omega_rad:.6g}; // {args.rpm} RPM
}}
"""
        write_file(case / "constant" / "MRFProperties", mrf)

    # --- 0/ boundary fields ---
    sides_u = "noSlip" if args.type == "internal-flow" else "slip"
    write_file(
        case / "0" / "U",
        foam_header("volVectorField", "U", "0")
        + f"""dimensions      [0 1 -1 0 0 0 0];
internalField   uniform ({U:.6g} 0 0);
boundaryField
{{
    inlet
    {{
        type            fixedValue;
        value           uniform ({U:.6g} 0 0);
    }}
    outlet
    {{
        type            inletOutlet;
        inletValue      uniform (0 0 0);
        value           uniform ({U:.6g} 0 0);
    }}
    sides
    {{
        type            {sides_u};
    }}
    "{solid_name}.*"
    {{
        type            noSlip;
    }}
}}
""",
    )

    if args.type in {"thermal-convection", "multiphase-vof"}:
        p_init = 101325.0 if args.type == "thermal-convection" else 0.0
        write_file(
            case / "0" / "p_rgh",
            foam_header("volScalarField", "p_rgh", "0")
            + f"""dimensions      [1 -1 -2 0 0 0 0];
internalField   uniform {p_init};
boundaryField
{{
    inlet           {{ type fixedFluxPressure; value uniform {p_init}; }}
    outlet          {{ type fixedValue; value uniform {p_init}; }}
    sides           {{ type fixedFluxPressure; value uniform {p_init}; }}
    "{solid_name}.*" {{ type fixedFluxPressure; value uniform {p_init}; }}
}}
""",
        )
        write_file(
            case / "0" / "p",
            foam_header("volScalarField", "p", "0")
            + f"""dimensions      [1 -1 -2 0 0 0 0];
internalField   uniform {p_init};
boundaryField
{{
    ".*" {{ type calculated; value uniform {p_init}; }}
}}
""",
        )
    else:
        write_file(
            case / "0" / "p",
            foam_header("volScalarField", "p", "0")
            + f"""dimensions      [0 2 -2 0 0 0 0];
internalField   uniform 0;
boundaryField
{{
    inlet           {{ type zeroGradient; }}
    outlet          {{ type fixedValue; value uniform 0; }}
    sides           {{ type zeroGradient; }}
    "{solid_name}.*" {{ type zeroGradient; }}
}}
""",
        )

    if turbulent:
        write_file(
            case / "0" / "k",
            foam_header("volScalarField", "k", "0")
            + f"""dimensions      [0 2 -2 0 0 0 0];
internalField   uniform {k_in:.6g};
boundaryField
{{
    inlet           {{ type fixedValue; value uniform {k_in:.6g}; }}
    outlet          {{ type inletOutlet; inletValue uniform {k_in:.6g}; value uniform {k_in:.6g}; }}
    sides           {{ type zeroGradient; }}
    "{solid_name}.*" {{ type kqRWallFunction; value uniform {k_in:.6g}; }}
}}
""",
        )
        write_file(
            case / "0" / "omega",
            foam_header("volScalarField", "omega", "0")
            + f"""dimensions      [0 0 -1 0 0 0 0];
internalField   uniform {omega_in:.6g};
boundaryField
{{
    inlet           {{ type fixedValue; value uniform {omega_in:.6g}; }}
    outlet          {{ type inletOutlet; inletValue uniform {omega_in:.6g}; value uniform {omega_in:.6g}; }}
    sides           {{ type zeroGradient; }}
    "{solid_name}.*" {{ type omegaWallFunction; value uniform {omega_in:.6g}; }}
}}
""",
        )
        write_file(
            case / "0" / "nut",
            foam_header("volScalarField", "nut", "0")
            + f"""dimensions      [0 2 -1 0 0 0 0];
internalField   uniform {nut_in:.6g};
boundaryField
{{
    inlet           {{ type calculated; value uniform {nut_in:.6g}; }}
    outlet          {{ type calculated; value uniform {nut_in:.6g}; }}
    sides           {{ type calculated; value uniform {nut_in:.6g}; }}
    "{solid_name}.*" {{ type nutkWallFunction; value uniform 0; }}
}}
""",
        )

    if args.type == "thermal-convection":
        write_file(
            case / "0" / "T",
            foam_header("volScalarField", "T", "0")
            + f"""dimensions      [0 0 0 1 0 0 0];
internalField   uniform {args.temp_in:.2f};
boundaryField
{{
    inlet           {{ type fixedValue; value uniform {args.temp_in:.2f}; }}
    outlet          {{ type inletOutlet; inletValue uniform {args.temp_in:.2f}; value uniform {args.temp_in:.2f}; }}
    sides           {{ type zeroGradient; }}
    "{solid_name}.*" {{ type fixedValue; value uniform {args.wall_temp:.2f}; }}
}}
""",
        )
        write_file(
            case / "0" / "alphat",
            foam_header("volScalarField", "alphat", "0")
            + f"""dimensions      [1 -1 -1 0 0 0 0];
internalField   uniform 0;
boundaryField
{{
    inlet           {{ type calculated; value uniform 0; }}
    outlet          {{ type calculated; value uniform 0; }}
    sides           {{ type calculated; value uniform 0; }}
    "{solid_name}.*" {{ type compressible::alphatWallFunction; Prt 0.85; value uniform 0; }}
}}
""",
        )

    if args.type == "multiphase-vof":
        write_file(
            case / "0" / "alpha.water",
            foam_header("volScalarField", "alpha.water", "0")
            + f"""dimensions      [0 0 0 0 0 0 0];
internalField   uniform 0;
boundaryField
{{
    inlet           {{ type fixedValue; value uniform 0; }}
    outlet          {{ type inletOutlet; inletValue uniform 0; value uniform 0; }}
    sides           {{ type zeroGradient; }}
    "{solid_name}.*" {{ type zeroGradient; }}
}}
""",
        )

    # --- Allrun & Allclean ---
    vof_step = "setFields | tee log.setFields\n" if args.type == "multiphase-vof" else ""
    allrun = f"""#!/usr/bin/env bash
set -euo pipefail
blockMesh | tee log.blockMesh
{feature_cmd} | tee log.{feature_cmd}
snappyHexMesh -overwrite | tee log.snappyHexMesh
checkMesh -allGeometry -allTopology | tee log.checkMesh
{vof_step}{run_cmd} | tee log.{run_cmd}
"""
    write_file(case / "Allrun", allrun)
    write_file(
        case / "Allclean",
        "#!/usr/bin/env bash\nrm -rf [1-9]* 0.* postProcessing processor* log.* constant/polyMesh constant/extendedFeatureEdgeMesh\n",
    )

    summary = {
        "case_dir": str(case),
        "flavor": flavor,
        "preset": args.type,
        "application": app_name,
        "solver_module": solver_module,
        "feature_tool": feature_cmd,
        "fluid": args.fluid,
        "input_stl": str(src_stl),
        "scaled_stl": str(dst_stl),
        "scale_applied": scale,
        "bbox_m": bbox,
        "physics": {
            "velocity_m_s": U,
            "L_char_m": round(L_char, 6),
            "reynolds_number": round(Re, 1),
            "regime": "turbulent (kOmegaSST)" if turbulent else "laminar",
            "k_inlet_m2_s2": round(k_in, 6),
            "omega_inlet_1_s": round(omega_in, 3),
        },
        "domain_m": {"min": [round(v, 5) for v in dmin], "max": [round(v, 5) for v in dmax], "cells": [nx, ny, nz]},
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
