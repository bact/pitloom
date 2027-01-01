# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An access token with a tab or line break inside it, for the masker.

See also: :mod:`pitloom.core.url_masking._tokens` (the shapes) and
:mod:`pitloom.core.url_masking._spaces` (what a tab or line break is, raw or
as an escape). Standard library only.

A reader of a value drops these characters
(:func:`~pitloom.core.url_masking._normalise.normalised`), so a token holding
one is still the token. In a text they part words, so what is joined over
one is masked only when it has the whole shape of a token, and letters of
both cases or a digit beside letters after its prefix, as no run of words has.
"""

from __future__ import annotations

import re
from itertools import islice
from typing import Final

from pitloom.core.url_masking._boundary import word_start
from pitloom.core.url_masking._spaces import SPACE
from pitloom.core.url_masking._tokens import TOKEN_PREFIXES, TOKEN_RE, token_prefix

__all__ = ["mask_split_tokens"]

#: The most places in one token a tab or line break is read at.
_MOST_SPLITS: Final = 3
#: The most characters read after a prefix, and after each of those places.
_MOST_PART: Final = 400
#: The fewest characters of a token: a legacy Slack one (``xoxo-``,
#: ``xoxs-``) of three one-digit groups and one more character.
_LEAST_TOKEN: Final = 12
#: The lookahead passes over the other characters faster.
_SPACES_RE: Final = re.compile(rf"(?=[\t\r\n\\]){SPACE}+")
_PART: Final = f"[A-Za-z0-9_.-]{{0,{_MOST_PART}}}"
#: A prefix, maybe split, and what may be the rest of the token, up to the last
#: place it is read at: no more of a text of many such places is looked at.
_SPLIT_RE: Final = re.compile(
    f"(?=[{''.join(sorted({prefix[0] for prefix in TOKEN_PREFIXES}))}])"
    + word_start("A-Za-z0-9_-")
    + "(?:"
    + "|".join(
        f"{SPACE}{{0,2}}".join(re.escape(char) for char in prefix)
        for prefix in TOKEN_PREFIXES
    )
    + f"){_PART}(?:{SPACE}{{1,{_MOST_PART}}}{_PART}){{0,{_MOST_SPLITS}}}"
)
#: The kinds of character of which a token's body holds two.
_KINDS: Final = (re.compile("[0-9]"), re.compile("[A-Z]"), re.compile("[a-z]"))


def _split_token(text: str) -> tuple[str, int] | None:
    """The prefix of the token *text* starts with, read over at most
    :data:`_MOST_SPLITS` tabs or line breaks and at least one, and where in
    *text* it ends; ``None`` for none."""
    plain = ""
    done = 0
    splits = list(islice(_SPACES_RE.finditer(text), _MOST_SPLITS + 1))
    for number, split in enumerate(splits):
        plain += text[done : split.start()]
        done = split.end()
        end = splits[number + 1].start() if number + 1 < len(splits) else len(text)
        if number == _MOST_SPLITS:
            break
        if len(plain) + end - done < _LEAST_TOKEN:
            continue
        found = TOKEN_RE.match(plain + text[done:end])
        if found is None or found.end() <= len(plain):
            continue
        prefix = token_prefix(found)
        body = found[0][len(prefix) :]
        if sum(kind.search(body) is not None for kind in _KINDS) > 1:
            return prefix, done + found.end() - len(plain)
    return None


def mask_split_tokens(text: str) -> str:
    """*text* with each token that a tab or line break splits written as its
    prefix and ``***``. The time is linear in *text*."""
    if _SPACES_RE.search(text) is None:
        return text
    parts: list[str] = []
    done = start = 0
    while (found := _SPLIT_RE.search(text, start)) is not None:
        token = _split_token(found[0])
        start = found.start() + 1
        if token is not None:
            parts += (text[done : found.start()], f"{token[0]}***")
            done = start = found.start() + token[1]
    return "".join((*parts, text[done:]))
