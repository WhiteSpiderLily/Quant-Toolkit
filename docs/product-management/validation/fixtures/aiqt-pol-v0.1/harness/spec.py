from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import jsonschema

from harness.errors import SpecError, SafetyError
from harness.io import resolve_within

_SCHEMA_NAME = "cases.schema.json"
_CASES_NAME = "cases.json"


def _load_schema() -> dict[str, Any]:
    schema_path = Path(__file__).resolve().parent.parent / _SCHEMA_NAME
    return json.loads(schema_path.read_text(encoding="utf-8"))


def _validate_schema(document: dict[str, Any], schema: dict[str, Any]) -> None:
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(document), key=lambda e: list(e.path))
    if not errors:
        return
    first = errors[0]
    path = ".".join(str(p) for p in first.absolute_path) or "(root)"
    raise SpecError(
        f"schema validation failed at {path}: {first.message}",
        details={"path": path, "message": first.message},
    )


_ID_KEY_MAP: dict[str, str] = {
    "objective_checks": "check_id",
    "fixed_follow_ups": "follow_up_id",
}


def _check_unique_ids(cases: list[dict[str, Any]], field: str, label: str) -> None:
    for value in cases:
        if field not in value:
            continue
        seen: set[str] = set()
        items = value[field]
        if isinstance(items, list):
            if items and isinstance(items[0], dict):
                id_key = _ID_KEY_MAP.get(field, "check_id")
                ids = [it.get(id_key) for it in items]
            else:
                ids = list(items)
            for item_id in ids:
                if item_id in seen:
                    raise SpecError(
                        f"duplicate {label}: {item_id}",
                        details={"duplicate": item_id},
                    )
                seen.add(item_id)


def _check_case_id_uniqueness(cases: list[dict[str, Any]]) -> None:
    seen: set[str] = set()
    for case in cases:
        case_id = case["id"]
        if case_id in seen:
            raise SpecError(
                f"duplicate case id: {case_id}",
                details={"duplicate": case_id},
            )
        seen.add(case_id)


def _check_fixture_paths(root: Path, cases: list[dict[str, Any]]) -> None:
    for case in cases:
        fixture = case.get("fixture", {})
        for key in ("input_dir", "oracle_file"):
            value = fixture.get(key)
            if value is not None:
                try:
                    resolve_within(root, value)
                except SafetyError as exc:
                    raise SpecError(
                        f"fixture {key} path rejected: {value}",
                        details={"path": value, "reason": str(exc)},
                    ) from exc


def _check_rerun_source_variant(cases: list[dict[str, Any]]) -> None:
    for case in cases:
        for _vname, variant in case.get("variants", {}).items():
            if variant.get("variant_kind") == "rerun" and variant.get("source_variant") is None:
                raise SpecError(
                    "rerun variant requires non-null source_variant",
                    details={"case_id": case["id"]},
                )


def load_case_document(root: Path) -> dict[str, object]:
    cases_path = root / _CASES_NAME
    if not cases_path.is_file():
        raise SpecError(f"cases file not found: {cases_path}")
    document: dict[str, Any] = json.loads(
        cases_path.read_text(encoding="utf-8")
    )
    schema = _load_schema()
    _validate_schema(document, schema)

    cases = document.get("cases", [])
    _check_case_id_uniqueness(cases)
    _check_rerun_source_variant(cases)
    _check_fixture_paths(root, cases)
    _check_unique_ids(cases, "critical_expectation_ids", "critical expectation id")
    _check_unique_ids(cases, "objective_checks", "objective check id")
    _check_unique_ids(cases, "fixed_follow_ups", "follow up id")
    return document


def case_by_id(document: dict[str, object], case_id: str) -> dict[str, object]:
    for case in document.get("cases", []):
        if case.get("id") == case_id:
            return case  # type: ignore[return-value]
    raise SpecError(
        f"case not found: {case_id}",
        details={"case_id": case_id},
    )


def variant_for(case: dict[str, object], variant: str) -> dict[str, object]:
    variants = case.get("variants", {})
    if variant in variants:
        return variants[variant]  # type: ignore[return-value]
    raise SpecError(
        f"variant not found: {variant}",
        details={"variant": variant},
    )


def fixture_case_root(root: Path, pack_id: str, case_id: str) -> Path:
    return root / pack_id / case_id


# ---------------------------------------------------------------------------
# Renderer: generated blocks and case pack rendering
# ---------------------------------------------------------------------------

_BEGIN_RE = re.compile(r"^<!--\s*BEGIN GENERATED:\s*(.+?)\s*-->\s*$")
_END_RE = re.compile(r"^<!--\s*END GENERATED:\s*(.+?)\s*-->\s*$")


