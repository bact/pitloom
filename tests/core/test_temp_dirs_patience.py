# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A patient removal of a temporary directory: one that survives is removed
again, after short waits, for a bounded time. On Windows a killed process
tree lets go of its working directory a moment after its parent is reaped.

See also: tests/core/test_temp_dirs.py (the removal itself),
tests/enrich/provenance_kit/test_kit_start.py (the kit's runs, the patient
caller).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import math
import shutil
from pathlib import Path
from typing import NamedTuple

import pytest

from pitloom.core import temp_dirs
from pitloom.core.temp_dirs import MAX_PATIENCE_SECONDS, remove_temp_dir, temp_dir
from pitloom.enrich.provenance_kit._kit_start import run_dirs
from pitloom.messages import GIT_FRAME, KIT_FRAME, Frame
from tests.build_and_read_shared import use_sys_tmp

pytestmark = pytest.mark.platform  # directories

_FRAME = GIT_FRAME


# pylint: disable-next=too-few-public-methods
class _Held:
    """A directory another process holds for the first *held* tries of its
    removal (``None``: for ever), on a clock that only the waits move."""

    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, held: int | None, frame: Frame = _FRAME
    ) -> None:
        self.held = held
        self.frame = frame
        self.tries = 0
        self.removed: list[Path] = []
        self.waits: list[float] = []
        # The names the module under test calls.
        monkeypatch.setattr(temp_dirs, "rmtree_quietly", self._remove)
        monkeypatch.setattr(temp_dirs, "sleep", self._wait)
        monkeypatch.setattr(temp_dirs, "monotonic", lambda: sum(self.waits))

    def _wait(self, seconds: float) -> None:
        self.waits.append(seconds)
        # A removal with no bound fails here, where it would wait for ever.
        assert len(self.waits) <= 100, "waits without end"

    def _remove(self, path: Path, *, frame: Frame) -> None:
        assert frame is self.frame
        self.tries += 1
        if self.held is not None and self.tries > self.held:
            shutil.rmtree(path)
            self.removed.append(path)


#: The waits of a patience of :data:`MAX_PATIENCE_SECONDS`: ten doublings,
#: then the time left.
_DOUBLINGS = [0.05 * 2**k for k in range(10)]
_CAPPED = [*_DOUBLINGS, MAX_PATIENCE_SECONDS - sum(_DOUBLINGS)]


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
        # The last wait is cut to the time left: never past the patience.
        pytest.param(_Case(None, 0.3, 4, [0.05, 0.1, 0.15], True), id="never-freed"),
        # Without end it would wait for ever: the longest patience stands in.
        pytest.param(_Case(None, math.inf, 12, _CAPPED, True), id="inf"),
        pytest.param(_Case(1, -1.0, 1, [], True), id="negative"),
        pytest.param(_Case(1, math.nan, 1, [], True), id="nan"),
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
    assert sum(state.waits) <= (case.patience if case.patience > 0 else 0.0)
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


def test_the_directory_of_a_kit_run_is_removed_patiently(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The caller whose process tree can be killed in its directory: the
    Model Provenance Kit's runs."""
    use_sys_tmp(tmp_path, monkeypatch)
    state = _Held(monkeypatch, 1, KIT_FRAME)
    with run_dirs() as dirs:
        assert dirs.work.is_dir()
    assert (state.tries, state.waits) == (2, [0.05])
    assert len(state.removed) == 1 and not state.removed[0].exists()
