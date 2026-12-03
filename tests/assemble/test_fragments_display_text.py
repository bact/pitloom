# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment stating a base model's display text with a control raw,
where the base wrote it escaped: the merge compares the two as shown, so
the same text is no rename, no conflict and no second entry, and whatever
the fragment adds is escaped once the last fragment is folded, with one
``text-unsafe`` line per package.

See also: tests/test_display_escape_merge_surfaces.py (each surface, with
a real ``loom.run``), test_fragments_model_names.py (the rename).
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_display_text import (
    escape_merged_display_text,
)
from pitloom.assemble.spdx3._fragments_generated import _equivalent
from pitloom.assemble.spdx3._fragments_props import (
    _normalize_value,
    _paths_suffix_match,
)
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.config import FragmentConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter, sha256_hash
from tests._license_graph import fragment_graph, write_fragment

_RLO = "\u202e"
_SHOWN = "\\u202e"
_NS = "https://spdx.org/spdxdocs/base"
_MODEL = f"{_NS}#M"
_DIGEST = "ab" * 32


def _base(**fields: Any) -> Spdx3JsonExporter:
    """The base document: a model as a build writes it (escaped)."""
    ci = spdx3.CreationInfo(
        specVersion="3.0.1",
        created=datetime(2026, 1, 1, tzinfo=timezone.utc),
        createdBy=[f"{_NS}#A"],
    )
    exporter = Spdx3JsonExporter()
    exporter.add_document(spdx3.SpdxDocument(spdxId=_NS, creationInfo=ci))
    exporter.add_agent(spdx3.Agent(spdxId=f"{_NS}#A", name="A", creationInfo=ci))
    model = spdx3.ai_AIPackage(spdxId=_MODEL, creationInfo=ci, **fields)
    model.verifiedUsing = [sha256_hash(_DIGEST)]
    exporter.add_package(model)
    return exporter


def _entry(key: str, value: str) -> dict[str, str]:
    return {"type": "DictionaryEntry", "key": key, "value": value}