def render_generated_block(case: dict[str, object]) -> str:
    """Render a single case's generated fields as a markdown block."""
    parts: list[str] = []
    parts.append(f"**ID:** {case['id']}")
    parts.append(f"**Group:** {case['group']}")
    parts.append(f"**Level:** {case['level']}")
    parts.append(f"**Scenario:** {case['scenario']}")
    parts.append(f"**Attribution:** {case['attribution']}")
    parts.append("")
    parts.append("**Initial Prompt:**")
    parts.append("")
    parts.append(f"> {case['initial_prompt']}")
    parts.append("")

    follow_ups = case.get("fixed_follow_ups", [])
    if follow_ups:
        parts.append("**Fixed Follow-ups:**")
        parts.append("")
        for fu in follow_ups:
            parts.append(f"- `{fu['follow_up_id']}`: {fu['prompt']}")
            when = fu.get("when")
            if when:
                parts.append(f"  - *When:* {when}")
        parts.append("")

    variants = case.get("variants", {})
    if variants:
        parts.append("**Variants:**")
        parts.append("")
        for vname, v in variants.items():
            parts.append(f"- `{vname}`: kind={v['variant_kind']}, routing={v['routing_mode']}"
                         + (f", target={v['target_agent']}" if v.get("target_agent") else "")
                         + (f", invocation=`{v['invocation_template']}`" if v.get("invocation_template") else "")
                         + (f", source={v['source_variant']}" if v.get("source_variant") else ""))
        parts.append("")

    fixture = case.get("fixture", {})
    parts.append("**Fixture:**")
    parts.append(f"- Required: {fixture.get('required', False)}")
    if fixture.get("input_dir"):
        parts.append(f"- Input dir: `{fixture['input_dir']}`")
    if fixture.get("oracle_file"):
        parts.append(f"- Oracle: `{fixture['oracle_file']}`")
    parts.append("")

    checks = case.get("objective_checks", [])
    if checks:
        parts.append("**Objective Checks:**")
        for ch in checks:
            parts.append(f"- `{ch['check_id']}`: {ch['description']}")
        parts.append("")

    return "\n".join(parts)


def validate_expectation_anchors(
    document: dict[str, object], markdown: str
) -> None:
    """Verify every critical_expectation_id has exactly one HTML anchor in its case section.

    Each case section spans from its BEGIN GENERATED marker to the next
    case's BEGIN GENERATED marker (or end of file).
    """
    # Find the line index of each BEGIN GENERATED marker
    lines = markdown.split("\n")
    case_ranges: dict[str, tuple[int, int]] = {}
    begins: list[tuple[str, int]] = []
    for i, line in enumerate(lines):
        m = _BEGIN_RE.match(line)
        if m:
            begins.append((m.group(1), i))

    for idx, (name, start) in enumerate(begins):
        end = begins[idx + 1][1] if idx + 1 < len(begins) else len(lines)
        case_ranges[name] = (start, end)

    for case in document.get("cases", []):
        case_id = case["id"]
        rng = case_ranges.get(case_id)
        if rng is None:
            raise SpecError(
                f"no generated block for case: {case_id}",
                details={"case_id": case_id},
            )
        section = "\n".join(lines[rng[0] : rng[1]])
        for eid in case.get("critical_expectation_ids", []):
            anchor = f'<a id="{eid}"></a>'
            count = section.count(anchor)
            if count == 0:
                raise SpecError(
                    f"missing anchor for expectation: {eid} in case {case_id}",
                    details={"expectation_id": eid, "case_id": case_id},
                )
            if count > 1:
                raise SpecError(
                    f"duplicate anchor for expectation: {eid} in case {case_id} (found {count})",
                    details={"expectation_id": eid, "case_id": case_id, "count": count},
                )


def render_case_pack(
    document: dict[str, object],
    case_pack: Path,
    *,
    check: bool,
) -> bool:
    """Render generated blocks into the case pack markdown.

    Returns True if the file was (or would be) changed.
    Raises on missing/duplicate/crossed markers.
    """
    text = case_pack.read_text(encoding="utf-8") if case_pack.is_file() else ""

    # Parse existing markers
    blocks: dict[str, tuple[int, int, int, int]] = {}
    stack: list[tuple[str, int]] = []
    lines = text.split("\n")
    for i, line in enumerate(lines):
        m = _BEGIN_RE.match(line)
        if m:
            name = m.group(1)
            if any(s[0] == name for s in stack):
                raise SpecError(
                    f"nested BEGIN marker: {name}",
                    details={"marker": name, "line": i + 1},
                )
            stack.append((name, i))
            continue
        m = _END_RE.match(line)
        if m:
            name = m.group(1)
            if not stack or stack[-1][0] != name:
                raise SpecError(
                    f"crossed or unmatched END marker: {name}",
                    details={"marker": name, "line": i + 1},
                )
            begin_name, begin_line = stack.pop()
            blocks[begin_name] = (begin_line, i, begin_line, i)
            continue

    if stack:
        raise SpecError(
            f"unclosed BEGIN marker: {stack[-1][0]}",
            details={"marker": stack[-1][0], "line": stack[-1][1] + 1},
        )

    # Build replacement map: case_id -> new content
    cases_by_id: dict[str, dict[str, object]] = {}
    for case in document.get("cases", []):
        cases_by_id[case["id"]] = case

    changed = False
    new_lines = list(lines)

    # Process in reverse order to preserve line offsets
    sorted_blocks = sorted(blocks.items(), key=lambda x: x[1][0], reverse=True)
    for name, (begin_line, end_line, _, _) in sorted_blocks:
        case = cases_by_id.get(name)
        if case is None:
            raise SpecError(
                f"generated block has no matching case: {name}",
                details={"marker": name},
            )
        generated = render_generated_block(case)
        old_block = "\n".join(new_lines[begin_line : end_line + 1])
        new_block = f"{new_lines[begin_line]}\n{generated}\n{new_lines[end_line]}"
        if old_block != new_block:
            changed = True
            if not check:
                new_lines[begin_line : end_line + 1] = [new_block]

    # If file doesn't exist or has no markers, we can't render
    if not blocks and not text:
        raise SpecError(
            "case pack file is empty or has no generated block markers",
            details={"path": str(case_pack)},
        )

    if changed and not check:
        from harness.io import atomic_write_text
        atomic_write_text(case_pack, "\n".join(new_lines))

    if check:
        validate_expectation_anchors(document, "\n".join(new_lines))
    elif changed:
        validate_expectation_anchors(
            document, case_pack.read_text(encoding="utf-8")
        )

    return changed
