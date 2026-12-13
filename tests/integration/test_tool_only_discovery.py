"""Compose parser discovery with changelog versioning for non-package repositories."""

from vega.packaging import factory
from vega.packaging.bootstrappers import update_semantic_version


def test_factory_ignores_tool_only_pyproject(tool_only_pyproject):
    """Both versioning and build callers must exclude tool-only configs."""
    assert factory.get_parser_from_path(str(tool_only_pyproject)) is None


def test_tool_only_pyproject_does_not_reset_changelog_or_advertise_builds(
    tool_only_pyproject,
):
    """Use the changelog's version and leave tool configuration byte-for-byte intact."""
    original = tool_only_pyproject.read_bytes()
    changelog = tool_only_pyproject.parent / "CHANGELOG.md"
    changelog.write_text(
        "# Changelog\n\n## [1.2.3]\n\n- Previous change\n", encoding="utf-8"
    )
    parsers = update_semantic_version.get_parsers_dict(
        [str(tool_only_pyproject), str(changelog)]
    )
    assert [parser.filename for parser in parsers["ordered"]] == ["CHANGELOG.md"]
    assert parsers["builds"] == {}
    assert update_semantic_version.update_semantic_version(
        "#patch #fixed tool-only repositories", parsers=parsers
    )
    assert "1.2.4" in changelog.read_text(encoding="utf-8")
    assert tool_only_pyproject.read_bytes() == original
