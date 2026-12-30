# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The first difference in words between a licence text and its licence, as a line
shows it: masked, cut and quoted.

See also: tests/extract/test_license_changed_words.py (which difference it is) and
tests/assemble/test_license_several_level.py (the line on every surface).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from pitloom.messages._fields import FIELDS
from tests._root_licence import MIT_TEXT, ROUTES, Sources, said

_FIELD = FIELDS["word_change"]
_TOKEN = "ghp_" + "a1B2" * 9


@pytest.mark.parametrize(
    ("sides", "text"),
    [
        (("free of charge", "for a fee"), "it reads 'for a fee' for 'free of charge'"),
        ((None, "for a fee"), "it adds 'for a fee'"),
        (("free of charge", None), "it lacks 'free of charge'"),
        (("free of charge", ""), "it has other words for 'free of charge'"),
        ((None, ""), "it adds words"),
        ((None, "x" * 60), f"it adds '{'x' * 60}'"),
        ((None, "x" * 61), f"it adds '{'x' * 60}...'"),
        ((None, "don't"), 'it adds "don\'t"'),
        ((None, "a\nERROR: b\x1b[31m"), "it adds 'a\\nERROR: b\\x1b[31m'"),
        ((None, "see https://u:pw@h.org/a"), "it adds 'see https://***:***@h.org/a'"),
        # masked before it is cut
        ((None, "x" * 50 + f" {_TOKEN}"), f"it adds '{'x' * 50} ghp_***'"),
        ((None, "a' for 'b"), "it adds \"a' for 'b\""),
    ],
    ids=[
        *("reads", "adds", "lacks", "html", "html-adds", "at-cap", "over-cap"),
        *("quote", "controls", "url", "token", "forged"),
    ],
)
def test_a_difference_in_words_is_one_safe_phrase(
    sides: tuple[str | None, str | None], text: str
) -> None:
    assert _FIELD.write(sides) == text
    assert re.fullmatch(_FIELD.pattern, text)


@pytest.mark.parametrize("value", [None, "ab", ("a",), (None, None), (1, "a")])
def test_what_is_no_pair_of_sides_is_refused(value: object) -> None:
    with pytest.raises(ValueError, match="not"):
        _FIELD.write(value)


@pytest.mark.usefixtures("licenseid_db_path")
def test_a_text_of_a_field_names_the_words(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    text = MIT_TEXT.decode().replace("without restriction, ", "")
    found = said(
        ROUTES["directory"](
            tmp_path, Sources(f"license = {{text = {json.dumps(text)}}}\n")
        )
    )
    assert (found.declared, found.concluded) == ([text.strip()], [])
    (line,) = [r.getMessage() for r in caplog.records if "closest" in r.getMessage()]
    assert "license: closest to MIT, but it lacks 'without restriction'; decl" in line


@pytest.mark.parametrize(
    ("words", "others"),
    [
        ("free of charge", "from https://h.org/x?token=\nhunter2SECRET"),
        ("to use, copy", "for https://user:hunter2SECRET use, copy@h.org"),
        ("free of charge", "https:// user:hunter2SECRET@h.org/a"),
        ("without restriction", "Authorization: Basic hunter2SECRET"),
    ],
    ids=["two-lines", "two-differences", "spaced", "header"],
)
@pytest.mark.usefixtures("licenseid_db_path")
def test_no_word_of_a_text_with_a_credential_is_shown(
    words: str, others: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    text = MIT_TEXT.decode().replace(words, others)
    assert others in text
    ROUTES["directory"](tmp_path, Sources(files={"LICENSE": text.encode()}))
    (line,) = [r.getMessage() for r in caplog.records if "closest" in r.getMessage()]
    assert "hunter2SECRET" not in line
    assert "but it has other words for '" in line or "but it adds words" in line
