# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How long a licence text LicenseID is asked about: of a longer one it reads the
``SPDX-License-Identifier`` tags alone, which say nothing of the rest.

See also: :mod:`pitloom.extract._license_detect` (how large a file is read).
"""

from __future__ import annotations

import functools
import logging
from dataclasses import replace
from typing import Final

from licenseid.normalize import normalize_text
from licenseid.textgrams import split_words

from pitloom.messages.files import NO_LICENCE, Cap, warn_over_cap

log = logging.getLogger(__name__)

#: The most characters of a text that is matched, its spaces counted: LicenseID
#: compares no longer one.
LONGEST_MATCHED: Final = 400_000
#: The most words, of the text as LicenseID normalises it.
MOST_WORDS_MATCHED: Final = 50_000
#: The two as a warning and a source outcome name them.
MATCH_CAPS: Final = (
    Cap(LONGEST_MATCHED, "character", "license-matching"),
    Cap(MOST_WORDS_MATCHED, "word", "license-matching"),
)


@functools.lru_cache(maxsize=8)
def matching_cap(text: str) -> Cap | None:
    """The one of :data:`MATCH_CAPS` that *text* is over, so that it is not matched
    with the licences' texts; ``None`` when it is over none."""
    if len(text) <= MOST_WORDS_MATCHED:
        return None  # a word has a character or more
    longest, most_words = MATCH_CAPS
    if len(text) > longest.limit:
        return longest
    words = split_words(normalize_text(text))
    return most_words if len(words) > most_words.limit else None


def say_over_long(
    cap: Cap, file: str, *, once: str, licence_open: bool, package: str | None = None
) -> None:
    """The ``WARNING:`` that the text of the licence *file* was not matched for
    *cap*, once per *once*; *licence_open*: with what it does to the package's
    licence. With *package*, a dependency, it is that of its metadata."""
    effect = f", {NO_LICENCE}" if licence_open else ""
    outcome = f"not compared with any licence{effect}"
    key = f"{once}|{licence_open}"
    if package is not None:
        cap = replace(cap, subject="FIELD")
    warn_over_cap(log, cap, file, outcome, once=True, key=key, package=package)
