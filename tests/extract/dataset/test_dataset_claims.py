# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of the dataset readers (``extract/dataset/_claims.py``): a
Croissant file's fields and a dataset card's, each naming its place in the
file as the file spells it, and how its value was got.

See also: test_croissant.py, test_card.py (the values),
tests/core/test_loom_dataset_claims.py (what a run writes of them).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim import ClaimText
from pitloom.core.claim.entry import entry_claims
from pitloom.core.dataset_metadata import DatasetMetadata, provenance_key
from pitloom.extract.dataset.card import read_dataset_card
from pitloom.extract.dataset.croissant import read_croissant

pytestmark = pytest.mark.platform  # it reads files

_READ = (cm.ORIGINATOR, None, None, cm.DECLARED)
_SPLIT = (cm.ORIGINATOR, cm.PARSED, "list-split", cm.DECLARED)
_WORD = (cm.SBOM_TOOL, cm.DERIVED, cm.TECHNIQUE_CODE_LOOKUP, cm.DECLARED)
_SENSITIVE = "has_sensitive_personal_information"


def _croissant(tmp_path: Path, text: str) -> DatasetMetadata:
    path = tmp_path / "ds.json"
    path.write_bytes(text.encode("utf-8"))
    return read_croissant(path, label="ds.json")


def _claim(meta: DatasetMetadata, field: str) -> cm.Claim:
    """The one claim of *field*, of the file and valid."""
    entry = meta.provenance[provenance_key(field)]
    assert isinstance(entry, ClaimText)
    (claim,) = entry_claims(entry) or ()
    assert claim.source is not None and claim.field == provenance_key(field)
    assert (claim.source.label, claim.source.kind) == ("ds.json", "card")
    assert claim.source.container is None and not cm.claim_problems(claim)
    return claim


def _how(claim: cm.Claim) -> tuple[str | None, ...]:
    return claim.asserter, claim.method, claim.technique, claim.basis


def _where(claim: cm.Claim) -> object:
    assert claim.source is not None
    return claim.source.location


@pytest.mark.parametrize(
    ("fields", "field", "value", "where", "how"),
    [
        ({}, "name", "ds", "#/sc:name", _READ),
        ({"version": 2}, "version", "2", "#/version", _READ),
        ({"sc:version": "2", "version": "1"}, "version", "1", "#/version", _READ),
        (
            {"schema:description": "d"},
            "description",
            "d",
            "#/schema:description",
            _READ,
        ),
        ({"sc:url": "s3://b/k"}, "download_url", "s3://b/k", "#/sc:url", _READ),
        ({"creator": " Ada "}, "creator", "Ada", "#/creator", _READ),
        (
            {"creator": {"sc:name": "Ada"}},
            "creator",
            "Ada",
            "#/creator/sc:name",
            _READ,
        ),
        (
            {"sc:creator": [None, "n/a", {"name": "Ada"}, "Bob"]},
            "creator",
            "Ada",
            "#/sc:creator/2/name",
            _READ,
        ),
        ({"creator": ["", "Ada"]}, "creator", "Ada", "#/creator/1", _READ),
        (
            {"rai:dataCollection": "c, d"},
            "data_collection_process",
            "c, d",
            "#/rai:dataCollection",
            _READ,
        ),
        ({"rai:dataBiases": ["a, b"]}, "known_bias", ["a, b"], None, _READ),
        ({"rai:dataBiases": "one"}, "known_bias", ["one"], None, _READ),
        ({"rai:dataBiases": "a, b"}, "known_bias", ["a", "b"], None, _SPLIT),
        ({"rai:dataBiases": "a; b, c"}, "known_bias", ["a; b, c"], None, _READ),
    ],
    ids=[
        "name",
        "number-version",
        "two-spellings",
        "description",
        "url",
        "creator-text",
        "creator-node",
        "creator-list-node",
        "creator-list-text",
        "text-with-a-comma",
        "list",
        "one-text",
        "split-text",
        "unsplit-text",
    ],
)
def test_a_croissant_field_names_its_place_and_how_it_was_read(
    tmp_path: Path,
    fields: dict[str, Any],
    field: str,
    value: object,
    where: str | None,
    how: tuple[str | None, ...],
) -> None:
    meta = _croissant(tmp_path, json.dumps({"sc:name": "ds", **fields}))
    assert getattr(meta, field) == value
    claim = _claim(meta, field)
    assert (_where(claim), _how(claim)) == (where or "#/rai:dataBiases", how)
    changed = None if claim.change is None else claim.change.kinds
    assert changed == ((cm.CHANGE_SPLIT,) if how is _SPLIT else None)


