# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One real fixture per AI model format, for tests that must hold for every
format alike (tests/extract/test_model_target.py): a guard test fails when a
format is added without one. A spy on the readers tells a read from a
format-only entry whatever libraries are installed.

See also: ``tests/fixtures/aimodels/README.md`` (the fixtures) and
tests/extract/test_model_target.py (the guard).
"""

from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.model_format_recognition import BY_MARKER, FormatRecognition
from pitloom.core.model_member import COMPANION_ROLE, MemberFile
from pitloom.extract.ai_model import reader as ai_model_reader
from pitloom.extract.ai_model.reader_requirements import require_library
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.models import READER_UNSAFE_REMOTE

_ROOT = Path(__file__).resolve().parent / "fixtures" / "aimodels"

#: Each supported format to its fixture, relative to ``tests/fixtures/aimodels``.
FORMAT_FIXTURES: dict[AiModelFormat, str] = {
    AiModelFormat.COREML: "coreml/rich.mlmodel",
    AiModelFormat.CRFSUITE: "crfsuite/complete.crfsuite",
    AiModelFormat.FASTTEXT: "fasttext/sentimentdemo.bin",
    AiModelFormat.GGUF: "gguf/ggml-vocab-bert-bge.gguf",
    AiModelFormat.HDF5: "hdf5/example-model.h5",
    AiModelFormat.KERAS: "keras/example-model.keras",
    AiModelFormat.NUMPY: "numpy/example-model-v1.npy",
    AiModelFormat.ONNX: "onnx/light-inception-v2.onnx",
    AiModelFormat.PYTORCH: "pytorch/example-model.pt",
    AiModelFormat.PYTORCH_PT2: "pytorch_pt2/example-model.pt2",
    AiModelFormat.SAFETENSORS: "safetensors/phi-tiny-random.safetensors",
    AiModelFormat.TFLITE: "tflite/tiny.tflite",
}

#: Formats the header alone does not confirm: a ZIP (Keras, PT2, PyTorch)
#: or protobuf (ONNX, Core ML) file needs its suffix, so a copy named
#: ``x.dat`` is not recognised by its content.
NEEDS_SUFFIX: frozenset[AiModelFormat] = frozenset(
    {
        AiModelFormat.COREML,
        AiModelFormat.KERAS,
        AiModelFormat.ONNX,
        AiModelFormat.PYTORCH,
        AiModelFormat.PYTORCH_PT2,
    }
)

#: Each file format with no reader to its fixture, relative to
#: ``tests/fixtures/aimodels``: a reader is never called for it.
UNREAD_FIXTURES: dict[AiModelFormat, str] = {
    AiModelFormat.FLAX: "flax/flax_model.msgpack",
    AiModelFormat.OPENVINO: "openvino/openvino_model.xml",
    AiModelFormat.RUST_OT: "rust_ot/rust_model.ot",
}

#: Each directory format to its fixture directory, relative to
#: ``tests/fixtures/aimodels``: the directory is the model.
DIRECTORY_FIXTURES: dict[AiModelFormat, str] = {
    AiModelFormat.COREML_COMPILED: "coreml_compiled/tiny.mlmodelc",
    AiModelFormat.COREML_PACKAGE: "coreml_package/tiny.mlpackage",
    AiModelFormat.ORBAX: "orbax/1",
    AiModelFormat.TF_SAVEDMODEL: "tf_savedmodel/tiny_savedmodel",
}

#: The formats of :data:`DIRECTORY_FIXTURES`, sorted, as ``parametrize`` values.
DIRECTORY_FORMATS: tuple[AiModelFormat, ...] = tuple(
    sorted(DIRECTORY_FIXTURES, key=str)
)

#: Those with no reader; the other, a Core ML package, is read on disk.
UNREAD_DIRECTORY_FORMATS: tuple[AiModelFormat, ...] = tuple(
    fmt for fmt in DIRECTORY_FORMATS if fmt is not AiModelFormat.COREML_PACKAGE
)

#: The formats of :data:`UNREAD_FIXTURES`, sorted, as ``parametrize`` values.
UNREAD_FORMATS: tuple[AiModelFormat, ...] = tuple(sorted(UNREAD_FIXTURES, key=str))

#: Those a copy named ``x.dat`` loses: recognised by name, not by content.
UNREAD_NEEDS_NAME: frozenset[AiModelFormat] = frozenset(UNREAD_FORMATS)

#: A Hatchling project whose wheel (its build file list) is package ``demo``.
_PYPROJECT = (
    b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
    b'[project]\nname = "demo"\nversion = "1.0"\n'
    b'[tool.hatch.build.targets.wheel]\npackages = ["demo"]\n'
)

#: The formats, sorted, as ``pytest.mark.parametrize`` values.
FORMATS: tuple[AiModelFormat, ...] = tuple(sorted(FORMAT_FIXTURES, key=str))


def fixture_path(fmt: AiModelFormat) -> Path:
    """The absolute path of *fmt*'s fixture."""
    return _ROOT / FORMAT_FIXTURES[fmt]


