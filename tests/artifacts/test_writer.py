from __future__ import annotations

from ai_quant_toolkit.artifacts.writer import write_text_artifact


def test_write_text_artifact(tmp_path) -> None:
    ref = write_text_artifact(tmp_path, "report.md", "# Report\n")
    assert ref["path"].endswith("report.md")
    assert (tmp_path / "report.md").read_text(encoding="utf-8") == "# Report\n"
