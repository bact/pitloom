# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every provenance string a model reader writes for a fixture model is
pinned, whole, in ``tests/fixtures/aimodels/provenance-golden.json``.

The readers' own tests assert a few provenance strings each; this one holds
all of them, so a change to any segment (``Source``, ``Location``,
``Technique``, ``Note``) of any fixture's record shows as a diff of that
file. An intended change is recorded by writing the file again::

    python tests/extract/ai_model/test_provenance_golden.py

A segment no fixture reaches is not covered here. The source distribution
leaves the model files out: a fixture that is not on disk is skipped.

See also: tests/fixtures/README.md, tests/test_provenance_builders_lint.py.
"""

from __future__ import annotations

import json
import logging
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract.ai_model import detect_ai_model_format, read_ai_model
from pitloom.extract.ai_model.format_roles import UNREAD_FORMATS
from pitloom.extract.ai_model.reader_requirements import REQUIREMENTS

pytestmark = pytest.mark.platform  # files, a memory map

_ROOT = Path(__file__).parents[2] / "fixtures" / "aimodels"
_GOLDEN = _ROOT / "provenance-golden.json"
#: Not model fixtures: files made to break a reader, notes on the fixtures.
_SKIPPED_DIRS = {"hostile", "details"}
_SKIPPED_NAMES = {".gitkeep", "generate_fixtures.py"}
#: How the file writes the tool that parsed a pickle, whatever its version.
_TOOL = "Tool: fickling <version>"
#: A library whose absence is no error but changes what a reader can state.
_OPTIONAL = {AiModelFormat.PYTORCH: "fickling"}


#: The formats of a file that pins nothing: none, or one with no reader.
_NOTHING_TO_PIN = UNREAD_FORMATS | {AiModelFormat.UNKNOWN}


def _fixtures() -> list[str]:
    """The model fixtures (the files of each format's folder that are a
    model file of a format Pitloom reads), as POSIX paths relative to the
    fixture folder. A file of a format with no reader gives no entry to
    pin, and a file beside a model (the weights of an OpenVINO IR, a member
    of a model directory, a script that makes a fixture) is no model
    file."""
    return sorted(
        path.relative_to(_ROOT).as_posix()
        for folder in sorted(_ROOT.iterdir())
        if folder.is_dir() and folder.name not in _SKIPPED_DIRS
        for path in folder.rglob("*")
        if path.is_file()
        and path.name not in _SKIPPED_NAMES
        and detect_ai_model_format(path) not in _NOTHING_TO_PIN
    )


def _library(path: Path) -> str:
    """The module the reader of *path* imports, ``""`` when it needs none."""
    fmt = detect_ai_model_format(path)
    if fmt in REQUIREMENTS:
        return REQUIREMENTS[fmt].module
    return _OPTIONAL.get(fmt, "")


def _written_tool() -> str | None:
    """The ``Tool`` text of the fickling installed; ``None`` without it."""
    try:
        return f"Tool: fickling {version('fickling')}"
    except PackageNotFoundError:
        return None


def _provenance(rel: str) -> dict[str, str]:
    """The entries the reader writes for *rel*, sorted. The version of the
    tool that parsed a pickle is written ``<version>``, so the file holds
    for any fickling installed (the exact text is pinned in
    test_model_reader_claims_formats.py)."""
    entries = dict(sorted(read_ai_model(_ROOT / rel).provenance.items()))
    tool = _written_tool()
    if tool is None:
        return entries
    return {field: entry.replace(tool, _TOOL) for field, entry in entries.items()}


def _golden() -> dict[str, dict[str, str]]:
    loaded: dict[str, dict[str, str]] = json.loads(_GOLDEN.read_bytes())
    return loaded


def test_the_golden_file_lists_every_model_fixture() -> None:
    """A fixture added is added to the file; in a checkout (every fixture
    is on disk) one removed is removed from it too."""
    golden = _golden()
    assert set(_fixtures()) <= set(golden)
    if (Path(__file__).parents[3] / ".git").exists():
        assert sorted(golden) == _fixtures()
    assert all(golden.values())  # a reader that wrote nothing pins nothing


@pytest.mark.parametrize("rel", sorted(_golden()))
def test_a_fixture_models_provenance_is_the_pinned_one(rel: str) -> None:
    if not (_ROOT / rel).is_file():
        pytest.skip(f"{rel} is not on disk")
    library = _library(_ROOT / rel)
    if library:
        pytest.importorskip(library)
    assert _provenance(rel) == _golden()[rel]


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    _GOLDEN.write_text(
        json.dumps({rel: _provenance(rel) for rel in _fixtures()}, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
