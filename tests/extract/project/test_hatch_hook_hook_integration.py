# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the Pitloom Hatchling build hook (pitloom.plugins.hatch):
sampleproject fixture integration, phantom dependencies, enrichment,
provenance-format annotation, dynamic version resolution, target/version
gating, and canonical JSON output.

See also: test_hatch_hook_hook_basic.py for lifecycle/creator/fragment
unit tests.
"""

# pylint: disable=protected-access

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
import rfc8785

from tests.provenance_helpers import statement_entries

from ..conftest import (
    PYPROJECT_WITH_PRETTY,
    make_hook,
    staged_sbom,
    write_pyproject,
    write_pyproject_with_pitloom_config,
)


def test_hook_with_sampleproject_fixture() -> None:
    """initialize() succeeds on the real 'sampleproject-hatchling' fixture."""
    fixture_dir = (
        Path(__file__).parent.parent.parent
        / "fixtures"
        / "projects"
        / "sampleproject-hatchling"
    )
    if not fixture_dir.exists():
        pytest.skip("sampleproject-hatchling fixture not found")

    hook = make_hook(str(fixture_dir), {})
    build_data: dict[str, Any] = {}
    hook.initialize("standard", build_data)

    staged = staged_sbom(build_data)

    assert staged is not None
    data = json.loads(staged.read_text(encoding="utf-8"))
    graph = data["@graph"]
    pkg_names = [e.get("name") for e in graph if e.get("type") == "software_Package"]
    # metadata_from_hatchling() uses core.raw_name (the un-normalised name),
    # not Hatchling's PEP-503-normalised core.name, so the package name here
    # is "sampleproject_hatchling" -- exactly the spelling written in
    # pyproject.toml's [project] name -- matching what the CLI (read_pyproject)
    # would report for the same project.
    # When change this line, also change the corresponding Verify SBOM step
    # in .github/workflows/hatch-integration.yml
    assert "sampleproject_hatchling" in pkg_names

    hook.finalize("standard", build_data, "")


@pytest.mark.parametrize(
    ("directory", "edge"),
    [
        ("testpkg.libs", ("LifecycleScopedRelationship", "dependsOn", "runtime")),
        ("testpkg/native", ("Relationship", "contains", None)),
    ],
    ids=["vendoring-directory", "suffix-alone"],
)
def test_hook_bundled_binary_produces_phantom_dependency(
    directory: str, edge: tuple[str, str, str | None]
) -> None:
    """A wheel containing a bundled .so must produce a phantom-dependency
    software_Package in the SBOM graph, via find_phantom_dependencies()
    wired into pitloom.plugins._hatch_document.build_document_model():
    a dependency under an auditwheel-style <package>.libs/ directory,
    content of the project elsewhere (ruled 2026-12-23)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject_with_pitloom_config(
            tmp_path,
            "[tool.hatch.build.targets.wheel]\npackages = "
            '["testpkg", "testpkg.libs"]\n',
        )
        (tmp_path / "testpkg").mkdir()
        (tmp_path / "testpkg" / "__init__.py").write_text("", encoding="utf-8")
        (tmp_path / directory).mkdir()
        (tmp_path / directory / "libfoo-abc123.so").write_bytes(
            b"\x7fELF fake binary content"
        )

        hook = make_hook(tmp, {})
        build_data: dict[str, Any] = {}
        hook.initialize("standard", build_data)

        staged = staged_sbom(build_data)

        assert staged is not None
        data = json.loads(staged.read_text(encoding="utf-8"))
        graph = data["@graph"]

        packages = [e for e in graph if e.get("type") == "software_Package"]
        phantom_pkg = next(p for p in packages if p["name"] == "libfoo-abc123")
        assert phantom_pkg["comment"].startswith("Metadata provenance/2: name: ")
        # Only a vendoring tool's directory gives a bundled-library claim.
        assert ("Technique: bundled-library" in phantom_pkg["comment"]) is (
            edge[1] == "dependsOn"
        )

        main_package = next(p for p in packages if p["name"] == "testpkg")
        edges = [
            (e["type"], e["relationshipType"], e.get("scope"))
            for e in graph
            if e.get("from") == main_package["spdxId"]
            and phantom_pkg["spdxId"] in e.get("to", [])
        ]
        assert edges == [edge]

        hook.finalize("standard", build_data, "")


