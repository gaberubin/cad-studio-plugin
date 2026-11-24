#!/usr/bin/env python3
"""Zero-dependency CLI helper for hierarchical CAD/CFD project management.

Subcommands:
  init           Scaffold hybrid project workspace, Git repo, and SolidCraft textconv diffing
  add-component  Create components/<slug>/ with plan, dirs, and register it in PROJECT_MAP.md
  new-trial      Create auto-numbered TRIAL-NNN-<slug>/ (component or system level) with params.json
  status         Print dashboard (or JSON) of components, versions, open unknowns, and trial verdicts
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path


def today() -> str:
    return dt.date.today().isoformat()


def slugify(raw: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw.strip().lower()).strip("-")
    return s or "item"


def write_if_missing(path: Path, content: str) -> bool:
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def setup_git(project_dir: Path) -> dict:
    info = {"git_initialized": False, "textconv_configured": False}
    git_dir = project_dir / ".git"
    if not git_dir.exists():
        proc = subprocess.run(["git", "init"], cwd=str(project_dir), capture_output=True, text=True)
        info["git_initialized"] = proc.returncode == 0

    gitattributes = project_dir / ".gitattributes"
    attr_lines = [
        "*.sc diff=solidcraft",
        "*.solidcraft diff=solidcraft",
        "*.scdwg diff=solidcraft",
    ]
    existing = gitattributes.read_text(encoding="utf-8") if gitattributes.exists() else ""
    missing = [l for l in attr_lines if l not in existing]
    if missing:
        prefix = existing + ("\n" if existing and not existing.endswith("\n") else "")
        gitattributes.write_text(prefix + "\n".join(missing) + "\n", encoding="utf-8")

    gitignore = project_dir / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text(
            "__pycache__/\n*.pyc\n.venv/\nprocessor*/\npostProcessing/\nconstant/polyMesh/\nlog.*\n",
            encoding="utf-8",
        )

    if (project_dir / ".git").exists():
        p = subprocess.run(
            ["git", "config", "diff.solidcraft.textconv", "solidcraft-cli textconv"],
            cwd=str(project_dir),
            capture_output=True,
            text=True,
        )
        info["textconv_configured"] = p.returncode == 0
    return info


def cmd_init(args: argparse.Namespace) -> int:
    proj = args.project_dir.resolve()
    proj.mkdir(parents=True, exist_ok=True)
    for sub in ("components", "trials", "adrs", "exports", "renders"):
        (proj / sub).mkdir(exist_ok=True)

    proj_map = f"""# Project Map: {args.name}
- **Status:** Discovery | **Rigor Tier:** Tier {args.tier}
- **Updated:** {today()} | **System Revision:** `v0.0`
- **Glossary:** [GLOSSARY.md](./GLOSSARY.md) | **Decision Records:** [adrs/](./adrs/)

## 1. System Vision & Top-Level Targets
<!-- Summarize core objective, headline performance targets, and explicit non-goals. -->

## 2. Durable System Architecture
- **Coordinate System & Master Datum:** Metric `mm` (CAD) / SI `m` (CFD), Z-up; origin `(0, 0, 0)` at `TBD`.
- **Manufacturing Strategy:** `TBD`
- **CFD / Simulation Strategy:** `TBD`

## 3. Component / Subsystem Tree & Active Versions

| Component | Path | Engine | CFD | Active Version | Status | Blocked By |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- |
<!-- COMPONENTS_TABLE_END -->

## 4. Coupling & Interface Matrix

| Coupling / Parameter | Nominal / Range | Owner Component | Dependent Components | Status |
| :--- | :--- | :--- | :--- | :--- |
| `TBD` | `TBD` | `TBD` | `TBD` | Open |

## 5. Open Unknowns & Questions Frontier

### System-Level Frontier (Resolve Before Component Specs)
- [ ] `[SYS]` Confirm top-level performance targets, operating loads, and envelope limits
- [ ] `[SYS]` Confirm primary manufacturing process(es) and material family

### Component-Level Unknowns
<!-- Add component unknowns as `- [ ] [<component>] <question>` -->

## 6. Known Facts, Features & References
- Created on {today()}.

## 7. System Integration Trials Ledger

| Trial | Date | System Rev | Kind | Verdict | Summary |
| :--- | :--- | :---: | :--- | :---: | :--- |
<!-- TRIALS_TABLE_END -->
"""

    glossary = f"""# Engineering Glossary: {args.name}

