# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The inputs the tests of the run record's settings read, and the settings
that shape the output of an SBOM's one record.

See also: tests/assemble/_run_record.py (reading the record).
"""

from __future__ import annotations

import zipfile
from pathlib import Path

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.output_settings import OUTPUT_SETTING_NAMES
from tests._model_fixtures import fixture_path
from tests.assemble._run_record import run_settings

_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
"""


def output_settings(sbom: str) -> dict[str, str]:
    """The settings of *sbom*'s one run record that shape the output."""
    settings = run_settings(sbom)
    return {k: v for k, v in settings.items() if k in OUTPUT_SETTING_NAMES}


def write_project(folder: Path, toml: str = "", *, model: bool = False) -> Path:
    package = folder / "demo"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("x = 1\n", encoding="utf-8")
    if model:
        source = fixture_path(AiModelFormat.SAFETENSORS)
        (package / "m.safetensors").write_bytes(source.read_bytes())
    (folder / "pyproject.toml").write_text(_PYPROJECT + toml, encoding="utf-8")
    return folder


def embedded_sbom(wheel: Path) -> str:
    with zipfile.ZipFile(wheel) as archive:
        (name,) = [n for n in archive.namelist() if "/sboms/" in n]
        return archive.read(name).decode("utf-8")
