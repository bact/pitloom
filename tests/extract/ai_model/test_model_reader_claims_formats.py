# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of the NumPy, PyTorch, PT2, fastText and CRFsuite readers
(wiring step 3): each site carries the facets of ``claims.md`` and writes
them in the claim form.

The ``*_entries`` tests pin the entries as written, the owner's four
rulings of 2026-12-09 among them (a tool as ``<name> <version>``; a JSON
Pointer that is the real path in the file; a PT2 member by its full name
in the archive; a field at fixed bytes as ``<part>/<label>[bytes a-b]``);
the ``*_facets`` tests read the claims through a spy
(:mod:`tests.extract.ai_model.claim_spy`). A pickle is only ever read by
Pitloom's own reader, which runs none of it.

See also: tests/extract/ai_model/test_model_reader_claims_keras.py (HDF5,
Keras), test_model_reader_claims.py (GGUF).
"""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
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
from tests.extract.ai_model.entry_text import (
    from_stated,
    legacy,
    made,
    of_facets,
    stated,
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
    """The entries of N2 to N4. The version bytes are addressed as a field
    at fixed bytes, ``<part>/<label>[bytes a-b]``, counted from 0 and
    inclusive (ruled), the format version (N1) among them; no type of
    model and so no entry for one (N5: written only when observed)."""
    assert _npy(tmp_path).provenance == {
        "format_version": stated("a.npy", "header/version[bytes 6-7]"),
        "property.header_encoding": from_stated(
            "a.npy", "header/version[bytes 6-7]", "code-lookup"
        ),
        "property.array_shape": stated("a.npy", "header/shape"),
        "property.array_dtype": stated("a.npy", "header/descr"),
    }
    assert _npz(tmp_path).provenance == {
        "property.array_count": made("b.npz", None, "element-count"),
    }


def test_the_numpy_facets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The encoding is looked up from the version bytes, the shape and the
    dtype are read at their header keys, the member count is Pitloom's own
    with no location; the format version is read at the version bytes, and
    no type of model is written."""
    seen = spy_claims(monkeypatch)
    _npy(tmp_path)
    _npz(tmp_path)
    encoding, count = "property.header_encoding", "property.array_count"
    assert [w.claim.field for w in seen] == [
        "format_version",
        encoding,
        "property.array_shape",
        "property.array_dtype",
        count,
    ]
    assert written(seen, encoding) == [
        row(encoding, "a.npy", "header/version[bytes 6-7]", *LOOKED_UP)
    ]
    for key, location in (("shape", "header/shape"), ("dtype", "header/descr")):
        field = f"property.array_{key}"
        assert written(seen, field) == [row(field, "a.npy", location)]
    assert written(seen, count) == [row(count, "b.npz", None, *COUNTED)]
    assert written(seen, "format_version") == [
        row("format_version", "a.npy", "header/version[bytes 6-7]")
    ]


# --- PyTorch ---------------------------------------------------------------


def _raw_pickle(tmp_path: Path) -> AiModelMetadata:
    pytest.importorskip("fickling.fickle")
    path = tmp_path / "raw.pt"
    path.write_bytes(_RAW_PICKLE)
    return read_pytorch(path)


def _parsed(label: str, member: str | None) -> str:
    """The entry of a class name fickling parsed: the tool as its name, a
    space and its version (ruled), never ``name==version``."""
    where = "" if member is None else f" | Location: {member}"
    return (
        f"Source: {label} | Kind: artifact-content{where} | Asserter: originator"
        f" | Method: parsed | Tool: fickling {version('fickling')}"
        " | Basis: declared"
    )


def test_the_pytorch_entries(tmp_path: Path) -> None:
    """The entries of Y2 (an archive's pickle member), Y3 and Y4 (a raw
    pickle, the whole file: no location)."""
    pytest.importorskip("fickling.fickle")
    archive = read_pytorch(_fixture(_PT)).provenance
    assert archive["type_of_model"] == _parsed(_PT.name, "entire_model/data.pkl")
    assert "==" not in archive["type_of_model"]
    assert _raw_pickle(tmp_path).provenance == {
        "property.format_detail": made("raw.pt", None, "format-signature"),
        "type_of_model": _parsed("raw.pt", None),
    }


def test_the_pytorch_facets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The class name is parsed by fickling (named, with its version) at
    the pickle member, or in the file itself (no location); a raw pickle is
    told from the file's signature."""
    pytest.importorskip("fickling.fickle")
    seen = spy_claims(monkeypatch)
    read_pytorch(_fixture(_PT))
    field, tool = "type_of_model", f"fickling {version('fickling')}"
    assert written(seen, field) == [
        row(field, _PT.name, "entire_model/data.pkl", *_PARSED)
    ]
    assert claim_of(seen, field).tool == tool

    seen.clear()
    _raw_pickle(tmp_path)
    detail = "property.format_detail"
    assert written(seen, detail) == [row(detail, "raw.pt", None, *_SIGNATURE)]
    assert written(seen, field) == [row(field, "raw.pt", None, *_PARSED)]
    assert claim_of(seen, field).tool == tool


