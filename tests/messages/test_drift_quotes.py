# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard on the docs and the skills: a backticked quote that holds a
catalogued family's marker text is a piece of one of its patterns, at a level
and with a code the entry has. Wording changes in the catalogue fail here
until the quote follows.

A quote may leave text out (``...``), name a value (``<path>``, ``%s``,
``(N files)``, ``byte(s)``, ``N-byte``) or give one (``'m.gguf'``,
``3 bytes``), start with ``LEVEL: `` and end with `` [code]``. A value given
has its field's shape; a free one (a file name) never holds the family's
marker, so the marker is the catalogue's wording, not a value.

See also: tests/messages/test_drift_sources.py, test_drift_records.py,
tests/messages/_quote_markers.py (the markers).
"""

from __future__ import annotations

import re

import pytest

from pitloom.messages import MESSAGES
from tests._docs_scan import CLI_DOC_FILES, read
from tests._message_drift import relative
from tests._message_quotes import quote_matches
from tests.messages._quote_markers_kit import ALL_MARKERS as _MARKERS

#: Families whose lines no doc or skill quotes yet (the docs name their codes
#: and link the generated pages): each leaves this set when one does. A new
#: family may start here; an existing family never joins.
_NOT_QUOTED: frozenset[str] = frozenset(
    {
        "archive-member-conflict",
        "license-lfs-pointer",
        "file-discovery-unsafe",
        "caller-info-unreadable",
        "claim-invalid",
        "tool-version-unreadable",
        "dataset-conflict",
        "dataset-field-invalid",
        "dataset-name-missing",
        "datetime-not-recordable",
        "dist-info-ambiguous",
        "environment-unreadable",
        "model-field-invalid",
        "project-unreadable",
        "sdist-unreadable",
        "project-version-missing",
        "sbom-name-invalid",
        "serialization-ambiguous",
        "wheel-name-conflict",
        "wheel-sbom-ambiguous",
        "wheel-sbom-conflict",
        "wheel-sbom-missing",
        "wheel-sbom-unusable",
        "wheel-sbom-wrong-format",
        "wheel-unreadable",
    }
)

#: Quotes of a tool's own lines, which no pattern here covers: (file, quote).
#: Shrink only.
_EXTERNAL: frozenset[tuple[str, str]] = frozenset()

_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
_FENCE = re.compile(r"^[ \t]*```.*?^[ \t]*```", re.DOTALL | re.MULTILINE)


def _quotes() -> list[tuple[str, tuple[str, ...], str]]:
    """(file, families, quote) for each inline code span, wrapped lines
    joined, that holds a family's marker: the families whose marker it
    holds, one of which it must say."""
    found = []
    for path in CLI_DOC_FILES:
        text = _FENCE.sub("", read(path))
        for span in _SPAN.finditer(text):
            # A table cell escapes a pipe, in a code span too (GFM).
            quote = " ".join(span.group(2).replace("\\|", "|").split())
            families = tuple(
                f for f, markers in _MARKERS.items() if any(m in quote for m in markers)
            )
            if families and (relative(path), quote) not in _EXTERNAL:
                found.append((relative(path), families, quote))
    return found


def test_every_family_has_a_marker() -> None:
    assert {m.family for m in MESSAGES.values()} <= set(_MARKERS)


_QUOTES = _quotes()


def test_the_scan_found_quotes() -> None:
    """The model-stub table in ``model-stub-diagnosis.md`` is generated, so it
    is exact by construction (tests/messages/test_generated_reference.py)."""
    files = {file for file, _, _ in _QUOTES}
    assert {
        "docs/ai-model-scan-limits.md",
        "skills/sbom-enrich/references/deterministic-pass.md",
        "skills/sbom-generate/references/git-url.md",
        "skills/sbom-generate/references/known-limitations-ai-models.md",
    } <= files
    quoted = {f for _, families, _ in _QUOTES for f in families}
    assert quoted | _NOT_QUOTED == set(_MARKERS)
    assert not quoted & _NOT_QUOTED  # a family quoted now leaves the set


@pytest.mark.parametrize(
    ("file", "families", "quote"),
    _QUOTES,
    ids=[f"{file}:{quote[:40]}" for file, _, quote in _QUOTES],
)
def test_a_quote_is_a_piece_of_the_catalogue(
    file: str, families: tuple[str, ...], quote: str
) -> None:
    assert any(
        quote_matches(quote, f, marker)
        for f in families
        for marker in _MARKERS[f]
        if marker in quote
    ), f"{file}: {quote!r}"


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
