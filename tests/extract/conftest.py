# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared helpers for the extract tests, including a Hatchling build hook
factory (pitloom.plugins.hatch)."""

# pylint: disable=protected-access

from __future__ import annotations

import types
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

import hatchling.metadata.core as hatchling_metadata_core
import pytest
from hatchling.plugin.manager import PluginManager

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.legacy_licence_entry import LicenceForm, legacy_licence_entry
from pitloom.core.project import ProjectMetadata
from pitloom.extract import _license_entries as entries_mod
from pitloom.plugins.hatch import (
    PitloomBuildHook,
)

#: Each claim and form a licence writer handed to the printer, in order.
Printed = list[tuple[cm.Claim, LicenceForm]]


@pytest.fixture(name="printed")
def _printed() -> Iterator[Printed]:
    """Each claim and form a licence writer hands to the printer."""
    seen: Printed = []

    def spy(claim: cm.Claim, form: LicenceForm) -> str:
        seen.append((claim, form))
        return legacy_licence_entry(claim, form)

    with mock.patch.object(
        entries_mod, "legacy_licence_entry", autospec=True, side_effect=spy
    ):
        yield seen


def assert_declared_empty_authors_no_copyright_text(metadata: ProjectMetadata) -> None:
    """Assert the shared contract every ``ProjectMetadata`` producer applies
    to an explicitly declared but empty ``authors`` field: provenance is
    still recorded (presence, not truthiness, gates it -- see AGENTS.md's
    "tri-state signal" bullet). The authors never make a copyright text:
    with no licence file, there is none, nor its provenance.
    """
    assert metadata.authors == []
    assert "authors" in metadata.provenance
    assert metadata.copyright_text is None
    assert "copyright_text" not in metadata.provenance


MINIMAL_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "testpkg"
version = "0.1.0"
description = "Test package."
requires-python = ">=3.10"
"""


def make_hook(
    root: str,
    config: dict[str, Any],
    target_name: str = "wheel",
) -> PitloomBuildHook:
    """Construct a ``PitloomBuildHook`` without invoking
    ``BuildHookInterface.__init__``.

    ``BuildHookInterface`` stores ``root``, ``config``, ``build_config``,
    ``project_metadata``, and ``target_name`` under mangled names and exposes them as
    read-only properties, so we set the mangled attributes directly via
    ``object.__setattr__``.  A bare ``SimpleNamespace`` satisfies
    ``build_config``: ``initialize()`` reads only its ``sbom_files`` (the project's
    own SBOM files, none here), and file discovery uses ``WheelBuilder``
    directly.

    ``project_metadata`` is a real ``hatchling.metadata.core.ProjectMetadata`` bound
    to *root*, matching what Hatchling itself passes to a build hook; its
    properties are evaluated lazily, so constructing it does not require
    ``root`` to contain a valid ``pyproject.toml`` yet.
    """
    hook: PitloomBuildHook = object.__new__(PitloomBuildHook)
    object.__setattr__(hook, "_BuildHookInterface__root", root)
    object.__setattr__(hook, "_BuildHookInterface__config", config)
    object.__setattr__(
        hook,
        "_BuildHookInterface__build_config",
        types.SimpleNamespace(sbom_files=[]),
    )
    object.__setattr__(
        hook,
        "_BuildHookInterface__metadata",
        hatchling_metadata_core.ProjectMetadata(root, PluginManager()),
    )
    object.__setattr__(hook, "_BuildHookInterface__target_name", target_name)
    hook._staging_dir = None
    hook._remove_staging = None
    return hook


def staged_sbom(build_data: dict[str, Any]) -> Path | None:
    """The SBOM file the hook registered with Hatchling in *build_data*
    (``build_data["sbom_files"]``), or ``None`` when it registered none."""
    files = build_data.get("sbom_files") or []
    return Path(files[-1]) if files else None


def write_pyproject(directory: Path, content: str = MINIMAL_PYPROJECT) -> None:
    """Write ``content`` as ``pyproject.toml`` in ``directory``."""
    (directory / "pyproject.toml").write_text(content, encoding="utf-8")


def write_pyproject_with_pitloom_config(directory: Path, extra_toml: str) -> None:
    """Write ``MINIMAL_PYPROJECT`` plus *extra_toml* (e.g. a ``[tool.pitloom]``
    or ``[tool.pitloom.creation]`` block) as ``pyproject.toml``."""
    write_pyproject(directory, MINIMAL_PYPROJECT + "\n" + extra_toml)


_FAKE_CORE_DEFAULTS: dict[str, Any] = {
    "description": "",
    "readme_path": "",
    "readme": "",
    "requires_python": "",
    "license": "",
    "license_expression": "",
    "classifiers": [],
    "keywords": [],
    "authors": [],
    "urls": {},
    "dependencies": [],
    "optional_dependencies": {},
}


