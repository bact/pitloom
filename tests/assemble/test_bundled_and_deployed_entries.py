# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of a bundled library (found in a vendoring tool's directory,
or by its suffix alone) and of a package of an environment (pipdeptree's
name and version), each technique applied only where the code fits its
definition (ruled 2026-12-09).

See also: tests/assemble/test_dep_claims.py (a declared dependency).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest

from pitloom.assemble.spdx3.deps_phantom import bundled_library_entries
from pitloom.core import claim as cm
from pitloom.core.phantom_dependency import PhantomDependency
from pitloom.core.project import ProjectFile
from pitloom.extract import env
from pitloom.extract.binary import find_phantom_dependencies, in_vendor_directory
from pitloom.extract.env import package_entries, pipdeptree_tool
from tests._wheel_fixtures import make_wheel, run_cli


@pytest.mark.parametrize(
    ("path", "vendored"),
    [
        ("s4demo.libs/libfoo-1a2b3c.so", True),
        ("pkg/.dylibs/libz.dylib", True),
        ("pkg/libbar.so", False),
        ("libbar.dll", False),
    ],
    ids=["auditwheel", "delocate", "in-package", "top-level"],
)
def test_a_library_is_vendored_only_in_a_vendoring_directory(
    path: str, vendored: bool
) -> None:
    assert in_vendor_directory(path) is vendored
    found = find_phantom_dependencies(
        [ProjectFile(physical_path=path, distribution_path=path)]
    )
    assert [dep.vendored for dep in found] == [vendored]


def test_a_vendoring_directory_alone_finds_no_library() -> None:
    """The three legs: a vendoring directory alone finds nothing (a
    library is told by its suffix first); a suffix alone is a library with
    no ``bundled-library`` edge; both give the edge (the directory wins)."""
    path = "s4demo.libs/README.txt"
    assert in_vendor_directory(path)
    assert not find_phantom_dependencies(
        [ProjectFile(physical_path=path, distribution_path=path)]
    )


def test_a_vendored_library_is_a_bundled_library() -> None:
    entries = bundled_library_entries(
        PhantomDependency("libfoo", "s4.libs/libfoo.so", vendored=True)
    )
    head = "Source: s4.libs/libfoo.so | Kind: artifact-name | Asserter: sbom-tool"
    assert entries == {
        "name": f"{head} | Method: synthesized | Technique: file-name-stem"
        " | Basis: inferred",
        "primary_purpose": f"{head} | Method: synthesized"
        " | Technique: library-file-suffix | Basis: inferred",
        "dependency": f"{head} | Method: synthesized | Technique: bundled-library"
        " | Basis: inferred",
    }


def test_a_library_found_by_its_suffix_has_no_edge() -> None:
    """No vendoring tool's directory: the suffix gives the purpose, no
    ``dependency`` claim and no note (R-a, ruled 2026-12-09)."""
    entries = bundled_library_entries(PhantomDependency("libbar", "pkg/libbar.so"))
    head = "Source: pkg/libbar.so | Kind: artifact-name | Asserter: sbom-tool"
    assert entries == {
        "name": f"{head} | Method: synthesized | Technique: file-name-stem"
        " | Basis: inferred",
        "primary_purpose": f"{head} | Method: synthesized"
        " | Technique: library-file-suffix | Basis: inferred",
    }
    for entry in entries.values():
        assert not cm.parse_claim_string(entry, field="x").problems


def test_loom_wheel_contains_a_library_told_by_its_suffix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``loom wheel`` of a wheel with both kinds: the vendored library is a
    runtime dependency, the other is content (ruled 2026-12-23)."""
    libs = {"demo.libs/libfoo-1a.so": b"\x7fELF1", "demo/libbar.so": b"\x7fELF2"}
    wheel = make_wheel(tmp_path, extra=libs)
    out = tmp_path / "sbom.json"
    run = run_cli(monkeypatch, capsys, "wheel", wheel, "-o", out, "--offline")
    assert run.status == 0
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    packages = {
        e["name"]: e["spdxId"] for e in graph if e["type"] == "software_Package"
    }
    edges = {
        name: [
            (e["type"], e["relationshipType"], e.get("scope"))
            for e in graph
            if e.get("from") == packages["demo"] and packages[name] in e["to"]
        ]
        for name in ("libfoo-1a", "libbar")
    }
    assert edges == {
        "libfoo-1a": [("LifecycleScopedRelationship", "dependsOn", "runtime")],
        "libbar": [("Relationship", "contains", None)],
    }


def test_a_package_of_an_environment() -> None:
    tool = pipdeptree_tool()
    entries = package_entries("PyYAML", "pyyaml", "6.0", tool=tool, required=True)
    head = "Source: pipdeptree | Kind: environment | Package: pyyaml"
    assert entries == {
        "name": f"{head} | Asserter: originator | Tool: {tool}"
        " | Basis: declared | Change: form",
        "version": f"{head} | Asserter: sbom-tool | Method: derived"
        f" | Technique: environment-inspection | Tool: {tool} | Basis: measured",
        "dependency": f"{head} | Asserter: sbom-tool | Method: matched"
        f" | Technique: installed-requirement-match | Tool: {tool}"
        " | Basis: detected",
    }
    for entry in entries.values():
        assert not cm.parse_claim_string(entry, field="x").problems


def test_no_version_no_version_entry() -> None:
    entries = package_entries("x", "x", "unknown", tool="t", required=False)
    assert set(entries) == {"name", "dependency"}
    assert "Change" not in entries["name"]
    assert "Technique" not in entries["dependency"]


def test_the_tool_is_named_alone_without_its_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert pipdeptree_tool().startswith("pipdeptree ")

    def missing(_name: str) -> str:
        raise PackageNotFoundError(_name)

    monkeypatch.setattr(env, "backend_tool", missing)
    assert pipdeptree_tool() == "pipdeptree"
