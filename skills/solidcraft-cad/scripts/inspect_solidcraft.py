#!/usr/bin/env python3
"""Headless inspection & multi-angle screenshot helper for SolidCraft designs (.sc / .step).

Runs `solidcraft-cli eval` (+ `solidcraft-cli check` for .sc drawings) and captures
iso/front/top/right screenshots through a short-lived headless SolidCraft MCP session.
If Pillow is installed, stitches the 4 views into a labelled 2x2 contact sheet.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


def run_cli_json(cmd: list[str]) -> tuple[int, dict[str, Any] | str]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = proc.stdout.strip()
    try:
        return proc.returncode, json.loads(out) if out else {}
    except json.JSONDecodeError:
        return proc.returncode, out or proc.stderr.strip()


class SolidCraftMCP:
    def __init__(self, allow_dir: Path) -> None:
        self._id = 0
        self.proc = subprocess.Popen(
            [
                "solidcraft-cli",
                "mcp",
                "--headless",
                "--compact",
                "--allow-any-path",
                "--allow-path",
                str(allow_dir),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def _send(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            err = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"SolidCraft MCP closed unexpectedly: {err}")
        return json.loads(line)

    def start(self) -> None:
        self._id += 1
        self._send(
            {
                "jsonrpc": "2.0",
                "id": self._id,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "inspect_solidcraft", "version": "0.1.0"},
                },
            }
        )
        assert self.proc.stdin
        self.proc.stdin.write(
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        )
        self.proc.stdin.flush()

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self._id += 1
        resp = self._send(
            {
                "jsonrpc": "2.0",
                "id": self._id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
        )
        if "error" in resp:
            raise RuntimeError(f"MCP error calling {name}: {resp['error']}")
        result = resp.get("result", {})
        if result.get("isError"):
            texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
            raise RuntimeError(f"Tool {name} failed: {' '.join(texts)}")
        return result

    def close(self) -> None:
        try:
            self.proc.terminate()
            self.proc.wait(timeout=3)
        except Exception:
            self.proc.kill()


def save_screenshot(mcp: SolidCraftMCP, view: str, out_path: Path, width: int, height: int) -> Path:
    res = mcp.call(
        "screenshot",
        {
            "view": view,
            "width": width,
            "height": height,
            "path": str(out_path),
            "grid": True,
            "axes": True,
        },
    )
    if out_path.exists():
        return out_path
    # Fallback: extract base64 image block if tool returned inline image instead of writing path
    for block in res.get("content", []):
        if block.get("type") == "image" and block.get("data"):
            out_path.write_bytes(base64.b64decode(block["data"]))
            return out_path
    raise RuntimeError(f"Screenshot for view '{view}' did not produce a PNG at {out_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect and render a SolidCraft design or STEP file.")
    parser.add_argument("input", type=Path, help="Path to .sc, .solidcraft, or .step file")
    parser.add_argument("--out-dir", type=Path, default=Path("renders"), help="Output directory for PNG renders")
    parser.add_argument("--views", nargs="+", default=["iso", "front", "top", "right"], help="Views to render")
    parser.add_argument("--width", type=int, default=800)
    parser.add_argument("--height", type=int, default=600)
    parser.add_argument("--no-sheet", action="store_true", help="Skip stitching a contact sheet")
    args = parser.parse_args()

    src = args.input.resolve()
    if not src.exists():
        print(f"Error: file not found: {src}", file=sys.stderr)
        return 1

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    eval_rc, eval_data = run_cli_json(["solidcraft-cli", "eval", str(src)])
    check_rc: int | None = None
    check_data: Any = None
    if src.suffix.lower() in {".sc", ".solidcraft", ".json"}:
        check_rc, check_data = run_cli_json(["solidcraft-cli", "check", str(src)])

    mcp = SolidCraftMCP(out_dir)
    rendered: dict[str, str] = {}
    measure_data: Any = None
    try:
        mcp.start()
        mcp.call("open", {"path": str(src)})
        m_res = mcp.call("measure", {"summary": True})
        m_text = next((c.get("text", "") for c in m_res.get("content", []) if c.get("type") == "text"), "")
        try:
            measure_data = json.loads(m_text)
        except json.JSONDecodeError:
            measure_data = m_text

        for view in args.views:
            png_path = out_dir / f"{src.stem}_{view}.png"
            save_screenshot(mcp, view, png_path, args.width, args.height)
            rendered[view] = str(png_path)
    finally:
        mcp.close()

    sheet_path: str | None = None
    if not args.no_sheet and len(rendered) >= 2:
        sheet_script = (
            Path(__file__).resolve().parents[2]
            / "cad-verification"
            / "scripts"
            / "make_contact_sheet.py"
        )
        if sheet_script.exists():
            target_sheet = out_dir / f"{src.stem}_sheet.png"
            cmd = [
                sys.executable,
                str(sheet_script),
                "--out",
                str(target_sheet),
                "--title",
                f"{src.name} — Multi-Angle Inspection",
            ]
            for label, path in rendered.items():
                cmd.extend(["--view", f"{label.upper()}={path}"])
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and target_sheet.exists():
                sheet_path = str(target_sheet)

    summary = {
        "input": str(src),
        "eval_exit_code": eval_rc,
        "eval": eval_data,
        "drawing_check_exit_code": check_rc,
        "drawing_check": check_data,
        "measure_summary": measure_data,
        "renders": rendered,
        "contact_sheet": sheet_path,
    }
    print(json.dumps(summary, indent=2))
    return 0 if eval_rc == 0 else eval_rc


if __name__ == "__main__":
    raise SystemExit(main())
