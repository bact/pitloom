# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The relay of a Model Provenance Kit run's standard error: another
program's text, shown one line each with no terminal sequence, no
credential (one spread over two lines too) and no line cut at its start.

See also: :mod:`tests.enrich.provenance_kit.test_runner_hardening` (the
same through a run).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging

import pytest

from pitloom.enrich.provenance_kit._kit_stderr import (
    STDERR_LINES,
    relay_stderr,
    whole_lines,
)
from pitloom.messages import RELAY_EXTRA

pytestmark = pytest.mark.platform  # line ends, encodings of another program


def _relayed(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records]


def test_no_terminal_sequence_reaches_a_relayed_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Taken out, not escaped: no ``\\x1b`` in any spelling, and a line that
    is only sequences is no line."""
    raw = (
        b"\x1b[2K\x1b[31mloading \x1b]0;title\x07weights\x1b[0m\n"
        b"\x1b[2K\x1b[0m\n"
        b"plain\n"
    )
    relay_stderr(raw, logging.WARNING)
    assert _relayed(caplog) == [
        "provenancekit: loading weights",
        "provenancekit: plain",
    ]
    assert all("\x1b" not in m and "x1b" not in m for m in _relayed(caplog))


def test_a_credential_spread_over_two_lines_is_masked_whole(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Masked before the text is split: neither piece of a password holding
    a line break is relayed."""
    raw = b"fetch https://user:s3c\nr3tXYZ@hub.example.invalid/x failed\nnext line\n"
    relay_stderr(raw, logging.WARNING)
    said = _relayed(caplog)
    assert said[-1] == "provenancekit: next line"
    assert all("s3c" not in m and "r3tXYZ" not in m for m in said)
    assert any("hub.example.invalid/x failed" in m for m in said)


def test_a_terminal_sequence_inside_a_credential_does_not_hide_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The sequence is taken out before the masking, which then sees the
    credential whole."""
    raw = b"Authorization: Bearer abc\x1b[0mdefghijklmnop sent\n"
    relay_stderr(raw, logging.WARNING)
    (said,) = _relayed(caplog)
    assert "defghijklmnop" not in said and "abc" not in said
    assert said.startswith("provenancekit: Authorization: Bearer ")


def test_the_last_lines_are_relayed_each_a_relay_at_the_level_asked(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="pitloom")
    raw = b"".join(b"line %d\n" % i for i in range(STDERR_LINES + 5))
    relay_stderr(raw, logging.DEBUG)
    assert _relayed(caplog) == [
        f"provenancekit: line {i}" for i in range(5, STDERR_LINES + 5)
    ]
    assert {r.levelname for r in caplog.records} == {"DEBUG"}
    for key, value in RELAY_EXTRA.items():
        assert all(getattr(r, key) == value for r in caplog.records)


@pytest.mark.parametrize(
    ("raw", "dropped", "kept"),
    [
        (b"cut\nwhole\n", 0, b"cut\nwhole\n"),
        (b"cut\nwhole\n", 7, b"whole\n"),
        (b"no line end at all", 7, b""),
        (b"\nwhole", 7, b"whole"),
    ],
    ids=["not-cut", "cut", "one-cut-line", "cut-at-a-line-start"],
)
def test_a_cut_tail_starts_at_a_whole_line(
    raw: bytes, dropped: int, kept: bytes
) -> None:
    assert whole_lines(raw, dropped) == kept
