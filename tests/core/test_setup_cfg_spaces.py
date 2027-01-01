# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``setup.cfg`` with more white space in long runs than the cap is refused
by every reader before ``configparser`` parses it, whose time on a line grows
with the square of such a run on Python 3.10.

See also: :mod:`tests.core.test_setup_cfg_length`.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

import pytest

from pitloom.core.discovery_limit import FileListNotReadError, one_run
from pitloom.core.setup_cfg_length import (
    SPACE_CHARACTERS,
    long_space_cap,
    refuse_overlong_values,
)
from pitloom.extract.project._package_dir import pyproject_package_dirs
from pitloom.extract.project.setuptools_cfg import (
    read_setup_cfg,
    setup_cfg_pitloom_config,
)

pytestmark = pytest.mark.platform

_CAP = f"larger than the {SPACE_CHARACTERS}-character setup-cfg-white-space cap"
_HEAD = "[metadata]\nname = demo\n"


def _cfg(spaces: int) -> str:
    return f"{_HEAD}a{' ' * spaces}b = 1\n"


@pytest.mark.parametrize(
    ("text", "over"),
    [
        (_cfg(SPACE_CHARACTERS), False),
        (_cfg(SPACE_CHARACTERS + 1), True),
        # Short runs do not count, however many.
        (_HEAD + ("a" + " " * 63 + "b\n") * 100_000, False),
        # Long ones add up by their squares, across lines too.
        (_HEAD + f"c{chr(9) * 1024}d = 1\n" * 256, False),
        (_HEAD + f"c{chr(9) * 1024}d = 1\n" * 257, True),
        (_HEAD + f"c{' ' * 1023}d = 1\n" * 3000, True),
        # The shortest that counts, 64.
        (_HEAD + f"c{' ' * 64}d\n" * 256**2, False),
        (_HEAD + f"c{' ' * 64}d\n" * (256**2 + 1), True),
        ("\n" * 100_000, False),
    ],
    ids=[
        "at-the-cap",
        "over",
        "short-runs",
        "summed",
        "summed-over",
        "many",
        "shortest",
        "shortest-over",
        "line-ends",
    ],
)
def test_the_white_space_that_counts(text: str, over: bool) -> None:
    assert (long_space_cap(text) is not None) is over


def test_an_over_cap_file_is_not_parsed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A line of 400,000 spaces is far over the cap."""
    text = _cfg(400_000)
    path = tmp_path / "setup.cfg"
    path.write_text(text, encoding="utf-8")
    started = time.monotonic()
    for read in (
        lambda: read_setup_cfg(tmp_path),
        lambda: setup_cfg_pitloom_config(text),
        lambda: setup_cfg_pitloom_config(text, "demo.tar.gz:setup.cfg"),
    ):
        with pytest.raises(ValueError, match=_CAP):
            read()
    with caplog.at_level(logging.WARNING), one_run():
        with pytest.raises(FileListNotReadError):
            refuse_overlong_values(logging.getLogger("pitloom"), path)
        pyproject: dict[str, object] = {"tool": {"setuptools": {}}}
        assert pyproject_package_dirs(pyproject, tmp_path).tables == ()
        pyproject_package_dirs(pyproject, tmp_path)
    assert time.monotonic() - started < 30
    first, second = [r.getMessage() for r in caplog.records]
    assert _CAP in first and first.endswith("; file list not read")
    assert _CAP in second and second.endswith("; no fact read from it")


@pytest.mark.parametrize("content", [None, b"\xff"], ids=["missing", "not-utf8"])
def test_what_setuptools_says_itself_is_left_to_it(
    tmp_path: Path, content: bytes | None
) -> None:
    path = tmp_path / "setup.cfg"
    if content is not None:
        path.write_bytes(content)
    refuse_overlong_values(logging.getLogger("pitloom"), path)
