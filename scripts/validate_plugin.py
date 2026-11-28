#!/usr/bin/env python3
"""Validate CAD Studio cross-agent plugin manifests, skills, hooks, and rules.

Usage:
  python3 scripts/validate_plugin.py             # run all checks
  python3 scripts/validate_plugin.py --sync-rules # sync Cursor & Copilot rule copies from rules/AGENTS.md
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PORTABLE_SKILL_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}

CURSOR_RULE_HEADER = """---
description: CAD Studio mechanical engineering, GD&T (ASME Y14.5-2018 / ISO GPS), SolidCraft & build123d CAD, OpenFOAM CFD, and mandatory verification rules.
alwaysApply: true
---

"""

COPILOT_RULE_HEADER = """---
applyTo: "**"
---

"""


def sync_rules() -> None:
    body = (ROOT / "rules" / "AGENTS.md").read_text(encoding="utf-8").lstrip("\n")
    (ROOT / ".cursor" / "rules" / "cad-studio.mdc").write_text(
        CURSOR_RULE_HEADER + body, encoding="utf-8"
    )
    (ROOT / "com.github.copilot" / "rules" / "cad-studio.instructions.md").write_text(
        COPILOT_RULE_HEADER + body, encoding="utf-8"
    )
    print("Synced .cursor/rules/cad-studio.mdc and com.github.copilot/rules/cad-studio.instructions.md from rules/AGENTS.md.")


def parse_frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: missing opening YAML frontmatter '---'")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError(f"{path}: missing closing YAML frontmatter '---'")
    raw = text[4:end]
    body = text[end + 5 :]

    # Minimal parser for standard single-line and folded (>-, >) YAML keys
    fields: dict[str, str] = {}
    current_key: str | None = None
    buf: list[str] = []
    for line in raw.splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m and not line.startswith((" ", "\t")):
            if current_key is not None:
                fields[current_key] = " ".join(s.strip() for s in buf).strip()
            current_key = m.group(1)
            val = m.group(2).strip()
            if val in (">-", ">", "|", "|-"):
                buf = []
            else:
                buf = [val.strip("\"'")]
        elif current_key is not None:
            buf.append(line.strip())
    if current_key is not None:
        fields[current_key] = " ".join(s.strip() for s in buf).strip()
    return fields, body


def strip_frontmatter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return text[end + 5 :].lstrip("\n")
    return text.lstrip("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate CAD Studio multi-agent plugin.")
    parser.add_argument(
        "--sync-rules",
        action="store_true",
        help="Sync Cursor & Copilot rule files from rules/AGENTS.md before validating.",
    )
    args = parser.parse_args()

    if args.sync_rules:
        sync_rules()

    errors: list[str] = []
    checks = 0

    def check(cond: bool, msg: str) -> None:
        nonlocal checks
        checks += 1
        if not cond:
            errors.append(msg)

    # 1. Load & validate all JSON manifests and MCP configs
    plugin_manifests = [
        "plugin.json",
        ".claude-plugin/plugin.json",
        ".github/plugin/plugin.json",
        ".codex-plugin/plugin.json",
        ".cursor-plugin/plugin.json",
        "gemini-extension.json",
    ]
    marketplace_manifests = [
        ".claude-plugin/marketplace.json",
        ".github/plugin/marketplace.json",
        ".agents/plugins/marketplace.json",
        ".cursor-plugin/marketplace.json",
    ]
    mcp_files = [
        "mcp_config.json",
        "mcp.json",
        ".mcp.json",
        "gemini-extension.json",
    ]

    parsed: dict[str, dict] = {}
    for rel in sorted(set(plugin_manifests + marketplace_manifests + mcp_files + ["hooks/hooks.json"])):
        p = ROOT / rel
        if not p.exists():
            errors.append(f"Missing required file: {rel}")
            continue
        try:
            parsed[rel] = json.loads(p.read_text(encoding="utf-8"))
            checks += 1
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {rel}: {exc}")

    if "plugin.json" in parsed:
        canonical_name = parsed["plugin.json"].get("name")
        canonical_ver = parsed["plugin.json"].get("version")
        check(
            parsed["plugin.json"].get("$schema")
            == "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
            "plugin.json missing Agent Plugins 1.0 $schema",
        )
        for rel in plugin_manifests:
            if rel not in parsed:
                continue
            data = parsed[rel]
            check(data.get("name") == canonical_name, f"{rel}: name mismatch ({data.get('name')} != {canonical_name})")
            check(data.get("version") == canonical_ver, f"{rel}: version mismatch ({data.get('version')} != {canonical_ver})")
            check(bool(data.get("description")), f"{rel}: missing description")

        for rel in marketplace_manifests:
            if rel not in parsed:
                continue
            plugins = parsed[rel].get("plugins", [])
            check(len(plugins) == 1, f"{rel}: expected 1 plugin entry")
            if plugins:
                entry = plugins[0]
                check(entry.get("name") == canonical_name, f"{rel}: plugin name mismatch")
                check(entry.get("version") == canonical_ver, f"{rel}: plugin version mismatch")
                check(entry.get("source") == "./", f"{rel}: expected root source './'")

    # Claude Code gotcha: never duplicate hooks in .claude-plugin/plugin.json
    if ".claude-plugin/plugin.json" in parsed:
        check(
            "hooks" not in parsed[".claude-plugin/plugin.json"],
            ".claude-plugin/plugin.json must not declare 'hooks' (auto-discovered from hooks/hooks.json)",
        )

    # Antigravity isolation: no root hooks.json and only AGENTS.md inside rules/
    check(not (ROOT / "hooks.json").exists(), "Root hooks.json should not exist (would conflict with Antigravity)")
    rule_files = sorted(p.name for p in (ROOT / "rules").iterdir() if p.is_file())
    check(rule_files == ["AGENTS.md"], f"rules/ must contain only AGENTS.md to avoid double-loading in Antigravity, found: {rule_files}")

    # MCP config parity across all 4 MCP declarations
    expected_cmd = None
    expected_args = None
    for rel in mcp_files:
        if rel not in parsed:
            continue
        servers = parsed[rel].get("mcpServers", {})
        sc = servers.get("cad-solidcraft")
        check(isinstance(sc, dict), f"{rel}: missing mcpServers.cad-solidcraft")
        if isinstance(sc, dict):
            if expected_cmd is None:
                expected_cmd = sc.get("command")
                expected_args = sc.get("args")
            check(sc.get("command") == expected_cmd, f"{rel}: cad-solidcraft command mismatch")
            check(sc.get("args") == expected_args, f"{rel}: cad-solidcraft args mismatch")
            if rel == "mcp.json":
                check(sc.get("type") == "stdio", "mcp.json: Agent Plugins 1.0 requires type: 'stdio'")
                check(
                    parsed[rel].get("$schema")
                    == "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
                    "mcp.json: missing Agent Plugins 1.0 mcp.schema.json $schema",
                )

    # 2. Verify rules parity across Antigravity / Cursor / Copilot
    canonical_rules = (ROOT / "rules" / "AGENTS.md").read_text(encoding="utf-8").lstrip("\n")
    for rel in (
        ".cursor/rules/cad-studio.mdc",
        "com.github.copilot/rules/cad-studio.instructions.md",
    ):
        p = ROOT / rel
        check(p.exists(), f"Missing rule adapter: {rel}")
        if p.exists():
            body = strip_frontmatter(p.read_text(encoding="utf-8"))
            check(
                body == canonical_rules,
                f"{rel} is out of sync with rules/AGENTS.md (run with --sync-rules)",
            )

    # 3. Verify Claude Code SessionStart hook script
    hook_script = ROOT / "hooks" / "session-start.sh"
    check(hook_script.exists(), "Missing hooks/session-start.sh")
    if hook_script.exists():
        check(os.access(hook_script, os.X_OK), "hooks/session-start.sh must be executable (chmod +x)")
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(ROOT))
        proc = subprocess.run(
            [str(hook_script)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        check(proc.returncode == 0, f"hooks/session-start.sh failed (rc={proc.returncode}): {proc.stderr}")
        if proc.returncode == 0:
            try:
                hook_out = json.loads(proc.stdout)
                hso = hook_out.get("hookSpecificOutput", {})
                check(hso.get("hookEventName") == "SessionStart", "Hook output missing hookEventName=SessionStart")
                check("CAD Studio Rules" in hso.get("additionalContext", ""), "Hook additionalContext missing CAD Studio Rules")
            except json.JSONDecodeError as exc:
                errors.append(f"hooks/session-start.sh output invalid JSON: {exc}")

    # 4. Validate all SKILL.md files (open Agent Skills standard + zero hardcoded paths + valid relative links)
    skills_dir = ROOT / "skills"
    skill_dirs = sorted(d for d in skills_dir.iterdir() if d.is_dir())
    check(len(skill_dirs) >= 7, f"Expected >= 7 skills, found {len(skill_dirs)}")

    path_ref_re = re.compile(r"(?:\.\./[a-z0-9-]+/)?(?:scripts|references|examples)/[A-Za-z0-9_.-]+\.(?:py|md|sh)")
    for sdir in skill_dirs:
        skill_md = sdir / "SKILL.md"
        check(skill_md.exists(), f"Missing {skill_md.relative_to(ROOT)}")
        if not skill_md.exists():
            continue
        try:
            fm, body = parse_frontmatter(skill_md)
        except ValueError as exc:
            errors.append(str(exc))
            continue

        check(fm.get("name") == sdir.name, f"{skill_md.relative_to(ROOT)}: frontmatter name '{fm.get('name')}' != dir '{sdir.name}'")
        check(bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", fm.get("name", ""))), f"{skill_md.relative_to(ROOT)}: invalid skill name format")
        desc = fm.get("description", "")
        check(1 <= len(desc) <= 1024, f"{skill_md.relative_to(ROOT)}: description length {len(desc)} outside 1..1024")
        extra_keys = set(fm.keys()) - PORTABLE_SKILL_KEYS
        check(not extra_keys, f"{skill_md.relative_to(ROOT)}: non-portable frontmatter keys: {sorted(extra_keys)}")

        full_text = skill_md.read_text(encoding="utf-8")
        check("~/.gemini/" not in full_text, f"{skill_md.relative_to(ROOT)}: contains hardcoded ~/.gemini/ path")

        for match in path_ref_re.findall(body):
            resolved = (sdir / match).resolve()
            check(
                resolved.exists() and ROOT in resolved.parents,
                f"{skill_md.relative_to(ROOT)}: broken relative path reference '{match}'",
            )

    # Check no hardcoded ~/.gemini/ anywhere in rules/ or skills/
    for folder in (ROOT / "rules", ROOT / "skills"):
        for f in folder.rglob("*"):
            if f.is_file() and f.suffix in (".md", ".mdc", ".py", ".sh"):
                txt = f.read_text(encoding="utf-8")
                check("~/.gemini/" not in txt, f"{f.relative_to(ROOT)}: contains hardcoded ~/.gemini/ path")

    if errors:
        print(f"VALIDATION FAILED ({len(errors)} error(s) across {checks} checks):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"OK: All {checks} cross-agent plugin checks passed ({len(skill_dirs)} skills, {len(plugin_manifests)} manifests, {len(marketplace_manifests)} marketplaces).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
