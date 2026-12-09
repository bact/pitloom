# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``Tool`` of the PyTorch reader's class-name claim: fickling as
installed, and a failure to name it kept apart from a failure of the read.

Pickles are read by Pitloom's own reader only, with its default (safe)
settings; nothing here unpickles a file.

See also: ``test_model_reader_claims_formats.py`` (the claims),
``tests/core/test_installed_tool.py``.
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest

from pitloom.core import installed_tool
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.ai_model.pytorch import read_pytorch
from tests.extract.ai_model.claim_spy import claim_of, spy_claims

pytestmark = pytest.mark.platform

_PT = (
    Path(__file__).parents[2] / "fixtures" / "aimodels" / "pytorch" / "example-model.pt"
)
#: A protocol-2 pickle of an empty ``collections.OrderedDict``, written by
#: hand: read by fickling only.
_RAW_PICKLE = b"\x80\x02ccollections\nOrderedDict\nq\x00)Rq\x01."


def _raw_pickle(tmp_path: Path) -> AiModelMetadata:
    pytest.importorskip("fickling.fickle")
    path = tmp_path / "raw.pt"
    path.write_bytes(_RAW_PICKLE)
    return read_pytorch(path)


def test_fickling_without_distribution_metadata_is_named_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fickling that is importable but has no installed distribution (a
    source checkout on the path) is still the tool: its name, no version."""

    def no_distribution(name: str) -> str:
        raise PackageNotFoundError(name)

    monkeypatch.setattr(installed_tool, "version", no_distribution)
    seen = spy_claims(monkeypatch)
    _raw_pickle(tmp_path)
    assert claim_of(seen, "type_of_model").tool == "fickling"


@pytest.mark.parametrize("raw", [False, True], ids=["archive", "raw-pickle"])
def test_metadata_that_cannot_be_opened_names_the_tool_alone(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    raw: bool,
) -> None:
    """The distribution metadata of fickling that cannot be opened is a
    version not read: the name alone, nothing said, the file read."""
    pytest.importorskip("fickling.fickle")

    def unreadable(name: str) -> str:
        raise OSError(f"cannot read the metadata of {name}")

    monkeypatch.setattr(installed_tool, "version", unreadable)
    seen = spy_claims(monkeypatch)
    if raw:
        _raw_pickle(tmp_path)
    else:
        read_pytorch(_PT)
    assert claim_of(seen, "type_of_model").tool == "fickling"
    assert caplog.records == []


@pytest.mark.parametrize("raw", [False, True], ids=["archive", "raw-pickle"])
def test_a_failure_to_name_the_tool_is_not_a_failure_of_the_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    raw: bool,
) -> None:
    """An error of the lookup that is no unreadable version is its own
    error: no "member unreadable" warning, no "failed to read the file"."""
    pytest.importorskip("fickling.fickle")

    def broken(name: str) -> str:
        raise ValueError(f"cannot name {name}")

    monkeypatch.setattr(installed_tool, "version", broken)
    with pytest.raises(ValueError, match="cannot name fickling"):
        if raw:
            _raw_pickle(tmp_path)
        else:
            read_pytorch(_PT)
    assert caplog.records == []
