# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project whose AI model folder's card declares a base model, for the
base model datasets surface tests.

See also: tests/test_base_datasets_surfaces.py and
tests/test_base_datasets_fetch_policy.py (the users).
"""

from __future__ import annotations

from pathlib import Path

from tests._model_fixtures import make_hf_folder


def base_card_project(tmp_path: Path, card: str, extra: str = "") -> Path:
    """A Hatchling project ``demo`` at *tmp_path*, enrichment on (and the
    ``[tool.pitloom]`` lines *extra*), with one model folder whose
    ``README.md`` is *card*."""
    project = tmp_path / "demo"
    (project / "demo" / "ft").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"")
    make_hf_folder(project / "demo" / "ft")
    (project / "demo" / "ft" / "README.md").write_text(card, encoding="utf-8")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1.0.0"\n'
        f"[tool.pitloom]\nenrich = true\n{extra}"
        '[tool.hatch.build.targets.wheel]\npackages = ["demo"]\n',
        encoding="utf-8",
    )
    return project
