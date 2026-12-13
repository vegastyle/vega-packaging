"""Reproduce the shared workflow's shell-transport bug without running CI.

The unsafe command models expression substitution BEFORE Bash parses a run
step. The safe command models step-level env values expanded inside quotes.
All shell probes are controlled literals and run only in pytest temp folders.
These are diagnostic/contract tests, not a patch to the external workflow.
"""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest
import toml


# Original body of vootstrap commit 605bcce6bf61cc47d39b0421cf798d8a67ca0810.
REPORTED_BODY = """#added sync logs how long each stage of a target took: the APM preflight, apply, staging, each converter and publishing a staged run
#added a native tool vootstrap waits on logs "still running after H:MM:SS" every 30 seconds, naming its redacted label, so a long clone or APM's per-user lock wait no longer looks like a hang
#patch

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
"""
SUBJECT = "Log how long each sync stage takes and when a native tool runs long"
ENV_FILENAME = "set_env_86bd2d54-09b3-476f-8235-5936444c37fa"
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="Bash is needed to model GitHub's runner shell")


def _run_cli(folder, subject, description, *, transport, parse_only=False):
    env = os.environ.copy()
    env.update({
        "CI_TEST_PYTHON": sys.executable,
        "COMMIT_SUBJECT": subject,
        "COMMIT_DESCRIPTION": description,
        "FAKE_APM_REMOTES": "EXPANDED_BY_SHELL",
        "GITHUB_ENV": str(folder / ENV_FILENAME),
        "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
    })
    command = '"$CI_TEST_PYTHON"'
    if parse_only:
        code = (
            "import json; "
            "from vega.packaging.bootstrappers.update_semantic_version import parse_args; "
            "args = parse_args(); "
            "print(json.dumps([args.subject, args.description]))"
        )
        command += " -c " + shlex.quote(code)
    else:
        command += " -m vega.packaging.bootstrappers.update_semantic_version"

    if transport == "unsafe":
        # Intentional reproduction, using ONLY controlled test literals.
        command += f' --subject "{subject}" --description "{description}"'
    else:
        assert transport == "env"
        command += ' --subject="$COMMIT_SUBJECT" --description="$COMMIT_DESCRIPTION"'
    if not parse_only:
        command += " --changelog_path CHANGELOG.md --pyproject_path pyproject.toml --github_env"
    # Like Actions, write a run-step script rather than putting a potentially
    # multi-kilobyte push aggregate on the process command line.
    script = folder / "ci_commit_transport.sh"
    script.write_text(command + "\n", encoding="utf-8", newline="\n")
    return subprocess.run(
        [BASH, "--noprofile", "--norc", "-e", "-o", "pipefail", script.as_posix()],
        cwd=folder, env=env, capture_output=True, text=True, timeout=20,
    )


@pytest.fixture
def project(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "transport-repro"\nversion = "1.2.3"\n', encoding="utf-8"
    )
    # GitHub's runner creates the environment file before starting the step.
    (tmp_path / ENV_FILENAME).touch()
    return tmp_path


def test_inline_expression_reproduces_reported_argparse_failure(project):
    result = _run_cli(project, SUBJECT, REPORTED_BODY, transport="unsafe")
    assert result.returncode == 2, result.stderr
    assert "unrecognized arguments: running after H:MM:SS every 30 seconds" in result.stderr
    assert toml.load(project / "pyproject.toml")["project"]["version"] == "1.2.3"
    assert not (project / "CHANGELOG.md").exists()
    assert (project / ENV_FILENAME).read_text() == ""


def test_env_transport_updates_version_with_original_message(project):
    result = _run_cli(project, SUBJECT, REPORTED_BODY, transport="env")
    assert result.returncode == 0, result.stderr
    assert toml.load(project / "pyproject.toml")["project"]["version"] == "1.2.4"
    assert '"still running after H:MM:SS"' in (project / "CHANGELOG.md").read_text()
    assert "SEMANTIC_VERSION=1.2.4" in (project / ENV_FILENAME).read_text()


@pytest.mark.parametrize("text", [
    REPORTED_BODY,
    "sync's APM preflight and the user's apm.yml",
    "remote dependencies from $FAKE_APM_REMOTES",
    "a literal $(printf substituted) expression",
    "a literal `printf substituted` expression",
    'balanced "double quotes" and an unmatched " quote',
    "line one\n\nline two\nCo-Authored-By: Example <noreply@example.com>\n",
    '"; printf injected > ci_transport_probe; #',
    "--an-option-looking-message",
])
def test_env_transport_preserves_subject_and_body_verbatim(tmp_path, text):
    result = _run_cli(tmp_path, text, text, transport="env", parse_only=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [text, text]
    assert not (tmp_path / "ci_transport_probe").exists()


def test_inline_expression_silently_expands_dollar_variable(tmp_path):
    body = "#added remote dependencies from $FAKE_APM_REMOTES\n#minor"
    result = _run_cli(tmp_path, SUBJECT, body, transport="unsafe", parse_only=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)[1] == body.replace("$FAKE_APM_REMOTES", "EXPANDED_BY_SHELL")


@pytest.mark.parametrize("transport,executed", [("unsafe", True), ("env", False)])
def test_command_substitution_is_code_only_with_inline_expression(tmp_path, transport, executed):
    # Harmless marker file, scoped to this test's temporary directory.
    body = "#added literal $(printf injected > ci_transport_probe)\n#patch"
    result = _run_cli(tmp_path, SUBJECT, body, transport=transport, parse_only=True)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "ci_transport_probe").exists() is executed
    if not executed:
        assert json.loads(result.stdout)[1] == body
