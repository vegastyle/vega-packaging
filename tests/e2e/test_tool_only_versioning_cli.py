"""Exercise the real versioning CLI without publishing to any registry."""

import os
import pathlib
import subprocess
import sys


def test_cli_versions_tool_only_repository_without_python_build(tool_only_pyproject):
    """Match the workflow invocation and preserve the non-package pyproject."""
    original = tool_only_pyproject.read_bytes()
    output = tool_only_pyproject.parent / "set_env_tool-only-regression"
    output.touch()
    source = pathlib.Path(__file__).resolve().parents[2] / "src"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "vega.packaging.bootstrappers.update_semantic_version",
            "--subject=Fix tool-only repositories",
            "--description=#patch #fixed tool-only repositories",
            "--changelog_path=CHANGELOG.md",
            "--pyproject_path=pyproject.toml",
            "--github_env",
        ],
        cwd=tool_only_pyproject.parent,
        env=dict(os.environ, GITHUB_ENV=str(output), PYTHONPATH=str(source)),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr or result.stdout
    assert tool_only_pyproject.read_bytes() == original
    changelog = tool_only_pyproject.parent / "CHANGELOG.md"
    assert "0.0.1" in changelog.read_text(encoding="utf-8")
    values = dict(
        line.split("=", 1) for line in output.read_text().splitlines() if line
    )
    assert values["SEMANTIC_VERSION"] == "0.0.1"
    assert values["BUILD"] == ""
