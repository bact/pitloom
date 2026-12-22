# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for metadata_from_hatchling()'s field-mapping and edge-case
behaviour.

See also: test_hatch_hook_metadata_parity.py for the CLI-vs-hook
metadata-parity tests, split out to keep this file under this repo's
file-size soft limit.
"""

from __future__ import annotations

import logging
import tempfile
import types
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as dist_version
from pathlib import Path
from unittest.mock import patch

import hatchling.metadata.core as hatchling_metadata_core
import pytest
from hatchling.plugin.manager import PluginManager

from pitloom.extract.project.hatchling import (
    _hatchling_field_declared,
    _license_field,
    metadata_from_hatchling,
)
from pitloom.extract.project.pyproject import read_pyproject
from pitloom.plugins._hatch_document import default_hook_sbom_basename
from pitloom.plugins.hatch import _check_hatchling_sbom_support

from ..conftest import (
    MISSING_LICENSE_FILE_PYPROJECT,
    MISSING_README_PYPROJECT,
    POETRY_GAP_FILL_PYPROJECT,
    _fake_hatch_metadata,
    assert_declared_empty_authors_no_copyright_text,
    write_pyproject,
)


def _hatch_entry(location: str) -> str:
    """The claim string of a project field the Hatchling hook read."""
    return (
        "Source: Hatchling build backend | Kind: build-backend | "
        f"Location: {location} | Asserter: originator | "
        f"Tool: hatchling {dist_version('hatchling')} | Basis: declared"
    )


def test_metadata_from_hatchling_maps_resolved_version() -> None:
    """The resolved (possibly dynamic) version must be used as-is."""
    hatch_meta = _fake_hatch_metadata(version="9.9.9")
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.version == "9.9.9"
    assert metadata.provenance["version"] == _hatch_entry("project.version")


def test_metadata_from_hatchling_maps_dependencies() -> None:
    """Resolved dependencies (including dynamic ones) must be carried over."""
    hatch_meta = _fake_hatch_metadata(core={"dependencies": ["requests>=2.0", "click"]})
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.dependencies == ["requests>=2.0", "click"]
    assert metadata.provenance["dependencies"] == _hatch_entry("project.dependencies")


def test_metadata_from_hatchling_declared_empty_authors_no_copyright_text() -> None:
    """An explicitly declared but empty ``authors`` (an empty
    ``authors`` list) must still record provenance for ``authors``, but
    with no authors to derive a name from, no ``copyright_text`` is
    inferred."""
    hatch_meta = _fake_hatch_metadata(core={"authors": []})
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert_declared_empty_authors_no_copyright_text(metadata)


def test_metadata_from_hatchling_empty_declared_dependencies_gets_provenance() -> None:
    """An explicitly declared but empty ``[project.dependencies]`` must
    still record provenance -- merge_project_metadata() relies on that
    presence to treat the empty list as authoritative, not absent. Rules out
    a truthiness check in _hatchling_field_declared()
    (``if dependencies:``) on the resolved list."""
    hatch_meta = _fake_hatch_metadata(core={"dependencies": []})
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.dependencies == []
    assert "dependencies" in metadata.provenance


def test_metadata_from_hatchling_explicit_empty_requires_python_gets_provenance() -> (
    None
):
    """An explicit `requires-python = ""` (PEP 621's equivalent of Poetry's
    `python = "*"`) resolves to None but must still record provenance --
    merge_project_metadata() relies on that presence to treat the None as
    an authoritative "no constraint", not absent."""
    hatch_meta = _fake_hatch_metadata(core={"requires_python": ""})
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.requires_python is None
    assert metadata.provenance["requires_python"] == _hatch_entry(
        "project.requires-python"
    )


def test_metadata_from_hatchling_no_requires_python_declared() -> None:
    """No ``[project.requires-python]`` key: resolves to None, and no
    provenance is recorded -- distinct from an explicit empty string."""
    hatch_meta = _fake_hatch_metadata()
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.requires_python is None
    assert "requires_python" not in metadata.provenance


def test_hatchling_field_declared_tolerates_oserror_on_config_access() -> None:
    """A ``core.config`` property access that raises ``OSError`` must
    resolve to "not declared" (``False``), not propagate -- mirroring the
    same class of lazily-evaluated Hatchling property failure every other
    ``core.X`` read in this module tolerates."""

    # pylint: disable-next=too-few-public-methods
    class _RaisingCore:
        @property
        def config(self) -> dict[str, object]:
            raise OSError("simulated filesystem error")

    assert _hatchling_field_declared(_RaisingCore(), "dependencies") is False
    # the licence's field: the plain one, as the CLI names an unread table
    assert _license_field(_RaisingCore(), None) == "license"


@pytest.mark.parametrize(
    ("config", "expression", "field"),
    [
        ({"license": {"text": "Some terms"}}, None, "license.text"),
        ({"license": {"file": "LICENSE"}}, None, "license"),
        ({"license": {"text": ""}}, None, "license"),
        ({"license": "MIT"}, "MIT", "license"),
        ({}, None, "license"),
        (None, None, "license"),  # no config
    ],
    ids=["text", "file", "empty-text", "expression", "absent", "no-config"],
)
def test_the_licence_field_is_named_as_on_the_cli(
    config: object, expression: str | None, field: str
) -> None:
    assert _license_field(types.SimpleNamespace(config=config), expression) == field


def test_metadata_from_hatchling_canonicalises_dependency_markers() -> None:
    """Dependency specifiers are normalised to ``packaging`` canonical form.

    Hatchling exposes markers with source quoting (single quotes); the CLI
    path (``read_pyproject`` via ``pyproject-metadata``) stringifies through
    ``packaging.Requirement`` (double quotes).  Canonicalising here keeps the
    hook and CLI dependency lists -- and thus the deterministic document
    UUID -- identical for the same source tree.
    """
    hatch_meta = _fake_hatch_metadata(
        core={"dependencies": ["tomli>=2.0.0; python_version<'3.11'"]}
    )
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.dependencies == ['tomli>=2.0.0; python_version < "3.11"']


def test_metadata_from_hatchling_maps_urls() -> None:
    """Resolved project URLs must be carried over verbatim."""
    hatch_meta = _fake_hatch_metadata(
        core={"urls": {"Homepage": "https://example.com"}}
    )
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.urls == {"Homepage": "https://example.com"}


def test_metadata_from_hatchling_maps_authors() -> None:
    """``authors`` keep their declared order and their ``name``/``email``;
    empty values are dropped, and an entry left with neither is skipped."""
    hatch_meta = _fake_hatch_metadata(
        core={
            "authors": [
                {"name": "Bob"},
                {"name": "Alice Smith", "email": "alice@example.com"},
                {"name": "", "email": "carol@example.com"},
                {"name": "", "email": ""},
                {"name": "Dan", "email": ""},
            ]
        }
    )
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.authors == [
        {"name": "Bob"},
        {"name": "Alice Smith", "email": "alice@example.com"},
        {"email": "carol@example.com"},
        {"name": "Dan"},
    ]
    assert metadata.provenance["authors"] == _hatch_entry("project.authors")


def test_metadata_from_hatchling_no_version_skips_provenance() -> None:
    """A falsy resolved version leaves ``provenance["version"]`` unset."""
    hatch_meta = _fake_hatch_metadata(version="")
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.version is None
    assert "version" not in metadata.provenance


def test_metadata_from_hatchling_tolerates_none_authors() -> None:
    """``authors=None`` must not crash ``metadata_from_hatchling``.

    Every sibling field is defended with ``or []``/``or {}``; a duck-typed
    stand-in (or a future Hatchling release) returning ``None`` for
    ``authors`` must degrade to "no authors" rather than raising
    ``AttributeError`` from ``None.get(...)``.
    """
    hatch_meta = _fake_hatch_metadata(core={"authors": None})
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert not metadata.authors
    assert "authors" not in metadata.provenance


def test_metadata_from_hatchling_license_expression_used_directly() -> None:
    """A resolved SPDX license expression needs no fallback detection."""
    hatch_meta = _fake_hatch_metadata(core={"license_expression": "Apache-2.0"})
    metadata = metadata_from_hatchling(hatch_meta, Path("."))
    assert metadata.license_name == "Apache-2.0"
    assert metadata.provenance["license"] == (
        "Source: Hatchling build backend | Field: project.license"
    )


def test_metadata_from_hatchling_identified_license_text_names_the_method() -> None:
    """A ``license`` text LicenseID identifies: the id, its provenance
    naming the method (not the plain field)."""
    detected = ("MIT", "Source: x | Method: licenseid_detection")
    hatch_meta = _fake_hatch_metadata(core={"license": "MIT License text"})
    with patch(
        "pitloom.extract.project.hatchling.stated_license_entry",
        autospec=True,
        return_value=detected,
    ):
        metadata = metadata_from_hatchling(hatch_meta, Path("does-not-exist"))
    assert (metadata.license_name, metadata.provenance["license"]) == detected


def test_metadata_from_hatchling_license_fallback_to_project_dir() -> None:
    """When neither ``license`` nor ``license_expression`` is set, the
    project's licence files are the declared licence
    (:func:`~pitloom.extract._license.apply_in_package_license`)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "LICENSE").write_text("MIT", encoding="utf-8")
        hatch_meta = _fake_hatch_metadata()
        metadata = metadata_from_hatchling(hatch_meta, tmp_path)
        assert metadata.license_name == "MIT"
        assert "LICENSE" in (metadata.provenance.get("license") or "")


