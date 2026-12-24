# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of a field two documents of a merge state differently:
its candidates, its rule and the value the element keeps.

See also: ``test_fragments_conflicts_again.py`` (a merged SBOM merged again),
``test_fragments_conflicts_claims.py`` (whose claim a candidate is) and
``tests/assemble/test_fragments_merge_lines.py`` (the lines said).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core import claim as cm
from pitloom.core.config import FragmentConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import fragment_graph, write_fragment
from tests._merge_conflicts import ELEMENT, document, element, merge, shown

pytestmark = pytest.mark.platform  # paths and files

_SELECTED, _PASSED = cm.SELECTED, cm.PASSED_OVER
_MODEL = "ai_AIPackage"
_DATASET = "dataset_DatasetPackage"
_TEXT_DATA: dict[str, Any] = {"dataset_datasetType": ["text"]}


def _entry(key: str, value: str | None) -> dict[str, Any]:
    entry = {"type": "DictionaryEntry", "key": key}
    return entry if value is None else {**entry, "value": value}


def test_a_fragment_s_value_is_passed_over_for_the_document_s(tmp_path: Path) -> None:
    """The value stays; the document's candidate names no fragment, and the
    record is the document's own, with an id of its own."""
    base = document("main", [element(software_packageVersion="1")])
    merged = merge(
        tmp_path, base, [("d/f.json", [element(software_packageVersion="2")])]
    )
    assert merged.elements[ELEMENT]["software_packageVersion"] == "1"
    ((key, record),) = merged.records.items()
    assert key == (ELEMENT, "version")
    assert shown(record) == (
        {"version": cm.RULE_SOURCE_ORDER},
        [
            ("1", _SELECTED, None, None, None),
            ("2", _PASSED, "d/f.json", "f.json", None),
        ],
    )
    (main,) = (e for e in merged.elements.values() if e["type"] == "SpdxDocument")
    assert merged.ids == [f"{main['spdxId']}#Annotation-conflict-1"]
    assert merged.elements[merged.ids[0]]["creationInfo"] == main["creationInfo"]


@pytest.mark.parametrize(
    ("directory", "rule"),
    [(False, cm.RULE_SOURCE_ORDER), (True, cm.RULE_TIE_BREAK)],
    ids=["configured", "directory"],
)
def test_two_fragments_and_what_puts_one_first(
    tmp_path: Path, directory: bool, rule: str
) -> None:
    """The order of configured fragments is the user's; of the files of a
    directory, that of their names."""
    fragments = [
        ("a.json", [element(software_packageVersion="1")]),
        ("b.json", [element(software_packageVersion="2")]),
        ("c.json", [element(software_packageVersion="3")]),
        ("d.json", [element(software_packageVersion="2")]),
    ]
    merged = merge(tmp_path, document("main"), fragments, directory=directory)
    assert merged.elements[ELEMENT]["software_packageVersion"] == "1"
    assert shown(merged.records[ELEMENT, "version"]) == (
        {"version": rule},
        [
            ("1", _SELECTED, "a.json", "a.json", None),
            ("2", _PASSED, "b.json", "b.json", None),
            ("3", _PASSED, "c.json", "c.json", None),
        ],
    )


def test_the_document_s_own_value_is_no_tie(tmp_path: Path) -> None:
    base = document("main", [element(software_packageVersion="1")])
    fragments = [("a.json", [element(software_packageVersion="2")])]
    merged = merge(tmp_path, base, fragments, directory=True)
    rules, _ = shown(merged.records[ELEMENT, "version"])
    assert rules == {"version": cm.RULE_SOURCE_ORDER}