def _fake_hatch_metadata(
    *,
    name: str = "fakepkg",
    version: str = "1.0.0",
    core: dict[str, Any] | None = None,
) -> SimpleNamespace:
    """Build a lightweight duck-typed stand-in for Hatchling's
    ``hatchling.metadata.core.ProjectMetadata`` (``.core`` + ``.version``).

    *core* overrides individual ``_FAKE_CORE_DEFAULTS`` fields (including
    ``raw_name``, which defaults to *name*), e.g.
    ``_fake_hatch_metadata(core={"license_expression": "MIT"})``.

    The fake ``core.config`` (the raw, unprocessed ``[project]`` table --
    see :func:`pitloom.extract.project.hatchling._hatchling_field_declared`) gets
    the corresponding ``[project]`` key exactly for whichever fields
    *core* explicitly overrides, mirroring how a real declared field
    would show up in both places at once -- every field
    ``metadata_from_hatchling()`` gates provenance on presence for
    (``authors``/``urls``/``dependencies``/``keywords``/
    ``requires-python``), not just one of them.
    """
    merged_core = {"raw_name": name, **_FAKE_CORE_DEFAULTS, **(core or {})}
    core_attr_to_config_key = {
        "authors": "authors",
        "urls": "urls",
        "dependencies": "dependencies",
        "optional_dependencies": "optional-dependencies",
        "keywords": "keywords",
        "requires_python": "requires-python",
    }
    config: dict[str, Any] = {
        core_attr_to_config_key[attr]: merged_core[attr]
        for attr in (core or {})
        if attr in core_attr_to_config_key and merged_core[attr] is not None
    }
    return SimpleNamespace(
        name=name,
        version=version,
        core=SimpleNamespace(config=config, **merged_core),
    )


SYNTHETIC_NONCANONICAL_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "My_Package.Extra"
version = "1.0.0"
dependencies = ["typing_extensions>=4.0", "zope.interface>=5.0"]
"""

CONFLICT_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "testpkg"
version = "1.0.0"
license = "MIT"
"""

MISSING_README_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "testpkg"
version = "0.1.0"
readme = "MISSING.md"
"""

MISSING_LICENSE_FILE_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "testpkg"
version = "0.1.0"
license = {file = "MISSING-LICENSE.txt"}
"""

POETRY_GAP_FILL_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "testpkg"
version = "0.1.0"
description = "Test package."

[tool.poetry]
name = "testpkg"
version = "0.1.0"
authors = ["Poetry Author <poetry@example.com>"]
keywords = ["from-poetry", "gap-fill"]
"""

PYPROJECT_WITH_PRETTY = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "testpkg"
version = "0.1.0"
description = "Test package."
requires-python = ">=3.10"

[tool.pitloom]
pretty = true
"""


__all__ = [
    "Any",
    "CONFLICT_PYPROJECT",
    "MINIMAL_PYPROJECT",
    "MISSING_LICENSE_FILE_PYPROJECT",
    "MISSING_README_PYPROJECT",
    "POETRY_GAP_FILL_PYPROJECT",
    "PYPROJECT_WITH_PRETTY",
    "Path",
    "PitloomBuildHook",
    "PluginManager",
    "SYNTHETIC_NONCANONICAL_PYPROJECT",
    "SimpleNamespace",
    "_FAKE_CORE_DEFAULTS",
    "_fake_hatch_metadata",
    "annotations",
    "assert_declared_empty_authors_no_copyright_text",
    "hatchling_metadata_core",
    "licence_pair",
    "make_hook",
    "pytest",
    "static_metadata",
    "types",
    "write_pyproject",
    "write_pyproject_with_pitloom_config",
]


def static_metadata(**overrides: object) -> ProjectMetadata:
    """Static (``pyproject.toml``) metadata for ``pkg`` 1.0.0, its name and
    version declared, with *overrides* set on it."""
    base = ProjectMetadata(name="pkg", version="1.0.0")
    base.provenance["name"] = "Source: pyproject.toml"
    base.provenance["version"] = "Source: pyproject.toml"
    for key, value in overrides.items():
        setattr(base, key, value)
    return base


def _licence_entry(source: str) -> LegacyEntry:
    """The entry of a licence *source* states, with its claim."""
    claim = cm.Claim(
        field=cm.LICENSE_FIELD,
        source=cm.SourceRef(label=source, kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
    return LegacyEntry.of(f"Source: {source}", claim)


def licence_pair(
    static_licence: str | None, installed_licence: str | None
) -> tuple[ProjectMetadata, ProjectMetadata]:
    """``(static, installed)`` metadata for ``pkg`` 1.0.0, each declaring
    its licence (``None`` is declared but blank)."""
    static = static_metadata(license_name=static_licence)
    static.provenance["license"] = _licence_entry("pyproject.toml")
    installed = ProjectMetadata(
        name="pkg", version="1.0.0", license_name=installed_licence
    )
    installed.provenance["version"] = "Source: pkg.egg-info"
    installed.provenance["license"] = _licence_entry("pkg.egg-info")
    return static, installed
