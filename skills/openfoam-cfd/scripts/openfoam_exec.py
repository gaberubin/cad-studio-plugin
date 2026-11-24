#!/usr/bin/env python3
"""Execute OpenFOAM commands via native installation or Docker/Podman container fallback.

Supports both OpenFOAM Foundation (v11-v14, `foamRun` / `surfaceFeatures`) and
OpenCFD (`v23xx`/`v24xx`, `simpleFoam` / `surfaceFeatureExtract`).

Usage:
  openfoam_exec.py --check
  openfoam_exec.py --case cfd/run1 -- blockMesh
  openfoam_exec.py --case cfd/run1 -- foamRun
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_IMAGE = os.environ.get("OPENFOAM_IMAGE", "opencfd/openfoam-default")


def find_native_bashrc() -> Path | None:
    wm_dir = os.environ.get("WM_PROJECT_DIR")
    if wm_dir:
        cand = Path(wm_dir) / "etc" / "bashrc"
        if cand.exists():
            return cand
    patterns = [
        "/opt/openfoam*/etc/bashrc",
        "/usr/lib/openfoam/openfoam*/etc/bashrc",
        "/usr/share/openfoam*/etc/bashrc",
    ]
    matches: list[Path] = []
    for pat in patterns:
        matches.extend(Path(p) for p in glob.glob(pat))
    if matches:
        matches.sort(reverse=True)
        return matches[0]
    return None


def detect_native_flavor(bashrc: Path | None) -> tuple[str | None, str | None]:
    """Return (flavor, version) where flavor is 'foundation' or 'opencfd'."""
    if bashrc and bashrc.exists():
        text = bashrc.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"WM_PROJECT_VERSION=([^\s;\"']+)", text)
        ver = m.group(1) if m else None
        root = bashrc.parent.parent
        has_foam_run = bool(list(root.glob("platforms/*/bin/foamRun")))
        has_simple = bool(list(root.glob("platforms/*/bin/simpleFoam")))
        if has_foam_run and not has_simple:
            return "foundation", ver
        if ver and ver.startswith("v"):
            return "opencfd", ver
        if ver and ver.isdigit() and int(ver) >= 11:
            return "foundation", ver
        return ("foundation" if has_foam_run else "opencfd"), ver

    if shutil.which("foamRun") and not shutil.which("simpleFoam"):
        return "foundation", os.environ.get("WM_PROJECT_VERSION")
    if shutil.which("simpleFoam"):
        return "opencfd", os.environ.get("WM_PROJECT_VERSION")
    return None, None


def detect_container_runtime() -> tuple[str | None, str | None]:
    for bin_name in ("docker", "podman"):
        path = shutil.which(bin_name)
        if path:
            proc = subprocess.run([path, "--version"], capture_output=True, text=True)
            ver = (proc.stdout or proc.stderr).strip().splitlines()[0] if (proc.stdout or proc.stderr) else ""
            return path, ver
    return None, None


def container_has_image(runtime: str, image: str) -> bool:
    proc = subprocess.run([runtime, "image", "inspect", image], capture_output=True, text=True)
    return proc.returncode == 0


def detect_runtime() -> dict:
    bashrc = find_native_bashrc()
    native_bin = shutil.which("foamRun") or shutil.which("simpleFoam") or shutil.which("blockMesh")
    flavor, version = detect_native_flavor(bashrc)
    container_bin, container_ver = detect_container_runtime()
    is_podman = bool(container_ver and "podman" in container_ver.lower())

    info = {
        "cpu_cores": os.cpu_count() or 1,
        "native_bashrc": str(bashrc) if bashrc else None,
        "native_bin_on_path": native_bin,
        "flavor": flavor,
        "version": version,
        "container_runtime": container_bin,
        "container_version": container_ver,
        "is_podman": is_podman,
        "default_image": DEFAULT_IMAGE,
        "image_present": container_has_image(container_bin, DEFAULT_IMAGE) if container_bin else False,
    }
    if bashrc or native_bin:
        info["mode"] = "native"
    elif container_bin:
        info["mode"] = "container"
        info["flavor"] = "opencfd" if "opencfd" in DEFAULT_IMAGE else "foundation"
    else:
        info["mode"] = "unavailable"
    return info


def run_native(bashrc: Path | None, case_dir: Path, cmd_args: list[str]) -> int:
    quoted = " ".join(shlex.quote(a) for a in cmd_args)
    if bashrc:
        # Use non-login bash (`-c`) and disable ParaView auto-probe (`pvdataserver --version` can hang headless)
        shell_cmd = (
            f"export ParaView_TYPE=none; "
            f"source {shlex.quote(str(bashrc))} ParaView_TYPE=none >/dev/null 2>&1 || true; "
            f"{quoted}"
        )
    else:
        shell_cmd = quoted
    proc = subprocess.run(["bash", "-c", shell_cmd], cwd=str(case_dir))
    return proc.returncode


def run_container(info: dict, case_dir: Path, cmd_args: list[str], image: str) -> int:
    runtime = info["container_runtime"]
    if not runtime:
        print("Error: Neither native OpenFOAM nor Docker/Podman was found.", file=sys.stderr)
        return 127

    quoted = " ".join(shlex.quote(a) for a in cmd_args)
    inner = (
        "export ParaView_TYPE=none; "
        "for f in /opt/openfoam*/etc/bashrc /usr/lib/openfoam/openfoam*/etc/bashrc; do "
        "  if [ -f \"$f\" ]; then source \"$f\" >/dev/null 2>&1 || true; break; fi; "
        "done; "
        f"{quoted}"
    )

    mount_opt = f"{case_dir.resolve()}:/case"
    docker_cmd = [runtime, "run", "--rm", "-w", "/case", "-v", mount_opt]
    if info.get("is_podman"):
        docker_cmd.append("--userns=keep-id")
    else:
        docker_cmd.extend(["--user", f"{os.getuid()}:{os.getgid()}"])
    docker_cmd.extend([image, "bash", "-c", inner])
    proc = subprocess.run(docker_cmd)
    return proc.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Run OpenFOAM commands natively or via Docker/Podman.")
    parser.add_argument("--check", action="store_true", help="Print detected OpenFOAM runtime info as JSON")
    parser.add_argument("--case", type=Path, default=Path("."), help="OpenFOAM case directory")
    parser.add_argument("--mode", choices=["auto", "native", "container"], default="auto")
    parser.add_argument("--image", type=str, default=DEFAULT_IMAGE, help="Container image for container mode")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="Command to execute (prefix with --)")
    args = parser.parse_args()

    info = detect_runtime()
    if args.check:
        if info["mode"] == "container" and not info["image_present"]:
            info["hint"] = (
                f"Pull the OpenFOAM container image before first run: "
                f"`{Path(info['container_runtime']).name} pull {args.image}` "
                f"(or run outside the sandbox if native OpenFOAM is installed under /opt)."
            )
        elif info["mode"] == "unavailable":
            info["hint"] = "Install OpenFOAM natively or install Docker/Podman."
        print(json.dumps(info, indent=2))
        return 0

    cmd_args = args.command[1:] if (args.command and args.command[0] == "--") else args.command
    if not cmd_args:
        parser.error("Provide a command to run (e.g., `-- blockMesh`) or pass `--check`.")

    case_dir = args.case.resolve()
    if not case_dir.exists():
        print(f"Error: case directory not found: {case_dir}", file=sys.stderr)
        return 1

    mode = info["mode"] if args.mode == "auto" else args.mode
    if mode == "native":
        bashrc = Path(info["native_bashrc"]) if info["native_bashrc"] else None
        return run_native(bashrc, case_dir, cmd_args)
    if mode == "container":
        return run_container(info, case_dir, cmd_args, args.image)

    print("Error: OpenFOAM runtime unavailable. Run with --check for details.", file=sys.stderr)
    return 127


if __name__ == "__main__":
    raise SystemExit(main())