# --- PT2 -------------------------------------------------------------------

#: Field -> the claim's location in the fixture, whose members are under
#: ``rich_model/``: the full member name as the archive lists it (ruled),
#: and for a key of a JSON member the path where the file holds it (ruled).
_PT2_FIELDS = {
    "format_version": "rich_model/archive_version",
    "description": "rich_model/extra/description",
    "version": "rich_model/extra/model_version",
    "property.author": "rich_model/extra/author",
    "property.tags": "rich_model/extra/tags",
    "originator": "rich_model/extra/author",
    "input": "rich_model/models/model.json#/graph_module/signature/input_specs",
    "output": "rich_model/models/model.json#/graph_module/signature/output_specs",
}
_PT2_LICENCE = "rich_model/extra/license"
_PT2_NOTES = {
    "input": " | Note: kind user_input",
    "output": " | Note: kind user_output",
}
#: Members of an archive with no root folder -> the pointer of the ``name``
#: claim in the last member.
_PT2_NAMES = {
    "meta": ({"METADATA.json": b'{"name": "N"}'}, "#/name"),
    "model-name": (
        {"extra/metadata.json": b'{"name": "", "model_name": "N"}'},
        "#/model_name",
    ),
    "extra": ({"METADATA.json": b'{"name": "N"}', "extra/name": b"E"}, ""),
}


def test_the_pt2_entries() -> None:
    """The entries of Q3, Q4, Q6 to Q8 and Q10 to Q12; the licence (Q5)
    keeps today's form; the PyTorch version (Q13) has none: the SBOM holds
    no framework version."""
    meta = read_pytorch_pt2(_fixture(_PT2))
    provenance = meta.provenance
    expected = {
        field: stated(_PT2.name, location, _PT2_NOTES.get(field, ""))
        for field, location in _PT2_FIELDS.items()
    }
    expected["license"] = legacy(_PT2.name, "extra/license")
    assert _subset(provenance, expected) == expected
    info = meta.format_info
    assert info.format_version and info.framework_version
    assert "framework_version" not in provenance


