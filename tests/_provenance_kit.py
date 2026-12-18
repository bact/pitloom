# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The captured Model Provenance Kit reports (``tests/fixtures/provenance-kit``)
and copies of them bound to a test's own model; a project holding models and
wheels of it, for the ``--provenance-scan`` surfaces.

A copy is written to the test's directory with only its subject changed (a
``scan``'s ``model_info.model_path``, or one side of a ``compare``, and the
``config_inconsistent`` entries that named that side): the fixtures
themselves are never edited.

See also: ``tests/fixtures/provenance-kit/README.md``.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from tests._author_routes import write_wheel

_WEIGHTS = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "aimodels"
    / "safetensors"
    / "phi-tiny-random.safetensors"
)
KIT_FIXTURES = Path(__file__).resolve().parent / "fixtures" / "provenance-kit"
#: Every captured report's file name, sorted.
CAPTURES: tuple[str, ...] = tuple(sorted(p.name for p in KIT_FIXTURES.glob("*.json")))


def capture(name: str) -> bytes:
    """The captured report *name*, its bytes as the kit wrote them."""
    return (KIT_FIXTURES / name).read_bytes()


def capture_json(name: str) -> dict[str, Any]:
    """The captured report *name*, parsed."""
    data: dict[str, Any] = json.loads(capture(name))
    return data


def bound_copy(name: str, dest: Path, subject: str, *, side: str = "model_b") -> Path:
    """A copy of the captured report *name* at *dest* whose subject is
    *subject* (a ``compare``'s *side*); returns *dest*."""
    data = capture_json(name)
    if "model_info" in data:
        data["model_info"]["model_path"] = subject
    else:
        replaced = data[side]
        data[side] = subject
        for entry in data.get("config_inconsistent") or []:
            if entry.get("model") == replaced:
                entry["model"] = subject
    dest.write_bytes(json.dumps(data, indent=2).encode("utf-8"))
    return dest


def scanned_model(
    base: str | None = None,
    *,
    fmt: AiModelFormat = AiModelFormat.SAFETENSORS,
    file_name: str = "model.safetensors",
) -> AiModelMetadata:
    """The model ``ft`` read from *file_name* of the folder ``ft`` (the one
    weight file :func:`make_hf_folder` writes, by default), its card
    declaring *base*."""
    return AiModelMetadata(
        name="ft",
        format_info=AiModelFormatInfo(
            file_name=file_name,
            physical_path=f"ft/{file_name}",
            model_format=fmt,
        ),
        base_models=None if base is None else [base],
    )


def make_hf_folder(dest: Path, *, base: str | None = None) -> Path:
    """A local Hugging Face model folder in *dest* (made): a ``config.json``,
    one small safetensors file and, with *base*, a model card declaring it
    as ``base_model`` (written as given, after ``base_model: ``)."""
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "config.json").write_bytes(b'{"model_type": "phi"}\n')
    shutil.copyfile(_WEIGHTS, dest / "model.safetensors")
    if base is not None:
        card = f"---\nbase_model: {base}\n---\n\n# A model\n"
        (dest / "README.md").write_bytes(card.encode("utf-8"))
    return dest


#: The core metadata of a wheel of :func:`kit_project`'s project.
_WHEEL_METADATA = "Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\n"


def kit_project(base: Path, *, models: int = 1) -> Path:
    """A project ``demo`` in *base* holding *models* Hugging Face model
    folders the kit reads (``demo/ft0``, ...)."""
    root = base / "demo"
    (root / "demo").mkdir(parents=True)
    (root / "demo" / "__init__.py").write_bytes(b"")
    for index in range(models):
        make_hf_folder(root / "demo" / f"ft{index}")
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1.0.0"\n'
        '[tool.hatch.build.targets.wheel]\npackages = ["demo"]\n',
        encoding="utf-8",
    )
    return root


def kit_wheel(directory: Path) -> Path:
    """A wheel of :func:`kit_project`'s project, in *directory* (made)."""
    directory.mkdir(parents=True, exist_ok=True)
    return write_wheel(directory, _WHEEL_METADATA, "1.0.0")


def unstartable_kit(base: Path) -> Path:
    """A kit executable in *base* (made) the system will not start: no
    program format it runs, with the execute bit (``provenancekit.exe`` on
    Windows, where ``CreateProcess`` refuses it with WinError 193)."""
    base.mkdir(parents=True)
    kit = base / ("provenancekit.exe" if sys.platform == "win32" else "provenancekit")
    kit.write_bytes(b"\x00\x01 not a program\n")
    kit.chmod(0o755)  # nosec B103: a test's own file
    return kit
