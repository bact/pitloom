# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merged comment says each entry once
(:mod:`pitloom.assemble.spdx3._fragments_comment`), and the line an earlier
release wrote is text to it.

See also: tests/assemble/test_fragments_reason_class.py (the class of a
reason) and tests/scripts/test_old_form_corpus_merge.py (whole files of
earlier releases).
"""

from __future__ import annotations

import pytest

from pitloom.assemble.spdx3._fragments_comment import said_once
from pitloom.core.claim import reason_class

_COUNT = "parameter_count: Source: m | Basis: declared"
_OLD = "Metadata provenance: name: Source: m; parameter_count: Source: m"
_REASON = "size: Source: m | Basis: not-measured | Reason: file-unreadable"
_CLASSED = f"{_REASON} | Reason-Class: {reason_class('file-unreadable')}"
_OUTCOME = "Source outcome/1: Source: x | Kind: artifact-content | Outcome: refused"


def _line(*parts: str) -> str:
    return "Metadata provenance/2: " + "; ".join(parts)


@pytest.mark.parametrize(
    ("lines", "kept"),
    [
        (["note", _line(_COUNT), "note"], ["note", _line(_COUNT), "note"]),
        ([_line("a: Source: x", _COUNT), _line(_COUNT)],
         [_line("a: Source: x", _COUNT)]),
        ([_line(_COUNT), "", _line(_COUNT, "a: Source: x")],
         [_line(_COUNT), "", _line("a: Source: x")]),
        ([_line(_COUNT), _line(_COUNT.replace("m |", "n |"))],
         [_line(_COUNT), _line(_COUNT.replace("m |", "n |"))]),
        ([_line(_REASON), _line(_CLASSED)], [_line(_CLASSED)]),
        ([_line(_CLASSED), _line(_REASON)], [_line(_CLASSED)]),
        ([_OUTCOME, _OUTCOME], [_OUTCOME]),
        ([_OLD, _line(_COUNT), _OLD], [_OLD, _line(_COUNT), _OLD]),
        ([_line("requires_python: Source: a | Kind: manifest")],
         [_line("requires_python: Source: a | Kind: manifest")]),
    ],
    ids=["text", "line-emptied", "line-shortened", "two-claims", "classed-last",
         "classed-first", "outcome", "earlier-release", "retired-field"],
)  # fmt: skip
def test_each_entry_is_said_once(lines: list[str], kept: list[str]) -> None:
    assert said_once("\n".join(lines)) == "\n".join(kept)


def test_a_claim_line_given_twice_is_kept_once() -> None:
    line = "Source: a.toml | Kind: manifest | Asserter: originator | Basis: declared"
    assert said_once(f"{line}\nBy hand.\n{line}\nBy hand.") == (
        f"{line}\nBy hand.\nBy hand."
    )
