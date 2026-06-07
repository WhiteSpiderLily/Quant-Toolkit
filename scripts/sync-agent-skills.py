#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


MANIFEST_HEADING = "## Skills this agent uses"
SKILL_RE = re.compile(r"`([^`]+)`")


@dataclass(frozen=True)
class SkillSource:
    name: str
    path: Path
    tree_hash: str


@dataclass(frozen=True)
class AgentManifest:
    plugin_dir: Path
    skills: tuple[str, ...]
    warnings: tuple[str, ...]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sync agent plugin skills from vertical plugin SSOT.")
    default_root = Path(__file__).resolve().parents[1]
    parser.add_argument("--root", type=Path, default=default_root)
    return parser.parse_args()


def fail(message: str) -> None:
    print(f"ERROR {message}", file=sys.stderr)
    raise SystemExit(1)


def tree_hash(directory: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*")):
        rel = path.relative_to(directory).as_posix()
        if path.is_symlink():
            fail(f"symlink not allowed in skill directory: {path}")
        if path.is_dir():
            continue
        if not path.is_file():
            fail(f"unsupported path in skill directory: {path}")
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def parse_manifest_file(path: Path) -> list[str] | None:
    lines = path.read_text(encoding="utf-8").splitlines()
    for idx, line in enumerate(lines):
        if line.strip() != MANIFEST_HEADING:
            continue
        section: list[str] = []
        for next_line in lines[idx + 1 :]:
            if next_line.startswith("## "):
                break
            section.append(next_line)
        text = "\n".join(section)
        return SKILL_RE.findall(text)
    return None


def read_agent_manifest(plugin_dir: Path) -> AgentManifest:
    agent_files = sorted((plugin_dir / "agents").glob("*.md"))
    if not agent_files:
        fail(f"agent plugin has no agents/*.md files: {plugin_dir}")

    raw_skills: list[str] = []
    saw_section = False
    for agent_file in agent_files:
        skills = parse_manifest_file(agent_file)
        if skills is None:
            continue
        saw_section = True
        raw_skills.extend(skills)

    if not saw_section:
        fail(f"agent plugin missing manifest section '{MANIFEST_HEADING}': {plugin_dir}")
    if not raw_skills:
        fail(f"agent plugin manifest is empty: {plugin_dir}")

    seen: set[str] = set()
    deduped: list[str] = []
    warnings: list[str] = []
    for skill in raw_skills:
        if skill in seen:
            warnings.append(f"WARN duplicate manifest skill '{skill}' in {plugin_dir}; using first occurrence")
            continue
        seen.add(skill)
        deduped.append(skill)
    return AgentManifest(plugin_dir=plugin_dir, skills=tuple(deduped), warnings=tuple(warnings))


def build_vertical_index(root: Path) -> tuple[dict[str, SkillSource], list[str]]:
    by_name: dict[str, list[SkillSource]] = {}
    for skill_dir in sorted((root / "plugins" / "vertical-plugins").glob("*/skills/*")):
        if not skill_dir.is_dir():
            continue
        source = SkillSource(skill_dir.name, skill_dir, tree_hash(skill_dir))
        by_name.setdefault(skill_dir.name, []).append(source)

    selected: dict[str, SkillSource] = {}
    warnings: list[str] = []
    for name, sources in sorted(by_name.items()):
        sources = sorted(sources, key=lambda item: item.path.as_posix())
        hashes = {source.tree_hash for source in sources}
        if len(hashes) > 1:
            details = ", ".join(f"{source.path} {source.tree_hash[:12]}" for source in sources)
            fail(f"conflicting vertical skill '{name}': {details}")
        if len(sources) > 1:
            details = ", ".join(f"{source.path} {source.tree_hash[:12]}" for source in sources)
            warnings.append(f"WARN duplicate skill '{name}' identical in {details}; using {sources[0].path}")
        selected[name] = sources[0]
    return selected, warnings


def preflight(root: Path) -> tuple[list[AgentManifest], dict[str, SkillSource], list[str]]:
    verticals, warnings = build_vertical_index(root)
    agent_dirs = sorted((root / "plugins" / "agent-plugins").glob("*"))
    manifests: list[AgentManifest] = []
    for plugin_dir in agent_dirs:
        if not plugin_dir.is_dir():
            continue
        manifest = read_agent_manifest(plugin_dir)
        manifests.append(manifest)
        warnings.extend(manifest.warnings)
        for skill in manifest.skills:
            if skill not in verticals:
                fail(f"missing vertical source for skill '{skill}' required by {plugin_dir}")
        existing = sorted((plugin_dir / "skills").glob("*")) if (plugin_dir / "skills").exists() else []
        manifest_skills = set(manifest.skills)
        for bundled in existing:
            if bundled.is_dir() and bundled.name not in manifest_skills:
                rel = bundled.relative_to(root).as_posix()
                warnings.append(f"WARN orphan bundled skill {rel} not listed in manifest; removing")
    return manifests, verticals, warnings


def sync(root: Path) -> int:
    manifests, verticals, warnings = preflight(root)
    for warning in warnings:
        print(warning)

    synced = 0
    for manifest in manifests:
        skills_dir = manifest.plugin_dir / "skills"
        staging = manifest.plugin_dir / ".skills-staging"
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True, exist_ok=True)
        for skill in manifest.skills:
            source = verticals[skill]
            destination = staging / skill
            shutil.copytree(source.path, destination)
            copied_hash = tree_hash(destination)
            if copied_hash != source.tree_hash:
                fail(f"post-sync hash mismatch for {destination}")
            synced += 1
        if skills_dir.exists():
            shutil.rmtree(skills_dir)
        staging.rename(skills_dir)

    print(f"synced {synced} skill dir(s) for {len(manifests)} agent plugin(s)")
    return 0


def main() -> int:
    args = parse_args()
    return sync(args.root.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
