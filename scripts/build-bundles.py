#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


MANIFEST_HEADING = "## Skills this agent uses"
SKILL_RE = re.compile(r"`([^`]+)`")


def read_skills_txt(path: Path) -> tuple[str, ...] | None:
    if not path.exists():
        return None
    skills: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            skills.append(stripped)
    return tuple(skills)


@dataclass(frozen=True)
class SkillSource:
    name: str
    vertical: str
    path: Path
    tree_hash: str


@dataclass(frozen=True)
class AgentManifest:
    bundle: str
    plugin_dir: Path
    skills: tuple[str, ...]
    warnings: tuple[str, ...]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build AIQT install bundles from plugin SSOT.")
    default_root = Path(__file__).resolve().parents[1]
    parser.add_argument("--root", type=Path, default=default_root)
    return parser.parse_args()


def fail(message: str) -> None:
    print(f"ERROR {message}", file=sys.stderr)
    raise SystemExit(1)


def get_version(root: Path) -> str:
    init_file = root / "src" / "ai_quant_toolkit" / "__init__.py"
    for line in init_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("__version__"):
            return line.split('"')[1]
    fail("Cannot determine ai_quant_toolkit.__version__")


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
        return SKILL_RE.findall("\n".join(section))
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
    return AgentManifest(bundle=plugin_dir.name, plugin_dir=plugin_dir, skills=tuple(deduped), warnings=tuple(warnings))


def build_vertical_index(root: Path) -> tuple[dict[str, SkillSource], list[str]]:
    by_name: dict[str, list[SkillSource]] = {}
    for skill_dir in sorted((root / "plugins" / "vertical-plugins").glob("*/skills/*")):
        if not skill_dir.is_dir():
            continue
        source = SkillSource(skill_dir.name, skill_dir.parents[1].name, skill_dir, tree_hash(skill_dir))
        by_name.setdefault(skill_dir.name, []).append(source)
    selected: dict[str, SkillSource] = {}
    warnings: list[str] = []
    for name, sources in sorted(by_name.items()):
        sources = sorted(sources, key=lambda item: item.path.as_posix())
        if len(sources) > 1:
            details = ", ".join(f"{source.path} {source.tree_hash[:12]}" for source in sources)
            fail(f"conflicting vertical skill '{name}': {details}")
        selected[name] = sources[0]
    return selected, warnings


def preflight(root: Path) -> tuple[list[AgentManifest], dict[str, SkillSource], list[str]]:
    verticals, warnings = build_vertical_index(root)
    manifests: list[AgentManifest] = []
    for plugin_dir in sorted((root / "plugins" / "agent-plugins").glob("*")):
        if not plugin_dir.is_dir():
            continue
        manifest = read_agent_manifest(plugin_dir)
        manifests.append(manifest)
        warnings.extend(manifest.warnings)
        for skill in manifest.skills:
            if skill not in verticals:
                fail(f"missing vertical source for skill '{skill}' required by {plugin_dir}")
    return manifests, verticals, warnings


def reset_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def copy_tree(source: Path, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest)


def write_json(path: Path, data: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def write_agent_bundle(root: Path, version: str, manifest: AgentManifest, verticals: dict[str, SkillSource]) -> int:
    skills_dir = manifest.plugin_dir / "skills"
    staging = manifest.plugin_dir / ".skills-staging"
    reset_dir(staging)
    for skill in manifest.skills:
        source = verticals[skill]
        destination = staging / skill
        shutil.copytree(source.path, destination)
        if tree_hash(destination) != source.tree_hash:
            fail(f"post-sync hash mismatch for {destination}")
    if skills_dir.exists():
        shutil.rmtree(skills_dir)
    staging.rename(skills_dir)

    bundle_dir = root / "src" / "ai_quant_toolkit" / "bundles" / manifest.bundle
    reset_dir(bundle_dir)
    shutil.copytree(manifest.plugin_dir / "agents", bundle_dir / "agents")
    shutil.copytree(skills_dir, bundle_dir / "skills")
    skill_paths = [f"skills/{skill}/SKILL.md" for skill in manifest.skills]
    agent_paths = [f"agents/{path.name}" for path in sorted((bundle_dir / "agents").glob("*.md"))]
    skill_sources = {skill: f"vertical://{verticals[skill].vertical}" for skill in manifest.skills}
    write_json(
        bundle_dir / "bundle.json",
        {
            "agents": agent_paths,
            "bundle": manifest.bundle,
            "kind": "agent",
            "plugin_name": f"aiqt-{manifest.bundle}",
            "skill_sources": skill_sources,
            "skills": skill_paths,
            "version": version,
        },
    )
    return len(manifest.skills)


def write_vertical_bundle(root: Path, version: str, vertical_dir: Path, verticals: dict[str, SkillSource]) -> int:
    bundle = vertical_dir.name
    bundle_dir = root / "src" / "ai_quant_toolkit" / "bundles" / bundle
    reset_dir(bundle_dir)
    (bundle_dir / "skills").mkdir(parents=True, exist_ok=True)
    skills: list[str] = []
    declared = read_skills_txt(vertical_dir / "skills.txt")
    if declared is None:
        declared = tuple(
            skill_dir.name
            for skill_dir in sorted((vertical_dir / "skills").glob("*"))
            if skill_dir.is_dir()
        )
    for skill in declared:
        if skill not in verticals:
            fail(f"missing vertical source for skill '{skill}' required by {vertical_dir}")
        source = verticals[skill]
        copy_tree(source.path, bundle_dir / "skills" / skill)
        skills.append(f"skills/{skill}/SKILL.md")
    write_json(
        bundle_dir / "bundle.json",
        {
            "agents": [],
            "bundle": bundle,
            "kind": "vertical",
            "plugin_name": f"aiqt-{bundle}",
            "skill_sources": {Path(skill).parent.name: f"vertical://{bundle}" for skill in skills},
            "skills": skills,
            "version": version,
        },
    )
    return len(skills)


def build(root: Path) -> int:
    root = root.resolve()
    version = get_version(root)
    manifests, verticals, warnings = preflight(root)
    for warning in warnings:
        print(warning)

    bundles_root = root / "src" / "ai_quant_toolkit" / "bundles"
    reset_dir(bundles_root)
    (bundles_root / "__init__.py").write_text('"""Generated AIQT install bundles."""\n', encoding="utf-8")

    skill_count = 0
    for manifest in manifests:
        skill_count += write_agent_bundle(root, version, manifest, verticals)
    for vertical_dir in sorted((root / "plugins" / "vertical-plugins").glob("*")):
        if vertical_dir.is_dir():
            skill_count += write_vertical_bundle(root, version, vertical_dir, verticals)

    print(f"built {len(manifests)} agent bundle(s), {skill_count} skill copy/copies")
    return 0


def main() -> int:
    args = parse_args()
    return build(args.root)


if __name__ == "__main__":
    raise SystemExit(main())
