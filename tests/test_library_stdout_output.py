# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A library generator (and ``embed_wheel_sbom``) given ``output_path="-"``
(a ``str`` or a ``Path``) writes the SBOM it returns to standard output, as
the CLI's ``-o -`` does, LF-terminated, and makes no file named ``-``.

See also: tests/test_library_empty_path.py (``output_path=""``) and
tests/test_sbom_io.py (the writer).
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    enrich_model,
    generate,
    generate_merged_sbom,
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.embed import embed_wheel_sbom
from tests.assemble.embed_surfaces_shared import demo_project, demo_wheel

pytestmark = pytest.mark.platform

_FIXTURES = Path(__file__).parent / "fixtures"
_NPY = _FIXTURES / "aimodels" / "numpy" / "example-model-v1.npy"


def _fragments(tmp_path: Path) -> Path:
    target = tmp_path / "fragments"
    target.mkdir()
    shutil.copy(_FIXTURES / "fragments" / "dataset-fragment.spdx3.json", target)
    return target


#: ``Any``: a ``str`` ``-`` is outside some generators' declared ``Path``.
_RUNS: dict[str, Callable[[Path, Any], str]] = {
    "generate": lambda tmp, out: generate(_NPY, output_path=out),
    "model": lambda tmp, out: generate_model_sbom(_NPY, output_path=out),
    "project": lambda tmp, out: generate_project_sbom(
        demo_project(tmp), output_path=out
    ),
    "merged": lambda tmp, out: generate_merged_sbom(_fragments(tmp), output_path=out),
    "wheel": lambda tmp, out: generate_wheel_sbom(demo_wheel(tmp), output_path=out),
    "enrich": lambda tmp, out: enrich_model(_NPY, output_path=out),
    "embed": lambda tmp, out: embed_wheel_sbom(
        demo_wheel(tmp), project_dir=demo_project(tmp), output_path=out
    )[2],
}


@pytest.mark.parametrize("spelling", ["-", Path("-")], ids=["str", "path"])
@pytest.mark.parametrize("entry", sorted(_RUNS))
def test_a_dash_output_path_writes_the_sbom_to_stdout(
    entry: str,
    spelling: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    work = tmp_path / "cwd"
    work.mkdir()
    monkeypatch.chdir(work)
    returned = _RUNS[entry](tmp_path, spelling)
    out = capsysbinary.readouterr().out
    assert returned and out == returned.rstrip("\n").encode("utf-8") + b"\n"
    assert not (work / "-").exists()
