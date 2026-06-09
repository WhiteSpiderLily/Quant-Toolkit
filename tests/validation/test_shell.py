from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from harness.prepare import launch_run_shell, write_run_shell
from harness.run import create_run_context


def _context(tmp_path: Path):
    return create_run_context(
        case_id="case-02",
        model="glm5.1",
        python_path=Path("/opt/python"),
        results_root=tmp_path / "results",
        temp_root=tmp_path / "temp",
    )


def test_run_shell_bakes_absolute_console_path(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    (context.run_root / "env.sh").write_text("export TEST_RUN=1\n")
    (context.run_root / "launch-instructions.md").write_text("launch\n")

    path = write_run_shell(
        context,
        console_script=Path("/venv/bin/aiqt-pol"),
    )
    content = path.read_text()

    assert 'command "/venv/bin/aiqt-pol" "$@"' in content
    assert 'if [ "$_pol_status" -eq 99 ]; then' in content
    assert "exit 0" in content


def test_launch_uses_execve_with_zdotdir_and_no_global_rcs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = _context(tmp_path)
    (context.run_root / "shell").mkdir()
    captured: dict[str, object] = {}

    monkeypatch.setattr(
        "harness.prepare.shutil.which",
        lambda command: "/bin/zsh" if command == "zsh" else "/venv/bin/aiqt-pol",
    )
    monkeypatch.setattr(
        "harness.prepare.os.chdir",
        lambda path: captured.update(cwd=path),
    )
    monkeypatch.setattr(
        "harness.prepare.os.execve",
        lambda path, argv, env: captured.update(
            path=path, argv=argv, env=env
        ),
    )

    launch_run_shell(context)

    assert captured["cwd"] == context.workspace
    assert captured["path"] == "/bin/zsh"
    assert captured["argv"] == ["/bin/zsh", "-d", "-i"]
    assert captured["env"]["ZDOTDIR"] == str(context.run_root / "shell")


def test_generated_zshrc_loads_without_user_zshrc(
    tmp_path: Path,
) -> None:
    context = _context(tmp_path)
    (context.run_root / "env.sh").write_text("export TEST_RUN=loaded\n")
    (context.run_root / "launch-instructions.md").write_text("launch\n")
    write_run_shell(context, console_script=Path("/usr/bin/true"))

    result = subprocess.run(
        [
            "/bin/zsh",
            "-d",
            "-c",
            f"export ZDOTDIR='{context.run_root / 'shell'}'; "
            f"source '{context.run_root / 'shell/.zshrc'}'; "
            "print -r -- $TEST_RUN",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "loaded" in result.stdout


def test_submit_help_does_not_exit_wrapper_shell(tmp_path: Path) -> None:
    fake = tmp_path / "aiqt-pol"
    fake.write_text(
        "#!/bin/sh\n"
        "if [ \"$1\" = submit ] && [ \"$2\" = --help ]; then exit 0; fi\n"
        "exit 1\n"
    )
    fake.chmod(0o755)
    wrapper = tmp_path / "wrapper.zsh"
    wrapper.write_text(
        "aiqt-pol() {\n"
        f"  command \"{fake}\" \"$@\"\n"
        "  _pol_status=$?\n"
        "  if [ \"$_pol_status\" -eq 99 ]; then exit 0; fi\n"
        "  return \"$_pol_status\"\n"
        "}\n"
        "aiqt-pol submit --help\n"
        "print -r -- STILL_RUNNING\n"
    )

    result = subprocess.run(
        ["/bin/zsh", "-d", str(wrapper)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "STILL_RUNNING" in result.stdout


def test_submit_99_exits_wrapper_before_next_command(tmp_path: Path) -> None:
    fake = tmp_path / "aiqt-pol"
    fake.write_text("#!/bin/sh\nexit 99\n")
    fake.chmod(0o755)
    wrapper = tmp_path / "wrapper.zsh"
    wrapper.write_text(
        "aiqt-pol() {\n"
        f"  command \"{fake}\" \"$@\"\n"
        "  _pol_status=$?\n"
        "  if [ \"$_pol_status\" -eq 99 ]; then exit 0; fi\n"
        "  return \"$_pol_status\"\n"
        "}\n"
        "aiqt-pol submit\n"
        "print -r -- SHOULD_NOT_PRINT\n"
    )

    result = subprocess.run(
        ["/bin/zsh", "-d", str(wrapper)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "SHOULD_NOT_PRINT" not in result.stdout


def test_wrapper_uses_baked_path_when_path_contains_shadow(
    tmp_path: Path,
) -> None:
    real = tmp_path / "real-aiqt-pol"
    real.write_text("#!/bin/sh\nprintf REAL\n")
    real.chmod(0o755)
    shadow_dir = tmp_path / "shadow"
    shadow_dir.mkdir()
    shadow = shadow_dir / "aiqt-pol"
    shadow.write_text("#!/bin/sh\nprintf SHADOW\n")
    shadow.chmod(0o755)

    script = tmp_path / "wrapper.zsh"
    script.write_text(
        f"export PATH='{shadow_dir}:$PATH'\n"
        "aiqt-pol() {\n"
        f"  command \"{real}\" \"$@\"\n"
        "}\n"
        "aiqt-pol evaluate\n"
    )
    result = subprocess.run(
        ["/bin/zsh", "-d", str(script)],
        capture_output=True,
        text=True,
    )
    assert result.stdout == "REAL"
