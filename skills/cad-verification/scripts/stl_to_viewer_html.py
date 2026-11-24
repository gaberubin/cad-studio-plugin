#!/usr/bin/env python3
"""Generate a 100% self-contained, zero-CDN WebGL 3D viewer HTML from an STL file.

Designed to work offline and inside Antigravity's strict CSP (no external CDN scripts,
semantic CSS variables with themechange sync, orbit/pan/zoom, wireframe, x-ray,
and interactive Z cross-section slider).
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import math
import struct
import sys
from pathlib import Path


def parse_stl(path: Path) -> tuple[list[float], list[float], dict[str, float | int | list[float]]]:
    data = path.read_bytes()
    if len(data) < 84:
        return parse_ascii_stl(data.decode("utf-8", errors="ignore"))

    tri_count = struct.unpack("<I", data[80:84])[0]
    expected_size = 84 + tri_count * 50
    if expected_size == len(data) and tri_count > 0:
        return parse_binary_stl(data, tri_count)
    return parse_ascii_stl(data.decode("utf-8", errors="ignore"))


def finalize_mesh(positions: list[float], normals: list[float]) -> tuple[list[float], list[float], dict]:
    n_tris = len(positions) // 9
    if n_tris == 0:
        raise RuntimeError("STL contains zero triangles.")

    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    signed_vol = 0.0
    area = 0.0

    for i in range(0, len(positions), 9):
        x0, y0, z0, x1, y1, z1, x2, y2, z2 = positions[i : i + 9]
        for x, y, z in ((x0, y0, z0), (x1, y1, z1), (x2, y2, z2)):
            if x < min_x: min_x = x
            if y < min_y: min_y = y
            if z < min_z: min_z = z
            if x > max_x: max_x = x
            if y > max_y: max_y = y
            if z > max_z: max_z = z

        # Signed tetrahedron volume
        signed_vol += (
            x0 * (y1 * z2 - y2 * z1)
            - y0 * (x1 * z2 - x2 * z1)
            + z0 * (x1 * y2 - x2 * y1)
        ) / 6.0

        ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
        vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
        cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        mag = math.sqrt(cx * cx + cy * cy + cz * cz)
        area += 0.5 * mag

        # Recompute unit face normal if STL normal was zero
        nx, ny, nz = normals[i], normals[i + 1], normals[i + 2]
        if abs(nx) + abs(ny) + abs(nz) < 1e-9 and mag > 1e-12:
            nx, ny, nz = cx / mag, cy / mag, cz / mag
            normals[i : i + 9] = [nx, ny, nz, nx, ny, nz, nx, ny, nz]

    metrics = {
        "triangles": n_tris,
        "min": [round(min_x, 3), round(min_y, 3), round(min_z, 3)],
        "max": [round(max_x, 3), round(max_y, 3), round(max_z, 3)],
        "size": [round(max_x - min_x, 3), round(max_y - min_y, 3), round(max_z - min_z, 3)],
        "volume_mm3": round(abs(signed_vol), 2),
        "area_mm2": round(area, 2),
    }
    return positions, normals, metrics


def parse_binary_stl(data: bytes, tri_count: int):
    positions: list[float] = []
    normals: list[float] = []
    offset = 84
    for _ in range(tri_count):
        nx, ny, nz, x0, y0, z0, x1, y1, z1, x2, y2, z2 = struct.unpack_from("<12f", data, offset)
        offset += 50
        positions.extend((x0, y0, z0, x1, y1, z1, x2, y2, z2))
        normals.extend((nx, ny, nz, nx, ny, nz, nx, ny, nz))
    return finalize_mesh(positions, normals)


def parse_ascii_stl(text: str):
    positions: list[float] = []
    normals: list[float] = []
    cur_n = (0.0, 0.0, 0.0)
    verts: list[tuple[float, float, float]] = []
    for raw_line in text.splitlines():
        parts = raw_line.strip().split()
        if not parts:
            continue
        head = parts[0].lower()
        if head == "facet" and len(parts) >= 5 and parts[1].lower() == "normal":
            cur_n = (float(parts[2]), float(parts[3]), float(parts[4]))
            verts = []
        elif head == "vertex" and len(parts) >= 4:
            verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif head == "endfacet" and len(verts) == 3:
            for v in verts:
                positions.extend(v)
                normals.extend(cur_n)
            verts = []
    return finalize_mesh(positions, normals)


def build_html(title: str, pos_b64: str, norm_b64: str, metrics: dict, inline: bool) -> str:
    safe_title = html.escape(title)
    metrics_json = json.dumps(metrics)
    canvas_h = "320px" if inline else "calc(100vh - 110px)"
    body_bg = "transparent" if inline else "var(--background, #0f172a)"
    wrap_pad = "6px 0" if inline else "14px"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{safe_title}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: {wrap_pad};
    background: {body_bg};
    color: var(--foreground, #f8fafc);
    font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    font-size: 13px;
  }}
  .toolbar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 6px 8px;
    border-bottom: 1px solid var(--card-border, #334155);
  }}
  .group {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }}
  .title {{
    font-weight: 600;
    font-size: 13px;
    margin-right: 6px;
  }}
  button {{
    background: var(--card, #1e293b);
    color: var(--foreground, #f8fafc);
    border: 1px solid var(--card-border, #334155);
    border-radius: 6px;
    padding: 4px 9px;
    font-size: 12px;
    cursor: pointer;
  }}
  button:hover {{
    border-color: var(--primary, #38bdf8);
  }}
  button.active {{
    background: var(--primary, #0284c7);
    color: var(--primary-foreground, #ffffff);
    border-color: var(--primary, #38bdf8);
  }}
  .stage {{
    position: relative;
    width: 100%;
    height: {canvas_h};
    min-height: 280px;
    overflow: hidden;
    border-bottom: 1px solid var(--card-border, #334155);
  }}
  canvas {{
    width: 100%;
    height: 100%;
    display: block;
    cursor: grab;
  }}
  canvas:active {{ cursor: grabbing; }}
  .hud {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 6px 8px;
    font-size: 12px;
    color: var(--muted-foreground, #94a3b8);
  }}
  .mono {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--foreground, #f8fafc);
  }}
  .slider-wrap {{
    display: flex;
    align-items: center;
    gap: 6px;
  }}
  input[type="range"] {{
    width: 120px;
    accent-color: var(--primary, #38bdf8);
  }}
</style>
</head>
<body>
  <div class="toolbar">
    <div class="group">
      <span class="title">{safe_title}</span>
      <button data-view="iso" class="active">Iso</button>
      <button data-view="front">Front</button>
      <button data-view="top">Top</button>
      <button data-view="right">Right</button>
      <button data-view="bottom">Bottom</button>
    </div>
    <div class="group">
      <button id="btn-wire">Wireframe</button>
      <button id="btn-xray">X-Ray</button>
      <label class="slider-wrap">
        Z-Slice
        <input id="slice" type="range" min="0" max="100" value="100" />
        <span id="slice-val" class="mono">100%</span>
      </label>
    </div>
  </div>
  <div class="stage">
    <canvas id="glcanvas"></canvas>
  </div>
  <div class="hud">
    <span>BBox: <span class="mono" id="hud-bbox"></span></span>
    <span>Volume: <span class="mono" id="hud-vol"></span></span>
    <span>Triangles: <span class="mono" id="hud-tris"></span></span>
    <span>Drag: orbit · Shift+Drag/Right: pan · Wheel: zoom</span>
  </div>

<script>
(() => {{
  const METRICS = {metrics_json};
  const POS_B64 = "{pos_b64}";
  const NORM_B64 = "{norm_b64}";

  document.getElementById("hud-bbox").textContent =
    `${{METRICS.size[0].toFixed(2)}} × ${{METRICS.size[1].toFixed(2)}} × ${{METRICS.size[2].toFixed(2)}} mm`;
  document.getElementById("hud-vol").textContent =
    `${{METRICS.volume_mm3.toLocaleString()}} mm³`;
  document.getElementById("hud-tris").textContent =
    METRICS.triangles.toLocaleString();

  function b64ToF32(b64) {{
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new Float32Array(bytes.buffer);
  }}

  const positions = b64ToF32(POS_B64);
  const normals = b64ToF32(NORM_B64);
  const vertCount = positions.length / 3;

  // Build wireframe edges buffer
  const edgePos = new Float32Array(vertCount * 2 * 3);
  let ep = 0;
  for (let i = 0; i < positions.length; i += 9) {{
    // v0-v1, v1-v2, v2-v0
    const pairs = [[0,3],[3,6],[6,0]];
    for (const [a,b] of pairs) {{
      edgePos[ep++] = positions[i+a];   edgePos[ep++] = positions[i+a+1]; edgePos[ep++] = positions[i+a+2];
      edgePos[ep++] = positions[i+b];   edgePos[ep++] = positions[i+b+1]; edgePos[ep++] = positions[i+b+2];
    }}
  }}

  const cx = (METRICS.min[0] + METRICS.max[0]) * 0.5;
  const cy = (METRICS.min[1] + METRICS.max[1]) * 0.5;
  const cz = (METRICS.min[2] + METRICS.max[2]) * 0.5;
  const diag = Math.max(Math.hypot(METRICS.size[0], METRICS.size[1], METRICS.size[2]), 1.0);

  const canvas = document.getElementById("glcanvas");
  const gl = canvas.getContext("webgl", {{ antialias: true, alpha: true }});
  if (!gl) {{
    canvas.parentElement.innerHTML = "<p style='padding:16px'>WebGL is unavailable in this browser.</p>";
    return;
  }}

  function compile(type, src) {{
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }}

  const vsSolid = `
    attribute vec3 aPos;
    attribute vec3 aNorm;
    uniform mat4 uMVP;
    varying vec3 vNorm;
    varying vec3 vWorld;
    void main() {{
      vNorm = aNorm;
      vWorld = aPos;
      gl_Position = uMVP * vec4(aPos, 1.0);
    }}
  `;
  const fsSolid = `
    precision mediump float;
    varying vec3 vNorm;
    varying vec3 vWorld;
    uniform vec3 uBaseColor;
    uniform float uAlpha;
    uniform float uClipZ;
    void main() {{
      if (vWorld.z > uClipZ) discard;
      vec3 n = normalize(vNorm);
      if (!gl_FrontFacing) n = -n;
      vec3 l1 = normalize(vec3(0.55, -0.45, 0.72));
      vec3 l2 = normalize(vec3(-0.65, 0.55, 0.35));
      float d1 = max(dot(n, l1), 0.0);
      float d2 = max(dot(n, l2), 0.0) * 0.45;
      float hemi = 0.24 + 0.14 * (n.z * 0.5 + 0.5);
      vec3 col = uBaseColor * (hemi + d1 * 0.78 + d2);
      gl_FragColor = vec4(col, uAlpha);
    }}
  `;

  const vsWire = `
    attribute vec3 aPos;
    uniform mat4 uMVP;
    varying vec3 vWorld;
    void main() {{
      vWorld = aPos;
      gl_Position = uMVP * vec4(aPos, 1.0);
    }}
  `;
  const fsWire = `
    precision mediump float;
    varying vec3 vWorld;
    uniform vec4 uColor;
    uniform float uClipZ;
    void main() {{
      if (vWorld.z > uClipZ) discard;
      gl_FragColor = uColor;
    }}
  `;

  const progSolid = gl.createProgram();
  gl.attachShader(progSolid, compile(gl.VERTEX_SHADER, vsSolid));
  gl.attachShader(progSolid, compile(gl.FRAGMENT_SHADER, fsSolid));
  gl.linkProgram(progSolid);

  const progWire = gl.createProgram();
  gl.attachShader(progWire, compile(gl.VERTEX_SHADER, vsWire));
  gl.attachShader(progWire, compile(gl.FRAGMENT_SHADER, fsWire));
  gl.linkProgram(progWire);

  const posBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
  gl.bufferData(gl.ARRAY_BUFFER, positions, gl.STATIC_DRAW);

  const normBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, normBuf);
  gl.bufferData(gl.ARRAY_BUFFER, normals, gl.STATIC_DRAW);

  const wireBuf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, wireBuf);
  gl.bufferData(gl.ARRAY_BUFFER, edgePos, gl.STATIC_DRAW);

  // Camera state (Z-up spherical coordinates)
  let yaw = -Math.PI * 0.30;
  let pitch = 0.48;
  let dist = diag * 1.65;
  let panX = 0, panY = 0, panZ = 0;
  let wireframe = false;
  let xray = false;
  let slicePct = 100;

  function setPreset(name) {{
    panX = panY = panZ = 0;
    dist = diag * 1.65;
    if (name === "iso") {{ yaw = -Math.PI * 0.30; pitch = 0.48; }}
    else if (name === "front") {{ yaw = -Math.PI / 2; pitch = 0.0; }}
    else if (name === "top") {{ yaw = -Math.PI / 2; pitch = Math.PI / 2 - 0.002; }}
    else if (name === "right") {{ yaw = 0.0; pitch = 0.0; }}
    else if (name === "bottom") {{ yaw = -Math.PI / 2; pitch = -Math.PI / 2 + 0.002; }}
    document.querySelectorAll("button[data-view]").forEach(b =>
      b.classList.toggle("active", b.dataset.view === name)
    );
    draw();
  }}

  function mul4(a, b) {{
    const out = new Float32Array(16);
    for (let c = 0; c < 4; c++) {{
      for (let r = 0; r < 4; r++) {{
        out[c*4+r] = a[r]*b[c*4] + a[4+r]*b[c*4+1] + a[8+r]*b[c*4+2] + a[12+r]*b[c*4+3];
      }}
    }}
    return out;
  }}

  function perspective(fov, aspect, near, far) {{
    const f = 1.0 / Math.tan(fov / 2);
    const nf = 1.0 / (near - far);
    return new Float32Array([
      f / aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far + near) * nf, -1,
      0, 0, 2 * far * near * nf, 0
    ]);
  }}

  function lookAt(eye, target, up) {{
    const zx = eye[0]-target[0], zy = eye[1]-target[1], zz = eye[2]-target[2];
    let zl = Math.hypot(zx, zy, zz) || 1;
    const z0 = zx/zl, z1 = zy/zl, z2 = zz/zl;
    const xx = up[1]*z2 - up[2]*z1, xy = up[2]*z0 - up[0]*z2, xz = up[0]*z1 - up[1]*z0;
    let xl = Math.hypot(xx, xy, xz) || 1;
    const x0 = xx/xl, x1 = xy/xl, x2 = xz/xl;
    const y0 = z1*x2 - z2*x1, y1 = z2*x0 - z0*x2, y2 = z0*x1 - z1*x0;
    return new Float32Array([
      x0, y0, z0, 0,
      x1, y1, z1, 0,
      x2, y2, z2, 0,
      -(x0*eye[0]+x1*eye[1]+x2*eye[2]),
      -(y0*eye[0]+y1*eye[1]+y2*eye[2]),
      -(z0*eye[0]+z1*eye[1]+z2*eye[2]),
      1
    ]);
  }}

  function isLightTheme() {{
    return document.documentElement.classList.contains("light");
  }}

  function resize() {{
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(1, Math.floor(canvas.clientWidth * dpr));
    const h = Math.max(1, Math.floor(canvas.clientHeight * dpr));
    if (canvas.width !== w || canvas.height !== h) {{
      canvas.width = w;
      canvas.height = h;
    }}
  }}

  function draw() {{
    resize();
    gl.viewport(0, 0, canvas.width, canvas.height);
    const light = isLightTheme();
    if (light) gl.clearColor(0.95, 0.96, 0.98, 1.0);
    else gl.clearColor(0.08, 0.12, 0.19, 1.0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);

    const tx = cx + panX, ty = cy + panY, tz = cz + panZ;
    const ex = tx + dist * Math.cos(pitch) * Math.cos(yaw);
    const ey = ty + dist * Math.cos(pitch) * Math.sin(yaw);
    const ez = tz + dist * Math.sin(pitch);

    const proj = perspective(Math.PI / 4, canvas.width / canvas.height, diag * 0.005, diag * 40);
    const view = lookAt([ex, ey, ez], [tx, ty, tz], [0, 0, 1]);
    const mvp = mul4(proj, view);

    const zSpan = Math.max(METRICS.max[2] - METRICS.min[2], 0.001);
    const clipZ = slicePct >= 100
      ? METRICS.max[2] + zSpan
      : METRICS.min[2] + zSpan * (slicePct / 100.0);

    if (!wireframe || xray) {{
      gl.useProgram(progSolid);
      gl.uniformMatrix4fv(gl.getUniformLocation(progSolid, "uMVP"), false, mvp);
      gl.uniform3fv(gl.getUniformLocation(progSolid, "uBaseColor"), light ? [0.06, 0.52, 0.80] : [0.22, 0.74, 0.97]);
      gl.uniform1f(gl.getUniformLocation(progSolid, "uAlpha"), xray ? 0.38 : 1.0);
      gl.uniform1f(gl.getUniformLocation(progSolid, "uClipZ"), clipZ);

      if (xray) {{
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
        gl.depthMask(false);
      }} else {{
        gl.disable(gl.BLEND);
        gl.depthMask(true);
      }}

      const aPos = gl.getAttribLocation(progSolid, "aPos");
      gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
      gl.enableVertexAttribArray(aPos);
      gl.vertexAttribPointer(aPos, 3, gl.FLOAT, false, 0, 0);

      const aNorm = gl.getAttribLocation(progSolid, "aNorm");
      gl.bindBuffer(gl.ARRAY_BUFFER, normBuf);
      gl.enableVertexAttribArray(aNorm);
      gl.vertexAttribPointer(aNorm, 3, gl.FLOAT, false, 0, 0);

      gl.drawArrays(gl.TRIANGLES, 0, vertCount);
      gl.depthMask(true);
    }}

    if (wireframe) {{
      gl.useProgram(progWire);
      gl.uniformMatrix4fv(gl.getUniformLocation(progWire, "uMVP"), false, mvp);
      gl.uniform4fv(
        gl.getUniformLocation(progWire, "uColor"),
        light ? [0.05, 0.25, 0.45, 0.85] : [0.55, 0.88, 1.0, 0.85]
      );
      gl.uniform1f(gl.getUniformLocation(progWire, "uClipZ"), clipZ);

      const aPos = gl.getAttribLocation(progWire, "aPos");
      gl.bindBuffer(gl.ARRAY_BUFFER, wireBuf);
      gl.enableVertexAttribArray(aPos);
      gl.vertexAttribPointer(aPos, 3, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.LINES, 0, vertCount * 2);
    }}
  }}

  let dragging = false, mode = "orbit", lx = 0, ly = 0;
  canvas.addEventListener("contextmenu", e => e.preventDefault());
  canvas.addEventListener("mousedown", e => {{
    dragging = true;
    mode = (e.button === 2 || e.shiftKey) ? "pan" : "orbit";
    lx = e.clientX; ly = e.clientY;
  }});
  window.addEventListener("mouseup", () => {{ dragging = false; }});
  window.addEventListener("mousemove", e => {{
    if (!dragging) return;
    const dx = e.clientX - lx, dy = e.clientY - ly;
    lx = e.clientX; ly = e.clientY;
    if (mode === "orbit") {{
      yaw -= dx * 0.008;
      pitch = Math.max(-Math.PI / 2 + 0.01, Math.min(Math.PI / 2 - 0.01, pitch + dy * 0.008));
    }} else {{
      const scale = dist * 0.0015;
      const rx = -Math.sin(yaw), ry = Math.cos(yaw);
      panX -= rx * dx * scale;
      panY -= ry * dx * scale;
      panZ += dy * scale;
    }}
    draw();
  }});
  canvas.addEventListener("wheel", e => {{
    e.preventDefault();
    dist = Math.max(diag * 0.2, Math.min(diag * 12, dist * (1 + e.deltaY * 0.001)));
    draw();
  }}, {{ passive: false }});

  document.querySelectorAll("button[data-view]").forEach(btn =>
    btn.addEventListener("click", () => setPreset(btn.dataset.view))
  );
  const btnWire = document.getElementById("btn-wire");
  btnWire.addEventListener("click", () => {{
    wireframe = !wireframe;
    btnWire.classList.toggle("active", wireframe);
    draw();
  }});
  const btnXray = document.getElementById("btn-xray");
  btnXray.addEventListener("click", () => {{
    xray = !xray;
    btnXray.classList.toggle("active", xray);
    draw();
  }});
  const sliceEl = document.getElementById("slice");
  const sliceVal = document.getElementById("slice-val");
  sliceEl.addEventListener("input", () => {{
    slicePct = Number(sliceEl.value);
    sliceVal.textContent = `${{slicePct}}%`;
    draw();
  }});

  window.addEventListener("resize", draw);
  window.addEventListener("themechange", draw);
  draw();
}})();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert an STL mesh into a self-contained zero-CDN WebGL HTML viewer.")
    parser.add_argument("stl", type=Path, help="Input binary or ASCII STL file")
    parser.add_argument("--out", type=Path, required=True, help="Output HTML file path")
    parser.add_argument("--title", type=str, default=None, help="Viewer title (defaults to STL filename)")
    parser.add_argument("--inline", action="store_true", help="Compact inline chat embed styling (~420px tall)")
    args = parser.parse_args()

    stl_path = args.stl.resolve()
    if not stl_path.exists():
        print(f"Error: STL not found: {stl_path}", file=sys.stderr)
        return 1

    positions, normals, metrics = parse_stl(stl_path)
    pos_bytes = struct.pack(f"<{len(positions)}f", *positions)
    norm_bytes = struct.pack(f"<{len(normals)}f", *normals)
    pos_b64 = base64.b64encode(pos_bytes).decode("ascii")
    norm_b64 = base64.b64encode(norm_bytes).decode("ascii")

    title = args.title or stl_path.stem
    html_doc = build_html(title, pos_b64, norm_b64, metrics, inline=args.inline)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(html_doc, encoding="utf-8")
    print(json.dumps({"html": str(args.out.resolve()), "metrics": metrics}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
