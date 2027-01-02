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
from typing import Final

from pitloom.core.url_masking._boundary import word_start
from pitloom.core.url_masking._spaces import SPACE
from pitloom.core.url_masking._tokens import TOKEN_PREFIXES, TOKEN_RE, token_prefix

__all__ = ["mask_split_tokens"]

#: The most places in one token a tab or line break is read at.
_MOST_SPLITS: Final = 3
#: The most characters read after a prefix, a tab or line break, raw or as an
#: escape, being one.
_MOST_BODY: Final = 400
#: The fewest characters of a token: a legacy Slack one (``xoxo-``,
#: ``xoxs-``) of three one-digit groups and one more character.
_LEAST_TOKEN: Final = 12
#: The lookahead passes over the other characters faster.
_SPACES_RE: Final = re.compile(rf"(?=[\t\r\n\\]){SPACE}+")
_SPACE_RE: Final = re.compile(SPACE)
_PART_RE: Final = re.compile("[A-Za-z0-9_.-]+")
#: How many tabs or line breaks are read at once.
_BREAKS: Final = 32
_BREAKS_RE: Final = re.compile(f"{SPACE}{{1,{_BREAKS}}}")
#: A prefix, maybe split.
_PREFIX_RE: Final = re.compile(
    f"(?=[{''.join(sorted({prefix[0] for prefix in TOKEN_PREFIXES}))}])"
    + word_start("A-Za-z0-9_-")
    + "(?:"
    + "|".join(
        f"{SPACE}{{0,2}}".join(re.escape(char) for char in prefix)
        for prefix in TOKEN_PREFIXES
    )
    + ")"
)
#: The kinds of character of which a token's body holds two.
_KINDS: Final = (re.compile("[0-9]"), re.compile("[A-Z]"), re.compile("[a-z]"))


def _breaks(text: str, start: int, most: int) -> tuple[int, int]:
    """Where the tabs and line breaks from *start* in *text* end, and how many
    they are: no more than *most* of them, or a few more, are read."""
    number = 0
    last = ""
    end = start
    while number < most:
        found = _BREAKS_RE.match(text, end)
        if found is None:
            break
        number += _BREAKS  # as many, unless they are the last ones
        last = found[0]
        end = found.end()
    return end, number - _BREAKS + len(_SPACE_RE.findall(last)) if last else 0


def _body(text: str, start: int) -> tuple[list[tuple[int, int]], int]:
    """What may be the rest of a token whose prefix ends at *start* in *text*:
    the places it is split at, where each starts and ends, and where the whole
    ends, :data:`_MOST_BODY` characters or the last place it is read at on."""
    splits: list[tuple[int, int]] = []
    left = _MOST_BODY
    end = start
    while True:
        part = _PART_RE.match(text, end, end + left)
        if part is not None:
            left -= part.end() - end
            end = part.end()
        after, number = _breaks(text, end, left)
        if not number or len(splits) == _MOST_SPLITS:
            return splits, end
        splits.append((end, after))
        left -= number
        end = after


def _split_token(text: str, start: int, body: int) -> tuple[str, int] | None:
    """The prefix of the token at *start* in *text*, whose prefix ends at *body*,
    read over at most :data:`_MOST_SPLITS` tabs or line breaks and at least one,
    and where it ends; ``None`` for none."""
    splits, last = _body(text, body)
    splits = [found.span() for found in _SPACES_RE.finditer(text, start, body)] + splits
    plain = ""
    done = start
    for number, (split, after) in enumerate(splits[:_MOST_SPLITS], 1):
        plain += text[done:split]
        done = after
        end = splits[number][0] if number < len(splits) else last
        if len(plain) + end - done < _LEAST_TOKEN:
            continue
        found = TOKEN_RE.match(plain + text[done:end])
        if found is None or found.end() <= len(plain):
            continue
        prefix = token_prefix(found)
        rest = found[0][len(prefix) :]
        if sum(kind.search(rest) is not None for kind in _KINDS) > 1:
            return prefix, done + found.end() - len(plain)
    return None


def _next_token(
    text: str, start: int, end: int, past: int = 0
) -> tuple[int, str, int] | None:
    """The first token of *text* that starts from *start*, before *end*, is
    split and ends after *past*: where it starts, its prefix and where it ends;
    ``None`` for none."""
    while (found := _PREFIX_RE.search(text, start)) is not None:
        start = found.start()
        if start >= end:
            return None
        token = _split_token(text, start, found.end())
        if token is not None and token[1] > past:
            return start, *token
        start += 1
    return None


def mask_split_tokens(text: str) -> str:
    """*text* with each token that a tab or line break splits written as its
    prefix and ``***``. Of two that overlap, as the first characters of one may
    complete what stands before it, each is written so. The time is linear in
    *text*."""
    if _SPACES_RE.search(text) is None:
        return text
    parts: list[str] = []
    done = 0
    token = _next_token(text, 0, len(text))
    while token is not None:
        start, prefix, end = token
        parts += (text[done:start], f"{prefix}***")
        token = _next_token(text, start + 1, end, past=end)
        if token is not None:
            done = token[0]
            continue
        done = end
        token = _next_token(text, end, len(text))
    return "".join((*parts, text[done:]))