def test_hook_enrichment_produces_dataset_and_annotation() -> None:
    """A discovered AI model file with an adjacent README.md whose YAML
    frontmatter has a dataset gap, plus [tool.pitloom] enrich = true,
    must produce the same enrichment artifacts (dataset_DatasetPackage,
    "enrichment"-kind Annotation) the build hook already produces via
    build() -- confirming the hook auto-inherits project-level enrichment
    with no new hook-specific config key."""
    fixture_model = (
        Path(__file__).parent.parent.parent
        / "fixtures"
        / "aimodels"
        / "safetensors"
        / "phi-tiny-random.safetensors"
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject_with_pitloom_config(
            tmp_path,
            '[tool.hatch.build.targets.wheel]\npackages = ["testpkg"]\n'
            "\n[tool.pitloom]\nenrich = true\n",
        )
        (tmp_path / "testpkg").mkdir()
        (tmp_path / "testpkg" / "__init__.py").write_text("", encoding="utf-8")
        (tmp_path / "testpkg" / "model.safetensors").write_bytes(
            fixture_model.read_bytes()
        )
        (tmp_path / "testpkg" / "README.md").write_text(
            "---\ndatasets:\n  - tiny-imagenet\n---\n", encoding="utf-8"
        )

        hook = make_hook(tmp, {})
        build_data: dict[str, Any] = {}
        hook.initialize("standard", build_data)

        staged = staged_sbom(build_data)

        assert staged is not None
        data = json.loads(staged.read_text(encoding="utf-8"))
        graph = data["@graph"]

        ds_pkgs = [e for e in graph if e.get("type") == "dataset_DatasetPackage"]
        assert len(ds_pkgs) == 1
        assert ds_pkgs[0]["name"] == "tiny-imagenet"

        annotations = [e for e in graph if e.get("type") == "Annotation"]
        enrichment_anns = [
            a
            for a in annotations
            if a.get("statement")
            and json.loads(a["statement"]).get("kind") == "enrichment"
        ]
        assert len(enrichment_anns) == 1

        hook.finalize("standard", build_data, "")


def test_hook_no_enrichment_by_default() -> None:
    """Same fixture as above but with no [tool.pitloom] enrich config at
    all: enrichment must stay off by default, same as every other surface."""
    fixture_model = (
        Path(__file__).parent.parent.parent
        / "fixtures"
        / "aimodels"
        / "safetensors"
        / "phi-tiny-random.safetensors"
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject_with_pitloom_config(
            tmp_path, '[tool.hatch.build.targets.wheel]\npackages = ["testpkg"]\n'
        )
        (tmp_path / "testpkg").mkdir()
        (tmp_path / "testpkg" / "__init__.py").write_text("", encoding="utf-8")
        (tmp_path / "testpkg" / "model.safetensors").write_bytes(
            fixture_model.read_bytes()
        )
        (tmp_path / "testpkg" / "README.md").write_text(
            "---\ndatasets:\n  - tiny-imagenet\n---\n", encoding="utf-8"
        )

        hook = make_hook(tmp, {})
        build_data: dict[str, Any] = {}
        hook.initialize("standard", build_data)

        staged = staged_sbom(build_data)

        assert staged is not None
        data = json.loads(staged.read_text(encoding="utf-8"))
        graph = data["@graph"]

        assert not [e for e in graph if e.get("type") == "dataset_DatasetPackage"]

        hook.finalize("standard", build_data, "")


def test_hook_honours_provenance_format_annotation() -> None:
    """The build hook must thread [tool.pitloom.provenance] format/schema
    through to the assembler -- with format = "annotation", the staged SBOM
    carries provenance as Core Annotation elements and the main package's
    comment is not set from provenance. The ``LICENSE`` notice gives a
    high-signal (copyright found) field under the default minimal detail --
    trivial name/version reads from the build backend are dropped."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(
            tmp_path,
            """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "testpkg"
version = "0.1.0"
description = "Test package."
requires-python = ">=3.10"
authors = [{name = "Jane Doe"}]

[tool.pitloom.provenance]
format = "annotation"
""",
        )

        (tmp_path / "LICENSE").write_text("Copyright (c) 2024 Jane Doe\n")
        hook = make_hook(tmp, {})
        build_data: dict[str, Any] = {}
        hook.initialize("standard", build_data)

        staged = staged_sbom(build_data)

        assert staged is not None
        data = json.loads(staged.read_text(encoding="utf-8"))
        graph = data["@graph"]

        main_package = next(
            e
            for e in graph
            if e.get("type") == "software_Package" and e.get("name") == "testpkg"
        )
        assert "comment" not in main_package or main_package["comment"] is None

        annotations = [e for e in graph if e.get("type") == "Annotation"]
        main_annotations = [
            a for a in annotations if a.get("subject") == main_package["spdxId"]
        ]
        assert len(main_annotations) == 1
        assert main_annotations[0]["contentType"] == "application/json"
        statement = json.loads(main_annotations[0]["statement"])
        # Minimal keeps the copyright found (a method), drops name/version.
        assert set(statement_entries(statement)) == {"copyright_text"}

        hook.finalize("standard", build_data, "")


def test_hook_uses_hatchling_resolved_dynamic_version() -> None:
    """initialize() must use ``self.metadata.version`` -- the version
    Hatchling resolves via its configured version source -- rather than a
    naive re-parse of ``pyproject.toml``.

    The 'sampleproject-hatchling-dynver' fixture computes its version at
    import time (``__version__ = "1.0." + str(2 + 3)``) via a
    ``[tool.hatch.version] source = "code"`` expression, so only Hatchling's
    own resolution yields the correct value.
    """
    fixture_dir = (
        Path(__file__).parent.parent.parent
        / "fixtures"
        / "projects"
        / "sampleproject-hatchling-dynver"
    )
    if not fixture_dir.exists():
        pytest.skip("sampleproject-hatchling-dynver fixture not found")

    hook = make_hook(str(fixture_dir), {})
    build_data: dict[str, Any] = {}
    hook.initialize("standard", build_data)

    staged = staged_sbom(build_data)

    assert staged is not None
    data = json.loads(staged.read_text(encoding="utf-8"))
    graph = data["@graph"]
    packages = [e for e in graph if e.get("type") == "software_Package"]
    # metadata_from_hatchling() uses core.raw_name, so the package name is
    # "sampleproject_hatchling_dynver" -- the un-normalised spelling written
    # in pyproject.toml's [project] name -- while the PURL is still
    # PEP-503-canonicalized (build_pypi_purl -> canonicalize_name()).
    (main_pkg,) = [
        p for p in packages if p.get("name") == "sampleproject_hatchling_dynver"
    ]
    assert main_pkg["software_packageVersion"] == "1.0.5"
    assert main_pkg["software_packageUrl"] == (
        "pkg:pypi/sampleproject-hatchling-dynver@1.0.5"
    )

    hook.finalize("standard", build_data, "")


def test_hook_skips_non_wheel_target() -> None:
    """initialize() must do nothing for targets other than 'wheel' (e.g. sdist)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path)

        hook = make_hook(tmp, {}, target_name="sdist")
        build_data: dict[str, Any] = {}
        hook.initialize("standard", build_data)

        assert staged_sbom(build_data) is None
        assert hook._staging_dir is None
        assert "sbom_files" not in build_data


def test_hook_initialize_raises_for_old_hatchling() -> None:
    """initialize() must surface the version-gate error for a wheel target."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path)

        hook = make_hook(tmp, {})
        build_data: dict[str, Any] = {}
        with (
            patch("pitloom.plugins.hatch._pkg_version", return_value="1.27.0"),
            pytest.raises(ValueError, match="1.27.0 cannot embed an SBOM"),
        ):
            hook.initialize("standard", build_data)

        assert staged_sbom(build_data) is None
        assert hook._staging_dir is None


def test_hook_skips_hatchling_check_for_non_wheel_target() -> None:
    """The version gate only applies to wheel builds; sdist must not raise
    even under an Hatchling older than the minimum."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path)

        hook = make_hook(tmp, {}, target_name="sdist")
        build_data: dict[str, Any] = {}
        with patch("pitloom.plugins.hatch._pkg_version", return_value="1.27.0"):
            hook.initialize("standard", build_data)  # must not raise

        assert staged_sbom(build_data) is None


def test_hook_invalid_config_raises_before_io() -> None:
    """initialize() raises ValueError on bad config without touching the filesystem."""
    # No pyproject.toml written -- error must occur before reading it
    with tempfile.TemporaryDirectory() as tmp:
        hook = make_hook(tmp, {"enabled": "yes"})
        build_data: dict[str, Any] = {}
        with pytest.raises(
            ValueError,
            match=r"\[tool.hatch.build.hooks.pitloom\] enabled: must be true or false",
        ):
            hook.initialize("standard", build_data)

        assert hook._staging_dir is None
        assert staged_sbom(build_data) is None


def test_hook_sbom_is_compact_despite_pretty_config() -> None:
    """The SBOM staged for the wheel must be RFC 8785 (JCS) canonical even when
    ``[tool.pitloom] pretty = true`` is set in the project's pyproject.toml.

    Compact, canonically-ordered output is required by the SPDX JSON
    Serialization Scheme for embedded SBOMs (PEP 770).
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        write_pyproject(tmp_path, PYPROJECT_WITH_PRETTY)

        hook = make_hook(tmp, {})
        build_data: dict[str, Any] = {}
        hook.initialize("standard", build_data)

        staged = staged_sbom(build_data)

        assert staged is not None
        raw = staged.read_bytes()

        # Must be byte-for-byte identical to RFC 8785 canonical form.
        data = json.loads(raw)
        assert raw == rfc8785.dumps(data), (
            "Embedded SBOM is not RFC 8785/JCS canonical. "
            "The [tool.pitloom] pretty=true setting must be ignored by the hook."
        )

        hook.finalize("standard", build_data, "")
