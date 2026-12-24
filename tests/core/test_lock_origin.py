# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the typed lock origin (:mod:`pitloom.core.lock_origin`) and
the document id it seeds: each lock route keeps its id, and the wording of
the provenance string is no id input.

See also: tests/core/test_models.py (the ids pinned on the seed text, and
the pylock.toml and poetry.lock routes).
"""

import json
from pathlib import Path

import pytest

from pitloom.assemble import project_document_id
from pitloom.core import claim as cm
from pitloom.core import project as project_module
from pitloom.core.internal_error import InternalError
from pitloom.core.lock_origin import (
    LockOrigin,
    lock_claim,
    lock_outcomes,
    lock_provenance,
    lock_seed_text,
)
from pitloom.core.project import ProjectMetadata, merge_project_metadata
from pitloom.extract.project import read_project

pytestmark = pytest.mark.platform

_PROJECT = '[project]\nname = "demo"\nversion = "1.0.0"\n'
_POETRY_PROJECT = '[tool.poetry]\nname = "demo"\nversion = "1.0.0"\n'
_UV_LOCK = (
    'version = 1\nrevision = 1\nrequires-python = ">=3.10"\n'
    '[[package]]\nname = "demo"\nversion = "1.0.0"\n'
    'source = { editable = "." }\n'
    'dependencies = [{ name = "requests" }]\n\n'
    '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
    'source = { registry = "https://pypi.org/simple" }\n'
)
_PDM_LOCK = (
    '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
    'groups = ["default"]\n[metadata]\nlock_version = "4.5.1"\n'
)
_PIPFILE_LOCK = json.dumps(
    {"_meta": {"pipfile-spec": 6}, "default": {"requests": {"version": "==2.31.0"}}}
)
_POETRY_LOCK = (
    '[[package]]\nname = "requests"\nversion = "2.31.0"\ngroups = ["main"]\n'
    '[metadata]\nlock-version = "2.1"\n'
)

#: (id, files of the project, the origin its reader records, today's id).
_ROUTES = [
    (
        "uv",
        {"pyproject.toml": _PROJECT, "uv.lock": _UV_LOCK},
        LockOrigin("uv.lock", "resolved_lockfile"),
        "https://spdx.org/spdxdocs/demo-3ed4d0cf-033c-5718-a6ac-0a53528fe7ee",
    ),
    (
        "pdm",
        {"pyproject.toml": _PROJECT, "pdm.lock": _PDM_LOCK},
        LockOrigin("pdm.lock", "resolved_lockfile"),
        "https://spdx.org/spdxdocs/demo-588c2071-b5a0-5883-8de3-52c57bb46b22",
    ),
    (
        "pipfile",
        {"pyproject.toml": _PROJECT, "Pipfile.lock": _PIPFILE_LOCK},
        LockOrigin("Pipfile.lock", "resolved_lockfile"),
        "https://spdx.org/spdxdocs/demo-50cac38e-f151-5cb3-a617-6e4cc775d2d4",
    ),
    (
        "requirements",
        {"pyproject.toml": _PROJECT, "requirements.txt": "requests==2.31.0\n"},
        LockOrigin("requirements.txt", "pinned_requirements"),
        "https://spdx.org/spdxdocs/demo-f154939d-ad63-5c6c-b3a5-1ee96752cde5",
    ),
    (
        "supersedes",
        {
            "pyproject.toml": _POETRY_PROJECT,
            "poetry.lock": _POETRY_LOCK,
            "uv.lock": _UV_LOCK,
        },
        LockOrigin("uv.lock", "resolved_lockfile", "poetry.lock"),
        "https://spdx.org/spdxdocs/demo-32d2192f-7005-5339-8565-243b894357bc",
    ),
]
_ROUTE_PARAMS = [pytest.param(*route[1:], id=route[0]) for route in _ROUTES]


def _write(root: Path, files: dict[str, str]) -> Path:
    root.mkdir()
    # write_bytes: the id covers file digests, so no CRLF on Windows.
    for name, text in files.items():
        (root / name).write_bytes(text.encode())
    return root


@pytest.mark.parametrize(
    ("origin", "text"),
    [
        (
            LockOrigin("pylock.toml", "resolved_lockfile"),
            "Source: pylock.toml | Method: resolved_lockfile",
        ),
        (
            LockOrigin("requirements.txt", "pinned_requirements"),
            "Source: requirements.txt | Method: pinned_requirements",
        ),
        (
            LockOrigin("uv.lock", "resolved_lockfile", "poetry.lock"),
            "Source: uv.lock | Method: resolved_lockfile"
            " | Note: supersedes poetry.lock",
        ),
    ],
)
def test_lock_seed_text_is_frozen(origin: LockOrigin, text: str) -> None:
    """The seed text, as literals: an id input, changed only as a deliberate
    id break. The provenance entry is the claim form, so it differs."""
    assert lock_seed_text(origin) == text
    assert lock_provenance(origin) != text


@pytest.mark.parametrize(
    ("origin", "text"),
    [
        (
            LockOrigin("pylock.toml", "resolved_lockfile"),
            "Source: pylock.toml | Kind: lock-file | Asserter: originator"
            " | Basis: declared",
        ),
        (
            LockOrigin("requirements.txt", "pinned_requirements"),
            "Source: requirements.txt | Kind: pin-file | Asserter: originator"
            " | Basis: declared",
        ),
        (
            LockOrigin("uv.lock", "resolved_lockfile", "poetry.lock", ("x",)),
            "Source: uv.lock | Kind: lock-file | Asserter: originator"
            " | Basis: declared | Note: supersedes poetry.lock",
        ),
    ],
)
def test_lock_provenance_is_the_claim_form(origin: LockOrigin, text: str) -> None:
    assert lock_provenance(origin) == text


def test_the_unsupported_entries_are_partial_outcomes_and_no_id_input() -> None:
    """Each entry Pitloom does not support is one ``partial`` outcome, in
    order; none for none. They seed no id."""
    origin = LockOrigin("uv.lock", "resolved_lockfile", None, ("a", "b"))
    outcomes = lock_outcomes(origin)
    assert [cm.outcome_string(o) for o in outcomes] == [
        f"Source: uv.lock | Kind: lock-file | Outcome: partial"
        f" | Reason: entry-unsupported | Reason-Class: unable | Note: {name}"
        for name in ("a", "b")
    ]
    assert not lock_outcomes(origin._replace(unsupported=()))
    assert lock_seed_text(origin) == lock_seed_text(origin._replace(unsupported=()))
    metadata = ProjectMetadata(name="demo")
    metadata.record_lock_origin(origin)
    assert metadata.lock_source_outcomes() == outcomes
    metadata.provenance["locked_dependencies"] = "Source: my lock"
    assert not metadata.lock_source_outcomes()


@pytest.mark.parametrize(("files", "origin", "expected"), _ROUTE_PARAMS)
def test_document_id_pinned_through_each_lock_reader(
    tmp_path: Path, files: dict[str, str], origin: LockOrigin, expected: str
) -> None:
    """Each real lock reader records its origin and yields today's id."""
    root = _write(tmp_path / "proj", files)
    metadata, _config, _path = read_project(root)
    assert metadata.locked_dependencies_origin == origin
    assert metadata.provenance["locked_dependencies"] == lock_provenance(origin)
    assert project_document_id(root) == expected


