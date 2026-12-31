# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim of a model's format (:mod:`pitloom.core.model_format_entry`):
one per recognition rule, the source named as the model's other claims name
it, a container in ``Note``, and none when nothing was recognised or a
reader told another format.

See also: tests/extract/ai_model/test_format_recognition.py (the rules) and
tests/test_model_format_surfaces.py (every route and surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.assemble.spdx3._ai_package import package_provenance
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.claim.technique_names import (
    TECHNIQUE_CONVENTIONAL_FILE_NAME,
    TECHNIQUE_FILE_EXTENSION,
)
from pitloom.core.claim_entry import claim_entry
from pitloom.core.invocation import caller_claim
from pitloom.core.model_format_entry import (
    format_claim,
    format_entries,
    format_restated,
)
from pitloom.core.model_format_recognition import (
    BY_FILE_NAME,
    BY_MARKER,
    BY_SIGNATURE,
    BY_SUFFIX,
    ZIP_ARCHIVE,
    FormatRecognition,
)
from pitloom.core.model_keys import MODEL_FORMAT_KEY
from pitloom.extract._license_root import RootLicences
from pitloom.extract.ai_model._content_claims import measured_claim
from pitloom.extract.ai_model.format_recognition import recognise_model_format
from tests._claim_entries import words_entry

_F = AiModelFormat
_RENAMED = "named m.gguf in the distribution"
_ADMITTED = "admitted by its .gguf suffix"
#: Its bytes, told under that name only.
_NAME_NEEDED = FormatRecognition(_F.GGUF, BY_SIGNATURE, name_needed=True)


def _info(
    recognition: FormatRecognition | None,
    fmt: AiModelFormat = _F.GGUF,
    **names: str,
) -> AiModelFormatInfo:
    return AiModelFormatInfo(
        file_name="m.gguf",
        model_format=fmt,
        recognition=recognition,
        **names,  # type: ignore[arg-type]
    )


@pytest.mark.parametrize(
    ("found", "kind", "method", "technique", "basis", "location", "note"),
    [
        (
            FormatRecognition(_F.GGUF, BY_SIGNATURE),
            cm.KIND_ARTIFACT_CONTENT,
            cm.DERIVED,
            cm.TECHNIQUE_FORMAT_SIGNATURE,
            cm.MEASURED,
            None,
            None,
        ),
        (
            FormatRecognition(_F.GGUF, BY_MARKER, marker="Manifest.json"),
            cm.KIND_ARTIFACT_CONTENT,
            cm.DERIVED,
            cm.TECHNIQUE_FORMAT_SIGNATURE,
            cm.MEASURED,
            "Manifest.json",
            None,
        ),
        (
            FormatRecognition(_F.GGUF, BY_SUFFIX),
            cm.KIND_ARTIFACT_NAME,
            cm.SYNTHESIZED,
            TECHNIQUE_FILE_EXTENSION,
            cm.INFERRED,
            None,
            None,
        ),
        (
            FormatRecognition(_F.GGUF, BY_SUFFIX, ZIP_ARCHIVE),
            cm.KIND_ARTIFACT_NAME,
            cm.SYNTHESIZED,
            TECHNIQUE_FILE_EXTENSION,
            cm.INFERRED,
            None,
            "its bytes open a ZIP archive",
        ),
        (
            FormatRecognition(_F.GGUF, BY_FILE_NAME),
            cm.KIND_ARTIFACT_NAME,
            cm.SYNTHESIZED,
            TECHNIQUE_CONVENTIONAL_FILE_NAME,
            cm.INFERRED,
            None,
            None,
        ),
        (
            FormatRecognition(_F.GGUF, BY_FILE_NAME, ZIP_ARCHIVE),
            cm.KIND_ARTIFACT_NAME,
            cm.SYNTHESIZED,
            TECHNIQUE_CONVENTIONAL_FILE_NAME,
            cm.INFERRED,
            None,
            "its bytes open a ZIP archive",
        ),
    ],
    ids=[
        "signature",
        "marker",
        "suffix",
        "suffix-container",
        "file-name",
        "file-name-container",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_each_rule_gives_its_claim(
    found: FormatRecognition,
    kind: cm.SourceKind,
    method: cm.MethodClass,
    technique: str,
    basis: cm.Basis,
    location: str | None,
    note: str | None,
) -> None:
    claim = format_claim(_info(found))
    assert claim == cm.Claim(
        field=MODEL_FORMAT_KEY,
        source=cm.SourceRef(label="m.gguf", kind=kind, location=location),
        asserter=cm.SBOM_TOOL,
        method=method,
        technique=technique,
        basis=basis,
        note=note,
    )


def test_the_source_is_named_as_the_models_other_claims() -> None:
    info = _info(
        FormatRecognition(_F.GGUF, BY_SUFFIX),
        source_label="d/m.gguf",
        container="w.whl",
        source_listed="D/m.gguf",
    )
    claim = format_claim(info)
    assert claim is not None
    assert claim.source == cm.SourceRef(
        label="d/m.gguf",
        kind=cm.KIND_ARTIFACT_NAME,
        container="w.whl",
        listed="D/m.gguf",
    )


@pytest.mark.parametrize(
    ("found", "label", "note"),
    [
        (FormatRecognition(_F.GGUF, BY_SUFFIX), "assets/m.bin", _RENAMED),
        (
            FormatRecognition(_F.GGUF, BY_FILE_NAME, ZIP_ARCHIVE),
            "assets/m.bin",
            f"{_RENAMED}; its bytes open a ZIP archive",
        ),
        (FormatRecognition(_F.GGUF, BY_SUFFIX), "pkg/m.gguf", None),
        (FormatRecognition(_F.GGUF, BY_SIGNATURE), "assets/m.bin", None),
        (_NAME_NEEDED, "assets/m.bin", f"{_RENAMED}; {_ADMITTED}"),
        (_NAME_NEEDED, "pkg/m.gguf", _ADMITTED),
    ],
    ids=[
        "renamed",
        "renamed-container",
        "same-name",
        "signature-renamed",
        "signature-name-needed-renamed",
        "signature-name-needed-same-name",
    ],
)
def test_a_name_that_is_not_the_sources_is_in_note(
    found: FormatRecognition, label: str, note: str | None
) -> None:
    # A Git URL clone labels a file by its path in the clone; a force-include
    # may give it another name in the distribution, the name that decided
    # (or took part, beside the bytes).
    claim = format_claim(_info(found, source_label=label))
    assert claim is not None
    assert claim.source is not None
    assert claim.source.label == label
    assert claim.note == note


_GGUF_V0 = b"GGUF" + bytes(12)  # version 0: confirmed by its suffix only
_TFL3 = b"\x1c\x00\x00\x00TFL3" + bytes(8)
_XML = b'<?xml version="1.0"?>\n<net name="x" version="11">\n\t<layers>\n'


@pytest.mark.parametrize(
    ("header", "name", "note"),
    [
        (b"\x08\x04\x12\x02ab", "m.mlmodel", "admitted by its .mlmodel suffix"),
        (b"\x08\x04\x12\x02ab", "m.MLModel", "admitted by its .mlmodel suffix"),
        (_XML, "m.xml", "admitted by its .xml suffix"),
        (_GGUF_V0, "m.gguf", "admitted by its .gguf suffix"),
        (b"lCRF" + bytes(12), "m.crfsuite", "admitted by its .crfsuite suffix"),
        (b"GGUF" + bytes([3]) + bytes(11), "m.gguf", None),
        (_TFL3, "m.tflite", None),
        (_TFL3, "m.dat", None),
    ],
    ids=[
        "coreml",
        "coreml-spelt",
        "openvino",
        "gguf-unconfirmed",
        "crfsuite-unconfirmed",
        "gguf-confirmed",
        "tflite",
        "tflite-any-name",
    ],
)
def test_bytes_told_under_a_suffix_only_name_the_suffix(
    header: bytes, name: str, note: str | None
) -> None:
    # TensorFlow Lite's identifier, and a confirmed GGUF magic, are told
    # under any name: no suffix took part.
    found = recognise_model_format(header, name, sibling=lambda _: True)
    assert found is not None
    info = AiModelFormatInfo(
        file_name=name, model_format=found.model_format, recognition=found
    )
    claim = format_claim(info)
    assert claim is not None
    assert claim.note == note


def test_a_name_with_no_suffix_names_none() -> None:
    info = AiModelFormatInfo(
        file_name="model", model_format=_F.GGUF, recognition=_NAME_NEEDED
    )
    claim = format_claim(info)
    assert claim is not None
    assert claim.note is None


@pytest.mark.parametrize(
    ("found", "fmt"),
    [(None, _F.UNKNOWN), (FormatRecognition(_F.HDF5, BY_SIGNATURE), _F.KERAS)],
    ids=["none-stated", "reader-told-another"],
)
def test_no_claim_of_no_format_or_of_a_finer_one(
    found: FormatRecognition | None, fmt: AiModelFormat
) -> None:
    info = _info(found, fmt)
    assert format_claim(info) is None
    assert not format_entries(info)


def test_a_format_a_caller_states_is_the_sbom_author_s() -> None:
    """Owner ruling R-33: one ``declared`` claim, of the calling script."""
    claim = format_claim(_info(None))
    assert claim is not None and claim.source is not None
    assert (claim.asserter, claim.basis) == (cm.SBOM_AUTHOR, cm.DECLARED)
    assert (claim.method, claim.technique, claim.note) == (None, None, None)
    assert claim.source.kind == cm.KIND_CALLER
    assert claim.source.label.endswith("test_model_format_entry.py")


def test_the_entry_is_the_claims_text_under_its_key() -> None:
    info = _info(FormatRecognition(_F.GGUF, BY_SIGNATURE))
    claim = format_claim(info)
    assert claim is not None
    assert format_entries(info) == {MODEL_FORMAT_KEY: claim_entry(claim)}


@pytest.mark.parametrize("rule", [BY_SIGNATURE, None], ids=["recognised", "told"])
def test_a_format_changed_after_reading_is_the_caller_s(rule: str | None) -> None:
    """A finer one the reader left itself is not."""
    found = None if rule is None else FormatRecognition(_F.HDF5, rule)
    info = _info(None, _F.KERAS)
    info.mark_recognised(found)
    assert not format_restated(info)
    assert (format_claim(info) is None) == (rule is not None)
    info.model_format = _F.ONNX
    claim = format_claim(info)
    assert format_restated(info) and claim is not None
    assert claim.asserter == cm.SBOM_AUTHOR
    info.model_format = _F.UNKNOWN
    assert format_claim(info) is None


def test_a_reader_s_own_claim_goes_with_the_format_it_was_of() -> None:
    model = AiModelMetadata(name="m", format_info=_info(None, _F.KERAS))
    model.format_info.mark_recognised(FormatRecognition(_F.HDF5, BY_SIGNATURE))
    source = cm.SourceRef(label="m.h5", kind=cm.KIND_ARTIFACT_CONTENT)
    technique = cm.TECHNIQUE_FORMAT_SIGNATURE
    reader = measured_claim("model_format", source, technique)
    model.provenance["model_format"] = claim_entry(reader)
    none = RootLicences(())
    assert package_provenance(model, none)["model_format"] == claim_entry(reader)
    model.format_info.model_format = _F.ONNX
    assert package_provenance(model, none)["model_format"] == claim_entry(
        caller_claim("model_format")
    )
    given = words_entry("model_format", "my own words")
    model.provenance["model_format"] = given
    assert package_provenance(model, none)["model_format"] == given
