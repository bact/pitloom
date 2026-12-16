# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The candidate cap of one folder
(:func:`pitloom.extract.model_target.model_files_in`): a folder over it is
refused unread, named as given or by its path.

See also: tests/extract/test_model_target.py (the rule).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.quote_source import quote_source
from pitloom.extract import model_target
from pitloom.extract.model_target import model_files_in
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import code_of
from pitloom.messages.files import Cap, over_cap_of

# Selected as tests/extract/test_model_target.py is, the file these came from.
pytestmark = pytest.mark.platform


def test_a_folder_over_the_candidate_cap_is_refused_unread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(model_target, "MAX_FOLDER_CANDIDATES", 2)
    for name in ("a.bin", "b.bin"):
        (tmp_path / name).write_bytes(b"x")
    (tmp_path / "c.txt").write_bytes(b"x")  # not a candidate: not counted
    assert not model_files_in(tmp_path)
    (tmp_path / "c.bin").write_bytes(b"x")
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        with pytest.raises(ValueError) as caught:
            model_files_in(tmp_path, subject="d")
    assert code_of(caught.value) == "model-ambiguous/over-cap"
    assert str(caught.value) == (
        "'d': more than 2 files that could be AI models, none read; name one file"
    )
    (record,) = caplog.records
    assert record.getMessage() == (
        "DIR=d: larger than the 2-entry model-candidate cap; no file read"
    )
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert over_cap_of(record) == (
        Cap(2, "entry", "model-candidate", "DIR"),
        "no file read",
    )


def test_the_cap_names_the_folder_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(model_target, "MAX_FOLDER_CANDIDATES", 0)
    (tmp_path / "a.bin").write_bytes(b"x")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        with pytest.raises(ValueError) as caught:
            model_files_in(tmp_path)
    where = quote_source(str(tmp_path))
    assert str(caught.value) == (
        f"{where}: more than 0 files that could be AI models, none read; name one file"
    )
    assert caplog.messages == [
        f"DIR={tmp_path}: larger than the 0-entry model-candidate cap; no file read"
    ]