Canonical names for parts, datums, shared parameters, and OpenFOAM patches so CAD, drawings, and CFD never drift.

| Term | Canonical ID / Name | Definition & Datum Reference |
| :--- | :--- | :--- |
| Master origin | `datum_origin` | Global `(0, 0, 0)` reference point (Z-up, mm) |
"""

    created_map = write_if_missing(proj / "PROJECT_MAP.md", proj_map)
    created_gloss = write_if_missing(proj / "GLOSSARY.md", glossary)
    git_info = {} if args.no_git else setup_git(proj)

    print(
        json.dumps(
            {
                "project_dir": str(proj),
                "name": args.name,
                "created": {"PROJECT_MAP.md": created_map, "GLOSSARY.md": created_gloss},
                "git": git_info,
            },
            indent=2,
        )
    )
    return 0


def insert_before_marker(md_path: Path, marker: str, row: str) -> bool:
    if not md_path.exists():
        return False
    text = md_path.read_text(encoding="utf-8")
    if row.strip() in text:
        return False
    if marker in text:
        text = text.replace(marker, row.rstrip() + "\n" + marker, 1)
    else:
        text = text.rstrip() + "\n" + row.rstrip() + "\n"
    md_path.write_text(text, encoding="utf-8")
    return True


def cmd_add_component(args: argparse.Namespace) -> int:
    proj = args.project_dir.resolve()
    slug = slugify(args.slug)
    title = args.title or slug.replace("-", " ").replace("_", " ").title()
    comp_dir = proj / "components" / slug
    for sub in ("exports", "renders", "trials"):
        (comp_dir / sub).mkdir(parents=True, exist_ok=True)
    if args.cfd:
        (comp_dir / "cfd").mkdir(exist_ok=True)

    plan_md = f"""# Component Plan: {title}
- **Project Map:** [PROJECT_MAP.md](../../PROJECT_MAP.md)
- **Component Spec:** [DESIGN_SPEC.md](./DESIGN_SPEC.md) *(author via `engineering-design-spec` once upstream couplings lock)*
- **CAD Engine:** {args.engine} | **CFD:** {"Yes" if args.cfd else "No"} | **Active Version:** `v0.0`

## 1. Inherited Interfaces & Durable Decisions
- **Local Datum:** Aligned with `PROJECT_MAP.md` master datum
- **Coupled Parameters:** `TBD`

## 2. Vertical Tracer-Bullet Slices

### S1 — Tracer Bullet: Master Envelope & Datum Skeleton `[AFK]`
- **Blocked by:** {args.blocked_by or "None"}
- **Skills:** `{args.engine}-cad`, `cad-verification`
- **Goal:** Prove outer envelope, master datums, parametric rebuild, STEP/STL export, and 4-view render end-to-end.
- **Pre-Build Acceptance Criteria (Hardware TDD):**
  - [ ] Closed solid matching bbox and volume within `±2%` of hand calculations
  - [ ] Parametric perturbation rebuilds cleanly with zero errors
  - [ ] 4-view inspection contact sheet verified with `read_file`
- **Artifacts:** `exports/{slug}_s1.step`, `renders/{slug}_s1_sheet.png`

## 3. Component Trials Ledger

