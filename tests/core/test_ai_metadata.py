# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the name helpers of :class:`pitloom.core.ai_metadata.AiModelMetadata`
and for :attr:`pitloom.core.ai_metadata.AiModelFormatInfo.shown_path`.

See also: :mod:`tests.assemble.test_assemble_ai` (the resolved name in the SBOM)
and :mod:`tests.core.test_source_metadata` (``source_metadata``).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.model_name_cap import (
    MAX_MODEL_NAME_CHARS,
    MODEL_NAME_CUT_NOTE,
    cap_model_name,
)


def _stem_entry(label: str, container: str | None = None) -> str:
    """The claim string of a name made from the stem of the file *label*."""
    held = "" if container is None else f" | Container: {container}"
    return (
        f"Source: {label} | Kind: artifact-name{held} | Asserter: sbom-tool"
        " | Method: synthesized | Technique: file-name-stem | Basis: inferred"
    )


@pytest.mark.parametrize(
    ("name", "file_name", "expected", "from_stem"),
    [
        ("tiny-model", "deepcut.onnx", "tiny-model", False),
        (None, "deepcut.onnx", "deepcut", True),
        (None, "model.tar.gz", "model.tar", True),
        (None, None, "onnx", False),
        (None, "", "onnx", False),
        ("", "deepcut.onnx", "deepcut", True),
        ("  ", "deepcut.onnx", "deepcut", True),
        ("  tiny  ", "deepcut.onnx", "tiny", False),
    ],
)
def test_resolve_name_cascade(
    name: str | None, file_name: str | None, expected: str, from_stem: bool
) -> None:
    """Own name stripped, else file name stem (with its provenance), else
    format; the model itself is never changed."""
    model = AiModelMetadata(
        name=name,
        format_info=AiModelFormatInfo(
            file_name=file_name, model_format=AiModelFormat.ONNX
        ),
        provenance={"version": "Source: x.onnx | Field: model_version"},
    )
    before = dict(model.provenance)
    resolved, provenance = model.resolve_name()
    assert resolved == expected
    assert model.name == name  # the read value stays as read
    if from_stem:
        assert provenance["name"] == _stem_entry(str(file_name))
        assert isinstance(provenance["name"], cm.ClaimText)
    else:
        assert "name" not in provenance
    assert provenance["version"] == before["version"]
    assert model.provenance == before  # the model's own map is not mutated
    provenance["probe"] = "x"  # a copy in every branch, never an alias
    assert "probe" not in model.provenance
    assert "probe" not in model.resolve_name()[1]


def test_format_fallback_drops_a_blank_names_provenance() -> None:
    """A reader that recorded provenance for a blank name cites nothing the
    SBOM shows once the format names the model."""
    model = AiModelMetadata(
        name="  ",
        format_info=AiModelFormatInfo(model_format=AiModelFormat.GGUF),
        provenance={"name": "Source: x.gguf | Field: general.name", "version": "v"},
    )
    assert model.resolve_name() == ("gguf", {"version": "v"})
    assert "name" in model.provenance  # the model's own map is unchanged


_READ_NAME = cm.claim_text(
    cm.Claim(
        field="name",
        source=cm.SourceRef(
            label="m.onnx", kind=cm.KIND_ARTIFACT_CONTENT, location="/graph/name"
        ),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
)


@pytest.mark.parametrize(
    ("label", "container", "expected"),
    [
        ("pkg/m.onnx", "w-1-py3-none-any.whl", ("pkg/m.onnx", "w-1-py3-none-any.whl")),
        ("pkg/m.onnx", None, ("pkg/m.onnx", None)),
        (None, None, ("m.onnx", None)),
    ],
    ids=["in-a-wheel", "label-only", "file-name"],
)
def test_a_stem_name_cites_the_file_as_its_claims_name_it(
    label: str | None, container: str | None, expected: tuple[str, str | None]
) -> None:
    """A file read inside an archive is named by its path there, with the
    archive as ``Container``, as its other claims are."""
    model = AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name="m.onnx",
            source_label=label,
            container=container,
            model_format=AiModelFormat.ONNX,
        )
    )
    assert model.resolve_name()[1]["name"] == _stem_entry(*expected)


