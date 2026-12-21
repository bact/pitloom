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

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo
from pitloom.core.claim.technique_names import (
    TECHNIQUE_CONVENTIONAL_FILE_NAME,
    TECHNIQUE_FILE_EXTENSION,
)
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.model_format_entry import format_claim, format_entries
from pitloom.core.model_format_recognition import (
    BY_FILE_NAME,
    BY_MARKER,
    BY_SIGNATURE,
    BY_SUFFIX,
    ZIP_ARCHIVE,
    FormatRecognition,
)
from pitloom.core.model_keys import MODEL_FORMAT_KEY

_F = AiModelFormat
_RENAMED = "named m.gguf in the distribution"
#: Its bytes, told under that name only.
_NAME_NEEDED = FormatRecognition(_F.GGUF, BY_SIGNATURE, name_needed=True)


def _info(
    recognition: FormatRecognition | None,
    fmt: AiModelFormat = _F.GGUF,
    **names: str,
) -> AiModelFormatInfo:
    return AiModelFormatInfo(
        file_name="m.gguf", model_format=fmt, recognition=recognition, **names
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
        (_NAME_NEEDED, "assets/m.bin", _RENAMED),
        (_NAME_NEEDED, "pkg/m.gguf", None),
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


@pytest.mark.parametrize(
    ("found", "fmt"),
    [(None, _F.GGUF), (FormatRecognition(_F.HDF5, BY_SIGNATURE), _F.KERAS)],
    ids=["none-recognised", "reader-told-another"],
)
def test_no_claim_without_a_recognition_of_this_format(
    found: FormatRecognition | None, fmt: AiModelFormat
) -> None:
    info = _info(found, fmt)
    assert format_claim(info) is None
    assert not format_entries(info)


def test_the_entry_is_the_claims_text_under_its_key() -> None:
    info = _info(FormatRecognition(_F.GGUF, BY_SIGNATURE))
    claim = format_claim(info)
    assert claim is not None
    assert format_entries(info) == {MODEL_FORMAT_KEY: claim_entry(claim)}