def _merge(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    exporter: Spdx3JsonExporter,
    *fragments: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    """Merge one fragment per *fragments* (the model's fields) into
    *exporter*; return the merged model and the ``Merge:`` lines said."""
    configs = []
    for n, fields in enumerate(fragments):
        element = {
            "type": "ai_AIPackage",
            "spdxId": _MODEL,
            "verifiedUsing": [
                {"type": "Hash", "algorithm": "sha256", "hashValue": _DIGEST}
            ],
            **fields,
        }
        path = f"f{n}.spdx3.json"
        write_fragment(tmp_path / path, fragment_graph([element]))
        configs.append(FragmentConfig(path=path))
    with caplog.at_level(logging.INFO):
        merge_fragments(tmp_path, configs, exporter)
    merged = exporter.to_json()
    assert _RLO not in merged
    (model,) = (e for e in json.loads(merged)["@graph"] if e["type"] == "ai_AIPackage")
    lines = [
        r.getMessage().split(": ", 2)[2]
        for r in caplog.records
        if r.getMessage().startswith("Merge: ELEMENT=")
    ]
    return model, lines


def _escaped_in(*properties: str) -> str:
    return "invisible or bidi control characters written as \\uXXXX in " + ", ".join(
        properties
    )


def test_the_same_text_raw_is_no_rename_no_conflict_and_no_second_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base(
        name=f"n{_SHOWN}m",
        description=f"d{_SHOWN}",
        comment=f"c{_SHOWN}",
        ai_domain=[f"a{_SHOWN}"],
        ai_hyperparameter=[spdx3.DictionaryEntry(key=f"k{_SHOWN}", value="1")],
    )
    raw = {
        "name": f"n{_RLO}m",
        "description": f"d{_RLO}",
        "comment": f"c{_RLO}",
        "ai_domain": [f"a{_RLO}"],
        "ai_hyperparameter": [_entry(f"k{_RLO}", "1")],
    }
    model, lines = _merge(tmp_path, caplog, base, raw)
    assert lines == []
    assert model["name"] == f"n{_SHOWN}m"
    assert model["description"] == f"d{_SHOWN}"
    assert model["comment"] == f"c{_SHOWN}"
    assert model["ai_domain"] == [f"a{_SHOWN}"]
    assert model["ai_hyperparameter"] == [_entry(f"k{_SHOWN}", "1")]


def test_what_only_the_fragment_holds_is_escaped_and_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base(
        name="m",
        ai_domain=[f"a{_SHOWN}"],
        ai_hyperparameter=[spdx3.DictionaryEntry(key=f"k{_SHOWN}", value="1")],
    )
    raw = {
        "name": "m",
        "summary": f"s{_RLO}",
        "ai_domain": [f"a{_RLO}", f"b{_RLO}"],
        "ai_hyperparameter": [_entry(f"k{_RLO}", "2"), _entry(f"j{_RLO}", "3")],
    }
    model, lines = _merge(tmp_path, caplog, base, raw, raw)
    assert model["summary"] == f"s{_SHOWN}"
    assert model["ai_domain"] == [f"a{_SHOWN}", f"b{_SHOWN}"]
    assert model["ai_hyperparameter"] == [
        _entry(f"k{_SHOWN}", "1"),
        _entry(f"j{_SHOWN}", "3"),
    ]
    # the value that differs is a conflict under the one key, per fragment;
    # the escape is said once, after the last fragment
    conflict = "ai_hyperparameter key 'k\\\\u202e' differs; kept '1', dropped '2'"
    assert lines == [
        conflict,
        conflict,
        _escaped_in("ai_domain", "ai_hyperparameter", "summary"),
    ]


@pytest.mark.parametrize("raw_first", [True, False], ids=["raw-first", "raw-last"])
def test_one_name_raw_and_escaped_is_one_name(
    raw_first: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two fragments agreeing on a name, one spelling it raw: a rename,
    not two names; the line shows it escaped either way."""
    names = [f"x{_RLO}", f"x{_SHOWN}"]
    first, second = names if raw_first else reversed(names)
    model, lines = _merge(
        tmp_path, caplog, _base(name="m"), {"name": first}, {"name": second}
    )
    assert model["name"] == f"x{_SHOWN}"
    replaced = "name replaced by the one the fragments agree on; kept "
    assert lines[0].startswith(replaced)
    # the name kept is the first given: escaped here only when given raw
    assert lines[1:] == ([_escaped_in("name")] if raw_first else [])


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (f"a{_SHOWN}", f"a{_RLO}", True),
        ([f"a{_SHOWN}", "b"], ["b", f"a{_RLO}"], True),
        (["a"], ["b"], False),
        (["a"], ["a", "b"], False),
        ('{"a":1}', '{ "a": 1 }', True),
        ("a", "b", False),
        (["a"], "a", False),
    ],
    ids=["text", "list", "other-list", "longer", "json", "other", "types"],
)
def test_a_generated_value_restated_raw_is_equivalent(
    old: object, new: object, expected: bool
) -> None:
    assert _equivalent(old, new) is expected


def test_text_is_compared_as_shown_and_nothing_else_is() -> None:
    assert _normalize_value(f"a{_RLO}") == _normalize_value(f"a{_SHOWN}")
    assert _normalize_value("a") != _normalize_value("b")
    assert _normalize_value(1) != _normalize_value("1")
    assert _normalize_value(True) == (3, "bool", True)
    assert _paths_suffix_match(f"d{_RLO}/m.gguf", f"x/d{_SHOWN}/m.gguf")
    assert not _paths_suffix_match(f"d{_RLO}/m.gguf", "x/d/m.gguf")


def test_every_model_and_dataset_package_is_escaped_in_id_order(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A package a fragment added (no fold) too; any other element, and one
    with no id, is left as it is."""
    exporter = Spdx3JsonExporter()
    model = spdx3.ai_AIPackage(spdxId="urn:x#b", name=f"m{_RLO}", summary=f"s{_RLO}")
    dataset = spdx3.dataset_DatasetPackage(spdxId="urn:x#a", description=f"d{_RLO}")
    clean = spdx3.ai_AIPackage(spdxId="urn:x#c", name="m")
    other = spdx3.software_Package(spdxId="urn:x#d", name=f"p{_RLO}")
    no_id = spdx3.ai_AIPackage(name=f"n{_RLO}")
    for element in (model, dataset, clean, other, no_id):
        exporter.object_set.add(element)
    with caplog.at_level(logging.WARNING):
        escape_merged_display_text(exporter)
    assert (model.name, model.summary) == (f"m{_SHOWN}", f"s{_SHOWN}")
    assert dataset.description == f"d{_SHOWN}"
    assert (other.name, no_id.name) == (f"p{_RLO}", f"n{_RLO}")
    assert [r.getMessage() for r in caplog.records] == [
        "Merge: ELEMENT=urn:x#a: " + _escaped_in("description"),
        "Merge: ELEMENT=urn:x#b: " + _escaped_in("name", "summary"),
    ]
    caplog.clear()
    escape_merged_display_text(exporter)  # nothing left: said once
    assert not caplog.records
