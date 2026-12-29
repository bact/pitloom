# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence conflict record: each candidate is what the source it names
states. A licence matched from a text is the claim of the field that holds
the text, no list of classifiers is a candidate, a changed value has the form
written, what Pitloom detects in a text is no other source than the text, and
what a library caller gives has no rule.

See also: test_licence_conflict_records.py (every other case).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.field_conflict import (
    ConflictCandidate,
    ConflictSide,
    UntypedConflict,
    source_order_conflict,
)
from pitloom.core.field_origin import stated_claim
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from tests import _installed_dependency as dep
from tests._claim_entries import words_entry
from tests._license_graph import project_graph
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    Sources,
    main_package,
    write_project,
)
from tests.assemble._licence_conflict_cases import (
    APACHE,
    TROVE,
    Build,
    Case,
    built,
    expression,
    in_directory,
    installed,
    lacking,
    licence_text,
    on_route,
)
from tests.assemble._licence_conflict_records import (
    DECLARED,
    Side,
    Wanted,
    differ,
    graded,
    kept,
    licence_records,
    passed,
    stands,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]


#: Too little of a licence text to conclude from, for Pitloom to detect MIT in.
_PART = MIT_TEXT[:700]
_PART_VALUE = _PART.decode().strip()
_GPL = "GNU General Public License v3 or later (GPLv3+)"
_ISC = "ISC License (ISCL)"
_LISTED = "".join(f"Classifier: {TROVE}{name}\n" for name in (APACHE, _ISC))
_UNKNOWN = cm.NO_CONCLUSION_RELATION_UNKNOWN


def _no_record(_label: str) -> None:
    """Nothing: one source states the text."""


#: The headers of a wheel, an sdist or a dependency, the licences declared,
#: and the record, by the label of the source.
_HEADERS: dict[str, tuple[str, str, Callable[[str], Wanted | None]]] = {
    "an-expression-and-a-text": (
        "License-Expression: ISC\n" + dep.header_text(MIT_TEXT),
        "ISC",
        lambda label: differ(kept("ISC", label), passed("MIT", label, matched=True)),
    ),
    "a-value-of-no-expression-and-a-text": (
        "License-Expression: Apache\n" + dep.header_text(MIT_TEXT),
        "Apache",
        lambda label: differ(kept("Apache", label), passed("MIT", label, matched=True)),
    ),
    "a-text-and-classifiers": (
        dep.header_text(MIT_TEXT) + _LISTED,
        "MIT",
        lambda label: differ(
            kept("MIT", label, matched=True),
            passed(APACHE, label),
            passed("ISC", label),
        ),
    ),
    "a-part-of-a-text-and-a-classifier-that-names-none": (
        dep.header_text(_PART) + "Classifier: License :: Freeware\n",
        _PART_VALUE,
        _no_record,
    ),
    "a-part-of-a-text": (dep.header_text(_PART), _PART_VALUE, _no_record),
    "an-expression-and-a-part-of-a-text": (
        "License-Expression: Proprietary\n" + dep.header_text(_PART),
        "Proprietary",
        lambda label: differ(kept("Proprietary", label), passed(_PART_VALUE, label)),
    ),
}
_ROUTES = {
    "embed-wheel": "METADATA",
    "sdist": "PKG-INFO",
    "library": "installed metadata",
}


def _build(route: str, headers: str) -> Build:
    if route == "library":
        return installed(route, headers)
    return on_route(route, "", headers)