def test_the_pt2_facets(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each value is read at its member, under the archive's root folder; an
    input or output at the signature's list, the entries taken told by the
    note; the PyTorch version has no claim."""
    seen = spy_claims(monkeypatch)
    read_pytorch_pt2(_fixture(_PT2))
    for field, location in _PT2_FIELDS.items():
        assert written(seen, field) == [row(field, _PT2.name, location)], field
    assert written(seen, "license") == [row("license", _PT2.name, _PT2_LICENCE)]
    assert claim_of(seen, "input").note == "kind user_input"
    assert claim_of(seen, "output").note == "kind user_output"
    assert claim_of(seen, "license").note is None
    assert not written(seen, "framework_version")


def _pt2(tmp_path: Path, case: str) -> AiModelMetadata:
    path = tmp_path / "m.pt2"
    path.write_bytes(dated_zip(_PT2_NAMES[case][0]))
    return read_pytorch_pt2(path)


@pytest.mark.parametrize("case", sorted(_PT2_NAMES))
def test_the_pt2_name_entries(tmp_path: Path, case: str) -> None:
    """The entries of Q1 (a metadata JSON's ``name``, else ``model_name``:
    the member, ``#`` and a pointer) and Q2 (``extra/name``, which wins)."""
    meta = _pt2(tmp_path, case)
    members, pointer = _PT2_NAMES[case]
    assert meta.name == ("E" if case == "extra" else "N")
    assert meta.provenance["name"] == stated("m.pt2", f"{sorted(members)[-1]}{pointer}")


@pytest.mark.parametrize("case", sorted(_PT2_NAMES))
def test_the_pt2_name_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """Q1 is read at the key of the JSON member (``#`` and a pointer), Q2
    at its member; the last claim written is the one kept."""
    seen = spy_claims(monkeypatch)
    _pt2(tmp_path, case)
    members, pointer = _PT2_NAMES[case]
    location = f"{sorted(members)[-1]}{pointer}"
    assert written(seen, "name")[-1] == row("name", "m.pt2", location)


def _pt2_rooted(tmp_path: Path) -> AiModelMetadata:
    path = tmp_path / "m.pt2"
    path.write_bytes(dated_zip({"r/extra/version": b"2", "r/x": b""}))
    return read_pytorch_pt2(path)


def test_the_pt2_version_fallback_entry(tmp_path: Path) -> None:
    """The entry of Q4 with ``extra/version`` only: the member's full
    name, its root folder included."""
    version_entry = _pt2_rooted(tmp_path).provenance["version"]
    assert version_entry == stated("m.pt2", "r/extra/version")


def test_the_pt2_version_fallback_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It is read at that member, under the root folder."""
    seen = spy_claims(monkeypatch)
    _pt2_rooted(tmp_path)
    assert written(seen, "version") == [row("version", "m.pt2", "r/extra/version")]


# --- fastText --------------------------------------------------------------

#: Field -> the claim's location and its other facets.
_FASTTEXT_FIELDS: dict[str, tuple[str, tuple[object, ...]]] = {
    "format_version": ("header/version[bytes 4-7]", ()),
    "hyperparameter.dim": ("args/dim", ()),
    "quantization": ("quant_input", LOOKED_UP),
    "type_of_model": ("args/model", LOOKED_UP),
    "domain": ("args/model", IMPLIED),
    "property.lossName": ("args/loss", LOOKED_UP),
    "property.label": ("dictionary", ()),
    "output": ("dictionary", IMPLIED),
}


def _fasttext() -> AiModelMetadata:
    pytest.importorskip("fasttext")
    return read_fasttext(_fixture(_FTZ))


def test_the_fasttext_entries() -> None:
    """The entries of T1 to T7."""
    expected = {
        field: of_facets(_FTZ.name, location, rest)
        for field, (location, rest) in _FASTTEXT_FIELDS.items()
    }
    meta = _fasttext()
    assert _subset(meta.provenance, expected) == expected
    assert meta.format_info.format_version == "12"


def test_the_fasttext_facets(monkeypatch: pytest.MonkeyPatch) -> None:
    """An argument is read at its field of the ``Args`` block; the words for
    the model kind, the loss and the quantisation flag are looked up; the
    domain and the output shape are implied by the format."""
    seen = spy_claims(monkeypatch)
    meta = _fasttext()
    for field, (location, rest) in _FASTTEXT_FIELDS.items():
        assert written(seen, field) == [row(field, _FTZ.name, location, *rest)], field
    assert len(seen) == len(meta.provenance)  # every entry is a claim's


# --- CRFsuite --------------------------------------------------------------

_CRFSUITE_FIELDS: dict[str, tuple[str, tuple[object, ...]]] = {
    "format_version": ("header/version[bytes 12-15]", ()),
    "type_of_model": ("header/type[bytes 8-11]", LOOKED_UP),
    "property.label": ("labels", ()),
    "property.model_type": ("header/type[bytes 8-11]", ()),
    "property.num_attributes": ("header/num_attrs[bytes 24-27]", ()),
    "property.num_features": ("FEAT/num", ()),
    "property.num_labels": ("header/num_labels[bytes 20-23]", ()),
    "description": ("labels", _SUMMARY),
    "output": ("header/type[bytes 8-11]", IMPLIED),
}


def test_the_crfsuite_entries() -> None:
    """The entries of C2 to C4, C6 and C7; the magic (C1) has none: the
    SBOM holds no framework."""
    provenance = read_crfsuite(_fixture(_CRF)).provenance
    expected = {
        field: of_facets(_CRF.name, location, rest)
        for field, (location, rest) in _CRFSUITE_FIELDS.items()
    }
    assert _subset(provenance, expected) == expected
    assert set(provenance) - set(expected) == {"parameter_count"}


def test_the_crfsuite_facets(monkeypatch: pytest.MonkeyPatch) -> None:
    """A header field or a chunk's field is read at its place; the model
    type is looked up, the description composed from the labels, the output
    shape implied by the format; ``magic`` has no claim."""
    seen = spy_claims(monkeypatch)
    read_crfsuite(_fixture(_CRF))
    for field, (location, rest) in _CRFSUITE_FIELDS.items():
        assert written(seen, field) == [row(field, _CRF.name, location, *rest)], field
    assert len(seen) == len(_CRFSUITE_FIELDS) + 1  # and the parameter count


def test_the_entry_helper_spells_each_facet() -> None:
    """A slip in the helper would make every entries test vacuous."""
    assert of_facets("f", "x") == stated("f", "x")
    assert of_facets("f", None, LOOKED_UP) == from_stated("f", None, "code-lookup")
    assert of_facets("f", "x", ("a", "m", "t", "b", ("cut", "split"))) == (
        "Source: f | Kind: artifact-content | Location: x | Asserter: a"
        " | Method: m | Technique: t | Basis: b | Change: cut, split"
    )
