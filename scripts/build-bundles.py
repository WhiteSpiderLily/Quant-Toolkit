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
PRIMITIVE_MODULES_HEADING = "## Primitive modules"
LEGACY_PRIMITIVES_RE = re.compile(r"^Primitives:", re.MULTILINE)

DEPENDENCY_VERBS = ("use", "invoke", "call", "delegate", "dispatch", "run", "apply")
DEPENDS_HEADING_RE = re.compile(r"^##\s+Depends on skills\s*$", re.IGNORECASE | re.MULTILINE)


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


@dataclass(frozen=True)
class SkillDeclaration:
    path: Path
    modules: tuple[str, ...] | None


@dataclass(frozen=True)
class PrimitiveCatalog:
    registry: list
    schemas: list[dict[str, object]]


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


def line_number(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def display_name_from_slug(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-"))


def agent_plugin_names(root: Path) -> tuple[str, ...]:
    plugin_root = root / "plugins" / "agent-plugins"
    return tuple(path.name for path in sorted(plugin_root.glob("*")) if path.is_dir())


def fail_vertical_authoring(path: Path, message: str) -> None:
    fail(f"vertical skill authoring violation in {path}: {message}")


def validate_vertical_skill_authoring(root: Path, verticals: dict[str, SkillSource]) -> None:
    agent_terms: list[str] = []
    for slug in agent_plugin_names(root):
        agent_terms.append(slug)
        agent_terms.append(display_name_from_slug(slug))
    known_skills = set(verticals)

    for source in sorted(verticals.values(), key=lambda item: item.path.as_posix()):
        skill_file = source.path / "SKILL.md"
        if not skill_file.exists():
            fail_vertical_authoring(skill_file, "missing SKILL.md")
        text = skill_file.read_text(encoding="utf-8")

        protocol_index = text.find("Agent protocol:")
        if protocol_index != -1:
            fail_vertical_authoring(
                skill_file,
                f"'Agent protocol:' is not allowed at line {line_number(text, protocol_index)}",
            )

        for term in sorted(set(agent_terms), key=len, reverse=True):
            pattern = re.compile(rf"(?<![\w-]){re.escape(term)}(?![\w-])")
            match = pattern.search(text)
            if match is not None:
                fail_vertical_authoring(
                    skill_file,
                    f"hardcoded agent plugin name '{term}' at line {line_number(text, match.start())}",
                )

        heading_match = DEPENDS_HEADING_RE.search(text)
        if heading_match is not None:
            fail_vertical_authoring(
                skill_file,
                f"'## Depends on skills' is not allowed at line {line_number(text, heading_match.start())}",
            )

        other_skills = sorted(known_skills - {source.name}, key=len, reverse=True)
        for other_skill in other_skills:
            linked_path = re.compile(rf"skills/{re.escape(other_skill)}/SKILL\.md")
            linked_match = linked_path.search(text)
            if linked_match is not None:
                fail_vertical_authoring(
                    skill_file,
                    f"hardcoded dependency on skill '{other_skill}' at line {line_number(text, linked_match.start())}",
                )

            verb_pattern = re.compile(
                rf"\b(?:{'|'.join(DEPENDENCY_VERBS)})\b[^\n.]*`{re.escape(other_skill)}`",
                re.IGNORECASE,
            )
            verb_match = verb_pattern.search(text)
            if verb_match is not None:
                fail_vertical_authoring(
                    skill_file,
                    f"hardcoded dependency on skill '{other_skill}' at line {line_number(text, verb_match.start())}",
                )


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


def load_primitive_catalog(root: Path) -> PrimitiveCatalog:
    source_root = str(root / "src")
    for cache_dir in Path(source_root).rglob("__pycache__"):
        if cache_dir.is_dir():
            shutil.rmtree(cache_dir)
    if source_root not in sys.path:
        sys.path.insert(0, source_root)
    from ai_quant_toolkit._primitive_schemas import PRIMITIVE_SCHEMAS, validate_primitive_schemas
    from ai_quant_toolkit._registry import REGISTRY

    errors = validate_primitive_schemas(REGISTRY, PRIMITIVE_SCHEMAS)
    if errors:
        fail("primitive schema validation failed:\n" + "\n".join(f"- {error}" for error in errors))
    return PrimitiveCatalog(list(REGISTRY), list(PRIMITIVE_SCHEMAS))


def parse_primitive_modules(skill_file: Path) -> tuple[str, ...] | None:
    text = skill_file.read_text(encoding="utf-8")
    legacy = LEGACY_PRIMITIVES_RE.search(text)
    if legacy is not None:
        fail_vertical_authoring(
            skill_file,
            f"legacy 'Primitives:' declaration is not allowed at line {line_number(text, legacy.start())}",
        )
    lines = text.splitlines()
    heading_indexes = [index for index, line in enumerate(lines) if line.strip() == PRIMITIVE_MODULES_HEADING]
    if not heading_indexes:
        return None
    if len(heading_indexes) > 1:
        fail_vertical_authoring(skill_file, "multiple primitive module sections")
    heading_index = heading_indexes[0]
    if any(line.startswith("## ") for line in lines[heading_index + 1 :]):
        fail_vertical_authoring(skill_file, "primitive module section must be the final level-2 section")
    body = "\n".join(lines[heading_index + 1 :]).strip()
    if not body:
        fail_vertical_authoring(skill_file, "primitive module section is empty")
    modules = SKILL_RE.findall(body)
    remainder = SKILL_RE.sub("", body).replace("·", "").strip()
    if remainder:
        fail_vertical_authoring(skill_file, "primitive module section contains non-module content")
    if len(modules) != len(set(modules)):
        fail_vertical_authoring(skill_file, "duplicate primitive module")
    return tuple(modules)


def read_skill_declarations(
    verticals: dict[str, SkillSource],
    catalog: PrimitiveCatalog,
) -> list[SkillDeclaration]:
    registered_modules = {entry.module for entry in catalog.registry}
    declarations: list[SkillDeclaration] = []
    for source in sorted(verticals.values(), key=lambda item: item.path.as_posix()):
        skill_file = source.path / "SKILL.md"
        if not skill_file.exists():
            fail_vertical_authoring(skill_file, "missing SKILL.md")
        modules = parse_primitive_modules(skill_file)
        for module in modules or ():
            if module not in registered_modules:
                fail_vertical_authoring(skill_file, f"unknown primitive module '{module}'")
        declarations.append(SkillDeclaration(source.path, modules))
    return declarations


def validate_build_inputs(
    root: Path,
) -> tuple[list[AgentManifest], list[SkillDeclaration], PrimitiveCatalog, list[str]]:
    verticals, warnings = build_vertical_index(root)
    catalog = load_primitive_catalog(root)
    declarations = read_skill_declarations(verticals, catalog)
    validate_vertical_skill_authoring(root, verticals)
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
    for vertical_dir in sorted((root / "plugins" / "vertical-plugins").glob("*")):
        if not vertical_dir.is_dir():
            continue
        declared = read_skills_txt(vertical_dir / "skills.txt")
        for skill in declared or ():
            if skill not in verticals:
                fail(f"missing vertical source for skill '{skill}' required by {vertical_dir}")
    return manifests, declarations, catalog, warnings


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


def write_primitive_json(path: Path, data: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def sync_primitive_assets(
    declarations: list[SkillDeclaration],
    catalog: PrimitiveCatalog,
) -> None:
    pending_deletes: list[Path] = []
    # (module, name) pairs are unique: validated by validate_primitive_schemas().
    schemas_by_pair = {
        (str(schema["module"]), str(schema["name"])): schema
        for schema in catalog.schemas
    }
    for declaration in declarations:
        asset = declaration.path / "assets" / "primitives.json"
        if declaration.modules is None:
            if asset.exists():
                pending_deletes.append(asset)
            continue
        selected = [
            schemas_by_pair[(entry.module, entry.name)]
            for entry in catalog.registry
            if entry.module in declaration.modules
        ]
        write_primitive_json(asset, selected)
    for asset in pending_deletes:
        asset.unlink()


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
    manifests, declarations, catalog, warnings = validate_build_inputs(root)
    sync_primitive_assets(declarations, catalog)
    verticals, hash_warnings = build_vertical_index(root)
    warnings.extend(hash_warnings)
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
