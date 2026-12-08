# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of the NumPy, PyTorch, PT2, fastText and CRFsuite
readers (wiring step 3): each site carries the facets of ``claims.md``
while its entry stays today's string.

The ``*_entries`` tests pin today's strings and read no claim, so they
pass on the tree before the conversion as well; the ``*_facets`` tests
read the claims through a spy (:mod:`tests.extract.ai_model.claim_spy`),
so a wiring slip that keeps the string (a technique or a location
dropped) fails them. A pickle is only ever read by Pitloom's own reader,
which runs none of it.

See also: tests/extract/ai_model/test_model_reader_claims_keras.py (HDF5,
Keras), test_model_reader_claims.py (GGUF).
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.ai_model import pytorch
from pitloom.extract.ai_model.crfsuite import read_crfsuite
from pitloom.extract.ai_model.fasttext import read_fasttext
from pitloom.extract.ai_model.numpy import read_numpy
from pitloom.extract.ai_model.pytorch import read_pytorch
from pitloom.extract.ai_model.pytorch_pt2 import read_pytorch_pt2
from tests.extract.ai_model.claim_spy import (
    COUNTED,
    IMPLIED,
    LOOKED_UP,
    claim_of,
    row,
    spy_claims,
    written,
)
from tests.extract.ai_model.zip_builders import dated_zip

pytestmark = pytest.mark.platform  # model files written and read

_MODELS = Path(__file__).parents[2] / "fixtures" / "aimodels"
_CRF = _MODELS / "crfsuite" / "complete.crfsuite"
_FTZ = _MODELS / "fasttext" / "lid.176.ftz"
_PT = _MODELS / "pytorch" / "example-model.pt"
_PT2 = _MODELS / "pytorch_pt2" / "example-model.pt2"
#: A protocol-2 pickle of ``collections.OrderedDict()``, written by hand.
_RAW_PICKLE = b"\x80\x02ccollections\nOrderedDict\nq\x00)Rq\x01."
_PARSED = ("originator", "parsed", None, "declared", ())
_SUMMARY = ("sbom-tool", "synthesized", "label-summary", "inferred", ())
_SIGNATURE = ("sbom-tool", "derived", "format-signature", "measured", ())


def _fixture(path: Path) -> Path:
    """*path*, a model fixture; skipped when not on disk (a source
    distribution leaves the model files out)."""
    if not path.is_file():
        pytest.skip(f"{path.name} is not on disk")
    return path


def _entries(label: str, **fields: str) -> dict[str, str]:
    """Today's entries of *fields*, each given as ``<Field text>`` or
    ``<Field text>|<Method word>``."""
    entries = {}
    for field, text in fields.items():
        location, _, method = text.partition("|")
        entry = f"Source: {label} | Field: {location}"
        entries[field.replace("__", ".")] = (
            f"{entry} | Method: {method}" if method else entry
        )
    return entries


def _subset(provenance: dict[str, str], expected: dict[str, str]) -> dict[str, str]:
    return {field: provenance[field] for field in expected}


# --- NumPy -----------------------------------------------------------------


def _npy(tmp_path: Path) -> AiModelMetadata:
    np = pytest.importorskip("numpy")
    path = tmp_path / "a.npy"
    np.save(path, np.zeros((2, 3), dtype="float32"))
    return read_numpy(path)


def _npz(tmp_path: Path) -> AiModelMetadata:
    np = pytest.importorskip("numpy")
    path = tmp_path / "b.npz"
    np.savez(path, x=np.zeros(1), y=np.zeros(2))
    return read_numpy(path)


def test_the_numpy_entries(tmp_path: Path) -> None:
    """Today's strings of N2 to N4, and of N1 and N5, which get no claim."""
    assert _npy(tmp_path).provenance == _entries(
        "a.npy",
        format_version=".npy format header version (bytes 6-7)",
        properties__header_encoding=".npy header encoding (from format version)",
        properties__array_shape=".npy header",
        properties__array_dtype=".npy header",
        type_of_model="format type",
    )
    assert _npz(tmp_path).provenance == _entries(
        "b.npz",
        properties__array_count=".npz archive members",
        type_of_model="format type",
    )


