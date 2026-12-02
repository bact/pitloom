# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The quote matcher of the drift guard
(:func:`tests._message_quotes.quote_matches`) on quotes made up here: it
reads elisions and values, and checks the level, the code and the wording.

See also: tests/messages/test_drift_quotes.py (the quotes of the docs and
the skills, and the markers), tests/_message_quotes.py.
"""

from __future__ import annotations

import pytest

from tests._message_quotes import quote_matches
from tests.messages.test_drift_quotes import _MARKERS


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("WARNING: ... Git LFS pointer, content not read ... [lfs-pointer]", True),
        ("Git LFS pointer, content not read", True),
        ("WARNING: FILE=<first>: Git LFS pointer, content not read (N files);", True),
        (
            "ERROR: ... header is a Git LFS pointer, content not pulled "
            "(oid sha256:<oid>, size <N> byte(s)); run 'git lfs pull'",
            True,
        ),
        ("Git LFS pointer, content not read [lfs-pointer/shipped]", False),
        ("INFO: Git LFS pointer shipped; the build did not pull LFS content", False),
        ("WARNING: Git LFS pointer, content unread", False),
        ("Git LFS pointer is skipped", False),
        # values given as themselves, or as the reference shows them
        (
            "ERROR: 'm.gguf': header is a Git LFS pointer, content not pulled "
            f"(oid sha256:{'0f' * 32}, size 3 bytes); run 'git lfs pull'",
            True,
        ),
        ("ERROR: '<path>': header is a Git LFS pointer, content not pulled", True),
        ("WARNING: FILE=m/a.bin: Git LFS pointer, content not read (2 files);", True),
        # a value without its field's shape, or one holding the marker
        ("ERROR: m.gguf: header is a Git LFS pointer, content not pulled", False),
        ("header is a Git LFS pointer, content not pulled (oid sha256:zz,", False),
        (
            "Git LFS pointer, content not pulled (oid sha256:<oid>, size 3x bytes)",
            False,
        ),
        ("WARNING: FILE=Git LFS pointer, content not read", False),
    ],
    ids=lambda v: str(v)[:24],
)
def test_the_matcher_reads_elisions_and_checks_level_code_and_wording(
    quote: str, expected: bool
) -> None:
    assert quote_matches(quote, "lfs-pointer", *_MARKERS["lfs-pointer"]) is expected


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("... larger than the 10000-byte .npy-header cap; metadata not read", True),
        (
            "WARNING: FILE=<wheel>: larger than the N-byte per-wheel model-scan budget",
            True,
        ),
        ("WARNING: ... model-scan budget cap; ...", True),
        (
            "WARNING: FORMAT=<fmt> FILE=<path>:<member>: larger than the "
            "8388608-byte archive-member cap; metadata not read",
            True,
        ),
        ("FILE=<path>: larger than the 10-byte usage-scan limit cap; skipped", True),
        (
            "ERROR: FILE=<path>: larger than the <limit>-byte config-member "
            "cap for the project metadata; not read [over-cap]",
            True,
        ),
        # the wording, a value's shape, the level or the code differs
        ("WARNING: FILE=<path>: larger than 10 bytes cap; skipped", False),
        ("WARNING: FILE=<path>: over the 10-byte usage-scan cap; skipped", False),
        ("FILE=<path>: larger than the 10-megabyte usage-scan cap; skipped", False),
        ("FILE=<path>: larger than the 10-byte a b c d cap; skipped", False),
        ("ERROR: FILE=<path>: larger than the 10-byte usage-scan cap; skipped", False),
        ("INFO: FILE=<path>: larger than the 10-byte usage-scan cap; skipped", False),
        ("FILE=<p>: larger than the 10-byte usage-scan cap; x [lfs-pointer]", False),
    ],
    ids=lambda v: str(v)[:24],
)
def test_the_matcher_reads_the_values_of_a_cap_line(quote: str, expected: bool) -> None:
    assert quote_matches(quote, "over-cap", *_MARKERS["over-cap"]) is expected


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("INFO: ID registry: '<type>' <key> not imported: its id is held under", True),
        ("INFO: ID registry: <type> <key> not imported: its id is held under", True),
        # the held key prints unquoted: a free value is never one
        # placeholder in quotes (a quoted field is matched by its shape)
        ("ID registry: '<type>' <key> not imported: its id is held under '<k>'", False),
        ("ID registry: 'a_Type' 'k' not imported: its id is held under x", True),
    ],
    ids=["shown", "bare", "old-quotes", "value-quoted"],
)
def test_a_placeholder_in_quotes_is_a_quoted_field(quote: str, expected: bool) -> None:
    marker = "its id is held under"
    assert quote_matches(quote, "registry-conflict", marker) is expected
