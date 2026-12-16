# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Folders holding one model in several serialisations, for the grouping
tests: a Hugging Face folder (its ``config.json``) with a
read model file and files of formats Pitloom has no reader for.

See also: tests/_model_fixtures.py (the fixtures these copy).
"""

from __future__ import annotations

import hashlib
import logging
import shutil
from collections.abc import Iterable
from pathlib import Path

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.project import ProjectFile
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import (
    UNREAD_FIXTURES,
    fixture_path,
    unread_files,
)

#: The code of the grouping's ``INFO:`` lines.
CODE = "serialization-ambiguous"
#: The code of a SavedModel or Orbax marker's ``INFO:`` lines in a directory
#: that is no model directory.
MARKER_CODE = "serialization-ambiguous/marker"
#: The unread files the tests put beside a read model, by format.
UNREAD_NAMES = {fmt: Path(rel).name for fmt, rel in UNREAD_FIXTURES.items()}


def put_unread(fmt: AiModelFormat, folder: Path) -> Path:
    """The fixture of the unread *fmt* (an OpenVINO IR with its ``.bin``)
    copied into *folder* (made if need be); its model file."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, source in unread_files(fmt).items():
        shutil.copyfile(source, folder / name)
    return folder / UNREAD_NAMES[fmt]


def put_read(fmt: AiModelFormat, folder: Path, name: str | None = None) -> Path:
    """The fixture of the read *fmt* copied into *folder* as *name*."""
    folder.mkdir(parents=True, exist_ok=True)
    source = fixture_path(fmt)
    target = folder / (name or source.name)
    shutil.copyfile(source, target)
    return target


#: A ``config.json`` that states a model: what makes the model files beside
#: it serialisations of one model.
MODEL_CONFIG = b'{"architectures": ["GPT2LMHeadModel"], "model_type": "gpt2"}\n'


def make_hf_folder(dest: Path, *, weights_name: str = "model.safetensors") -> Path:
    """A Hugging Face model folder in *dest* (made if need be): a
    ``config.json`` that states a model and one small Safetensors fixture
    as *weights_name*."""
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "config.json").write_bytes(MODEL_CONFIG)
    shutil.copyfile(fixture_path(AiModelFormat.SAFETENSORS), dest / weights_name)
    return dest


def hf_folder(
    dest: Path, *unread: AiModelFormat, weights: bool = True, config: bool = True
) -> Path:
    """A Hugging Face folder in *dest*: its ``config.json`` (unless
    not *config*), ``model.safetensors`` when *weights*, and each *unread*
    format's files."""
    make_hf_folder(dest)
    if not weights:
        (dest / "model.safetensors").unlink()
    if not config:
        (dest / "config.json").unlink()
    for fmt in unread:
        put_unread(fmt, dest)
    return dest


def project_files(folder: Path, prefix: str = "") -> list[ProjectFile]:
    """A :class:`ProjectFile` of each file of *folder*, named *prefix* and its
    name, with its real digests (so a scan can reuse them)."""
    files = []
    for path in sorted(folder.iterdir()):
        data = path.read_bytes()
        name = f"{prefix}{path.name}"
        files.append(
            ProjectFile(
                name,
                name,
                hashlib.sha256(data).hexdigest(),
                hashlib.sha512(data).hexdigest(),
            )
        )
    return files


def scan(folder: Path, files: list[ProjectFile] | None = None) -> list[AiModelMetadata]:
    """A project scan of *folder*'s *files* (default: every file in it)."""
    return scan_project_for_ai_models(
        folder,
        project_files(folder) if files is None else files,
        scan_usage=False,
        usage_hint=lambda: False,
    )


def codes(records: Iterable[logging.LogRecord]) -> list[str]:
    """The catalogued codes of *records*, in order."""
    return [getattr(r, CODE_ATTR) for r in records if hasattr(r, CODE_ATTR)]
