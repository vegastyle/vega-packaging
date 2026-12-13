"""Pytest configuration for test startup."""

from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.fixture
def docker_home(tmp_path, monkeypatch):
    """Keep Docker config discovery independent of the developer's home."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    return home


def _parse_env_line(line: str) -> tuple[str, str] | None:
    """Parse a single KEY=VALUE line from a .env file."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    if stripped.startswith("export "):
        stripped = stripped[len("export "):].strip()
    if "=" not in stripped:
        return None

    key, value = stripped.split("=", 1)
    key = key.strip()
    value = value.strip()

    if value and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]

    return key, value


def _load_repo_env() -> None:
    """Load the repository .env into the current process for subprocess-based tests."""
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.is_file():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        parsed = _parse_env_line(line)
        if parsed is None:
            continue
        key, value = parsed
        os.environ.setdefault(key, value)

    # Keep compatibility with the existing .env spelling.
    if "TWINE_USERNAME" not in os.environ and "TWINE_USENAME" in os.environ:
        os.environ["TWINE_USERNAME"] = os.environ["TWINE_USENAME"]


@pytest.fixture
def tool_only_pyproject(tmp_path):
    """Create a tool-only config whose comments and CRLF bytes must survive versioning."""
    path = tmp_path / "pyproject.toml"
    path.write_bytes(
        b'# Tool configuration, not a Python distribution.\r\n'
        b'[tool.pytest.ini_options]\r\n'
        b'testpaths = ["tests"]\r\n'
        b'\r\n[tool.ruff]\r\n'
        b'line-length = 100\r\n'
    )
    return path


def pytest_configure() -> None:
    """Load environment variables before tests are collected or executed."""
    _load_repo_env()