@pytest.mark.parametrize(("files", "origin", "expected"), _ROUTE_PARAMS)
def test_rewording_the_provenance_keeps_the_document_id(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    files: dict[str, str],
    origin: LockOrigin,
    expected: str,
) -> None:
    """The provenance string a reader writes is no id input."""
    monkeypatch.setattr(
        project_module,
        "lock_provenance",
        lambda origin: f"Source: {origin.source} | Technique: lock, reworded",
    )
    root = _write(tmp_path / "proj", files)
    metadata, _config, _path = read_project(root)
    # Not vacuous: the text did change.
    assert metadata.provenance["locked_dependencies"] != lock_provenance(origin)
    assert project_document_id(root) == expected


def test_seed_of_a_caller_built_metadata_is_its_provenance_string() -> None:
    """Without an origin the provenance string seeds as given; a recorded
    origin seeds while its string is the one recorded with it."""
    by_hand = ProjectMetadata(
        name="demo", provenance={"locked_dependencies": "Source: my lock"}
    )
    assert by_hand.locked_dependencies_seed() == "Source: my lock"
    assert ProjectMetadata(name="demo").locked_dependencies_seed() is None

    origin = LockOrigin("uv.lock", "resolved_lockfile")
    by_hand.record_lock_origin(origin)
    assert by_hand.locked_dependencies_seed() == lock_seed_text(origin)