| Trial | Date | Base Rev | Kind | Verdict | Summary |
| :--- | :--- | :---: | :--- | :---: | :--- |
<!-- TRIALS_TABLE_END -->
"""
    write_if_missing(comp_dir / "plan.md", plan_md)

    row = (
        f"| `{slug}` | [components/{slug}/](./components/{slug}/) | {args.engine} | "
        f"{'Yes' if args.cfd else 'No'} | `v0.0` | Planning | {args.blocked_by or 'None'} |"
    )
    registered = insert_before_marker(proj / "PROJECT_MAP.md", "<!-- COMPONENTS_TABLE_END -->", row)

    print(
        json.dumps(
            {
                "component": slug,
                "dir": str(comp_dir),
                "registered_in_project_map": registered,
            },
            indent=2,
        )
    )
    return 0


def next_trial_number(trials_root: Path) -> int:
    max_n = 0
    if trials_root.exists():
        for p in trials_root.iterdir():
            m = re.match(r"^TRIAL-(\d+)", p.name)
            if m:
                max_n = max(max_n, int(m.group(1)))
    return max_n + 1


def cmd_new_trial(args: argparse.Namespace) -> int:
    proj = args.project_dir.resolve()
    if args.component:
        comp_slug = slugify(args.component)
        comp_dir = proj / "components" / comp_slug
        if not comp_dir.exists():
            print(f"Error: component directory not found: {comp_dir}", file=sys.stderr)
            return 1
        trials_root = comp_dir / "trials"
        ledger_md = comp_dir / "plan.md"
        scope_label = comp_slug
    else:
        trials_root = proj / "trials"
        ledger_md = proj / "PROJECT_MAP.md"
        scope_label = "system"

    trials_root.mkdir(parents=True, exist_ok=True)
    num = next_trial_number(trials_root)
    trial_id = f"TRIAL-{num:03d}"
    slug = slugify(args.slug)
    trial_dir = trials_root / f"{trial_id}-{slug}"
    (trial_dir / "artifacts").mkdir(parents=True, exist_ok=True)

    git_hash = "uncommitted"
    p = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(proj), capture_output=True, text=True)
    if p.returncode == 0 and p.stdout.strip():
        git_hash = p.stdout.strip()

    trial_md = f"""# {trial_id}: {args.slug}
- **Date:** {today()} | **Scope:** `{scope_label}`
- **Base Version:** `{args.version}` | **Git Commit:** `{git_hash}`
- **Kind:** `{args.kind}`
- **Verdict:** `In-Progress`

## 1. Hypothesis & Change Tested
{args.hypothesis or "<!-- State what changed vs base version and expected quantitative outcome. -->"}

## 2. Parameter Snapshot
Recorded in [params.json](./params.json).

## 3. Quantitative Results vs Spec Targets

| Metric | Spec Target | Measured | Pass? | Artifact |
| :--- | :--- | :--- | :---: | :--- |
| `TBD` | `TBD` | `TBD` | Pending | `./artifacts/` |

## 4. Visual / Physical Observations
- <!-- Summarize observations from multi-angle renders, CFD convergence/flow plots, or physical test. -->

