# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a later word is looked for, what the line names, and what a fold
writes out under defaults that hold one.

See also: ``tests/assemble/test_fragments_later_words.py``.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.config import FragmentConfig
from tests._license_graph import fragment_graph, write_fragment
from tests._merge_conflicts import (
    ELEMENT,
    annotation,
    claim_line,
    document,
    element,
    merge,
)
from tests.assemble.test_fragments_later_words import (
    _RECORD,
    _run_of,
    _said,
    _say_words,
    _written_out,
)

pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]


def _note(statement: dict[str, Any], spdx_id: str = "x:a") -> spdx3.Annotation:
    return spdx3.Annotation(
        _id=spdx_id, subject=ELEMENT, statement=canonical_json(statement)
    )


def _say(caplog: pytest.LogCaptureFixture, *held: spdx3.SHACLObject) -> str:
    with caplog.at_level(logging.INFO):
        _say_words(*held)
    (line,) = _said(caplog)
    return line


@pytest.mark.parametrize(
    ("statement", "words"),
    [
        (
            {
                "schema": cm.FIELDS_SCHEMA_V2,
                "field": {"v": [_RECORD, {**_RECORD, "technique": "other-new"}]},
            },
            "technique=new-technique, technique=other-new",
        ),
        (
            {"schema": ENRICHMENT_SCHEMA_URL, "field": {"v": _RECORD}},
            "technique=new-technique",
        ),
    ],
    ids=["two-records", "enrichment"],
)
def test_the_words_of_a_statement_are_found(
    caplog: pytest.LogCaptureFixture, statement: dict[str, Any], words: str
) -> None:
    assert _say(caplog, _note(statement)).endswith(f"does not know: {words}")


def test_a_comment_outcome_is_read_as_one(caplog: pytest.LogCaptureFixture) -> None:
    held = spdx3.software_Package(
        _id="x:p",
        comment="Source outcome/1: Source: m | Kind: card | Outcome: new-outcome",
    )
    assert _say(caplog, held).endswith("does not know: outcome=new-outcome")


def test_the_first_holder_by_id_is_named(caplog: pytest.LogCaptureFixture) -> None:
    statement = {"schema": cm.FIELDS_SCHEMA_V2, "field": {"v": _RECORD}}
    line = _say(caplog, _note(statement, "x:b"), _note(statement, "x:a"))
    assert "ELEMENT=x:a:" in line


def test_as_many_words_as_are_shown_are_not_among_more(
    caplog: pytest.LogCaptureFixture,
) -> None:
    records = {f"f{i}": {**_RECORD, "technique": f"new-{i}"} for i in range(10)}
    line = _say(caplog, _note({"schema": cm.FIELDS_SCHEMA_V2, "field": records}))
    assert "10 word(s)" in line and "among them" not in line


def test_a_record_left_out_has_no_word_to_keep(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    statement = canonical_json(
        {
            "schema": cm.RUN_SCHEMA,
            "kind": "run",
            "setting": {},
            "default": {"verified_using": _RECORD},
        }
    )
    with caplog.at_level(logging.INFO):
        merge(
            tmp_path,
            document("base"),
            [("f.json", [element(), annotation(statement)])],
        )
    assert _said(caplog, "fragment-invalid/provenance")
    assert not _said(caplog)


@pytest.mark.parametrize("same", [False, True], ids=["hashes-differ", "alike"])
def test_a_fold_under_unread_defaults_writes_no_entry(
    tmp_path: Path, same: bool
) -> None:
    fragments = []
    for index, technique in enumerate(("new-technique", "other-technique")):
        value = "a" * 64 if same else str(index) * 64
        digest = {"type": "Hash", "algorithm": "sha256", "hashValue": value}
        held = [element(verifiedUsing=[digest]), _run_of(technique)]
        fragments.append((f"{index}.json", held))
    merged = merge(tmp_path, document("base"), fragments)
    assert not _written_out(merged.text)


_NEW = claim_line(
    "name", "Source: a | Kind: card | Asserter: originator | Basis: x-new"
)
_NO_ID: dict[str, dict[str, Any]] = {
    "CreationInfo": {},
    "Hash": {"algorithm": "sha256", "hashValue": "a" * 64},
    "ExternalIdentifier": {"externalIdentifierType": "other", "identifier": "i"},
    "ExternalRef": {"externalRefType": "other", "locator": ["https://e.org/r"]},
}


def _noted(kind: str, name: str) -> dict[str, Any]:
    """A fragment whose *kind*, an object with no ``spdxId``, has a comment
    with a later word; its package is *name*."""
    held = element(comment="c")
    held["spdxId"] = f"{ELEMENT}-{name}"
    graph = fragment_graph([held])
    if kind == "CreationInfo":
        graph["@graph"][0]["comment"] = _NEW
    else:
        noted = {"type": kind, "@id": "_:n", "comment": _NEW, **_NO_ID[kind]}
        graph["@graph"].append(noted)
    return graph


@pytest.mark.parametrize("adopt", [False, True], ids=["merge", "adopt-roots"])
@pytest.mark.parametrize("kind", _NO_ID)
def test_a_word_of_an_object_with_no_id_is_said_as_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, kind: str, adopt: bool
) -> None:
    write_fragment(tmp_path / "f.json", _noted(kind, "f"))
    base = document("base")
    with caplog.at_level(logging.INFO):
        merge_fragments(
            tmp_path,
            [FragmentConfig(path="f.json")],
            base,
            adopt_fragment_roots=adopt,
        )
    assert "x-new" in base.to_json()
    (line,) = _said(caplog)
    assert "ELEMENT=-: provenance merged; kept as written 1 word(s)" in line


def test_a_word_of_a_creation_info_no_element_keeps_went_with_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The second fragment's elements fold into the first's, so its
    ``CreationInfo`` is not written."""
    write_fragment(tmp_path / "f.json", fragment_graph([element()]))
    noted = fragment_graph([element()])
    noted["@graph"][0]["comment"] = _NEW
    write_fragment(tmp_path / "g.json", noted)
    base = document("base")
    configs = [FragmentConfig(path=name) for name in ("f.json", "g.json")]
    with caplog.at_level(logging.INFO):
        merge_fragments(tmp_path, configs, base)
    assert "x-new" not in base.to_json()
    (line,) = _said(caplog)
    assert "superseded" in line and "basis=x-new" in line