def test_metadata_from_hatchling_tolerates_missing_readme_file() -> None:
    """A declared readme file that does not exist must not crash the hook.

    Hatchling's ``core.readme`` / ``core.readme_path`` are lazily evaluated
    and raise a bare ``OSError`` (not ``FileNotFoundError``) when the file is
    missing; ``metadata_from_hatchling`` must catch it and degrade to
    ``readme=None`` rather than propagate it, mirroring
    ``read_pyproject()``'s existing tolerance for the same situation.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path, MISSING_README_PYPROJECT)

        hatch_pm = hatchling_metadata_core.ProjectMetadata(
            str(tmp_path), PluginManager()
        )
        metadata = metadata_from_hatchling(hatch_pm, tmp_path)

        assert metadata.readme is None


def test_metadata_from_hatchling_tolerates_missing_license_file() -> None:
    """A declared licence *file* that does not exist must not crash the hook.

    Mirrors :func:`test_metadata_from_hatchling_tolerates_missing_readme_file`
    for ``core.license`` / ``core.license_expression``, which raise the same
    bare ``OSError`` for a missing ``project.license.file``.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path, MISSING_LICENSE_FILE_PYPROJECT)

        hatch_pm = hatchling_metadata_core.ProjectMetadata(
            str(tmp_path), PluginManager()
        )
        # Should not raise; falls through to licence detection (finds nothing).
        metadata = metadata_from_hatchling(hatch_pm, tmp_path)

        assert metadata.license_name is None