def test_the_numpy_facets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The encoding is looked up from the version bytes, the shape and the
    dtype are read at their header keys, the member count is Pitloom's own
    with no location; the format version and the constant type have no
    claim."""
    seen = spy_claims(monkeypatch)
    _npy(tmp_path)
    _npz(tmp_path)
    encoding, count = "properties.header_encoding", "properties.array_count"
    assert [w.claim.field for w in seen] == [
        encoding,
        "properties.array_shape",
        "properties.array_dtype",
        count,
    ]
    assert written(seen, encoding) == [
        row(encoding, "a.npy", "header/version[bytes 6-7]", *LOOKED_UP)
    ]
    for key, location in (("shape", "header/shape"), ("dtype", "header/descr")):
        field = f"properties.array_{key}"
        assert written(seen, field) == [row(field, "a.npy", location)]
    assert written(seen, count) == [row(count, "b.npz", None, *COUNTED)]


# --- PyTorch ---------------------------------------------------------------


def _raw_pickle(tmp_path: Path) -> AiModelMetadata:
    pytest.importorskip("fickling.fickle")
    path = tmp_path / "raw.pt"
    path.write_bytes(_RAW_PICKLE)
    return read_pytorch(path)


def test_the_pytorch_entries(tmp_path: Path) -> None:
    """Today's strings of Y2 (an archive's pickle member), Y3 and Y4 (a
    raw pickle)."""
    pytest.importorskip("fickling.fickle")
    archive = read_pytorch(_fixture(_PT)).provenance
    expected = _entries(_PT.name, type_of_model="entire_model/data.pkl (fickling)")
    assert _subset(archive, expected) == expected
    assert _raw_pickle(tmp_path).provenance == _entries(
        "raw.pt",
        properties__format_detail="raw pickle format",
        type_of_model="raw pickle (fickling)",
    )


def test_the_pytorch_facets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The class name is parsed by fickling (named, with its version) at
    the pickle member, or in the file itself (no location); a raw pickle is
    told from the file's signature."""
    pytest.importorskip("fickling.fickle")
    seen = spy_claims(monkeypatch)
    read_pytorch(_fixture(_PT))
    field, tool = "type_of_model", f"fickling=={version('fickling')}"
    assert written(seen, field) == [
        row(field, _PT.name, "entire_model/data.pkl", *_PARSED)
    ]
    assert claim_of(seen, field).tool == tool

    seen.clear()
    _raw_pickle(tmp_path)
    detail = "properties.format_detail"
    assert written(seen, detail) == [row(detail, "raw.pt", None, *_SIGNATURE)]
    assert written(seen, field) == [row(field, "raw.pt", None, *_PARSED)]
    assert claim_of(seen, field).tool == tool


