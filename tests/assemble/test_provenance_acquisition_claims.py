# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The acquisition record of a download (the PyPI address route), through
the real writer: the entries in the claim form, literal, and what the
run record keeps of the address asked for.

See also: test_generate_pypi_provenance.py (the record through a
download), tests/core/test_legacy_entry.py (the printer).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest

from pitloom.assemble.spdx3.provenance_acquisition import (
    acquisition_provenance,
    asked_of,
    yanked_text,
)
from pitloom.core import claim as cm
from pitloom.core.acquisition import Acquisition
from pitloom.core.hash_comments import ARCHIVE_HASH_COMMENT
from pitloom.core.internal_error import InternalError
from pitloom.core.run_settings import RUN_RECORD_TEXT_MAX

_API = "PyPI JSON API"
_FILE = "demo-1.0.0-py3-none-any.whl"
_PAGE = "https://pypi.org/project/demo/1.0.0/"
_ASKED = "https://pypi.org/project/Demo/1.0/"
_URL = "https://files.pythonhosted.org/x/" + _FILE
_SOURCE = f"Source: {_API} | Kind: registry"
_HUB_SAYS = " | Asserter: other-party | Basis: declared"
_VERSION = (
    f"{_SOURCE} | Location: #/info/version | Asserter: originator | Basis: declared"
)
#: Text that would forge a segment and a line if written raw.
_HOSTILE = "x | Basis: measured\nSource: y\x07"


def _acquisition(**changes: Any) -> Acquisition:
    values: dict[str, Any] = {
        "index": "PyPI",
        "project_url": _PAGE,
        "file_url": _URL,
        "filename": _FILE,
        "version": "1.0.0",
        "sha256": "a" * 64,
        "declared_sha256": "a" * 64,
        "declared_by": _API,
        "requested_version": "1.0.0",
        **changes,
    }
    return Acquisition(**values)


def _named(typed: str) -> dict[str, str]:
    """The project's name as the index was asked (``demo``) and as typed."""
    return {"name": "demo", "requested_name": typed}


@pytest.mark.parametrize(
    ("changes", "entry"),
    [
        ({}, _SOURCE + _HUB_SAYS),
        ({"url_index": 0}, f"{_SOURCE} | Location: #/urls/0/url{_HUB_SAYS}"),
        (
            {"url_index": 3, "chosen_by": "running-environment"},
            f"{_SOURCE} | Location: #/urls/3/url{_HUB_SAYS}",
        ),
        (
            {"chosen_by": "running-environment", "compatible_skipped": 0},
            _SOURCE + _HUB_SAYS,
        ),
        ({"compatible_skipped": 2}, _SOURCE + _HUB_SAYS),
        (
            {"chosen_by": "running-environment", "compatible_skipped": 1},
            _SOURCE + _HUB_SAYS + " | Rule: running-environment",
        ),
    ],
    ids=[
        "no-place",
        "first-file",
        "picked-none-count",
        "picked-alone",
        "no-word",
        "picked-among-several",
    ],
)
def test_the_download_location_entry(changes: dict[str, Any], entry: str) -> None:
    """The index's own record of the file's URL, at the file's place in its
    answer when known; the rule only for a wheel picked for the running
    environment with another compatible wheel passed over."""
    record = acquisition_provenance(_acquisition(**changes))
    assert record["download_url"] == entry


@pytest.mark.parametrize(
    ("requested", "entry"),
    [
        (None, _VERSION + " | Rule: latest"),
        ("1.0.0", _VERSION),
        ("1.0", _VERSION),
        ("", _VERSION),
    ],
    ids=["none-named", "named", "respelled", "empty"],
)
def test_the_version_entry(requested: str | None, entry: str) -> None:
    """The uploader's version as the index relays it; the rule only when
    the address named no release (an empty one is a named one)."""
    record = acquisition_provenance(_acquisition(requested_version=requested))
    assert record["version"] == entry


@pytest.mark.parametrize(
    ("status", "last"), [("yanked", ["source_info"]), ("other", [])]
)
def test_the_entries_are_in_a_fixed_order(status: str, last: list[str]) -> None:
    """Whatever the download: no entry for the release page, a pre-release
    status, a wheel's tags or the wheels passed over; a last one for a yanked
    file."""
    record = acquisition_provenance(
        _acquisition(
            status=("prerelease", status),
            yanked_reason="broken",
            tags=("py3-none-any",),
            compatible_skipped=2,
            chosen_by="running-environment",
        )
    )
    assert list(record) == ["download_url", "version", "verified_using", *last]
    for field, entry in record.items():
        assert isinstance(entry, cm.ClaimText), field
        for line in entry.split("\n"):
            parsed = cm.parse_claim_string(line, field=field)
            assert not parsed.problems, field
            assert not cm.claim_problems(parsed.claim), field


def test_the_sentence_names_the_index_of_the_yanked_file() -> None:
    yanked = _acquisition(index="Other", status=("yanked",), yanked_reason=" a\n b")
    assert yanked_text(yanked) == f"Other lists {_FILE} as yanked: a b"
    assert yanked_text(_acquisition(yanked_reason="a")) is None