def directory_fixture(fmt: AiModelFormat) -> Path:
    """The absolute path of the directory format *fmt*'s fixture directory."""
    return _ROOT / DIRECTORY_FIXTURES[fmt]


def marked(fmt: AiModelFormat, marker: str = "marker") -> FormatRecognition:
    """The directory format *fmt* as a marker file named *marker* shows it."""
    return FormatRecognition(fmt, BY_MARKER, marker=marker)


def found_format(found: FormatRecognition | None) -> AiModelFormat | None:
    """The format of the recognition *found*, ``None`` for none."""
    return None if found is None else found.model_format


def copy_directory_fixture(fmt: AiModelFormat, folder: Path) -> Path:
    """A copy of *fmt*'s fixture directory in *folder* (created if missing),
    under its own name; its path."""
    source = directory_fixture(fmt)
    folder.mkdir(parents=True, exist_ok=True)
    return Path(shutil.copytree(source, folder / source.name))


def unread_files(fmt: AiModelFormat) -> dict[str, Path]:
    """The files of *fmt*'s fixture folder that belong to the model (the
    ``.xml`` and ``.bin`` of an OpenVINO IR), by name."""
    folder = (_ROOT / UNREAD_FIXTURES[fmt]).parent
    return {
        p.name: p
        for p in sorted(folder.iterdir())
        if p.is_file() and p.suffix not in {".md", ".py"}
    }


def write_model_project(folder: Path, models: list[Path]) -> Path:
    """A ``demo`` project in the new *folder* whose package, and so its build
    file list, holds a copy of each of *models*."""
    (folder / "demo").mkdir(parents=True)
    (folder / "demo" / "__init__.py").write_bytes(b"")
    (folder / "pyproject.toml").write_bytes(_PYPROJECT)
    for model in models:
        shutil.copy(model, folder / "demo")
    return folder


#: The files of ``hf-folder/``: the config and tokenizer files of a model.
HF_FOLDER_SIDECARS: tuple[str, ...] = (
    "config.json",
    "generation_config.json",
    "tokenizer.json",
    "tokenizer_config.json",
)


def make_hf_model_folder(
    dest: Path, *, weights_name: str = "model.safetensors"
) -> Path:
    """Build a local Hugging Face model folder in *dest* (created if
    missing): the files of :data:`HF_FOLDER_SIDECARS` and one small
    safetensors fixture as *weights_name*. Returns *dest*."""
    dest.mkdir(parents=True, exist_ok=True)
    for name in HF_FOLDER_SIDECARS:
        shutil.copyfile(_ROOT / "hf-folder" / name, dest / name)
    shutil.copyfile(
        _ROOT / "safetensors" / "phi-tiny-random.safetensors", dest / weights_name
    )
    return dest


def grouped_files(model: AiModelMetadata) -> list[MemberFile]:
    """The member files of *model* that are of it by grouping or by its
    format (weights, serialisations, a directory's files): all but the
    config and tokenizer files beside it."""
    return [f for f in model.member_files if f.role != COMPANION_ROLE]


def has_reader_library(fmt: AiModelFormat) -> bool:
    """Whether *fmt*'s reader can run here (its optional library, if any, is
    installed): without it a scan does not call the reader."""
    try:
        require_library(fmt)
    except ImportError:
        return False
    return True


def spy_readers(
    monkeypatch: pytest.MonkeyPatch, formats: tuple[AiModelFormat, ...] = FORMATS
) -> list[tuple[AiModelFormat, Path]]:
    """Wrap the reader of each of *formats* in the dispatch every read goes
    through; the list returned records each call, then the read runs."""
    read: list[tuple[AiModelFormat, Path]] = []
    # pylint: disable-next=protected-access
    readers = ai_model_reader._READERS

    def spy(fmt: AiModelFormat) -> Callable[[Path], AiModelMetadata]:
        real = readers[fmt]

        def run(path: Path) -> AiModelMetadata:
            read.append((fmt, path))
            return real(path)

        return run

    for fmt in formats:
        monkeypatch.setitem(readers, fmt, spy(fmt))
    return read


def remote_gate_infos(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The ``INFO:`` lines of the Git URL reader gate
    (``reader-unsafe/remote``) that *caplog* holds."""
    return [
        r.getMessage()
        for r in caplog.records
        if r.levelno == logging.INFO
        and getattr(r, CODE_ATTR, None) == READER_UNSAFE_REMOTE.code
    ]
