# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A patient removal of a temporary directory: one that survives is removed
again, after short waits, for a bounded time. On Windows a killed process
tree lets go of its working directory a moment after its parent is reaped.

See also: tests/core/test_temp_dirs.py (the removal itself),
tests/enrich/provenance_kit/test_kit_start.py (the caller that is patient).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import NamedTuple

import pytest

from pitloom.core import temp_dirs
from pitloom.core.temp_dirs import remove_temp_dir, temp_dir
from pitloom.messages import GIT_FRAME, Frame
from tests.build_and_read_shared import use_sys_tmp

pytestmark = pytest.mark.platform  # directories

_FRAME = GIT_FRAME


# pylint: disable-next=too-few-public-methods
class _Held:
    """A directory another process holds for the first *held* tries of its
    removal (``None``: for ever), on a clock that only the waits move."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, held: int | None) -> None:
        self.held = held
        self.tries = 0
        self.waits: list[float] = []
        # The names the module under test calls.
        monkeypatch.setattr(temp_dirs, "rmtree_quietly", self._remove)
        monkeypatch.setattr(temp_dirs, "sleep", self.waits.append)
        monkeypatch.setattr(temp_dirs, "monotonic", lambda: sum(self.waits))

    def _remove(self, path: Path, *, frame: Frame) -> None:
        assert frame is _FRAME
        self.tries += 1
        if self.held is not None and self.tries > self.held:
            shutil.rmtree(path)


class _Case(NamedTuple):
    """A removal: how long the directory is held, the patience given, and
    what is expected (tries, waits, whether it is left behind)."""

    held: int | None
    patience: float
    tries: int
    waits: list[float]
    left: bool


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(_Case(0, 2.0, 1, [], False), id="free-at-once"),
        pytest.param(_Case(1, 2.0, 2, [0.05], False), id="freed-after-one-wait"),
        pytest.param(_Case(3, 2.0, 4, [0.05, 0.1, 0.2], False), id="freed-after-three"),
        # Without patience it is tried once, as before.
        pytest.param(_Case(1, 0.0, 1, [], True), id="no-patience"),
        # The waits end at the deadline: 0.05 + 0.1 + 0.2 passes 0.3.
        pytest.param(_Case(None, 0.3, 4, [0.05, 0.1, 0.2], True), id="never-freed"),
    ],
)
def test_a_directory_still_held_is_removed_again_for_a_bounded_time(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    case: _Case,
) -> None:
    target = tmp_path / "t-held"
    (target / "work").mkdir(parents=True)
    state = _Held(monkeypatch, case.held)
    with caplog.at_level(logging.WARNING):
        remove_temp_dir(target, frame=_FRAME, patience=case.patience)
    assert state.tries == case.tries
    assert state.waits == pytest.approx(case.waits)
    assert target.exists() is case.left
    said = [r.getMessage() for r in caplog.records]
    assert len(said) == (1 if case.left else 0)  # one line, only when it is left
    assert all("could not be fully removed" in line for line in said)


def test_temp_dir_hands_its_patience_to_the_removal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_sys_tmp(tmp_path, monkeypatch)
    state = _Held(monkeypatch, 1)
    with temp_dir("t-", frame=_FRAME, patience=1.0) as path:
        pass
    assert (state.tries, state.waits, path.exists()) == (2, [0.05], False)