@pytest.mark.parametrize(
    ("kind", "fields", "field", "values"),
    [
        (_MODEL, ({"ai_autonomyType": w} for w in ("yes", "no")), "autonomy_type", ()),
        (
            "software_Package",
            ({"releaseTime": f"2026-01-0{n}T00:00:00Z"} for n in (1, 2)),
            "release_time",
            ("2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"),
        ),
        (
            _DATASET,
            (dict(_TEXT_DATA, dataset_datasetSize=n) for n in (1, 2)),
            "byte_size",
            ("1", "2"),
        ),
        (
            _DATASET,
            (
                {**_TEXT_DATA, "software_downloadLocation": f"https://h/{n}"}
                for n in "ab"
            ),
            "download_url",
            ("https://h/a", "https://h/b"),
        ),
        (
            "software_Package",
            ({"software_downloadLocation": f"https://h/{n}"} for n in "ab"),
            "download_location",
            ("https://h/a", "https://h/b"),
        ),
        (
            "software_Package",
            ({"software_copyrightText": n} for n in ("one\n| two; x: \u202ey", "b")),
            "copyright_text",
            ("one\n| two; x: \\u202ey", "b"),
        ),
        (
            "software_Package",
            ({"suppliedBy": f"https://x.example/{n}"} for n in ("Alice", "Bob")),
            "supplied_by",
            ("https://x.example/Alice", "https://x.example/Bob"),
        ),
    ],
    ids=["word", "date", "number", "data-url", "url", "text", "element"],
)
def test_a_value_of_each_type_is_a_text(
    tmp_path: Path, kind: str, fields: Any, field: str, values: Any
) -> None:
    first, second = fields
    base = document("main", [element(kind, **first)])
    merged = merge(tmp_path, base, [("f.json", [element(kind, **second)])])
    record = merged.records[ELEMENT, field]
    found = tuple(one.claim.value for one in record.candidates)
    assert found == (tuple(values) or ("yes", "no"))


def test_an_object_is_its_canonical_json(tmp_path: Path) -> None:
    """An object with no id is what it states; its order of keys is none."""

    def model(quantity: str) -> list[dict[str, Any]]:
        used = {
            "type": "ai_EnergyConsumptionDescription",
            "ai_energyUnit": "kilowattHour",
            "ai_energyQuantity": quantity,
        }
        energy = {
            "type": "ai_EnergyConsumption",
            "ai_trainingEnergyConsumption": [used],
        }
        return [element(_MODEL, ai_energyConsumption=energy)]

    merged = merge(tmp_path, document("m", model("1.5")), [("f.json", model("2.5"))])
    record = merged.records[ELEMENT, "energy_consumption"]
    assert [json.loads(one.claim.value or "") for one in record.candidates] == [
        {
            "ai_trainingEnergyConsumption": [
                {"ai_energyQuantity": quantity, "ai_energyUnit": "kilowattHour"}
            ]
        }
        for quantity in ("1.5", "2.5")
    ]


def test_an_element_is_its_id(tmp_path: Path) -> None:
    """Whether the document holds the element or only names it."""

    def supplied(name: str) -> list[dict[str, Any]]:
        agent = {"type": "Person", "spdxId": f"{ELEMENT}-{name}", "name": name}
        return [element(suppliedBy=agent["spdxId"]), agent]

    merged = merge(tmp_path, document("m", supplied("A")), [("f.json", supplied("B"))])
    record = merged.records[ELEMENT, "supplied_by"]
    values = [one.claim.value for one in record.candidates]
    assert values == [f"{ELEMENT}-A", f"{ELEMENT}-B"]


def test_a_relationship_s_completeness_is_compared(tmp_path: Path) -> None:
    """``noAssertion`` asserts nothing, so it is no candidate."""

    def related(word: str) -> list[dict[str, Any]]:
        relationship = {
            "type": "Relationship",
            "spdxId": f"{ELEMENT}-R",
            "from": ELEMENT,
            "relationshipType": "contains",
            "to": [f"{ELEMENT}2"],
            "completeness": word,
        }
        other = {**element(), "spdxId": f"{ELEMENT}2"}
        return [element(), other, relationship]

    fragments = [
        ("a.json", related("noAssertion")),
        ("b.json", related("complete")),
        ("c.json", related("incomplete")),
    ]
    merged = merge(tmp_path, document("main"), fragments)
    ((key, record),) = merged.records.items()
    assert key == (f"{ELEMENT}-R", "completeness")
    assert [(one.claim.value, one.fragment) for one in record.candidates] == [
        ("complete", "b.json"),
        ("incomplete", "c.json"),
    ]


def test_each_key_has_a_record_of_its_own(tmp_path: Path) -> None:
    """A hyperparameter and a metric of one key are two fields; a key two
    documents agree on, or one alone states, has none."""

    def model(*values: str | None) -> list[dict[str, Any]]:
        lr, seed, f1 = values
        entries = [_entry("lr", lr), _entry("seed", seed), _entry("f1", "9")]
        return [
            element(_MODEL, ai_hyperparameter=entries, ai_metric=[_entry("f1", f1)])
        ]

    fragments = [("a.json", model("2", "7", "0.6")), ("b.json", model("3", "8", "0.5"))]
    merged = merge(tmp_path, document("main", model("1", None, "0.5")), fragments)
    found = {field: shown(record)[1] for (_, field), record in merged.records.items()}
    assert found == {
        "hyperparameter.lr": [
            ("1", _SELECTED, None, None, None),
            ("2", _PASSED, "a.json", "a.json", None),
            ("3", _PASSED, "b.json", "b.json", None),
        ],
        # The document's entry has no value: the first fragment fills it.
        "hyperparameter.seed": [
            ("7", _SELECTED, "a.json", "a.json", None),
            ("8", _PASSED, "b.json", "b.json", None),
        ],
        "metric.f1": [
            ("0.5", _SELECTED, None, None, None),
            ("0.6", _PASSED, "a.json", "a.json", None),
        ],
    }