@pytest.mark.parametrize(
    ("raw", "word", "how"),
    [
        ('"yes"', "yes", _READ),
        ('" No "', "no", _READ),
        ('"true"', "yes", _WORD),
        ('"0"', "no", _WORD),
        ("true", "yes", _WORD),
        ("false", "no", _WORD),
        ("1", "yes", _WORD),
        ('"holds names"', "noAssertion", _WORD),
    ],
)
def test_a_sensitivity_word_is_read_or_looked_up(
    tmp_path: Path, raw: str, word: str, how: tuple[str | None, ...]
) -> None:
    """SPDX's own word is read; any other statement is mapped to one."""
    key = "rai:personalSensitiveInformation"
    meta = _croissant(tmp_path, f'{{"name": "ds", "{key}": {raw}}}')
    assert meta.has_sensitive_personal_information == word
    claim = _claim(meta, _SENSITIVE)
    assert (_where(claim), _how(claim)) == (f"#/{key}", how)


@pytest.mark.parametrize("raw", ["null", '" "', "2", "{}", "[]"])
def test_no_sensitivity_has_no_claim(
    tmp_path: Path, raw: str, caplog: pytest.LogCaptureFixture
) -> None:
    meta = _croissant(
        tmp_path, f'{{"name": "ds", "rai:personalSensitiveInformation": {raw}}}'
    )
    assert meta.has_sensitive_personal_information is None
    assert set(meta.provenance) == {"name"}
    assert len(caplog.records) == (raw not in ("null", '" "', "[]"))


def test_the_dataset_types_name_the_first_place_of_each(tmp_path: Path) -> None:
    """In the order of the values; a value that is no text keeps its place,
    and a key with ``/`` and ``~`` is escaped as a JSON Pointer wants."""
    document = {
        "name": "ds",
        "a/b~c": {"dataType": ["sc:Text", 7, "sc:Integer"]},
        "recordSet": [
            {"field": {"cr:dataType": "sc:Text"}},
            {"field": [{"sc:dataType": "sc:Nothing"}, {"dataType": "sc:Else"}]},
        ],
    }
    meta = _croissant(tmp_path, json.dumps(document))
    assert meta.dataset_types == ["text", "numeric", "other"]
    claim = _claim(meta, "dataset_types")
    assert _where(claim) == (
        "#/a~1b~0c/dataType/0",
        "#/a~1b~0c/dataType/2",
        "#/recordSet/1/field/0/sc:dataType",
    )
    assert _how(claim) == _WORD


def test_one_dataset_type_has_one_place(tmp_path: Path) -> None:
    meta = _croissant(
        tmp_path, json.dumps({"name": "d", "x": [{"dataType": "sc:Text"}] * 2})
    )
    assert _where(_claim(meta, "dataset_types")) == "#/x/0/dataType"


def test_a_hostile_key_forges_no_segment(tmp_path: Path) -> None:
    key = "x | Asserter: author\nBasis: measured"
    meta = _croissant(tmp_path, json.dumps({"name": "d", key: {"dataType": "sc:Text"}}))
    entry = meta.provenance[provenance_key("dataset_types")]
    assert entry.count("Asserter: ") == 2 and entry.count(" | Asserter: ") == 1
    assert "\n" not in entry and entry.endswith("| Basis: declared")


def test_a_lone_surrogate_keeps_the_claim_form(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """In a value and in a key: each entry is still a claim."""
    meta = _croissant(
        tmp_path,
        '{"name": "d\\ud800", "k\\udc00": {"dataType": "sc:Text"}, "url": "s3://b/k"}',
    )
    assert set(meta.provenance) == {"name", "dataset_type", "download_url"}
    for entry in meta.provenance.values():
        assert isinstance(entry, ClaimText)
        entry.encode("utf-8")
    assert caplog.records


@pytest.mark.parametrize("reader", ["croissant", "card"])
def test_keywords_are_read_and_have_no_entry(tmp_path: Path, reader: str) -> None:
    """No SBOM property holds a dataset's keywords."""
    if reader == "croissant":
        meta = _croissant(tmp_path, '{"name": "d", "keywords": "a, b"}')
    else:
        (tmp_path / "README.md").write_bytes(
            b"---\npretty_name: d\ntags: [a, b]\n---\n"
        )
        card = read_dataset_card(tmp_path, label="corpus")
        assert card is not None
        meta = card
    assert meta.keywords == ["a", "b"]
    assert set(meta.provenance) == {"name"}


def test_a_card_field_names_its_key(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_bytes(
        b"---\npretty_name: My Corpus\nversion: '2.0'\nlicense: mit\n---\n"
    )
    meta = read_dataset_card(tmp_path, label="corpus")
    assert meta is not None
    card = "Source: corpus/README.md | Kind: card | Location: #/"
    stated = " | Asserter: originator | Basis: declared"
    assert (meta.provenance["name"], meta.provenance["version"]) == (
        f"{card}pretty_name{stated}",
        f"{card}version{stated}",
    )
    # The licence keeps the older form.
    assert meta.provenance["license"] == ("Source: corpus/README.md | Field: license")
