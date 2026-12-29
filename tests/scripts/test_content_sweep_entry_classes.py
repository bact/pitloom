# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The named classes of the entries that moved in a sweep
(``scripts/content_sweep/_cs_entry_classes.py``): every move of one key
in one class of the AI model readers' output change, else
``unexplained``.

See also: ``test_content_sweep_entries.py`` (the moves themselves).
"""

import importlib
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

MODEL = "https://x/d#M-1"
_COMPACT: dict[str, Any] = {"sort_keys": True, "separators": (",", ":")}
_READ = {"asserter": "originator", "basis": "declared", "kind": "artifact-content"}
_STEM = {
    "asserter": "sbom-tool",
    "basis": "inferred",
    "kind": "artifact-name",
    "method": "synthesized",
    "technique": "file-name-stem",
}


@pytest.fixture(name="classes")
def classes_fixture(content_sweep: dict[str, ModuleType]) -> ModuleType:
    """The module, loaded as its siblings are (their folder on the path)."""
    assert "_cs_facts" in content_sweep
    return importlib.import_module("_cs_entry_classes")


def _sbom(legacy: dict[str, Any], field: dict[str, Any], comment: str) -> Any:
    statement = {"kind": "fields", "legacy": legacy, "field": field}
    return {
        "@graph": [
            {"type": "ai_AIPackage", "spdxId": MODEL, "comment": comment},
            {
                "type": "Annotation",
                "subject": MODEL,
                "statement": json.dumps(statement, **_COMPACT),
            },
        ]
    }


def _save(out: Path, side: str, sbom: Any) -> None:
    folder = out / side / "model-x" / "both-full"
    folder.mkdir(parents=True)
    (folder / "sbom.json").write_text(json.dumps(sbom), encoding="utf-8")


def _claim(source: str, **more: str) -> dict[str, str]:
    return {**_READ, "source": source, "location": "k", **more}


def _string(source: str, container: str = "") -> str:
    held = f" | Container: {container}" if container else ""
    return (
        f"Source: {source} | Kind: artifact-content | Location: k{held}"
        " | Asserter: originator | Basis: declared"
    )


def _classes(classes: ModuleType, out: Path, base: Any, head: Any) -> list[str]:
    _save(out, "base", base)
    _save(out, "head", head)
    found = (
        classes.saved_entries(out / "base")[1],
        classes.saved_entries(out / "head")[1],
    )
    moves = classes.compare(*found)
    return [classes.classify(g[2], m) for g, m in classes.grouped(moves).items()]


_OLD = {"source": "m.gguf", "location": "k"}
_OLD_LINE = "Metadata provenance: v: Source: m.gguf | Field: k"


@pytest.mark.parametrize(
    ("base", "head", "expected"),
    [
        (
            _sbom({"v": _OLD}, {}, _OLD_LINE),
            _sbom(
                {},
                {"v": _claim("m.gguf")},
                "Metadata provenance/1: v: " + _string("m.gguf"),
            ),
            "claim-form",
        ),
        (
            _sbom({"v": _OLD}, {}, ""),
            _sbom({}, {"v": _claim("d/m.gguf", container="w.whl")}, ""),
            "claim-form-contained",
        ),
        (
            _sbom(
                {"name": {"source": "Pitloom generator", "method": "file_name_stem"}},
                {},
                "",
            ),
            _sbom({}, {"name": {**_STEM, "source": "m.gguf"}}, ""),
            "claim-form-stem-name",
        ),
        (
            _sbom(
                {},
                {"v": _claim("m.gguf")},
                "Metadata provenance/1: v: " + _string("m.gguf"),
            ),
            _sbom(
                {},
                {"v": _claim("d/m.gguf", container="w.whl")},
                "Metadata provenance/1: v: " + _string("d/m.gguf", "w.whl"),
            ),
            "archive-container-canonical",
        ),
        (
            _sbom({"format_version": _OLD}, {}, ""),
            _sbom({}, {}, ""),
            "dropped-by-ruling",
        ),
    ],
    ids=["claim-form", "contained", "stem-name", "container-named", "dropped"],
)
def test_each_named_class(
    classes: ModuleType, tmp_path: Path, base: Any, head: Any, expected: str
) -> None:
    assert _classes(classes, tmp_path, base, head) == [expected]
    assert classes.main([str(tmp_path)]) == 0


_UNEXPLAINED = [
    # an entry lost with no claim: a loss
    (_sbom({"v": _OLD}, {}, ""), _sbom({}, {}, "")),
    # the comment entry lost, its claim only in the statement: a loss
    (
        _sbom({"v": _OLD}, {}, _OLD_LINE),
        _sbom({}, {"v": _claim("m.gguf")}, ""),
    ),
    # a claim of another file
    (_sbom({"v": _OLD}, {}, ""), _sbom({}, {"v": _claim("n.gguf")}, "")),
    # a contained claim of another file
    (
        _sbom({"v": _OLD}, {}, ""),
        _sbom({}, {"v": _claim("d/n.gguf", container="w.whl")}, ""),
    ),
    # the generator's entry turned into a claim of another technique
    (
        _sbom({"name": {"source": "Pitloom generator"}}, {}, ""),
        _sbom({}, {"name": {**_STEM, "source": "m.gguf", "technique": "x"}}, ""),
    ),
    # a claim changed in more than its source
    (
        _sbom({}, {"v": _claim("m.gguf")}, ""),
        _sbom({}, {"v": _claim("d/m.gguf", container="w.whl", basis="x")}, ""),
    ),
    # a claim renamed with no container
    (_sbom({}, {"v": _claim("m.gguf")}, ""), _sbom({}, {"v": _claim("d/m.gguf")}, "")),
    # an entry of the old form changed
    (_sbom({"v": _OLD}, {}, ""), _sbom({"v": {"source": "x"}}, {}, "")),
    # an entry added, no entry lost
    (_sbom({}, {}, ""), _sbom({}, {"v": _claim("m.gguf")}, "")),
    # an entry lost and another of the same form added
    (_sbom({"v": _OLD}, {}, ""), _sbom({"v": _OLD, "w": _OLD}, {}, "")),
]


@pytest.mark.parametrize("pair", _UNEXPLAINED, ids=[str(i) for i in range(10)])
def test_anything_else_is_unexplained(
    classes: ModuleType, tmp_path: Path, pair: tuple[Any, Any]
) -> None:
    assert "UNEXPLAINED" in _classes(classes, tmp_path, *pair)
    assert classes.main([str(tmp_path)]) == 1


def test_two_moves_of_one_form_are_unexplained(classes: ModuleType) -> None:
    """A key moved twice in one form (two indexes) is not one move."""
    entries = importlib.import_module("_cs_entries")
    entry = entries.Entry("r", MODEL, "ai_AIPackage", "legacy", "v", 0, "{}")
    moves = [entries.Move("entry-lost", entry, "{}", None)] * 2
    assert classes.classify("v", moves) == "UNEXPLAINED"


def test_a_record_that_is_no_object_is_read_whole(classes: ModuleType) -> None:
    assert classes.facets("field", "[1]") == {"": [1]}
    assert classes.facets("comment/1", "odd | Kind: x") == {"": "odd", "kind": "x"}


def test_a_side_with_no_run_fails(classes: ModuleType, tmp_path: Path) -> None:
    _save(tmp_path, "base", _sbom({}, {}, ""))
    assert classes.main([str(tmp_path)]) == 2


def test_the_line_of_a_class(classes: ModuleType, tmp_path: Path) -> None:
    base, head = _sbom({"format_version": _OLD}, {}, ""), _sbom({}, {}, "")
    _save(tmp_path, "base", base)
    _save(tmp_path, "head", head)
    moves = classes.compare(
        classes.saved_entries(tmp_path / "base")[1],
        classes.saved_entries(tmp_path / "head")[1],
    )
    ((group, found),) = classes.grouped(moves).items()
    assert classes.class_line("dropped-by-ruling", group, found) == (
        f'CLASS=dropped-by-ruling RUN=model-x/both-full ELEMENT="{MODEL}"'
        ' KEY="format_version" FORMS=entry-lost:legacy'
    )


@pytest.mark.parametrize(
    ("key", "older"),
    [
        ("property.a.b", "properties.a.b"),
        ("property.label", "properties.labels"),
        ("property.archive_content", "properties.archive_contents"),
        ("hyperparameter.label", "hyperparameters.label"),
        ("hyperparameter.k", "hyperparameters.k"),
        ("author", "originators"),
        ("file_contributor", "file_contributors"),
        ("property.loss_name", "properties.lossName"),
        ("property.feature_count", "properties.num_features"),
        ("input", "inputs"),
        ("output", "outputs"),
        ("dataset", "datasets"),
        ("name", "name"),
        ("properties.x", "properties.x"),
    ],
)
def test_a_singular_key_is_read_in_its_older_spelling(
    classes: ModuleType, key: str, older: str
) -> None:
    assert classes.older_key(key) == older


def test_a_renamed_key_is_classed_under_its_older_spelling_and_counted(
    classes: ModuleType, tmp_path: Path
) -> None:
    """``properties.v`` in the base, ``property.v`` as a claim: one claim-form
    move, one renamed key."""
    _save(tmp_path, "base", _sbom({"properties.v": _OLD}, {}, ""))
    _save(tmp_path, "head", _sbom({}, {"property.v": _claim("m.gguf")}, ""))
    entries = classes.saved_entries(tmp_path / "head")[1]
    older, renamed = classes.in_older_keys(entries)
    assert renamed == 1 and {e.key for e in older} == {"properties.v"}
    moves = classes.compare(classes.saved_entries(tmp_path / "base")[1], older)
    groups = classes.grouped(moves)
    assert [classes.classify(g[2], m) for g, m in groups.items()] == ["claim-form"]
    assert classes.main([str(tmp_path)]) == 0