@pytest.mark.parametrize(
    ("place", "location"),
    [(None, ""), (3, " | Location: #/urls/3/digests/sha256")],
    ids=["no-place", "placed"],
)
def test_the_hash_entry(place: int | None, location: str) -> None:
    """The digest Pitloom measured, naming the index that agrees; then the
    index's own, at the file's place in its answer when known."""
    record = acquisition_provenance(_acquisition(url_index=place))
    digest = "Value: sha256:" + "a" * 64
    assert record["verified_using"].split("\n") == [
        f"Source: {_FILE} | Kind: artifact-content | Asserter: sbom-tool"
        " | Method: derived | Technique: content-hash | Basis: measured"
        f" | Agrees: {_API} | {digest} | Note: {ARCHIVE_HASH_COMMENT}",
        f"{_SOURCE}{location} | Asserter: other-party | Basis: detected | {digest}",
    ]


@pytest.mark.parametrize(
    "field",
    [
        "declared_by",
        "filename",
        "file_url",
        "project_url",
        "version",
        "yanked_reason",
        "requested_version",
        "requested_url",
    ],
)
def test_text_from_the_index_cannot_add_a_segment(field: str) -> None:
    """Only the index's label and the file's name are text of the record; a
    pipe, a newline or a control character in one adds no segment and no
    line."""
    benign = acquisition_provenance(_acquisition())
    hostile = acquisition_provenance(_acquisition(**{field: _HOSTILE}))
    assert set(hostile) == set(benign)
    for name, entry in hostile.items():
        assert entry.count("\n") == benign[name].count("\n"), name
        assert "\x07" not in entry, name
        assert entry.count(" | ") == benign[name].count(" | "), name
        holds_it = field == "declared_by" or (field, name) == (
            "filename",
            "verified_using",
        )
        assert (entry != benign[name]) is holds_it, name
    if field == "declared_by":
        assert hostile["version"].startswith(
            "Source: x \\u007c Basis: measured\\u000aSource: y\\u0007"
            " | Kind: registry | "
        )


@pytest.mark.parametrize(
    ("changes", "asked"),
    [
        ({"requested_url": None, "requested_version": "1.0"}, None),
        ({"requested_url": _PAGE, "requested_version": None}, None),
        ({"requested_url": _PAGE, "requested_version": "1.0.0"}, None),
        (
            {"requested_url": "https://pypi.org/project/demo/1.0/"},
            {"target": "https://pypi.org/project/demo/1.0/", "version": "1.0"},
        ),
        (
            {"requested_url": _PAGE, "requested_version": None, **_named("demo")},
            None,
        ),
        (
            {"requested_url": _ASKED, "requested_version": None, **_named("Demo")},
            {"target": _ASKED},
        ),
        (
            {
                "requested_url": _ASKED,
                "requested_version": None,
                "name": "flask-sqlalchemy",
                "requested_name": "Flask_SQLAlchemy",
            },
            {"target": _ASKED},
        ),
        (
            {"requested_url": _ASKED, **_named("Demo")},
            {"target": _ASKED, "version": "1.0"},
        ),
        (
            {"requested_url": _PAGE, "requested_version": None, "name": "demo"},
            None,
        ),
    ],
    ids=[
        "no-address",
        "no-version",
        "same-spelling",
        "respelled",
        "same-name",
        "name-case",
        "name-underscore",
        "name-and-version",
        "name-not-kept",
    ],
)
def test_what_the_run_record_keeps_of_the_address(
    changes: dict[str, Any], asked: dict[str, str] | None
) -> None:
    """The address is kept when it names the project or spells the version
    otherwise than the index was asked or answered, each compared as text;
    the version with it when that differs."""
    values = {"requested_version": "1.0", **changes}
    assert asked_of(_acquisition(**values)) == asked


@pytest.mark.parametrize(
    "bad",
    ["d" * RUN_RECORD_TEXT_MAX, "d\u00adx", "d\u200bx", "d\nx"],
    ids=["long", "soft-hyphen", "zero-width", "newline"],
)
def test_text_the_run_record_cannot_hold_is_a_programming_error(bad: str) -> None:
    """The parser refuses such an address; the writer holds the merge
    check's own rule (run_record_text)."""
    record = _acquisition(
        requested_url="https://pypi.org/project/" + bad, **_named("D")
    )
    with pytest.raises(InternalError):
        asked_of(record)
    version = _acquisition(requested_url=_ASKED, requested_version="1." + bad)
    with pytest.raises(InternalError):
        asked_of(version)


def test_an_address_at_the_run_records_bound_is_kept() -> None:
    """The bound itself fits."""
    url = ("https://pypi.org/project/" + "d" * RUN_RECORD_TEXT_MAX)[
        :RUN_RECORD_TEXT_MAX
    ]
    assert asked_of(_acquisition(requested_url=url, **_named("D"))) == {"target": url}


@pytest.mark.parametrize("word", ["by-hand", "x | Basis: measured\nSource: y"])
def test_a_pick_word_that_is_no_rule_is_a_programming_error(word: str) -> None:
    """The pick is a rule of the claim model where it is set; any other
    word is refused, never written."""
    with pytest.raises(InternalError):
        acquisition_provenance(_acquisition(chosen_by=word, compatible_skipped=2))