@pytest.mark.parametrize("later", ["Source: my lock", "", None])
def test_a_string_set_after_the_origin_seeds_in_its_place(
    later: str | None,
) -> None:
    """A provenance string a caller set, emptied or removed after a reader
    recorded the origin is the newer statement: it seeds the id as given
    (removed: no seed), not the origin."""
    metadata = ProjectMetadata(name="demo", locked_dependencies=["idna==3.7"])
    origin = LockOrigin("uv.lock", "resolved_lockfile")
    metadata.record_lock_origin(origin)
    if later is None:
        del metadata.provenance["locked_dependencies"]
    else:
        metadata.provenance["locked_dependencies"] = later
    assert metadata.locked_dependencies_seed() == later


def test_merge_keeps_the_origin_with_its_provenance() -> None:
    """The origin follows ``provenance["locked_dependencies"]``: a primary
    that declares the lock by hand is not given the secondary's origin, and
    a primary with no lock takes the secondary's."""
    read = ProjectMetadata(name="demo", locked_dependencies=["idna==3.7"])
    read.record_lock_origin(LockOrigin("uv.lock", "resolved_lockfile"))
    by_hand = ProjectMetadata(
        name="demo", provenance={"locked_dependencies": "Source: my lock"}
    )

    kept = merge_project_metadata(by_hand, read)
    assert kept.locked_dependencies_origin is None
    assert kept.locked_dependencies_seed() == "Source: my lock"

    filled = merge_project_metadata(ProjectMetadata(name="demo"), read)
    assert filled.locked_dependencies_origin == read.locked_dependencies_origin
    assert filled.locked_dependencies_seed() == read.locked_dependencies_seed()


@pytest.mark.parametrize(("files", "origin", "expected"), _ROUTE_PARAMS)
def test_each_lock_reader_gives_the_claims_facets(
    tmp_path: Path, files: dict[str, str], origin: LockOrigin, expected: str
) -> None:
    """The claim behind ``locked_dependencies``, through each real reader:
    the project's own statement (``originator``, ``declared``), read, no
    technique or rule; ``pin-file`` for ``requirements.txt``; the note of
    a lock that replaced another."""
    del expected
    metadata, _config, _path = read_project(_write(tmp_path / "proj", files))
    recorded = metadata.locked_dependencies_origin
    assert recorded == origin
    claim = lock_claim(recorded)
    pin = origin.source == "requirements.txt"
    kind: cm.SourceKind = cm.KIND_PIN_FILE if pin else cm.KIND_LOCK_FILE
    assert claim == cm.Claim(
        field="locked_dependencies",
        source=cm.SourceRef(label=origin.source, kind=kind),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        note=None if origin.supersedes is None else "supersedes poetry.lock",
    )
    assert cm.effective_method(claim.asserter, claim.method) == cm.READ


def test_a_lock_origin_of_no_known_method_is_an_internal_error() -> None:
    with pytest.raises(InternalError, match="no known method"):
        lock_claim(LockOrigin("uv.lock", "resolved"))