CASES: dict[str, Case] = {
    **{
        f"{name}-{route}": Case(
            _build(route, headers),
            [declared],
            [],
            record(label),
            dep.DEP if route == "library" else None,
        )
        for name, (headers, declared, record) in _HEADERS.items()
        for route, label in _ROUTES.items()
    },
    "a-part-of-a-text-in-a-named-file": Case(
        on_route("directory", 'license = {file = "LICENSE"}\n', LICENSE=_PART),
        [_PART_VALUE],
        [],
        None,
    ),
    "a-part-of-a-text-and-another-file": Case(
        on_route("directory", licence_text(_PART.decode()), LICENSE=APACHE_TEXT),
        ["Apache-2.0", _PART_VALUE],
        [],
        differ(
            stands("Apache-2.0", "LICENSE", matched=True),
            stands(_PART_VALUE, "pyproject.toml"),
            reason=_UNKNOWN,
        ),
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_one_record_says_it(name: str, tmp_path: Path) -> None:
    lacks = lacking(CASES[name], tmp_path)
    assert not lacks, "\n".join(lacks)


def _pkg_info(*classifiers: str) -> str:
    lines = "".join(f"Classifier: {TROVE}{name}\n" for name in classifiers)
    return f"Metadata-Version: 2.1\nName: p\nVersion: 1\n{lines}"


@pytest.mark.parametrize(
    "build",
    [
        on_route(
            "directory",
            licence_text("Zlib")
            + f'classifiers = ["{TROVE}{_ISC}", "{TROVE}{_GPL}"]\n',
            LICENSE=b"LGPL-2.1\n",
        ),
        in_directory(
            {
                "pyproject.toml": "[project]\nname = 'p'\nversion = '1'\n"
                + expression("MIT"),
                "p.egg-info/PKG-INFO": _pkg_info(_GPL, _ISC),
                "LICENSE": "LGPL-2.1\n",
            }
        ),
        on_route(
            "hook",
            f'classifiers = ["{TROVE}{_ISC}", "{TROVE}{_GPL}"]\n',
            LICENSE=b"MIT\n",
        ),
    ],
    ids=["beside-a-near-licence", "of-an-installed-copy", "of-the-build-backend"],
)
def test_a_changed_classifier_has_the_form_written(
    build: Build, tmp_path: Path
) -> None:
    graph, package = built(Case(build, [], [], None), tmp_path)
    ((_, record),) = licence_records(graph, package)
    forms = {
        one["value"]: (one.get("written"), one.get("change"))
        for one in record["candidate"]
    }
    respelled = [cm.CHANGE_RESPELLED]
    assert forms["GPL-3.0-or-later"] == (_GPL, respelled)
    assert forms["ISC"] == (_ISC, respelled)


def _given(tmp: Path, text: str, name: str) -> list[dict[str, Any]]:
    """The project of the licence *text*, a classifier and a file that differ,
    whose licence a library caller changes to *name*."""
    table = licence_text(text) + f'classifiers = ["{TROVE}{_ISC}"]\n'
    sources = Sources(table, files={"LICENSE": b"Apache-2.0\n"})
    held = read_project(write_project(tmp / "d", sources))[0]
    assert held.license_name != name
    return project_graph(replace(held, license_name=name))


@pytest.mark.parametrize(
    ("name", "text", "beside"),
    [
        ("Zlib", "MIT", ["MIT", "ISC"]),
        ("ISC", "MIT", ["MIT"]),
        ("MIT", "MIT License", ["ISC"]),
        ("Zlib", MIT_TEXT.decode(), ["MIT", "ISC"]),
    ],
    ids=["another", "of-a-classifier", "of-the-value-read", "of-a-text"],
)
def test_what_a_caller_declares_has_no_rule(
    name: str, text: str, beside: list[str], tmp_path: Path
) -> None:
    """The order of sources chose the licence read, not the caller's."""
    agrees = () if "ISC" in beside and name == "Zlib" else ("pyproject.toml",)
    matched = "\n" in text
    case = Case(
        lambda tmp: _given(tmp, text, name),
        sorted(["Apache-2.0", name]),
        [],
        differ(
            Side(
                name, cm.COEXISTING, DECLARED, "caller", cm.SBOM_AUTHOR, agrees=agrees
            ),
            stands("Apache-2.0", "LICENSE"),
            *(
                passed(one, "pyproject.toml", matched=matched and one == "MIT")
                for one in beside
            ),
            grades=graded(name, "Apache-2.0"),
        ),
    )
    lacks = lacking(case, tmp_path)
    assert not lacks, "\n".join(lacks)


def _manifest(label: str) -> cm.SourceRef:
    return cm.SourceRef(label=label, kind=cm.KIND_MANIFEST, location="license")


def _in_both(first: ConflictCandidate) -> tuple[UntypedConflict, ...]:
    """Two conflicts a library caller records, *first* kept in each."""
    others: list[ConflictCandidate] = [
        {"value": value, "role": "declared", "source": words_entry("license", words)}
        for value, words in (("ISC", "my notes"), ("Zlib", "a mail"))
    ]
    return tuple(UntypedConflict((first, other)) for other in others)


@pytest.mark.parametrize("value", ["MIT", "0BSD"], ids=["as-read", "another"])
def test_a_side_of_two_conflicts_is_told_once(value: str, tmp_path: Path) -> None:
    """The one kept in both is no source that agrees, and gave way to none."""
    held = read_project(write_project(tmp_path, Sources(expression("MIT"))))[0]
    entry = (
        held.provenance["license"]
        if value == "MIT"
        else words_entry("license", "my tool")
    )
    conflicts = _in_both({"value": value, "role": "declared", "source": entry})
    graph = project_graph(replace(held, field_conflicts={"license": conflicts}))
    ((_, record),) = licence_records(graph, main_package(graph))
    assert [
        (one["value"], one["status"], one["kind"], one.get("note"), "agrees" in one)
        for one in record["candidate"]
    ] == [
        ("MIT", cm.SELECTED, cm.KIND_MANIFEST, None, False),
        ("ISC", cm.PASSED_OVER, cm.KIND_CALLER, "my notes", False),
        ("Zlib", cm.PASSED_OVER, cm.KIND_CALLER, "a mail", False),
    ]


def test_a_typed_side_no_statement_carries_keeps_its_claim() -> None:
    """Its source is the one its claim names, not a library caller."""
    mit, isc = (
        ConflictSide(value, ClaimEntry.of((stated_claim("license", _manifest(label)),)))
        for value, label in (("MIT", "a.toml"), ("ISC", "b.toml"))
    )
    held = ProjectMetadata("demo", "1", license_name="MIT")
    held.provenance["license"] = mit.entry
    held.field_conflicts["license"] = (source_order_conflict("license", mit, isc),)
    graph = project_graph(held)
    ((_, record),) = licence_records(graph, main_package(graph))
    assert [
        (one["value"], one["source"], one["kind"], "agrees" in one)
        for one in record["candidate"]
    ] == [
        ("MIT", "a.toml", cm.KIND_MANIFEST, False),
        ("ISC", "b.toml", cm.KIND_MANIFEST, False),
    ]


def test_a_licence_passed_over_has_no_ref(tmp_path: Path) -> None:
    """Also when a library caller concludes it: only that candidate stands."""
    sources = Sources(licence_text("Zlib") + f'classifiers = ["{TROVE}MIT License"]\n')
    held = read_project(write_project(tmp_path, sources))[0]
    graph = project_graph(replace(held, license_concluded="MIT"))
    ((_, record),) = licence_records(graph, main_package(graph))
    stand = [("MIT", cm.SELECTED), ("Zlib", cm.SELECTED), ("MIT", cm.PASSED_OVER)]
    assert [(c["value"], c["status"]) for c in record["candidate"]] == stand
    assert ["ref" in one for one in record["candidate"]] == [True, True, False]