def test_the_fragment_that_gave_a_value_is_its_candidate_s(tmp_path: Path) -> None:
    """The document states no version and no ``lr``: the first fragment gives
    them, and the second is passed over for it."""

    def model(value: str) -> list[dict[str, Any]]:
        entries = [_entry("lr", value)]
        fields = {"software_packageVersion": value, "ai_hyperparameter": entries}
        return [element(_MODEL, **fields)]

    fragments = [("a.json", model("1")), ("b.json", model("2"))]
    merged = merge(tmp_path, document("main", [element(_MODEL)]), fragments)
    for field in ("version", "hyperparameter.lr"):
        assert shown(merged.records[ELEMENT, field])[1] == [
            ("1", _SELECTED, "a.json", "a.json", None),
            ("2", _PASSED, "b.json", "b.json", None),
        ]


@pytest.mark.parametrize("nothing", ["UNKNOWN", "NOASSERTION", " NOASSERTION "])
def test_a_placeholder_is_no_candidate(tmp_path: Path, nothing: str) -> None:
    """Beside one value there is no conflict to record; beside two, none is
    selected, as the element keeps the placeholder, and no rule is named."""
    base = [element(software_packageVersion=nothing)]
    one = ("a.json", [element(software_packageVersion="1")])
    two = ("b.json", [element(software_packageVersion="2")])
    assert not merge(tmp_path, document("main", base), [one]).records
    assert not merge(tmp_path, document("main", one[1]), [("u.json", base)]).records
    merged = merge(tmp_path, document("main", base), [one, two])
    assert merged.elements[ELEMENT]["software_packageVersion"] == nothing
    assert shown(merged.records[ELEMENT, "version"]) == (
        {},
        [
            ("1", _PASSED, "a.json", "a.json", None),
            ("2", _PASSED, "b.json", "b.json", None),
        ],
    )


@pytest.mark.parametrize(
    ("first", "second"),
    [("1", "1"), ('{"a":1,"b":2}', '{ "b": 2, "a": 1 }')],
    ids=["equal", "same-json"],
)
def test_two_documents_that_agree_make_no_record(
    tmp_path: Path, first: str, second: str
) -> None:
    base = document("main", [element(description=first)])
    fragments = [("f.json", [element(description=second)])]
    assert not merge(tmp_path, base, fragments).records


def test_the_records_do_not_depend_on_where_the_objects_lie(tmp_path: Path) -> None:
    """Two merges of one input are one text, and the ids of the records are
    in the order of their elements and fields."""

    def documents(n: str) -> list[dict[str, Any]]:
        return [
            {**element(description=n, summary=n), "spdxId": f"{ELEMENT}{i}"}
            for i in range(6)
        ]

    texts = set()
    for turn in ("x", "y"):
        merged = merge(
            tmp_path / turn,
            document("main", documents("1")),
            [("f.json", documents("2"))],
        )
        texts.add(merged.text)
        subjects = [
            (merged.elements[f"{_doc(merged.elements)}#Annotation-conflict-{n}"])
            for n in range(1, 13)
        ]
        fields = [(s["subject"], json.loads(s["statement"])["field"]) for s in subjects]
        assert fields == sorted(fields) and len(fields) == 12
    assert len(texts) == 1


def _doc(elements: dict[str, dict[str, Any]]) -> str:
    (found,) = (i for i, e in elements.items() if e["type"] == "SpdxDocument")
    return found


def test_an_object_set_with_no_document_takes_no_record(tmp_path: Path) -> None:
    """Nothing says who would state it."""
    exporter = Spdx3JsonExporter()
    for name, version in (("a.json", "1"), ("b.json", "2")):
        graph = fragment_graph([element(software_packageVersion=version)])
        write_fragment(tmp_path / name, graph)
    configs = [FragmentConfig(path=name) for name in ("a.json", "b.json")]
    merge_fragments(tmp_path, configs, exporter)
    assert "conflict/2" not in "".join(
        str(getattr(o, "statement", "")) for o in exporter.object_set.objects
    )
