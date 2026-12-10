# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the change "the type of a model, only when observed"
(``scripts/content_sweep/_cs_type_classes.py``, ``_cs_type_values.py``):
a constant type removed, a type read from an operator with its claim,
else ``UNEXPLAINED``. A class must not hide a loss: most cases here are
counter-examples.

See also: ``test_content_sweep_entry_classes.py`` (the entries' classes).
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
_COMPACT: dict[str, Any] = {"sort_keys": True, "separators": (",", ":")}
_NOT, _FROM, _UN = "type-not-observed", "type-from-operator", "UNEXPLAINED"
_NN, _NP, _LM = ["neural network"], ["numpy array"], ["linear model"]
_KEY = "type_of_model"
_NAME = {"name": {"source": "m", "kind": "artifact-content"}}
_OLD_LINE = "Metadata provenance: type_of_model: Source: a.npy | Field: format type"
_AT = "/graph/node/1/op_type"


def _o12(source: str = "m.onnx", **over: str) -> dict[str, str]:
    claim = {
        "asserter": "sbom-tool",
        "basis": "measured",
        "kind": "artifact-content",
        "location": _AT,
        "method": "derived",
        "source": source,
        "technique": "code-lookup",
    }
    return {**claim, **over}


def _o12_line(location: str = _AT) -> str:
    return (
        "Metadata provenance/2: type_of_model: Source: m.onnx | Kind: "
        f"artifact-content | Location: {location} | Asserter: sbom-tool"
        " | Method: derived | Technique: code-lookup | Basis: measured"
    )


@pytest.fixture(name="classes")
def classes_fixture(content_sweep: dict[str, ModuleType]) -> ModuleType:
    """The module, loaded as its siblings are (their folder on the path)."""
    assert "_cs_facts" in content_sweep
    return importlib.import_module("_cs_type_classes")


# pylint: disable-next=too-many-arguments
def _sbom(
    file: str,
    kind: list[str] | None = None,
    *,
    legacy: dict[str, Any] | None = None,
    field: dict[str, Any] | None = None,
    comment: str | None = None,
    **more: Any,
) -> Any:
    """A model element of the file *file* with the type *kind*, its fields
    statement (the ``name`` claim always, so the base has an entry) and
    its comment."""
    model: dict[str, Any] = {
        "type": "ai_AIPackage",
        "spdxId": MODEL,
        "name": "m",
        "software_packageUrl": f"pkg:generic/{file}?checksum=sha256:00",
        **more,
    }
    if kind is not None:
        model["ai_typeOfModel"] = kind
    if comment is not None:
        model["comment"] = comment
    statement = {"kind": "fields", "field": {**_NAME, **(field or {})}}
    if legacy:
        statement["legacy"] = legacy
    note = {
        "type": "Annotation",
        "spdxId": NOTE,
        "subject": MODEL,
        "statement": json.dumps(statement, **_COMPACT),
    }
    return {"@graph": [model, note]}


def _save(out: Path, side: str, sbom: Any, run: str = "model-x/both-full") -> None:
    folder = out / side / run
    folder.mkdir(parents=True)
    (folder / "sbom.json").write_text(json.dumps(sbom), encoding="utf-8")


def _classes(classes: ModuleType, out: Path, base: Any, head: Any) -> dict[str, int]:
    """The count of each class of *base* against *head*, beside a run that
    is equal on both sides and holds a type (the sweep's guard needs one
    on the base)."""
    anchor = _sbom("g.gguf", ["llama"], field={"architecture": {"source": "g"}})
    for side, sbom in (("base", base), ("head", head)):
        _save(out, side, sbom)
        _save(out, side, anchor, "model-anchor/both-full")
    status, _, counts = classes.sweep_classes(out)
    assert status == (1 if _UN in counts else 0)
    return {name: len(groups) for name, groups in counts.items()}


_NUMPY_ENTRY = {_KEY: {"location": "format type", "source": "a.npy"}}


@pytest.mark.parametrize(
    ("base", "head", "expected"),
    [
        (_sbom("m.onnx", _NN), _sbom("m.onnx"), {_NOT: 1}),
        (
            _sbom("a.npy", _NP, legacy=_NUMPY_ENTRY, comment=_OLD_LINE),
            _sbom("a.npy"),
            {_NOT: 1},
        ),
        (
            _sbom("a.npz", _NP, comment=_OLD_LINE.replace("npy", "npz")),
            _sbom("a.npz"),
            {_NOT: 1},
        ),
        (
            _sbom("m.onnx"),
            _sbom("m.onnx", _LM, field={_KEY: _o12()}, comment=_o12_line()),
            {_FROM: 1},
        ),
        (_sbom("m.onnx", _NN), _sbom("m.onnx", _NN), {}),
    ],
    ids=["onnx-constant", "numpy-both-forms", "numpy-comment", "operator", "equal"],
)
def test_the_ruled_changes_are_in_their_class(
    classes: ModuleType, tmp_path: Path, base: Any, head: Any, expected: dict[str, int]
) -> None:
    assert _classes(classes, tmp_path, base, head) == expected


@pytest.mark.parametrize(
    ("base", "head"),
    [
        # a type removed on another format
        (_sbom("m.bin", ["supervised"]), _sbom("m.bin")),
        # the ONNX constant on a file of another format, and the reverse
        (_sbom("m.gguf", _NN), _sbom("m.gguf")),
        (_sbom("m.onnx", _NP), _sbom("m.onnx")),
        # a type changed rather than removed
        (_sbom("m.onnx", _NN), _sbom("m.onnx", _LM)),
        (_sbom("m.onnx", _NN), _sbom("m.onnx", _LM, field={_KEY: _o12()})),
        # the constant beside another type, or not a list of one text
        (_sbom("m.onnx", [*_NN, "llama"]), _sbom("m.onnx")),
        (_sbom("m.onnx", ai_typeOfModel="neural network"), _sbom("m.onnx")),
        # the ONNX type had an entry: it was no constant without one
        (_sbom("m.onnx", _NN, field={_KEY: _o12()}), _sbom("m.onnx")),
        (
            _sbom("m.onnx", _NN, field={_KEY: _o12()}),
            _sbom("m.onnx", field={_KEY: _o12()}),
        ),
        # NumPy's constant gone, its entry kept; or the entry is not the
        # constant's (another field, a facet more, another file)
        (_sbom("a.npy", _NP, legacy=_NUMPY_ENTRY), _sbom("a.npy", legacy=_NUMPY_ENTRY)),
        (
            _sbom("a.npy", _NP, legacy={_KEY: {"location": "k", "source": "a.npy"}}),
            _sbom("a.npy"),
        ),
        (
            _sbom("a.npy", _NP, legacy={_KEY: {**_NUMPY_ENTRY[_KEY], "method": "x"}}),
            _sbom("a.npy"),
        ),
        (_sbom("b.npy", _NP, legacy=_NUMPY_ENTRY), _sbom("b.npy")),
        # the constant removed, and something else moved with it
        (_sbom("m.onnx", _NN, description="d"), _sbom("m.onnx")),
        (_sbom("m.onnx", _NN), _sbom("m.onnx", name="other")),
        (_sbom("m.onnx", _NN, field={"version": {"source": "m"}}), _sbom("m.onnx")),
        (_sbom("m.onnx", _NN, comment="Written by: a"), _sbom("m.onnx", comment="b")),
        # an entry lost, the value kept
        (_sbom("a.npy", _NP, legacy=_NUMPY_ENTRY), _sbom("a.npy", _NP)),
        # a type added with no claim, or a claim that is not O12
        (_sbom("m.onnx"), _sbom("m.onnx", _LM)),
        (_sbom("m.onnx"), _sbom("m.onnx", _LM, field={_KEY: _o12(technique="x")})),
        (
            _sbom("m.onnx"),
            _sbom("m.onnx", _LM, field={_KEY: _o12(location="/graph/name")}),
        ),
        (
            _sbom("m.onnx"),
            _sbom("m.onnx", _LM, field={_KEY: _o12(location=_AT + "/x")}),
        ),
        (
            _sbom("m.onnx"),
            _sbom("m.onnx", _LM, field={_KEY: _o12(source="other.onnx")}),
        ),
        (_sbom("m.onnx"), _sbom("m.onnx", _LM, field={_KEY: _o12(note="n")})),
        (_sbom("m.onnx"), _sbom("m.onnx", _LM, legacy={_KEY: _o12()})),
        (
            _sbom("m.onnx"),
            _sbom("m.onnx", _LM, comment=_o12_line("/graph/node/01/op_type")),
        ),
        # a word outside the table; the table's word on another format
        (_sbom("m.onnx"), _sbom("m.onnx", ["transformer"], field={_KEY: _o12()})),
        (_sbom("m.gguf"), _sbom("m.gguf", _LM, field={_KEY: _o12("m.gguf")})),
        # the element is no model
        (_sbom("m.onnx", _NN, type="software_Package"), _sbom("m.onnx", type="x")),
        # the model has no file name to tell its format by
        (
            _sbom("m.onnx", _NN, software_packageUrl="pkg:huggingface/a/m.onnx"),
            _sbom("m.onnx", software_packageUrl="pkg:huggingface/a/m.onnx"),
        ),
    ],
)
def test_anything_else_is_unexplained(
    classes: ModuleType, tmp_path: Path, base: Any, head: Any
) -> None:
    """Counter-examples: none is in a named class."""
    found = _classes(classes, tmp_path, base, head)
    assert found.get(_UN, 0) >= 1
    assert set(found) == {_UN}


def test_an_element_or_a_property_lost_is_unexplained(
    classes: ModuleType, tmp_path: Path
) -> None:
    """An element the head lacks loses every value; a value of an element
    that is no model is read as any other."""
    base = _sbom("m.onnx", _NN)
    base["@graph"].append({"type": "software_File", "spdxId": "f", "name": "x"})
    head = _sbom("m.onnx")
    assert _classes(classes, tmp_path, base, head) == {_NOT: 1, _UN: 1}


def test_the_exit_status_and_the_lines(
    classes: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "ok"
    _save(out, "base", _sbom("m.onnx", _NN))
    _save(out, "head", _sbom("m.onnx"))
    _save(out, "base", _sbom("m.onnx", _NN), "model-x/comment-full")
    _save(out, "head", _sbom("m.onnx"), "model-x/comment-full")
    assert classes.main([str(out)]) == 0
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        f"CLASS={_NOT} RUN=model-x/{config} ELEMENT={json.dumps(MODEL)}"
        ' MOVES="value-removed:ai_typeOfModel"'
        for config in ("both-full", "comment-full")
    ] + [
        f"NO_ENTRY=base RUN=model-x/{config} ELEMENT={json.dumps(MODEL)}"
        " PROPERTY=ai_typeOfModel"
        for config in ("both-full", "comment-full")
    ]
    assert f"INFO: type classes: {_NOT}: COUNT=2 CASES=1\n" in captured.err
    assert "no entry: base: LISTED=2 RUN_RECORD_DEFAULT=2\n" in captured.err
    assert "no entry: head: LISTED=0 RUN_RECORD_DEFAULT=2\n" in captured.err
    bad = tmp_path / "bad"
    _save(bad, "base", _sbom("m.onnx", _NN))
    _save(bad, "head", _sbom("m.onnx", _LM, ai_domain=["x"]))
    assert classes.main([str(bad)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith(f"CLASS={_UN} ")
    assert '"value-changed:ai_typeOfModel,value-added:ai_domain"' in lines[0]
    # the type without an entry was so on the base; the domain is new
    assert [line.rpartition("PROPERTY=")[2] for line in lines if "=head" in line] == [
        f"ai_domain CLASS={_UN}",
        "ai_typeOfModel",
    ]


def test_a_sweep_that_recorded_nothing_proves_nothing(
    classes: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Exit 2: no saved run on a side, or no type of model on the base."""
    (tmp_path / "base").mkdir()
    assert classes.main([str(tmp_path)]) == 2
    assert "base: no saved run" in capsys.readouterr().err
    _save(tmp_path, "base", _sbom("m.onnx"))
    assert classes.main([str(tmp_path)]) == 2
    assert "head: no saved run" in capsys.readouterr().err
    _save(tmp_path, "head", _sbom("m.onnx"))
    assert classes.main([str(tmp_path)]) == 2
    assert "no ai_typeOfModel to compare" in capsys.readouterr().err


def test_values_are_read_without_what_another_reader_holds(
    classes: ModuleType,
) -> None:
    """The comment without its provenance lines, a fields statement
    without its maps of entries, any other statement whole; a graph that
    is none has no value."""
    values = importlib.import_module("_cs_type_values")
    sbom = _sbom("m.onnx", _NN, comment=f"Written by: a\n{_OLD_LINE}")
    sbom["@graph"] += [
        {"type": "Annotation", "spdxId": "r", "statement": '{"kind":"run","n":1}'},
        {"type": "Annotation", "spdxId": "t", "statement": "plain"},
        {"type": "Annotation", "spdxId": "l", "statement": "[1]"},
        {"type": "Relationship"},
        "text",
    ]
    found = {(v.element, v.name): v.text for v in values.values_of("r/c", sbom)}
    assert found[(MODEL, "comment")] == '"Written by: a"'
    assert found[(NOTE, "statement")] == '{"kind":"fields"}'
    assert found[("r", "statement")] == '{"kind":"run","n":1}'
    assert found[("t", "statement")] == '"plain"'
    assert found[("l", "statement")] == '"[1]"'
    assert (MODEL, "spdxId") not in found and (MODEL, "type") not in found
    only_lines = _sbom("m.onnx", comment=_OLD_LINE)
    assert (MODEL, "comment") not in {
        (v.element, v.name) for v in values.values_of("r/c", only_lines)
    }
    assert values.values_of("r/c", {"@graph": {}}) == []
    assert values.values_of("r/c", []) == []
    assert classes.file_name(None) == ""
    assert classes.file_name('"pkg:pypi/x"') == ""
    assert classes.file_name('"pkg:generic/a%20b.onnx?checksum=sha256:0"') == "a b.onnx"


def test_a_value_with_no_entry(classes: ModuleType) -> None:
    """A property is fed by its fields (either spelling); the type needs an
    entry for each of its values; a hyperparameter one for each key; a
    property no field feeds has none."""
    assert classes.RUN_RECORD_DEFAULTS == ("software_packageUrl", "verifiedUsing")
    values = importlib.import_module("_cs_type_values")
    entries = importlib.import_module("_cs_entries")
    fields: dict[str, dict[str, str]] = {
        "architecture": {},
        "hyperparameters.dim": {},
        "hyperparameter.ws": {},
        "parameter_count": {},
        "quantization": {},
        "inputs": {},
    }
    sbom = _sbom(
        "m.gguf",
        ["transformer", "llama"],
        field=fields,
        ai_hyperparameter=[
            {"key": key, "value": "1"}
            for key in ("dim", "ws", "parameters", "quantization", "epoch")
        ]
        + ["text"],
        ai_informationAboutApplication="{}",
        ai_domain=["x"],
        ai_metric=[],
        verifiedUsing=[],
        creationInfo="_:c",
        comment="c",
    )
    found = values.no_entry(
        values.values_of("r/c", sbom), entries.entries_of("r/c", sbom)
    )
    assert [value.name for value in found] == [
        "ai_domain",
        "ai_hyperparameter",  # epoch
        "ai_metric",
        "ai_typeOfModel",  # two values, one entry
        "software_packageUrl",
        "verifiedUsing",
    ]
    fed = _sbom("m.gguf", ["llama"], field={"architecture": {}})
    assert [
        value.name
        for value in values.no_entry(
            values.values_of("r/c", fed), entries.entries_of("r/c", fed)
        )
    ] == ["software_packageUrl"]