def test_fickling_without_distribution_metadata_is_named_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fickling that is importable but has no installed distribution (a
    source checkout on the path) is still the tool: its name, no version."""

    def no_distribution(name: str) -> str:
        raise PackageNotFoundError(name)

    monkeypatch.setattr(pytorch, "version", no_distribution)
    seen = spy_claims(monkeypatch)
    _raw_pickle(tmp_path)
    assert claim_of(seen, "type_of_model").tool == "fickling"


# --- PT2 -------------------------------------------------------------------

#: Field -> today's ``Field`` text and the claim's location in the fixture,
#: whose members are under ``rich_model/``.
_PT2_FIELDS = {
    "description": ("extra/description", "rich_model/extra/description"),
    "version": ("extra/model_version", "rich_model/extra/model_version"),
    "license": ("extra/license", "rich_model/extra/license"),
    "properties.author": ("extra/author", "rich_model/extra/author"),
    "properties.tags": ("extra/tags", "rich_model/extra/tags"),
    "originators": ("extra/author", "rich_model/extra/author"),
    "inputs": (
        "models/model.json signature.input_specs user_input",
        "rich_model/models/model.json#/graph_module/signature/input_specs",
    ),
    "outputs": (
        "models/model.json signature.output_specs user_output",
        "rich_model/models/model.json#/graph_module/signature/output_specs",
    ),
}
#: Members of an archive with no root folder -> the ``name`` entry's
#: ``Field`` text and the claim's location.
_PT2_NAMES = {
    "meta": ({"METADATA.json": b'{"name": "N"}'}, "METADATA.json.name", "#/name"),
    "model-name": (
        {"extra/metadata.json": b'{"name": "", "model_name": "N"}'},
        "extra/metadata.json.model_name",
        "#/model_name",
    ),
    "extra": (
        {"METADATA.json": b'{"name": "N"}', "extra/name": b"E"},
        "extra/name",
        "",
    ),
}


def test_the_pt2_entries() -> None:
    """Today's strings of Q3 to Q7 and Q10 to Q12, and of Q8 and Q13, which
    get no claim."""
    provenance = read_pytorch_pt2(_fixture(_PT2)).provenance
    expected = {
        field: f"Source: {_PT2.name} | Field: {text}"
        for field, (text, _) in _PT2_FIELDS.items()
    }
    expected.update(
        _entries(
            _PT2.name,
            format_version="rich_model/archive_version",
            framework_version="models/model.json torch_version",
        )
    )
    assert _subset(provenance, expected) == expected


def test_the_pt2_facets(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each value is read at its member, under the archive's root folder; an
    input or output at the signature's list, the entries taken told by the
    note; the two version entries have no claim."""
    seen = spy_claims(monkeypatch)
    read_pytorch_pt2(_fixture(_PT2))
    for field, (_, location) in _PT2_FIELDS.items():
        assert written(seen, field) == [row(field, _PT2.name, location)], field
    assert claim_of(seen, "inputs").note == "kind user_input"
    assert claim_of(seen, "outputs").note == "kind user_output"
    assert claim_of(seen, "license").note is None
    assert not written(seen, "format_version")
    assert not written(seen, "framework_version")


def _pt2(tmp_path: Path, case: str) -> AiModelMetadata:
    path = tmp_path / "m.pt2"
    path.write_bytes(dated_zip(_PT2_NAMES[case][0]))
    return read_pytorch_pt2(path)


@pytest.mark.parametrize("case", sorted(_PT2_NAMES))
def test_the_pt2_name_entries(tmp_path: Path, case: str) -> None:
    """Today's strings of Q1 (a metadata JSON's ``name``, else
    ``model_name``) and Q2 (``extra/name``, which wins)."""
    meta = _pt2(tmp_path, case)
    assert meta.name == ("E" if case == "extra" else "N")
    assert meta.provenance["name"] == f"Source: m.pt2 | Field: {_PT2_NAMES[case][1]}"


@pytest.mark.parametrize("case", sorted(_PT2_NAMES))
def test_the_pt2_name_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """Q1 is read at the key of the JSON member (``#`` and a pointer), Q2
    at its member; the last claim written is the one kept."""
    seen = spy_claims(monkeypatch)
    _pt2(tmp_path, case)
    members, _, pointer = _PT2_NAMES[case]
    location = f"{sorted(members)[-1]}{pointer}"
    assert written(seen, "name")[-1] == row("name", "m.pt2", location)


def _pt2_rooted(tmp_path: Path) -> AiModelMetadata:
    path = tmp_path / "m.pt2"
    path.write_bytes(dated_zip({"r/extra/version": b"2", "r/x": b""}))
    return read_pytorch_pt2(path)


def test_the_pt2_version_fallback_entry(tmp_path: Path) -> None:
    """Today's string of Q4 with ``extra/version`` only, in a root folder."""
    version_entry = _pt2_rooted(tmp_path).provenance["version"]
    assert version_entry == "Source: m.pt2 | Field: extra/version"


