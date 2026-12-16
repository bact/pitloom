# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the dependency sweep (``scripts/content_sweep``,
``_cs_deps_rules.py`` and ``_cs_deps_classify.py``): one case per class,
each with a counter-example that must come out ``UNEXPLAINED`` or in
another class, so that a lost or changed fact is never hidden.

See also: ``test_content_sweep_entry_classes.py`` (the model readers'
sweep).
"""

import importlib
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pitloom.extract.binary import in_vendor_directory

pytestmark = pytest.mark.platform

_PIP = "pipdeptree (deployed environment)"
_NOTE = "Phantom dependency bundled in distribution artifact"
_TOOL = {"source": "pipdeptree", "kind": "environment", "package": "pkg"}
_PIP_NAME = {**_TOOL, "tool": "pipdeptree 1", "asserter": "originator"}
_PIP_NAME |= {"basis": "declared"}
_PIP_VERSION = {**_TOOL, "tool": "pipdeptree 1", "asserter": "sbom-tool"}
_PIP_VERSION |= {"method": "derived", "technique": "environment-inspection"}
_PIP_VERSION |= {"basis": "measured"}
_PIP_EDGE = {**_TOOL, "tool": "pipdeptree 1", "asserter": "sbom-tool"}
_PIP_EDGE |= {"method": "matched", "technique": "installed-requirement-match"}
_PIP_EDGE |= {"basis": "detected"}
_ROOT_EDGE = {**_TOOL, "tool": "pipdeptree 1", "asserter": "sbom-tool"}
_ROOT_EDGE |= {"method": "derived", "basis": "measured"}


def _library(path: str, technique: str) -> dict[str, Any]:
    return {
        "source": path,
        "kind": "artifact-name",
        "asserter": "sbom-tool",
        "method": "synthesized",
        "technique": technique,
        "basis": "inferred",
    }


@pytest.fixture(name="mods")
def mods_fixture(content_sweep: dict[str, ModuleType]) -> dict[str, ModuleType]:
    """The rules, the records and the compare, loaded as the runner loads
    them (their folder on the path)."""
    assert "_cs_facts" in content_sweep
    return {
        name: importlib.import_module(f"_cs_deps_{name}")
        for name in ("rules", "records", "classify")
    }


def _view(mods: dict[str, ModuleType], **parts: Any) -> Any:
    package = mods["records"].PackageView(
        name="pkg",
        props={"name": '"pkg"', **parts.get("props", {})},
        statement={
            (mapping, field): json.dumps(value, sort_keys=True)
            for (mapping, field), value in parts.get("statement", {}).items()
        },
        comment=parts.get("comment", {}),
        conflicts=parts.get("conflicts", {}),
    )
    return mods["records"].SbomView(
        packages={"P": package}, elements=parts.get("elements", {})
    )


def _classes(
    mods: dict[str, ModuleType],
    base: dict[str, Any],
    head: dict[str, Any],
    reference: dict[str, Any] | None = None,
) -> list[str]:
    ref = None if reference is None else _view(mods, **reference)
    found = mods["classify"].classify_run(
        "case/run", (_view(mods, **base), _view(mods, **head)), ref
    )
    return sorted(f.cls for f in found)


def _legacy(field: str, value: Any) -> dict[str, Any]:
    return {"statement": {("legacy", field): value}}


def _claim(field: str, value: Any) -> dict[str, Any]:
    return {"statement": {("field", field): value}}


def _claims(**fields: Any) -> dict[str, Any]:
    return {"statement": {("field", k): v for k, v in fields.items()}}


_AUTHOR = {"source": "deployed package metadata", "package": "pkg"}
_DEP = {"source": "pyproject.toml"}
_DEP_CLAIM = {**_DEP, "asserter": "originator", "basis": "declared"}


@pytest.mark.parametrize(
    ("base", "head", "want"),
    [
        (
            _legacy("originatedBy", _AUTHOR),
            _claim("author", {**_AUTHOR, "asserter": "originator"}),
            ["claim-form"],
        ),
        (
            _legacy("originatedBy", _AUTHOR),
            _claim("author", {**_AUTHOR, "asserter": "originator", "package": "x"}),
            ["UNEXPLAINED"],
        ),
        (_legacy("declared_constraint", {"note": "x>=1"}), {}, ["dropped-by-ruling"]),
        (_legacy("purpose", {"note": "x"}), {}, ["UNEXPLAINED"]),
        (
            _legacy("software_attributionText", {"note": "n"}),
            _legacy("attribution_text", {"note": "n"}),
            ["renamed-kept-form"],
        ),
        (
            _legacy("software_attributionText", {"note": "n"}),
            _legacy("attribution_text", {"note": "m"}),
            ["UNEXPLAINED"],
        ),
        (
            _legacy("dependencies", _DEP),
            _legacy("dependency", _DEP),
            ["renamed-singular"],
        ),
        (
            _legacy("dependencies", _DEP),
            _claim("dependency", _DEP_CLAIM),
            ["renamed-singular"],
        ),
        (
            _legacy("dependencies", _DEP),
            _claim("dependency", {**_DEP_CLAIM, "source": "setup.cfg"}),
            ["UNEXPLAINED"],
        ),
        (
            {},
            _claim("version", {"asserter": "originator", "kind": "lock-file"}),
            ["version-claim-added"],
        ),
        ({}, _claim("version", {"note": "x"}), ["entry-added"]),
        ({}, _claim("dependency", _DEP_CLAIM), ["entry-added"]),
        (
            {},
            {"statement": {("source_outcome", ""): ["partial entry-unsupported"]}},
            ["outcome-added"],
        ),
        ({}, {"statement": {("source_outcome", ""): ["failed"]}}, ["UNEXPLAINED"]),
        (
            {"props": {"software_packageVersion": '"unknown"'}},
            {},
            ["version-unknown-gone"],
        ),
        ({"props": {"software_packageVersion": '"1.0"'}}, {}, ["UNEXPLAINED"]),
        (
            {"statement": {("stand_in", "name"): "a"}},
            {"statement": {("stand_in", "name"): "b"}},
            ["UNEXPLAINED"],
        ),
        ({"elements": {"R": "a"}}, {"elements": {"R": "b"}}, ["UNEXPLAINED"]),
        (_legacy("version", {"note": "x"}), _legacy("version", {"note": "x"}), []),
    ],
)
def test_each_class_and_its_counter_example(
    mods: dict[str, ModuleType],
    base: dict[str, Any],
    head: dict[str, Any],
    want: list[str],
) -> None:
    assert _classes(mods, base, head) == want


@pytest.mark.parametrize(
    ("one", "two", "want"),
    [
        (
            '[{"source": "pyproject.toml", "value": "1"}]',
            '[{"source": "Source: pyproject.toml | Kind: manifest", "value": "1"}]',
            ["conflict-source-claim-form"],
        ),
        (
            '[{"source": "pyproject.toml", "value": "1"}]',
            '[{"source": "Source: pyproject.toml | Kind: manifest", "value": "2"}]',
            ["UNEXPLAINED"],
        ),
        (
            '[{"source": "a", "value": "1"}]',
            '[{"source": "b", "value": "1"}]',
            ["UNEXPLAINED"],
        ),
        ('[{"source": "a"}]', "[]", ["UNEXPLAINED"]),
        ('{"source": "a"}', '{"source": "b"}', ["UNEXPLAINED"]),
        ('[{"source": "a"}]', None, ["UNEXPLAINED"]),
    ],
)
def test_a_conflict_record_that_moved_only_its_sources(
    mods: dict[str, ModuleType], one: str, two: str | None, want: list[str]
) -> None:
    head = {} if two is None else {"conflicts": {"version": two}}
    assert _classes(mods, {"conflicts": {"version": one}}, head) == want


@pytest.mark.parametrize(
    ("claim", "want"),
    [
        (
            {"kind": "manifest", "asserter": "originator", "basis": "declared"},
            ["comment-short-form"],
        ),
        (
            {
                "kind": "manifest",
                "asserter": "originator",
                "basis": "declared",
                "method": "parsed",
            },
            ["UNEXPLAINED"],
        ),
    ],
)
def test_a_transparent_claim_left_off_the_comment_line(
    mods: dict[str, ModuleType], claim: dict[str, Any], want: list[str]
) -> None:
    base = {"comment": {("v1", "dependencies"): ["Source: pyproject.toml"]}}
    reference = _claim("dependency", {**claim, "source": "pyproject.toml"})
    assert _classes(mods, base, {}, reference) == want


def test_a_package_on_one_side_only(mods: dict[str, ModuleType]) -> None:
    head = mods["records"].SbomView()
    found = mods["classify"].classify_run("r", (_view(mods), head), None)
    assert [f.cls for f in found] == ["UNEXPLAINED"]


def test_the_comment_lines_and_an_outcome_line(mods: dict[str, ModuleType]) -> None:
    lines = {("other", ""): ["Source outcome/1: x | partial entry-unsupported", "z"]}
    base = {"comment": {("other", ""): ["z"]}}
    assert _classes(mods, base, {"comment": lines}) == ["outcome-added"]


def _without(claim: dict[str, Any], key: str) -> dict[str, Any]:
    return {k: v for k, v in claim.items() if k != key}


_PIP_HEAD = {"name": _PIP_NAME, "version": _PIP_VERSION, "dependency": _PIP_EDGE}


@pytest.mark.parametrize(
    ("head", "want"),
    [
        (_PIP_HEAD, "package-split"),
        ({**_PIP_HEAD, "dependency": _ROOT_EDGE}, "package-split"),
        # A split that lost its version.
        ({"name": _PIP_NAME, "dependency": _PIP_EDGE}, "UNEXPLAINED"),
        # A matched edge with no technique, and one with no tool.
        ({**_PIP_HEAD, "dependency": _without(_PIP_EDGE, "technique")}, "UNEXPLAINED"),
        ({**_PIP_HEAD, "dependency": _without(_PIP_EDGE, "tool")}, "UNEXPLAINED"),
        ({**_PIP_HEAD, "version": {**_PIP_VERSION, "package": "x"}}, "UNEXPLAINED"),
        ({**_PIP_HEAD, "name": [_PIP_NAME, _PIP_NAME]}, "UNEXPLAINED"),
        ({**_PIP_HEAD, "name": {"note": "pkg"}}, "UNEXPLAINED"),
    ],
)
def test_a_package_of_an_environment(
    mods: dict[str, ModuleType], head: dict[str, Any], want: str
) -> None:
    assert _classes(mods, _legacy("package", {"source": _PIP}), _claims(**head)) == [
        want
    ]


_S4 = "s4.libs/libfoo.so"
_S5 = "pkg/libbar.so"


@pytest.mark.parametrize(
    ("head", "want"),
    [
        (
            {
                "name": _library(_S4, "file-name-stem"),
                "primary_purpose": _library(_S4, "library-file-suffix"),
                "dependency": _library(_S4, "bundled-library"),
            },
            "library-purpose-claim",
        ),
        (
            {
                "name": _library(_S5, "file-name-stem"),
                "primary_purpose": _library(_S5, "library-file-suffix"),
            },
            "library-purpose-claim",
        ),
        # A vendored library that lost its bundled-library edge.
        (
            {
                "name": _library(_S4, "file-name-stem"),
                "primary_purpose": _library(_S4, "library-file-suffix"),
            },
            "UNEXPLAINED",
        ),
        # A suffix-only library given an edge the ruling leaves out.
        (
            {
                "name": _library(_S5, "file-name-stem"),
                "primary_purpose": _library(_S5, "library-file-suffix"),
                "dependency": _library(_S5, "bundled-library"),
            },
            "UNEXPLAINED",
        ),
        # A purpose claim of other facets than the ruling's.
        (
            {
                "name": _library(_S5, "file-name-stem"),
                "primary_purpose": {
                    **_library(_S5, "library-file-suffix"),
                    "method": "matched",
                    "basis": "declared",
                    "asserter": "originator",
                },
            },
            "UNEXPLAINED",
        ),
        # The note dropped with no purpose claim.
        ({"name": _library(_S5, "file-name-stem")}, "UNEXPLAINED"),
        # A purpose by another technique, and of another file.
        (
            {
                "name": _library(_S5, "file-name-stem"),
                "primary_purpose": _library(_S5, "file-name-stem"),
            },
            "UNEXPLAINED",
        ),
        (
            {
                "name": _library(_S5, "file-name-stem"),
                "primary_purpose": _library(_S4, "library-file-suffix"),
            },
            "UNEXPLAINED",
        ),
        ({"primary_purpose": _library(_S5, "library-file-suffix")}, "UNEXPLAINED"),
    ],
)
def test_a_bundled_library(
    mods: dict[str, ModuleType], head: dict[str, Any], want: str
) -> None:
    assert _classes(mods, _legacy("package", {"note": _NOTE}), _claims(**head)) == [
        want
    ]


def test_another_package_entry_is_unexplained(mods: dict[str, ModuleType]) -> None:
    base = _legacy("package", {"note": "another"})
    head = _claim("name", _library(_S5, "file-name-stem"))
    assert _classes(mods, base, head) == ["UNEXPLAINED"]


@pytest.mark.parametrize(
    "path",
    [_S4, _S5, "a/.dylibs/libx.dylib", "a.libs", "libs/x.so", "x.libs/y/z.so", ""],
)
def test_the_vendoring_rule_is_production_s(
    mods: dict[str, ModuleType], path: str
) -> None:
    """The copy in the sweep (pure: it never imports Pitloom) and the
    production rule agree."""
    assert mods["rules"].in_vendor_directory(path) is in_vendor_directory(path)


@pytest.mark.parametrize(
    ("value", "want"),
    [
        ("Source: x | Method: y", [{"source": "x", "method": "y"}]),
        ("free text | more", [{"note": "free text | more"}]),
        ('[{"a": 1}, 2]', [{"a": 1}]),
        ("[]", [{}]),
        ('"text"', [{"note": "text"}]),
        ('{"a": 1}', [{"a": 1}]),
    ],
)
def test_the_records_of_an_entry(
    mods: dict[str, ModuleType], value: str, want: list[dict[str, Any]]
) -> None:
    assert mods["rules"].entry_claims(value) == want


_LOCK = "Version resolved: Project lock file"
_ENV = "Version resolved: Build-time environment (importlib.metadata)"


@pytest.mark.parametrize(
    ("base", "claim", "want"),
    [
        (
            {"source": "wheel METADATA", "file": "x.whl"},
            {"source": "METADATA", "container": "x.whl"},
            True,
        ),
        (
            {"source": "wheel METADATA", "file": "x.whl"},
            {"source": "METADATA", "container": "y.whl"},
            False,
        ),
        (
            {"source": "p.dist-info", "file": "METADATA"},
            {"source": "METADATA", "container": "p.dist-info"},
            True,
        ),
        ({"source": "a.txt, b.txt"}, {"source": "b.txt"}, True),
        (
            {"source": "a", "method": "resolved_lockfile"},
            {"source": "a", "kind": "pin-file"},
            False,
        ),
        ({"source": "a", "note": "n"}, {"source": "a", "note": "m"}, False),
        (
            {"note": _LOCK},
            {"kind": "lock-file", "location": "version", "package": "pkg"},
            True,
        ),
        ({"note": _LOCK}, {"kind": "pin-file", "package": "pkg"}, True),
        ({"note": _LOCK}, {"kind": "lock-file", "package": "pkg"}, False),
        (
            {"note": _ENV},
            {
                "source": "installed metadata",
                "technique": "environment-inspection",
                "package": "pkg",
            },
            True,
        ),
        ({"note": _ENV}, {"source": "installed metadata", "package": "pkg"}, False),
    ],
)
def test_the_same_fact(
    mods: dict[str, ModuleType], base: dict[str, Any], claim: dict[str, Any], want: bool
) -> None:
    assert mods["rules"].same_fact(base, [{"asserter": "x", **claim}], "pkg") is want


def test_no_claim_is_no_fact(mods: dict[str, ModuleType]) -> None:
    assert not mods["rules"].same_fact({"source": "a"}, [], "pkg")
    assert not mods["rules"].same_fact({"source": "a"}, [{"source": "a"}], "pkg")


@pytest.mark.parametrize("flag", ["--project", "--remote"])
def test_the_dependency_mode_goes_with_no_other_mode(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    flag: str,
) -> None:
    repo = Path(__file__).resolve().parents[2]
    argv = ["--dependencies", flag, "--base", str(repo), "--head", str(repo)]
    out = tmp_path / "out"
    code = content_sweep["main"].main([*argv, "--same-tree", "--out", str(out)])
    assert code == 2
    assert "--dependencies goes with neither --remote nor --project" in (
        capsys.readouterr().err
    )
    assert not out.exists()
