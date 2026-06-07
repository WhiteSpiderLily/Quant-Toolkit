from __future__ import annotations

import shutil
import sys
from pathlib import Path

from ai_quant_toolkit.installer._util import copy_resource_tree
from ai_quant_toolkit.installer.bundles import bundle_root, load_bundle
from ai_quant_toolkit.installer.markers import ManagedMarker, ensure_managed_or_absent, now_utc_iso, write_marker


PROJECT_SCOPE_SUPPORTED = False


def user_paths(bundle: str) -> tuple[Path, Path]:
    home = Path.home()
    return home / ".codex" / "agents" / f"aiqt-{bundle}.toml", home / ".agents" / "skills" / f"aiqt-{bundle}"


def project_paths(bundle: str) -> tuple[Path, Path]:
    return Path(".codex") / "agents" / f"aiqt-{bundle}.toml", Path(".codex") / "skills" / f"aiqt-{bundle}"


def marker_for(bundle: str, version: str, scope: str) -> ManagedMarker:
    return ManagedMarker(
        version=version,
        bundle=bundle,
        platform="codex",
        scope=scope,
        installed_at=now_utc_iso(),
    )


def render_agent_toml(bundle_name: str, skills_dir: Path, scope: str, marker: ManagedMarker) -> str:
    bundle = load_bundle(bundle_name)
    skill_paths = []
    for skill in bundle.skills:
        skill_path = skills_dir / Path(skill).relative_to("skills")
        path_value = str(
            skill_path
            if scope == "user"
            else Path(".codex") / "skills" / f"aiqt-{bundle_name}" / Path(skill).relative_to("skills")
        )
        skill_paths.append(path_value)
    blocks = "\n\n".join(
        f'[[skills.config]]\npath = "{path}"\nenabled = true' for path in skill_paths
    )
    return (
        f'name = "{bundle.plugin_name}"\n'
        f'description = "AIQT {bundle.name} bundle"\n'
        'developer_instructions = """Use AIQT stage boundaries and bundled skills. '
        'Use python -m ai_quant_toolkit env python before running AIQT primitives."""\n\n'
        "[aiqt]\n"
        "managed = true\n"
        f'version = "{marker.version}"\n'
        f'bundle = "{marker.bundle}"\n'
        f'platform = "{marker.platform}"\n'
        f'scope = "{marker.scope}"\n'
        f'installed_at = "{marker.installed_at}"\n\n'
        f"{blocks}\n"
    )


def install(bundle_name: str, scope: str, dry_run: bool = False) -> int:
    if scope == "project" and not PROJECT_SCOPE_SUPPORTED:
        print(
            "ERROR: Codex project scope requires verified relative skills.config paths. Use --scope user.",
            file=sys.stderr,
        )
        return 1
    bundle = load_bundle(bundle_name)
    agent_path, skills_dir = user_paths(bundle_name) if scope == "user" else project_paths(bundle_name)
    marker = marker_for(bundle_name, bundle.version, scope)
    if dry_run:
        print(f"Codex agent: {agent_path if bundle.kind == 'agent' else '(none)'}")
        print(f"Codex skills: {skills_dir}")
        return 0
    ensure_managed_or_absent(skills_dir)
    if agent_path.exists() and bundle.kind == "agent":
        text = agent_path.read_text(encoding="utf-8")
        if "[aiqt]" not in text or "managed = true" not in text:
            raise FileExistsError(f"target exists but is not AIQT-managed: {agent_path}")
    if skills_dir.exists():
        shutil.rmtree(skills_dir)
    skills_dir.mkdir(parents=True, exist_ok=True)
    source_root = bundle_root(bundle_name).joinpath("skills")
    copy_resource_tree(source_root, skills_dir)
    write_marker(skills_dir, marker)
    if bundle.kind == "agent":
        agent_path.parent.mkdir(parents=True, exist_ok=True)
        agent_path.write_text(render_agent_toml(bundle_name, skills_dir, scope, marker), encoding="utf-8")
    return 0


def uninstall(bundle_name: str, scope: str) -> int:
    bundle = load_bundle(bundle_name)
    agent_path, skills_dir = user_paths(bundle_name) if scope == "user" else project_paths(bundle_name)
    if skills_dir.exists():
        from ai_quant_toolkit.installer.markers import is_managed_dir

        if is_managed_dir(skills_dir):
            shutil.rmtree(skills_dir)
        else:
            print(f"WARN skipping unmanaged target: {skills_dir}", file=sys.stderr)
    if bundle.kind == "agent" and agent_path.exists():
        text = agent_path.read_text(encoding="utf-8")
        if "[aiqt]" in text and "managed = true" in text:
            agent_path.unlink()
        else:
            print(f"WARN skipping unmanaged target: {agent_path}", file=sys.stderr)
    return 0