@pytest.mark.parametrize(
    ("own", "source", "cut_mark"),
    [
        (True, "Source: m.onnx | Field: graph.name", f" | Note: {MODEL_NAME_CUT_NOTE}"),
        (True, _READ_NAME, " | Change: cut"),
        (False, None, " | Change: cut"),
    ],
    ids=["own-name-today-s-form", "own-name-claim", "stem"],
)
@pytest.mark.parametrize("extra", [-1, 0, 1, 2**20], ids=["1023", "1024", "1025", "1M"])
def test_resolve_name_caps_a_long_name(
    own: bool, source: str | None, cut_mark: str, extra: int
) -> None:
    """A name or stem over the cap is cut to its start, ``...``, ``~`` and 8
    hex digits of the SHA-256 of the whole name, that many code points in
    all, and its provenance says so (a claim by ``Change: cut``, an entry
    of today's form, as the Hub route still writes, by a ``Note``);
    ``name`` stays as read. The registry candidates and the label see the
    same cut name."""
    long = "\u0e01" * (MAX_MODEL_NAME_CHARS + extra)  # one code point, 3 bytes
    model = AiModelMetadata(
        name=f" {long} " if own else None,
        format_info=AiModelFormatInfo(
            file_name="m.onnx" if own else f"{long}.onnx",
            model_format=AiModelFormat.ONNX,
        ),
        provenance={"name": source} if source is not None else {},
    )
    resolved, provenance = model.resolve_name()
    cut = extra > 0
    assert len(resolved) == min(len(long), MAX_MODEL_NAME_CHARS)
    digest = hashlib.sha256(long.encode()).hexdigest()[:8]
    expected = long[: MAX_MODEL_NAME_CHARS - 12] + f"...~{digest}" if cut else long
    assert resolved == expected
    assert (model.own_name if own else model.file_name_stem) == resolved
    assert model.name_cut_length() == (len(long) if cut else None)
    base = source if source is not None else _stem_entry(f"{long}.onnx")
    assert provenance["name"] == base + (cut_mark if cut else "")
    assert isinstance(provenance["name"], cm.ClaimText) == (
        cut_mark != f" | Note: {MODEL_NAME_CUT_NOTE}"
    )
    assert model.name == (f" {long} " if own else None)
    assert model.provenance == ({"name": source} if own else {})


def test_two_long_names_sharing_their_cut_start_stay_different() -> None:
    """The digest covers the whole name: names differing only past the cut,
    or only in their last character, never share a cut name."""
    start = "a" * MAX_MODEL_NAME_CHARS
    names = {cap_model_name(start + tail) for tail in ("x", "y", "xy", "yx")}
    assert len(names) == 4
    assert {len(name) for name in names} == {MAX_MODEL_NAME_CHARS}
    assert cap_model_name(start + "x") == cap_model_name(start + "x")  # stable


def test_a_cut_name_without_provenance_gets_none() -> None:
    model = AiModelMetadata(name="x" * (MAX_MODEL_NAME_CHARS + 1))
    assert not model.resolve_name()[1]


@pytest.mark.parametrize(
    ("physical", "relative", "name", "shown"),
    [
        ("src/p/m.gguf", "p/m.gguf", "m.gguf", "src/p/m.gguf"),
        (None, "p/m.gguf", "m.gguf", "p/m.gguf"),
        ("", "", "m.gguf", "m.gguf"),
        (None, None, None, None),
        ("", "", "", None),
    ],
    ids=["physical", "relative", "name", "none", "all-empty"],
)
def test_shown_path_takes_the_first_path_stated(
    physical: str | None, relative: str | None, name: str | None, shown: str | None
) -> None:
    """A model file as warnings name it: physical path, then path in the
    package, then file name; ``None``, never ``""``, with none stated."""
    info = AiModelFormatInfo(
        file_name=name, file_path_relative=relative, physical_path=physical
    )
    assert info.shown_path == shown


@pytest.mark.parametrize(
    ("info", "name", "shown"),
    [
        ({"source_label": "a/m.gguf", "file_name": "m.gguf"}, "n", "a/m.gguf"),
        ({"file_name": "m.gguf", "physical_path": "p/x"}, "n", "m.gguf"),
        ({"source_label": " ", "physical_path": "/tmp/x/m.gguf"}, "n", "m.gguf"),
        ({"physical_path": "C:\\x\\m.onnx\\"}, "n", "m.onnx"),
        ({"file_path_relative": "pkg/m.gguf"}, "n", "m.gguf"),
        ({"logged_path": "/tmp/x/m.gguf"}, "org/n", "org/n"),
        ({"model_format": AiModelFormat.GGUF}, " ", str(AiModelFormat.GGUF)),
    ],
    ids=["label", "name", "path", "windows", "in-package", "as-read", "format"],
)
def test_the_source_name_is_never_empty_nor_a_whole_path(
    info: dict[str, Any], name: str, shown: str
) -> None:
    model = AiModelMetadata(name=name, format_info=AiModelFormatInfo(**info))
    assert model.source_name == shown