def test_metadata_from_hatchling_does_not_fill_gaps_from_poetry(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Hatchling does not read ``[tool.poetry]``: its ``authors`` and
    ``keywords`` fill no gap in ``[project]``, with one ``WARNING:`` naming
    them, on the hook and the CLI alike."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path, POETRY_GAP_FILL_PYPROJECT)

        hatch_pm = hatchling_metadata_core.ProjectMetadata(
            str(tmp_path), PluginManager()
        )
        with caplog.at_level(logging.WARNING):
            hook = metadata_from_hatchling(hatch_pm, tmp_path)
            cli, _ = read_pyproject(tmp_path / "pyproject.toml")

    for metadata in (hook, cli):
        assert metadata.description == "Test package."
        assert not metadata.authors
        assert not metadata.keywords
    assert (
        caplog.messages
        == [
            f"FILE={tmp_path / 'pyproject.toml'}: [tool.poetry] authors, "
            "keywords not read: build-backend hatchling.build does not read "
            "them; ignored"
        ]
        * 2
    )


def test_check_hatchling_sbom_support_raises_when_metadata_missing() -> None:
    """If Hatchling's version can't be determined, raise a clear coded error
    (a ``ValueError``) rather than letting a raw ``PackageNotFoundError``
    escape (e.g. a vendored copy or zipapp bundle without dist-info)."""
    with patch(
        "pitloom.plugins.hatch._pkg_version",
        side_effect=PackageNotFoundError("hatchling"),
    ):
        with pytest.raises(ValueError, match="version unknown"):
            _check_hatchling_sbom_support()


@pytest.mark.parametrize(
    ("raw_name", "version", "expected"),
    [
        pytest.param("My_Pkg.Name", "1.0", "My_Pkg.Name-1.0", id="raw-name-kept"),
        pytest.param("My_Pkg.Name", None, "My_Pkg.Name", id="no-version"),
        # The placeholder is named as the document names it.
        pytest.param("UNKNOWN", "1.0", "unknown-1.0", id="placeholder"),
    ],
)
def test_default_hook_basename_uses_the_raw_name(
    raw_name: str, version: str | None, expected: str
) -> None:
    metadata = types.SimpleNamespace(
        core=types.SimpleNamespace(raw_name=raw_name, name=raw_name.lower()),
        version=version,
    )
    assert default_hook_sbom_basename(metadata) == expected
