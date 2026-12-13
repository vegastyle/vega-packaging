"""Check whether a pyproject declares package metadata without changing the file."""

import pytest
import toml

from vega.packaging.parsers import pyproject


def test_tool_only_pyproject_is_not_applicable(tool_only_pyproject):
    """Tool settings alone do not define a package to version or build."""
    parser = pyproject.PyProject(str(tool_only_pyproject))
    assert not parser.is_applicable


def test_package_pyproject_is_applicable(tmp_path):
    """Keep discovering ordinary Python packages."""
    path = tmp_path / "pyproject.toml"
    path.write_text('[project]\nname = "demo"\nversion = "1.2.3"\n', encoding="utf-8")
    assert pyproject.PyProject(str(path)).is_applicable


def test_missing_pyproject_remains_applicable_for_explicit_creation(tmp_path):
    """Do not remove the parser's existing create workflow."""
    assert pyproject.PyProject(str(tmp_path / "pyproject.toml")).is_applicable


def test_malformed_pyproject_still_raises(tmp_path):
    """A parse error must not be mistaken for an inapplicable tool config."""
    path = tmp_path / "pyproject.toml"
    path.write_text("[broken\n", encoding="utf-8")
    with pytest.raises(toml.TomlDecodeError):
        _ = pyproject.PyProject(str(path)).is_applicable