## 5. Verdict & Back-Propagated Unknowns
- **Verdict:** `In-Progress` *(set to `Promoted`, `Rejected`, or `Inconclusive`)*
- **New Unknowns Added to `PROJECT_MAP.md`:** None yet
"""
    (trial_dir / "TRIAL.md").write_text(trial_md, encoding="utf-8")
    (trial_dir / "params.json").write_text(
        json.dumps(
            {
                "trial_id": trial_id,
                "scope": scope_label,
                "base_version": args.version,
                "kind": args.kind,
                "date": today(),
                "git_commit": git_hash,
                "parameters": {},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    rel_link = f"./trials/{trial_dir.name}/TRIAL.md"
    row = f"| [{trial_id}]({rel_link}) | {today()} | `{args.version}` | `{args.kind}` | `In-Progress` | {args.hypothesis or args.slug} |"
    logged = insert_before_marker(ledger_md, "<!-- TRIALS_TABLE_END -->", row)

    print(
        json.dumps(
            {
                "trial_id": trial_id,
                "scope": scope_label,
                "trial_dir": str(trial_dir),
                "logged_in": str(ledger_md) if logged else None,
            },
            indent=2,
        )
    )
    return 0


def parse_trials(trials_root: Path) -> list[dict]:
    items = []
    if not trials_root.exists():
        return items
    for p in sorted(trials_root.iterdir()):
        tmd = p / "TRIAL.md"
        if not tmd.is_file():
            continue
        text = tmd.read_text(encoding="utf-8", errors="ignore")
        m_v = re.search(r"\*\*Verdict:\*\*\s*`([^`]+)`", text)
        m_k = re.search(r"\*\*Kind:\*\*\s*`([^`]+)`", text)
        m_rev = re.search(r"\*\*Base Version:\*\*\s*`([^`]+)`", text)
        items.append(
            {
                "name": p.name,
                "base_version": m_rev.group(1) if m_rev else "unknown",
                "kind": m_k.group(1) if m_k else "unknown",
                "verdict": m_v.group(1) if m_v else "unknown",
            }
        )
    return items


def cmd_status(args: argparse.Namespace) -> int:
    proj = args.project_dir.resolve()
    map_path = proj / "PROJECT_MAP.md"
    open_unknowns: list[str] = []
    if map_path.exists():
        for line in map_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if s.startswith("- [ ] "):
                open_unknowns.append(s[6:])

    components = []
    comp_root = proj / "components"
    if comp_root.exists():
        for c in sorted(comp_root.iterdir()):
            if not c.is_dir():
                continue
            components.append(
                {
                    "name": c.name,
                    "has_spec": (c / "DESIGN_SPEC.md").exists(),
                    "has_plan": (c / "plan.md").exists(),
                    "trials": parse_trials(c / "trials"),
                }
            )

    adrs = sorted(p.name for p in (proj / "adrs").glob("*.md")) if (proj / "adrs").exists() else []
    sys_trials = parse_trials(proj / "trials")

    tags: list[str] = []
    p = subprocess.run(["git", "tag", "--sort=-creatordate"], cwd=str(proj), capture_output=True, text=True)
    if p.returncode == 0:
        tags = [t.strip() for t in p.stdout.splitlines() if t.strip()]

    data = {
        "project_dir": str(proj),
        "has_project_map": map_path.exists(),
        "open_unknowns_count": len(open_unknowns),
        "open_unknowns": open_unknowns,
        "adrs": adrs,
        "git_tags": tags,
        "system_trials": sys_trials,
        "components": components,
    }
    if args.json:
        print(json.dumps(data, indent=2))
        return 0

    print(f"=== CAD Project Status: {proj.name} ===")
    print(f"PROJECT_MAP.md: {'present' if data['has_project_map'] else 'MISSING'} | ADRs: {len(adrs)} | Git tags: {len(tags)}")
    print(f"Open Unknowns ({len(open_unknowns)}):")
    for u in open_unknowns[:10]:
        print(f"  - [ ] {u}")
    print(f"Components ({len(components)}):")
    for c in components:
        verdicts = ", ".join(f"{t['name']}:{t['verdict']}" for t in c["trials"]) or "no trials"
        print(f"  - {c['name']} (spec={'yes' if c['has_spec'] else 'no'}, plan={'yes' if c['has_plan'] else 'no'}) -> {verdicts}")
    print(f"System Integration Trials ({len(sys_trials)}):")
    for t in sys_trials:
        print(f"  - {t['name']} [{t['kind']}] ({t['base_version']}) -> {t['verdict']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Hierarchical CAD/CFD project management helper.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize a new CAD/CFD project workspace")
    p_init.add_argument("project_dir", type=Path)
    p_init.add_argument("--name", required=True, help="Human-readable project name")
    p_init.add_argument("--tier", choices=["1", "2", "3"], default="2")
    p_init.add_argument("--no-git", action="store_true", help="Skip git init and textconv config")
    p_init.set_defaults(func=cmd_init)

    p_comp = sub.add_parser("add-component", help="Create a component folder and register it in PROJECT_MAP.md")
    p_comp.add_argument("project_dir", type=Path)
    p_comp.add_argument("slug", help="Component folder slug (e.g., cylinder-head)")
    p_comp.add_argument("--title", default=None)
    p_comp.add_argument("--engine", choices=["solidcraft", "build123d"], default="solidcraft")
    p_comp.add_argument("--cfd", action="store_true", help="Include cfd/ directory")
    p_comp.add_argument("--blocked-by", default=None)
    p_comp.set_defaults(func=cmd_add_component)

    p_trial = sub.add_parser("new-trial", help="Scaffold a new numbered TRIAL-NNN folder")
    p_trial.add_argument("project_dir", type=Path)
    p_trial.add_argument("--slug", required=True, help="Short trial slug")
    p_trial.add_argument("--component", default=None, help="Component slug (omit for system integration trial)")
    p_trial.add_argument("--version", default="v0.1", help="Base revision tag/label")
    p_trial.add_argument("--kind", choices=["cad", "cfd", "thermal", "print-fit", "bench"], default="cad")
    p_trial.add_argument("--hypothesis", default="")
    p_trial.set_defaults(func=cmd_new_trial)

    p_stat = sub.add_parser("status", help="Show project dashboard of components, unknowns, versions, and trials")
    p_stat.add_argument("project_dir", type=Path)
    p_stat.add_argument("--json", action="store_true")
    p_stat.set_defaults(func=cmd_status)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
