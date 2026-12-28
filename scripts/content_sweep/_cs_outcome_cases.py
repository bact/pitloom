# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The outcome cases of the content sweep: one per fixed limit of the
model readers (M: the whole model, F: one field) and per read failure (E)
of ``wiring-step-3/limits.md``.

A real file over most of these limits is large or hostile, so a case
lowers the limit in process (:func:`lower`: one module attribute, or one
field of a ``Cap`` or ``Limits`` a module holds) and reads a small
fixture; a failure case reads a file written by hand
(``_cs_outcome_inputs.py``) or breaks ``zipfile`` in process. The limit a
lowered run reports is the lowered one. A ``control`` case reads a
fixture in full, nothing lowered. No case reads the hostile fixtures
folder.

Every change to a module goes through a :class:`Patch` (``setattr`` and
``delattr``): the driver's plain one in a process of its own, pytest's
``MonkeyPatch`` in a test, which undoes it.

See also: ``_cs_outcome_driver.py`` (runs one case under a tree),
``_cs_outcome_main.py`` (the sweep of the cases).
"""

from __future__ import annotations

import dataclasses
import importlib
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import _cs_outcome_inputs as made

__all__ = ["CASES", "GROUPS", "OutcomeCase", "Patch", "PlainPatch", "lower"]

#: The groups a case is of: the plan's three, a failure the plan leaves to
#: the builder, and a file read in full.
GROUPS = ("M", "F", "E", "other", "control")

_AI = "pitloom.extract.ai_model."
_MODELS = ("tests", "fixtures", "aimodels")
#: One lowering: the module, its attribute, the field of the dataclass
#: that attribute holds (``""``: the attribute itself) and the new value.
Lowering = tuple[str, str, str, Any]


class Patch(Protocol):
    """What changes a module for one case."""

    def setattr(self, target: object, name: str, value: object) -> None:
        """Set *name* of *target* to *value*."""

    def delattr(self, target: object, name: str) -> None:
        """Remove *name* from *target*."""


class PlainPatch:
    """A :class:`Patch` that is never undone: for a process that runs one
    case and ends."""

    def setattr(self, target: object, name: str, value: object) -> None:
        """Set *name* of *target* to *value*."""
        setattr(target, name, value)

    def delattr(self, target: object, name: str) -> None:
        """Remove *name* from *target*."""
        delattr(target, name)


@dataclass(frozen=True)
class OutcomeCase:
    """One case: the *group* of the plan it is of (``M``, ``F``, ``E`` or
    ``other``), how its input is made (*make*: the corpus root and the
    run's folder give the file), and what is lowered or broken in process
    before the read (*lowered*, *broken*)."""

    group: str
    make: Callable[[Path, Path], Path]
    lowered: tuple[Lowering, ...] = ()
    broken: Callable[[Patch], None] | None = None

    def apply(self, patch: Patch) -> None:
        """Lower and break what the case names, through *patch*."""
        for lowering in self.lowered:
            lower(lowering, patch)
        if self.broken is not None:
            self.broken(patch)


def lower(lowering: Lowering, patch: Patch) -> None:
    """Apply one *lowering* to the modules as imported, through *patch*."""
    module_name, attribute, field, value = lowering
    module = importlib.import_module(module_name)
    if field:
        value = dataclasses.replace(getattr(module, attribute), **{field: value})
    patch.setattr(module, attribute, value)


def _fixture(*parts: str) -> Callable[[Path, Path], Path]:
    def make(root: Path, _work: Path) -> Path:
        return root.joinpath(*_MODELS, *parts)

    return make


def _written(name: str, data: Callable[[], bytes]) -> Callable[[Path, Path], Path]:
    def make(_root: Path, work: Path) -> Path:
        path = work / name
        path.write_bytes(data())
        return path

    return make


def _changed(
    parts: tuple[str, ...], change: Callable[[bytes], bytes]
) -> Callable[[Path, Path], Path]:
    def make(root: Path, work: Path) -> Path:
        path = work / parts[-1]
        path.write_bytes(change(root.joinpath(*_MODELS, *parts).read_bytes()))
        return path

    return make


def _onnx_authors(_root: Path, work: Path) -> Path:
    return made.onnx_with_authors(work / "authors.onnx", "Ada, Bo, Cy, Di")


def _h5_object(_root: Path, work: Path) -> Path:
    config = '{"note": "' + "n" * 600 + '"}'
    return made.h5_with_config(work / "object.h5", config)


def _h5_broken(_root: Path, work: Path) -> Path:
    return made.h5_with_config(work / "broken.h5", "{" + "n" * 600)


def _zip(name: str) -> Any:
    """A private name of ``zipfile`` the archive bounds ask."""
    return getattr(zipfile, name)


def _archive_member() -> Any:
    return importlib.import_module(_AI + "archive_member")


def _raises(_fh: object) -> None:
    raise RuntimeError("changed")


def _no_private(patch: Patch) -> None:
    patch.delattr(zipfile, "_ECD_SIZE")


def _end_record_raises(patch: Patch) -> None:
    patch.setattr(zipfile, "_EndRecData", _raises)


def _end_record_short(patch: Patch) -> None:
    real = _zip("_EndRecData")
    patch.setattr(_archive_member(), "_zip64_start_shift", lambda _api: 0)
    patch.setattr(zipfile, "_EndRecData", lambda fh: real(fh)[:2])


def _end_record_raises_on_file(patch: Patch) -> None:
    patch.setattr(_archive_member(), "_zip64_start_shift", lambda _api: 0)
    _end_record_raises(patch)


def _other_convention(patch: Patch) -> None:
    real, at = _zip("_EndRecData"), _zip("_ECD_LOCATION")

    def moved(fh: object) -> list[object]:
        record = list(real(fh))
        record[at] += 5
        return record

    patch.setattr(zipfile, "_EndRecData", moved)


_GGUF = ("gguf", "stories260K.gguf")
_KERAS = ("keras", "example-model.keras")
_CRF = ("crfsuite", "complete.crfsuite")
_FTZ = ("fasttext", "lid.176.ftz")
_SAFE = ("safetensors", "phi-tiny-random.safetensors")
_GGUF_LIMITS = (_AI + "_gguf_bounds", "GGUF_LIMITS")
_DATASETS = [
    made.gguf_string("general.name", "sets"),
    made.gguf_strings("general.datasets", ["one", "two", "three"]),
]
_LONG_ARRAY = made.gguf_declared_array("x.names", 2**40)
_NAMED = [made.gguf_string("general.name", "a-name-of-some-length")]

#: Every case, by id: the plan's id, then what the case reaches.
CASES: dict[str, OutcomeCase] = {
    "M1-safetensors-header": OutcomeCase(
        "M",
        _fixture(*_SAFE),
        ((_AI + "safetensors", "MAX_SAFETENSORS_HEADER_BYTES", "", 10),),
    ),
    "M2-npy-header": OutcomeCase(
        "M",
        _fixture("numpy", "example-model-v1.npy"),
        ((_AI + "numpy", "_MAX_NPY_HEADER_BYTES", "", 10),),
    ),
    "M3-archive-member": OutcomeCase(
        "M",
        _fixture(*_KERAS),
        ((_AI + "archive_member", "MAX_ARCHIVE_MEMBER_BYTES", "", 16),),
    ),
    "M4-zip-directory": OutcomeCase(
        "M",
        _fixture(*_KERAS),
        ((_AI + "archive_member", "_MAX_ZIP_DIRECTORY_BYTES", "", 10),),
    ),
    "M5-zip-entries": OutcomeCase(
        "M",
        _fixture(*_KERAS),
        ((_AI + "archive_member", "MAX_MODEL_ZIP_ENTRIES", "", 1),),
    ),
    "M6-first-pickle": OutcomeCase(
        "M",
        _written("raw.pt", lambda: made.raw_pickle(200)),
        ((_AI + "archive_member", "MAX_ARCHIVE_MEMBER_BYTES", "", 16),),
    ),
    "M7-pickle-opcodes": OutcomeCase(
        "M",
        _fixture("pytorch", "example-model.pt"),
        ((_AI + "_pickle_bounds", "MAX_PICKLE_OPCODES", "", 5),),
    ),
    "M8-fasttext-subword": OutcomeCase(
        "M",
        _fixture(*_FTZ),
        (
            (_AI + "fasttext", "_LIMITS", "max_fasttext_subword_units", 1),
            (_AI + "fasttext", "MAX_FASTTEXT_SUBWORD_UNITS", "", 1),
        ),
    ),
    "M8-fasttext-dictionary": OutcomeCase(
        "M",
        _fixture(*_FTZ),
        (
            (_AI + "fasttext", "_LIMITS", "max_fasttext_entries", 1),
            (_AI + "fasttext", "MAX_FASTTEXT_ENTRIES", "", 1),
        ),
    ),
    "F1-entries": OutcomeCase(
        "F",
        _fixture("gguf", "ggml-vocab-phi-3.gguf"),
        (
            (_AI + "limits", "MAX_MODEL_ENTRIES", "", 3),
            (_AI + "limits", "MODEL_ENTRIES_CAP", "limit", 3),
        ),
    ),
    "F2-name": OutcomeCase(
        "F",
        _written("named.gguf", lambda: made.gguf_bytes(_NAMED)),
        (
            ("pitloom.core.model_name_cap", "MAX_MODEL_NAME_CHARS", "", 16),
            ("pitloom.core.ai_metadata", "MAX_MODEL_NAME_CHARS", "", 16),
            ("pitloom.core.model_name_cap", "MODEL_NAME_CAP", "limit", 16),
            (_AI + "limits", "MODEL_NAME_CAP", "limit", 16),
        ),
    ),
    "F3-label-bytes-crfsuite": OutcomeCase(
        "F", _fixture(*_CRF), ((_AI + "crfsuite", "_LIMITS", "max_label_bytes", 1),)
    ),
    "F3-label-bytes-fasttext": OutcomeCase(
        "F", _fixture(*_FTZ), ((_AI + "fasttext", "_LIMITS", "max_label_bytes", 1),)
    ),
    "F4-crfsuite-labels": OutcomeCase(
        "F",
        _fixture(*_CRF),
        ((_AI + "crfsuite", "_LIMITS", "max_crfsuite_labels", 1),),
    ),
    "F4-crfsuite-labels-chunk": OutcomeCase(
        "F",
        _fixture(*_CRF),
        ((_AI + "crfsuite", "_LIMITS", "max_crfsuite_labels_chunk_bytes", 1),),
    ),
    "F5-fasttext-labels": OutcomeCase(
        "F", _fixture(*_FTZ), ((_AI + "fasttext", "_LABELS_CAP", "limit", 1),)
    ),
    "F6-onnx-authors": OutcomeCase(
        "F",
        _onnx_authors,
        (
            ("pitloom.core.model_originators", "MAX_ORIGINATOR_PARTS", "", 2),
            ("pitloom.core.model_originators", "ORIGINATOR_PARTS_CAP", "limit", 2),
            (_AI + "_onnx_properties", "ORIGINATOR_PARTS_CAP", "limit", 2),
        ),
    ),
    "F7-parameter-count": OutcomeCase(
        "F",
        _fixture(*_SAFE),
        (
            ("pitloom.core.model_parameters", "MAX_PARAMETER_COUNT", "", 10),
            ("pitloom.core.model_parameters", "PARAMETER_COUNT_CAP", "limit", 10),
            (_AI + "parameter_count", "PARAMETER_COUNT_CAP", "limit", 10),
        ),
    ),
    "F8-gguf-datasets": OutcomeCase(
        "F",
        _written("sets.gguf", lambda: made.gguf_bytes(_DATASETS)),
        ((_AI + "_gguf_datasets", "GGUF_DATASETS_CAP", "limit", 1),),
    ),
    "F9-raw-config-object": OutcomeCase("F", _h5_object),
    "F9-raw-config-broken": OutcomeCase("F", _h5_broken),
    "F10-gguf-header": OutcomeCase(
        "F", _fixture(*_GGUF), ((*_GGUF_LIMITS, "max_gguf_parsed", 120),)
    ),
    "F10-gguf-skipped": OutcomeCase(
        "F", _fixture(*_GGUF), ((*_GGUF_LIMITS, "max_gguf_skipped_elements", 100),)
    ),
    "F10-gguf-string": OutcomeCase(
        "F", _fixture(*_GGUF), ((*_GGUF_LIMITS, "max_gguf_string_bytes", 20),)
    ),
    "F10-gguf-strings": OutcomeCase(
        "F", _fixture(*_GGUF), ((*_GGUF_LIMITS, "max_gguf_total_string_bytes", 200),)
    ),
    "E1-gguf-tensors": OutcomeCase(
        "E", _written("tensors.gguf", lambda: made.gguf_declares(2**40, 0))
    ),
    "E2-gguf-pairs": OutcomeCase(
        "E", _written("pairs.gguf", lambda: made.gguf_declares(0, 2**40))
    ),
    "E3-gguf-array": OutcomeCase(
        "E", _written("array.gguf", lambda: made.gguf_bytes([_LONG_ARRAY]))
    ),
    "E4-gguf-version": OutcomeCase(
        "E",
        _fixture(*_GGUF),
        ((_AI + "formats.gguf_header", "SUPPORTED_VERSIONS", "", (2,)),),
    ),
    "other-gguf-version-1": OutcomeCase(
        "other", _written("version.gguf", lambda: made.gguf_declares(0, 0, 1))
    ),
    "E5-zip-end-record-raises": OutcomeCase(
        "E", _fixture(*_KERAS), broken=_end_record_raises
    ),
    "E6-zip-other-convention": OutcomeCase(
        "E", _fixture(*_KERAS), broken=_other_convention
    ),
    "E7-zip-no-private": OutcomeCase("E", _fixture(*_KERAS), broken=_no_private),
    "E8-zip-end-record-raises-on-file": OutcomeCase(
        "E", _fixture(*_KERAS), broken=_end_record_raises_on_file
    ),
    "E9-zip-end-record-short": OutcomeCase(
        "E", _fixture(*_KERAS), broken=_end_record_short
    ),
    "E10-zip-negative-start": OutcomeCase(
        "E", _changed(_KERAS, made.zip_negative_start)
    ),
    "E11-zip-bad-header": OutcomeCase("E", _changed(_KERAS, made.zip_bad_header)),
    "other-safetensors-truncated": OutcomeCase(
        "other", _changed(_SAFE, lambda raw: raw[:64])
    ),
    "other-gguf-truncated": OutcomeCase("other", _changed(_GGUF, lambda raw: raw[:40])),
    "control-gguf": OutcomeCase("control", _fixture(*_GGUF)),
    "control-keras": OutcomeCase("control", _fixture(*_KERAS)),
    "control-crfsuite": OutcomeCase("control", _fixture(*_CRF)),
    "control-fasttext": OutcomeCase("control", _fixture(*_FTZ)),
    "control-safetensors": OutcomeCase("control", _fixture(*_SAFE)),
    "control-numpy": OutcomeCase("control", _fixture("numpy", "example-model-v1.npy")),
    "control-pytorch": OutcomeCase("control", _fixture("pytorch", "example-model.pt")),
}
