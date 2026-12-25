# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift-guard: the ``Reason`` table of ``docs/metadata-provenance-reasons.md``
against the reason registry, and its ``Setting`` column against the run
record's settings.

The registered reasons fall in three named sets: written by this version
(each has a row), registered but not written with a row (marked so on the
page), registered but not written without a row. A reason moving between
the sets, or a new one, fails here until the page and the sets agree.

See also: :mod:`tests.test_provenance_method_rows` (the ``method`` table).
"""

from __future__ import annotations

import re

import pytest

import pitloom.core.claim as cm
from pitloom.core.run_settings import RUN_SETTING_NAMES
from tests._docs_scan import REPO_ROOT

_PAGE = REPO_ROOT / "docs" / "metadata-provenance-reasons.md"
_HEADER = "| `Reason` | Setting | Meaning |"
_WORD = re.compile(r"`([a-z_-]+)`")
_MARK = "Registered; not written by this version."

#: Reasons this version writes: each has a row.
WRITTEN: frozenset[str] = frozenset(
    {
        "over-dataset-hash-size",  # a loom dataset over its cap
        "over-size-number-limit",  # a number over 2**53-1
        "over-model-extract-size",  # a wheel's model over its cap
        "over-reader-model-limit",  # a reader's whole-file limit
        "over-reader-field-limit",  # a reader's one-field limit
        "source-malformed",  # a model read that failed: broken file
        "format-unsupported",  # a model version the reader lacks; uncounted
        "weights-undecoded",  # a Core ML ML Program's compressed weights
        "tool-incompatible",  # a library that answers otherwise
        "tool-missing",  # a format's library or LicenseID's data absent
        "reader-not-run",  # model_reader safe-only
        "no-reader",  # a recognised model format with no reader
        "not-cached",  # a kit compare whose base model is not cached
        "tool-failed",  # a kit run that did not finish properly
        "tool-not-applicable",  # a kit run that cannot be of the model
        "over-hub-timeout",  # a Hub request past its time limit
        "over-hub-fetch-limit",  # a Hub file or lookup over a cap
        "over-license-file-limit",  # a licence file over a cap
        "outside-project",  # a licence file outside the project
        "access-denied",  # Hub or authors-file HTTP 401 or 403
        "address-refused",  # a Hub download address refused
        "entry-unsupported",  # a lock entry Pitloom does not support
        "file-unreadable",  # the system refused the read
        "dir-unlistable",  # the system refused the listing
        "download-network-failed",  # a Hub or authors-file request failed
        "download-timeout",  # an authors file past its time limit
        "lfs-pointer",  # a Core ML model file or a licence file not fetched
    }
)
#: Registered, not written, kept in the table with :data:`_MARK`.
UNWRITTEN_LISTED: frozenset[str] = frozenset()
#: Registered, not written, and not in the table.
UNWRITTEN_UNLISTED: frozenset[str] = frozenset()
#: The claim-package constant of each unwritten reason: a message code
#: shares the spelling of some, so the constant is what a writer imports.
_CONSTANTS: dict[str, str] = {}


def _rows() -> list[tuple[str, str, str]]:
    """The (reason, setting, meaning) cells of each row of the table."""
    text = _PAGE.read_text(encoding="utf-8")
    body = text.split(_HEADER, 1)[1].split("\n\n", 1)[0]
    rows = [line.split("|") for line in body.splitlines()[2:]]
    return [(row[1], row[2], row[3]) for row in rows]


def _reasons(marked: bool) -> set[str]:
    return {
        w
        for reason, _, meaning in _rows()
        if (_MARK in meaning) is marked
        for w in _WORD.findall(reason)
    }


def test_sets_cover_the_registry_once() -> None:
    sets = (WRITTEN, UNWRITTEN_LISTED, UNWRITTEN_UNLISTED)
    assert sum(len(s) for s in sets) == len(cm.VOCABULARIES["reason"])
    assert set().union(*sets) == set(cm.VOCABULARIES["reason"])


def test_written_reasons_have_unmarked_rows() -> None:
    assert len(_rows()) >= 10  # not vacuous: the header was found
    assert _reasons(marked=False) == WRITTEN


def test_unwritten_listed_reasons_are_marked() -> None:
    assert _reasons(marked=True) == UNWRITTEN_LISTED


def test_every_setting_is_a_run_setting() -> None:
    settings = {w for _, setting, _ in _rows() for w in _WORD.findall(setting)}
    assert settings  # not vacuous
    assert not settings - set(RUN_SETTING_NAMES)


@pytest.mark.parametrize("reason", sorted(_CONSTANTS))
def test_unwritten_reason_has_no_writer(reason: str) -> None:
    """No module outside the claim package names the reason's constant."""
    assert reason in UNWRITTEN_LISTED | UNWRITTEN_UNLISTED
    src = REPO_ROOT / "src" / "pitloom"
    claim = src / "core" / "claim"
    found = [
        path.relative_to(src).as_posix()
        for path in sorted(src.rglob("*.py"))
        if claim not in path.parents
        and _CONSTANTS[reason] in path.read_text(encoding="utf-8")
    ]
    assert not found
