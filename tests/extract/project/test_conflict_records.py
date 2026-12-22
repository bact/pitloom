# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each site that records a project-metadata conflict holds for it:
``setup.py`` against ``setup.cfg``
(:mod:`pitloom.extract.project._setuptools_conflicts`) and the static
metadata against in-tree installed metadata
(:mod:`pitloom.extract.project._installed_reconcile`).

See also: ``tests/core/test_field_conflict.py`` (the record and its
``conflict/1`` candidates),
``tests/extract/project/test_conflict_records_installed.py`` (the
installed site's own cases),
``tests/extract/project/_conflict_record_support.py`` (the shared
checks).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.creation import CreationMetadata
from pitloom.core.field_conflict import (
    UntypedConflict,
    conflict_candidates,
)
from pitloom.extract.project import read_project
from pitloom.extract.project.setuptools import read_setuptools
from tests.extract.project._conflict_record_support import (
    HOSTILE,
    HOSTILE_LINES,
    labels,
    the_record,
)
from tests.extract.project.test_setuptools_merge import write_project

pytestmark = pytest.mark.platform

_FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "projects"


@pytest.mark.parametrize(
    ("key", "cfg", "py"),
    [
        ("name", "c", "p"),
        ("version", "1.0", "2.0"),
        ("version", HOSTILE, "2.0"),
        ("version", "1.0", HOSTILE_LINES),
        ("version", "1.0", "unknown"),  # the placeholder word is upper case
    ],
    ids=["name", "version", "cfg-hostile", "py-hostile", "version-lower-case"],
)
def test_setup_py_over_setup_cfg_is_a_typed_record(
    key: str, cfg: str, py: str, tmp_path: Path
) -> None:
    """``setup.py``'s value is ``selected``, ``setup.cfg``'s
    ``passed-over``, each with the facets of its claim and its value as
    read; ``conflict/1`` lists the two, the winner first."""
    name = "" if key == "name" else "name = p\n"
    write_project(tmp_path, f"[metadata]\n{name}{key} = {cfg}\n", f"{key}={py!r}")
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    record = the_record(metadata.field_conflicts[key])
    assert record.field == key
    assert labels(record) == [(py, "setup.py"), (cfg, "setup.cfg")]
    winner, loser = record.candidates
    assert (winner.asserter, winner.basis) == ("originator", "declared")
    assert (winner.method, winner.technique) == ("parsed", "call-keyword")
    assert (loser.method, loser.technique) == (None, None)
    assert conflict_candidates(metadata.field_conflicts[key]) == [
        {"value": py, "role": "declared", "source": metadata.provenance[key]},
        {
            "value": cfg,
            "role": "declared",
            "source": "Source: setup.cfg | Kind: manifest | "
            f"Location: metadata.{key} | Asserter: originator | Basis: declared",
        },
    ]


@pytest.mark.parametrize(
    ("key", "cfg", "py"),
    [
        ("name", "My_Pkg", "my-pkg"),  # PEP 503
        ("version", "1.0.0", "1.0"),  # PEP 440
        ("version", "", "2.0"),  # empty but present: setup.cfg states none
        ("version", "1.0", ""),  # not given: setup.cfg's is kept
        ("version", "1.0", " "),  # blank: absent, no candidate (step 8 Q16)
        ("license", "UNKNOWN", "MIT"),  # a placeholder is no candidate
        ("license", "mit", "MIT"),
    ],
    ids=[
        "name-pep503",
        "version-pep440",
        "cfg-empty",
        "py-empty",
        "py-blank",
        "weak",
        "same-id",
    ],
)
def test_setuptools_values_that_agree_record_nothing(
    key: str, cfg: str, py: str, tmp_path: Path
) -> None:
    name = "" if key == "name" else "name = p\n"
    write_project(tmp_path, f"[metadata]\n{name}{key} = {cfg}\n", f"{key}={py!r}")
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    assert cfg != py  # the two files do differ as written
    assert not metadata.field_conflicts


@pytest.mark.parametrize(
    ("cfg", "py", "kept"),
    [
        ("license = Apache-2.0", "license='MIT'", ["MIT", "Apache-2.0"]),
        (
            "license = Apache-2.0",
            "classifiers=['License :: OSI Approved :: MIT License']",
            ["Apache-2.0", "MIT License"],
        ),
    ],
    ids=["py-kept", "cfg-kept"],
)
def test_a_setuptools_licence_conflict_is_left_untyped(
    cfg: str, py: str, kept: list[str], tmp_path: Path
) -> None:
    """A licence's conflict is held as ``conflict/1`` writes it, the one
    kept first, whichever file states it."""
    write_project(tmp_path, f"[metadata]\nname = p\n{cfg}\n", py)
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    (held,) = metadata.field_conflicts["license"]
    assert isinstance(held, UntypedConflict)
    assert [candidate["value"] for candidate in held.candidates] == kept
    assert held.candidates[0]["source"] == metadata.provenance["license"]


@pytest.mark.parametrize(
    ("cfg", "py", "kept"),
    [
        ("version = 1.0.0", "'UNKNOWN'", "1.0.0"),
        ("version = UNKNOWN", "'1.0.0'", "1.0.0"),  # the other side
        # alone: no version (ruled 2026-12-09, Q15 a "A")
        ("", "'UNKNOWN'", None),
        ("version = UNKNOWN", None, None),
        ("version = UNKNOWN", "'UNKNOWN'", None),
        ("version = 1.0.0", "' UNKNOWN '", "1.0.0"),
        ("version = UNKNOWN", "'0.0.0'", "0.0.0"),  # 0.0.0 is a version
        ("version = 0.0.0", "'UNKNOWN'", "0.0.0"),
        ("version = attr: p.__version__", "'1.0.0'", "1.0.0"),  # resolved
    ],
    ids=[
        "py",
        "cfg",
        "py-alone",
        "cfg-alone",
        "both",
        "spaces",
        "cfg-zero",
        "py-zero",
        "cfg-attr",
    ],
)
def test_a_placeholder_version_gives_way_with_no_record(
    cfg: str, py: str | None, kept: str | None, tmp_path: Path
) -> None:
    """``UNKNOWN`` is no candidate (ruled 2026-12-09, step 8 Q15 C): the
    other file's version is written, no conflict is held, and alone it is
    no version and no claim."""
    keyword = "" if py is None else f"version={py}"
    write_project(tmp_path, f"[metadata]\nname = p\n{cfg}\n", keyword)
    (tmp_path / "p.py").write_bytes(b"__version__ = 'UNKNOWN'\n")
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    assert metadata.version == kept
    assert ("version" in metadata.provenance) == (kept is not None)
    assert not metadata.field_conflicts


def test_the_installed_fixture_holds_a_typed_record() -> None:
    metadata = read_project(_FIXTURES / "installed-metadata-conflict", quiet=True)[0]
    record = the_record(metadata.field_conflicts["version"])
    assert labels(record) == [("1.0.0", "pyproject.toml"), ("1.0.1", "PKG-INFO")]
    assert [candidate.source for candidate in record.candidates][1] == cm.SourceRef(
        label="PKG-INFO",
        kind="core-metadata",
        location="Version",
        container="sampleproject_installed_conflict.egg-info",
    )


def test_the_setuptools_fixture_holds_two_typed_records_and_the_licence() -> None:
    metadata = read_project(_FIXTURES / "setuptools-conflict", quiet=True)[0]
    assert list(metadata.field_conflicts) == ["name", "version", "license"]
    assert labels(the_record(metadata.field_conflicts["name"])) == [
        ("sampleproject-setuptools-conflict", "setup.py"),
        ("sampleproject-setuptools-conflict-cfg", "setup.cfg"),
    ]
    assert labels(the_record(metadata.field_conflicts["version"])) == [
        ("2.0.0", "setup.py"),
        ("1.0.0", "setup.cfg"),
    ]
    (licence,) = metadata.field_conflicts["license"]
    assert isinstance(licence, UntypedConflict)


def test_three_sources_of_a_version_are_one_record() -> None:
    """``setup.py``, ``setup.cfg`` and the in-tree ``.egg-info`` each state
    another version: one record, ``setup.py``'s the one winner, the two
    others ``passed-over`` in the order met. The licence's two conflicts
    stay two, untyped."""
    fixture = _FIXTURES / "setuptools-installed-conflict"
    metadata = read_project(fixture, quiet=True)[0]
    assert metadata.version == "2.0.0"
    record = the_record(metadata.field_conflicts["version"])
    assert labels(record) == [
        ("2.0.0", "setup.py"),
        ("1.0.0", "setup.cfg"),
        ("3.0.0", "PKG-INFO"),
    ]
    licences = metadata.field_conflicts["license"]
    assert [type(found) for found in licences] == [UntypedConflict] * 2
    assert [c["value"] for c in conflict_candidates(licences)] == [
        "Apache-2.0",
        "MIT",
        "BSD-3-Clause",
    ]


def _conflict_statements(sbom: str) -> dict[str, list[tuple[str, str]]]:
    """``field -> (value, source)`` of each candidate, for every conflict
    Annotation of *sbom*; each candidate is ``declared``."""
    found: dict[str, list[tuple[str, str]]] = {}
    for element in json.loads(sbom)["@graph"]:
        statement = json.loads(element.get("statement", "{}"))
        if statement.get("kind") != "conflict":
            continue
        assert statement["schema"].endswith("/provenance/conflict/1")
        assert {c["role"] for c in statement["candidates"]} == {"declared"}
        assert statement["field"] not in found  # one Annotation per field
        found[statement["field"]] = [
            (c["value"], c["source"]) for c in statement["candidates"]
        ]
    return found


_PY_CLAIM = (
    "Source: setup.py | Kind: manifest | Location: %s | Asserter: originator | "
    "Method: parsed | Technique: call-keyword | Basis: declared"
)
_CFG_CLAIM = (
    "Source: setup.cfg | Kind: manifest | Location: metadata.%s | "
    "Asserter: originator | Basis: declared"
)
_PY_LICENCE = "Source: setup.py | Field: setup(license=...)"
_CFG_LICENCE = "Source: setup.cfg | Field: metadata.license"
_EGG_INFO = "sampleproject_setuptools_installed_conflict.egg-info"


def test_the_sbom_writes_each_conflict_as_before() -> None:
    """The ``conflict/1`` statement of every conflict held, typed or not,
    of one comparison or two: the candidates, their order and their
    ``source`` text, the same in a second run."""
    created = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
    one = _FIXTURES / "setuptools-conflict"
    two = _FIXTURES / "setuptools-installed-conflict"
    sbom = generate_project_sbom(two, creation_metadata=created)
    assert sbom == generate_project_sbom(two, creation_metadata=created)
    assert _conflict_statements(sbom) == {
        "version": [
            ("2.0.0", _PY_CLAIM % "version"),
            ("1.0.0", _CFG_CLAIM % "version"),
            (
                "3.0.0",
                "Source: PKG-INFO | Kind: core-metadata | Location: Version | "
                f"Container: {_EGG_INFO} | Asserter: originator | Basis: declared",
            ),
        ],
        "license": [
            ("Apache-2.0", _PY_LICENCE),
            ("MIT", _CFG_LICENCE),
            ("BSD-3-Clause", f"Source: {_EGG_INFO} | File: PKG-INFO"),
        ],
    }
    assert _conflict_statements(
        generate_project_sbom(one, creation_metadata=created)
    ) == {
        "name": [
            ("sampleproject-setuptools-conflict", _PY_CLAIM % "name"),
            ("sampleproject-setuptools-conflict-cfg", _CFG_CLAIM % "name"),
        ],
        "version": [
            ("2.0.0", _PY_CLAIM % "version"),
            ("1.0.0", _CFG_CLAIM % "version"),
        ],
        "license": [("Apache-2.0", _PY_LICENCE), ("MIT", _CFG_LICENCE)],
    }