def test_the_pt2_version_fallback_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It is read at that member, under the root folder."""
    seen = spy_claims(monkeypatch)
    _pt2_rooted(tmp_path)
    assert written(seen, "version") == [row("version", "m.pt2", "r/extra/version")]


# --- fastText --------------------------------------------------------------

#: Field -> today's entry text, the claim's location and its other facets.
_FASTTEXT_FIELDS: dict[str, tuple[str, str, tuple[object, ...]]] = {
    "hyperparameters.dim": ("args.dim", "args/dim", ()),
    "quantization": ("quant_input", "quant_input", LOOKED_UP),
    "type_of_model": ("args.model", "args/model", LOOKED_UP),
    "domain": ("args.model|derived_from_format", "args/model", IMPLIED),
    "properties.lossName": ("args.loss", "args/loss", LOOKED_UP),
    "properties.labels": ("labels", "dictionary", ()),
    "outputs": (
        "labels (supervised class count)|derived_from_format",
        "dictionary",
        IMPLIED,
    ),
}


def _fasttext() -> AiModelMetadata:
    pytest.importorskip("fasttext")
    return read_fasttext(_fixture(_FTZ))


def test_the_fasttext_entries() -> None:
    """Today's strings of T1 to T7."""
    expected = _entries(
        _FTZ.name, **{field: text for field, (text, *_) in _FASTTEXT_FIELDS.items()}
    )
    assert _subset(_fasttext().provenance, expected) == expected


def test_the_fasttext_facets(monkeypatch: pytest.MonkeyPatch) -> None:
    """An argument is read at its field of the ``Args`` block; the words for
    the model kind, the loss and the quantisation flag are looked up; the
    domain and the output shape are implied by the format."""
    seen = spy_claims(monkeypatch)
    meta = _fasttext()
    for field, (_, location, rest) in _FASTTEXT_FIELDS.items():
        assert written(seen, field) == [row(field, _FTZ.name, location, *rest)], field
    assert len(seen) == len(meta.provenance)  # every entry is a claim's


# --- CRFsuite --------------------------------------------------------------

_CRFSUITE_FIELDS: dict[str, tuple[str, str, tuple[object, ...]]] = {
    "type_of_model": ("header.type|crfsuite_model_type", "header/type", LOOKED_UP),
    "properties.labels": ("labels CQDB", "labels", ()),
    "properties.model_type": ("header.type", "header/type", ()),
    "properties.num_attributes": ("header.num_attrs", "header/num_attrs", ()),
    "properties.num_features": ("FEAT.num", "FEAT/num", ()),
    "properties.num_labels": ("header.num_labels", "header/num_labels", ()),
    "description": ("labels CQDB|generated_from_labels", "labels", _SUMMARY),
    "outputs": (
        "header.type (one label per item)|derived_from_format",
        "header/type",
        IMPLIED,
    ),
}


def test_the_crfsuite_entries() -> None:
    """Today's strings of C3, C4, C6 and C7, and of C1 and C2, which get no
    claim."""
    expected = _entries(
        _CRF.name,
        framework="magic",
        format_version="version",
        **{field: text for field, (text, *_) in _CRFSUITE_FIELDS.items()},
    )
    assert _subset(read_crfsuite(_fixture(_CRF)).provenance, expected) == expected


def test_the_crfsuite_facets(monkeypatch: pytest.MonkeyPatch) -> None:
    """A header field or a chunk's field is read at its place; the model
    type is looked up, the description composed from the labels, the output
    shape implied by the format; ``magic`` and ``version`` have no claim."""
    seen = spy_claims(monkeypatch)
    read_crfsuite(_fixture(_CRF))
    for field, (_, location, rest) in _CRFSUITE_FIELDS.items():
        assert written(seen, field) == [row(field, _CRF.name, location, *rest)], field
    assert len(seen) == len(_CRFSUITE_FIELDS)


def test_the_entry_helpers_of_this_file() -> None:
    """A slip in the helpers would make every entries test vacuous."""
    assert _entries("f", a__b="x|m", c="y") == {
        "a.b": "Source: f | Field: x | Method: m",
        "c": "Source: f | Field: y",
    }
