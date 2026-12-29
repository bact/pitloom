# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The value changes that are no provenance entry
(``scripts/content_sweep/_cs_value_classes.py``): a key Pitloom made
singular inside a value it writes, else ``UNEXPLAINED``.

See also: ``test_content_sweep_entry_classes.py`` (the entries).
"""

import importlib
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

MODEL = "https://x/d#M-1"
NOTE = "https://x/d#Annotation-1"


@pytest.fixture(name="values")
def values_fixture(content_sweep: dict[str, ModuleType]) -> ModuleType:
    assert "_cs_facts" in content_sweep
    return importlib.import_module("_cs_value_classes")


def _meta(metadata: dict[str, Any], types: dict[str, str] | None = None) -> str:
    statement: dict[str, Any] = {"kind": "artifact-metadata", "metadata": metadata}
    if types is not None:
        statement["valueTypes"] = types
    return json.dumps(statement, sort_keys=True)


def _sbom(io: str | None, statement: str) -> Any:
    model: dict[str, Any] = {"type": "ai_AIPackage", "spdxId": MODEL}
    if io is not None:
        model["ai_informationAboutApplication"] = io
    note = {"type": "Annotation", "spdxId": NOTE, "statement": statement}
    return {"@graph": [model, note]}


def _save(out: Path, side: str, sbom: Any) -> None:
    folder = out / side / "model-x" / "both-full"
    folder.mkdir(parents=True)
    (folder / "sbom.json").write_text(json.dumps(sbom), encoding="utf-8")


_OLD_IO = '{"inputs":[1],"outputs":[2],"intended_use":"u"}'
_NEW_IO = '{"input":[1],"output":[2],"intended_use":"u"}'
_OLD_META = _meta(
    {"labels": ["a"], "archive_contents": ["m"], "n": "1"}, {"n": "integer"}
)
_NEW_META = _meta(
    {"label": ["a"], "archive_content": ["m"], "n": "1"}, {"n": "integer"}
)


@pytest.mark.parametrize(
    ("base", "head", "expected"),
    [
        (
            _sbom(_OLD_IO, _OLD_META),
            _sbom(_NEW_IO, _NEW_META),
            ["io-keys-singular", "metadata-keys-singular"],
        ),
        (_sbom(_NEW_IO, _NEW_META), _sbom(_NEW_IO, _NEW_META), []),
        (_sbom(None, _NEW_META), _sbom(None, _NEW_META), []),
        (
            _sbom(_OLD_IO, _OLD_META),
            _sbom('{"input":[9]}', _NEW_META),
            ["UNEXPLAINED", "metadata-keys-singular"],
        ),
        (
            _sbom(_OLD_IO, _OLD_META),
            _sbom(_NEW_IO, _meta({"label": ["b"], "archive_content": ["m"], "n": "1"})),
            ["io-keys-singular", "UNEXPLAINED"],
        ),
        (
            _sbom("not json", '{"kind": "fields"}'),
            _sbom(_NEW_IO, '{"kind": "run"}'),
            ["UNEXPLAINED"],
        ),
    ],
    ids=["renamed", "equal", "no-value", "io-changed", "metadata-changed", "other"],
)
def test_each_value_change_is_classed(
    values: ModuleType, tmp_path: Path, base: Any, head: Any, expected: list[str]
) -> None:
    _save(tmp_path, "base", base)
    _save(tmp_path, "head", head)
    assert [name for name, _, _ in values.value_classes(tmp_path)] == expected
    assert values.count_values(tmp_path) == {n: expected.count(n) for n in expected}


def test_a_run_missing_on_the_head_is_skipped(
    values: ModuleType, tmp_path: Path
) -> None:
    _save(tmp_path, "base", _sbom(_OLD_IO, _OLD_META))
    (tmp_path / "head").mkdir()
    assert not list(values.value_classes(tmp_path))


def test_a_statement_or_sbom_that_is_no_object(values: ModuleType) -> None:
    assert values.metadata_class("[1]", "[2]") is None
    assert values.renamed([1], values.IO_KEYS) == [1]


def test_metadata_with_no_value_types_and_an_unusable_sbom(
    values: ModuleType, tmp_path: Path
) -> None:
    old, new = _meta({"labels": ["a"]}), _meta({"label": ["a"]})
    assert values.metadata_class(old, new) == "metadata-keys-singular"
    for side in ("base", "head"):
        folder = tmp_path / side / "model-x" / "both-full"
        folder.mkdir(parents=True)
        (folder / "sbom.json").write_bytes(b"not json")
    assert not list(values.value_classes(tmp_path))


_OLD = {
    "schema": "https://x/artifact-metadata/1",
    "kind": "artifact-metadata",
    "metadata": {"n": "1"},
    "valueTypes": {"n": "integer"},
    "truncated": True,
    "truncatedKeyCount": 3,
    "truncatedKeys": ["a"],
    "maxEntries": 1000,
    "maxMetadataBytes": 500,
}
_TODAY = {
    "schema": "https://x/artifact-metadata/1",
    "kind": "artifact-metadata",
    "metadata": {"n": "1"},
    "value_type": {"n": "integer"},
    "truncated": True,
    "truncated_key_count": 3,
    "truncated_key": ["a"],
}


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (_OLD, _TODAY, "metadata-record"),
        (_OLD, {**_TODAY, "truncated_key_count": 2}, "UNEXPLAINED"),
        (_OLD, {**_TODAY, "truncated": 1}, "UNEXPLAINED"),
        (_OLD, {**_TODAY, "truncated_key_count": 3.0}, "UNEXPLAINED"),
        ({**_OLD, "schema": "https://x/artifact-metadata/1"}, _TODAY, "UNEXPLAINED"),
    ],
    ids=["renamed", "count-moved", "flag-a-number", "count-a-float", "older"],
)
def test_the_record_of_0_25_2_as_todays(
    values: ModuleType, old: dict[str, Any], new: dict[str, Any], expected: str
) -> None:
    assert values.metadata_class(json.dumps(old), json.dumps(new)) == expected
