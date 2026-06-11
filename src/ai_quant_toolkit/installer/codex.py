from __future__ import annotations

import json
import re
import shutil
import sys
import tomllib
from dataclasses import dataclass
from importlib.resources.abc import Traversable
from pathlib import Path

from ai_quant_toolkit.installer._util import copy_resource_tree
from ai_quant_toolkit.installer.bundles import Bundle, bundle_root, load_bundle
from ai_quant_toolkit.installer.markers import ManagedMarker, ensure_managed_or_absent, now_utc_iso, write_marker


PROJECT_SCOPE_SUPPORTED = False

_AGENT_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True)
class AgentRole:
    name: str
    description: str
    instructions: str


def parse_agent_markdown(path: Traversable) -> AgentRole:
    text = path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise ValueError(f"agent markdown missing front matter: {path}")
    fields: dict[str, str] = {}
    for line in parts[1].splitlines():
        key, separator, value = line.partition(":")
        if separator:
            fields[key.strip()] = value.strip()
    name = fields.get("name", "")
    description = fields.get("description", "")
    instructions = parts[2].strip()
    if not _AGENT_NAME_RE.fullmatch(name):
        raise ValueError(f"invalid agent name in {path}: {name!r}")
    if not description:
        raise ValueError(f"agent description missing in {path}")
    if not instructions:
        raise ValueError(f"agent instructions missing in {path}")
    return AgentRole(name=name, description=description, instructions=instructions)


def skills_path(bundle: str) -> Path:
    return Path.home() / ".agents" / "skills" / f"aiqt-{bundle}"


def agents_dir() -> Path:
    return Path.home() / ".codex" / "agents"


def role_agent_path(role_name: str) -> Path:
    return agents_dir() / f"aiqt-{role_name}.toml"


def marker_for(bundle: str, version: str, scope: str) -> ManagedMarker:
    return ManagedMarker(
        version=version,
        bundle=bundle,
        platform="codex",
        scope=scope,
        installed_at=now_utc_iso(),
    )


def render_role_toml(
    role: AgentRole,
    bundle: Bundle,
    installed_skills_dir: Path,
    marker: ManagedMarker,
) -> str:
    skill_paths = [
        installed_skills_dir / Path(skill).relative_to("skills")
        for skill in bundle.skills
    ]
    blocks = "\n\n".join(
        "[[skills.config]]\n"
        f"path = {json.dumps(str(path), ensure_ascii=False)}\n"
        "enabled = true"
        for path in skill_paths
    )
    return (
        f"name = {json.dumps(role.name, ensure_ascii=False)}\n"
        f"description = {json.dumps(role.description, ensure_ascii=False)}\n"
        f"developer_instructions = {json.dumps(role.instructions, ensure_ascii=False)}\n\n"
        "[aiqt]\n"
        "managed = true\n"
        f"version = {json.dumps(marker.version)}\n"
        f"bundle = {json.dumps(marker.bundle)}\n"
        f"platform = {json.dumps(marker.platform)}\n"
        f"scope = {json.dumps(marker.scope)}\n"
        f"installed_at = {json.dumps(marker.installed_at)}\n\n"
        f"{blocks}\n"
    )


def managed_agent_bundle(path: Path) -> str | None:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    aiqt = data.get("aiqt")
    if not isinstance(aiqt, dict) or aiqt.get("managed") is not True:
        return None
    bundle = aiqt.get("bundle")
    return bundle if isinstance(bundle, str) else None


def managed_agent_paths(bundle_name: str) -> tuple[Path, ...]:
    root = agents_dir()
    if not root.exists():
        return ()
    return tuple(
        path
        for path in sorted(root.glob("aiqt-*.toml"))
        if managed_agent_bundle(path) == bundle_name
    )


def install(bundle_name: str, scope: str, dry_run: bool = False) -> int:
    if scope == "project" and not PROJECT_SCOPE_SUPPORTED:
        print(
            "ERROR: Codex project scope requires verified relative skills.config paths. Use --scope user.",
            file=sys.stderr,
        )
        return 1
    bundle = load_bundle(bundle_name)
    installed_skills_dir = skills_path(bundle_name)
    marker = marker_for(bundle_name, bundle.version, scope)

    if dry_run:
        if bundle.kind == "agent":
            roles = [
                parse_agent_markdown(bundle_root(bundle_name).joinpath(agent_path))
                for agent_path in bundle.agents
            ]
            for role in roles:
                print(f"Codex agent: {role_agent_path(role.name)}")
        else:
            print("Codex agent: (none)")
        print(f"Codex skills: {installed_skills_dir}")
        return 0

    ensure_managed_or_absent(installed_skills_dir)
    if installed_skills_dir.exists():
        shutil.rmtree(installed_skills_dir)
    installed_skills_dir.mkdir(parents=True, exist_ok=True)
    source_root = bundle_root(bundle_name).joinpath("skills")
    copy_resource_tree(source_root, installed_skills_dir)
    write_marker(installed_skills_dir, marker)

    if bundle.kind == "agent":
        roles = [
            parse_agent_markdown(bundle_root(bundle_name).joinpath(agent_path))
            for agent_path in bundle.agents
        ]
        targets = {role_agent_path(role.name): role for role in roles}
        if len(targets) != len(roles):
            raise ValueError(f"duplicate agent role name in bundle '{bundle_name}'")
        for target in targets:
            if target.exists() and managed_agent_bundle(target) != bundle_name:
                raise FileExistsError(f"target exists but is not AIQT-managed: {target}")

        for stale in managed_agent_paths(bundle_name):
            if stale not in targets:
                stale.unlink()

        for target, role in targets.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                render_role_toml(role, bundle, installed_skills_dir, marker),
                encoding="utf-8",
            )
    return 0


def uninstall(bundle_name: str, scope: str) -> int:
    installed_skills_dir = skills_path(bundle_name)
    if installed_skills_dir.exists():
        from ai_quant_toolkit.installer.markers import is_managed_dir

        if is_managed_dir(installed_skills_dir):
            shutil.rmtree(installed_skills_dir)
        else:
            print(f"WARN skipping unmanaged target: {installed_skills_dir}", file=sys.stderr)

    for path in managed_agent_paths(bundle_name):
        path.unlink()
    return 0
