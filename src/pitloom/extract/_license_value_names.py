# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a licence value, of a project or an AI model, that is no SPDX id (``llama3``,
``Apache License Version 2.0, January 2004``) names the licence found in its
licence files, or another.

The names and the pages of the licences are those of the SPDX licence list that
LicenseID holds; Pitloom adds only the few that it does not (:data:`_OTHER_NAMES`,
:data:`_OTHER_PAGES`). A word in any script that no name has is more than the name.

See also: :mod:`pitloom.extract._model_licence_conflict` (two sources of one
model's licence).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Final, cast

from licenseid.urlkey import url_key

from pitloom.core.license_text_ref import empty_blank_lines, same_words
from pitloom.extract._license_changed_words import TERM_WORDS
from pitloom.extract._license_classify import (
    classify_license,
    is_vague_license_value,
    is_weak_licence,
)
from pitloom.extract._license_creative_commons import with_creative_commons_ids
from pitloom.extract._license_declared import is_name_of
from pitloom.extract._license_gnu_names import (
    is_variant_unread,
    names_gnu_licence,
    respelled,
    says_later,
)
from pitloom.extract._license_limits import is_unread_script
from pitloom.extract._license_notice import holds_condition, is_plain_notice
from pitloom.extract._license_own_name import with_own_names
from pitloom.extract._license_relation import relate
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_words import listed_name, naming_words

if TYPE_CHECKING:
    from licenseid import LicenseDetector

__all__ = [
    "is_whole_name",
    "licence_key",
    "licences_agree",
    "names_no_licence_value",
    "names_one_of",
    "without_version",
]
__all__ += ["read_name", "read_value", "spelling", "starts_by_page"]
__all__ += ["states_another_licence"]

#: Words that name no licence: they point to one, or say that there is one.
_NAMING_NONE: Final = frozenset(
    "a agreement also an and any approved are as at available below by card check "
    "code copying custom description details directory dual example file files folder "
    "follows for found free full given here in info information is it later licence "
    "licences license licensed licenses licensing link many model more multiple n/a "
    "never newer no none not null of on one open or osi other our page please provided "
    "read readme refer released repo repository root see several site software source "
    "specified stated tba tbd terms text the this to todo undefined under unknown "
    "unspecified unstated use various version website with".split()
)
_WORD: Final = re.compile(r"[^\s()\[\]{}<>\"',;:\uff08\uff09\u3001\uff0c\uff1b\uff0f]+")
#: Two Latin letters, or one of a script whose words may be one character.
_LETTERS: Final = re.compile(r"[^\W\d_]{2}|[^\W\d_a-zA-Z]")
_FILE_NAME: Final = re.compile(r"(licen[cs]e|copying|readme)\.\w+", re.IGNORECASE)
#: The version that a name ends with, and that or a count of clauses.
_LAST_VERSION: Final = re.compile(
    r"(?<=[a-z])[ -]?(?:v\.? ?)?([1-9]\d?(?:\.\d{1,2}){0,2})$", re.IGNORECASE
)
_COUNT_OR_VERSION: Final = re.compile(
    r"(?<=[a-z])[ -]?(?:[2-4][ -]clause|(?:v\.? ?)?\d{1,2}(?:\.\d{1,2}){0,2})$",
    re.IGNORECASE,
)
_VERSION_WORD: Final = re.compile(r",?\s+version\s+(?=\d)", re.IGNORECASE)
_MONTHS: Final = (
    "january|february|march|april|may|june|july|august|september|october|november"
    "|december"
)
#: Short or long forms of a version and of a count of clauses.
_SPELLINGS: Final = (
    (re.compile(r"\bver\b\.?\s*(?=\d)", re.IGNORECASE), "version "),
    (re.compile(r"\b(?:two|2)[ -]clause\b", re.IGNORECASE), "2-clause"),
    (re.compile(r"\b(?:three|3)[ -]clause\b", re.IGNORECASE), "3-clause"),
    (re.compile(r"\bnew or modified (?=bsd\b)", re.IGNORECASE), "new "),
    # what ends the heading of a licence, or its notice
    (re.compile(rf",?\s+(?:{_MONTHS})\s+\d{{4}}\s*$", re.IGNORECASE), ""),
    (re.compile(r"[,.;]?\s+all rights reserved\.?\s*$", re.IGNORECASE), ""),
)
#: ``Charm is released under the terms of``, ``This project is licensed
#: under``, before the name of a licence.
_UNDER: Final = re.compile(
    r"^\s*(?:(?:(?:the|this) )?([^\s,;:]+) is )?"
    r"(?:distributed|licen[cs]ed|released) under (?:the terms of )?",
    re.IGNORECASE,
)
#: Words before it that name a part of a work.
_PARTS: Final = frozenset(
    "assets backend client code core data docs documentation examples fonts frontend "
    "icons images it model most nothing part plugin plugins server some tests "
    "that".split()
)
#: Words of a comment that may say a term, those of a condition aside.
_COMMENT_TERMS: Final = TERM_WORDS | frozenset(
    "addendum clause clauses commons days eula exception exceptions limited "
    "modification modifications modified plus students trial".split()
)
#: A name with another in brackets: ``Expat (MIT)``.
_IN_BRACKETS: Final = re.compile(r"([^()]+?)\s*\(([^()]+)\)\W*")
_ONWARDS: Final = re.compile(r"(?<=\d{4}) onwards?\b", re.IGNORECASE)
_COPYRIGHT: Final = re.compile(
    r"[\s,;.]*(?:\bcopyright\b|\(c\)(?= ?\d)|\xa9)", re.IGNORECASE
)
#: What joins two licences (``LGPL+BSD``); the full-width signs are those of Chinese,
#: Japanese.
_CHOICE: Final = re.compile(
    r"\s+-?(?:and|or)-?\s+|(?<=[a-z])\s?\+\s?(?=[a-z])|[/,;&\u3001\uff0c\uff1b\uff0f]",
    re.IGNORECASE,
)
#: The end of an id that its bare name (``CC-BY-NC``, ``GPL``) does not have.
_VERSION: Final = re.compile(r"-v?\d[\d.]*(-only|-or-later)?$")
#: Terms beside the licence that a value names: more than that licence.
_MORE_TERMS: Final = re.compile(
    r"(?<!for )(?<!for the )\b(?:additional|custom|extra|further|more|other|special)\s+"
    r"(?:conditions|restrictions|terms)\b",
    re.IGNORECASE,
)
#: The date that the Apache licence's own heading ends with.
_DATE: Final = re.compile(r",?\s*\bjanuary\s+2004\b", re.IGNORECASE)
#: Names in use that the SPDX licence list does not give; ``library`` was the word of
#: the LGPL to version 2.0.
_OTHER_NAMES: Final = {"asl": "apache", "expat": "mit", "library": "lesser"}
#: The same, whole names only, each with the ids that it is of.
_WHOLE_NAMES: Final = {
    "freebsd": ("BSD-2-Clause", "BSD-2-Clause-Views", "BSD-2-Clause-FreeBSD"),
    "iscl": ("ISC",),
    "psfl": ("PSF-2.0",),
    "zlib/libpng": ("Zlib",),
}
#: Pages of a licence that the list does not give, by the start of its id.
_OTHER_PAGES: Final = {
    "https://www.apache.org/licenses/": "Apache-",
    "https://docs.python.org/3/license.html": "PSF-2.0",
    "https://eupl.eu/1.2/en/": "EUPL-1.2",
    "https://mit-license.org": "MIT",
    "https://opensource.org/licenses/apache2.0.php": "Apache-2.0",
    "https://opensource.org/licenses/bsd-license.php": "BSD-",
    "https://opensource.org/licenses/mit-license.php": "MIT",
    "https://www.gnu.org/licenses/agpl-3.0.html": "AGPL-3.0",
    "https://www.gnu.org/licenses/gpl-2.0.html": "GPL-2.0",
    "https://www.gnu.org/licenses/gpl-3.0.html": "GPL-3.0",
    "https://www.gnu.org/licenses/gpl.html": "GPL-3.0",
    "https://www.gnu.org/licenses/lgpl-2.1.html": "LGPL-2.1",
    "https://www.gnu.org/licenses/lgpl-3.0.html": "LGPL-3.0",
    "https://www.gnu.org/licenses/lgpl.html": "LGPL-3.0",
    "https://www.mozilla.org/en-US/MPL/2.0/": "MPL-2.0",
    "http://www.wtfpl.net/": "WTFPL",
}
_CREATIVE_COMMONS: Final = "creative commons "
#: Words of a listed name that a value leaves out, those of the version aside.
_LEFT_OUT: Final = _NAMING_NONE | {"gnu", "international", "only"}
_NAME_PART: Final = re.compile(r"\d+(?:\.\d+)*|[^\W\d_]+|\+")
#: More characters than a licence's name, on a line of its own, has. A longer text
#: is not compared as a name, which the patterns here rely on for their time.
_NAME_CHARACTERS: Final = 200
#: ``or any later version`` of any licence, or the ``+`` of ``v3+``.
_LATER: Final = re.compile(
    r"\b(?:and|or)\W+(?:at\s+your\s+option\W+)?(?:any\s+)?(?:higher|later|newer)\b"
    r"|\d\+",
    re.IGNORECASE,
)
_ONLY: Final = re.compile(r"\bonly\b", re.IGNORECASE)
#: Whom or what a licence is for, alone: ``for one site only``, ``only if asked``.
_LIMITED: Final = re.compile(
    r"\bfor\b.*\bonly\b|\bonly\s+(?:as|by|for|if|in|on|to|when|with)\b", re.IGNORECASE
)
#: What denies a licence (``not MIT``), not its later versions (``v3, never later``).
_DENIES: Final = re.compile(
    r"\b(?:except|unlike)\b"
    r"|(?<![^\W_]-)\b(?:never|no|not)\b(?!.*\b(?:higher|later|newer)\b)",
    re.IGNORECASE,
)
_URL: Final = re.compile(r"\w+://[^\s()<>\[\]\"']+")
_LANGUAGE: Final = re.compile(r"\.[a-z]{2}(?=\.html$)")


#: More characters than a value that says nothing of a licence has.
_NOTHING_CHARACTERS: Final = 80
#: Words of a value that says nothing of a licence: where one may be, or that none is
#: told. None that tells something of it: ``free``, ``dual``, ``none``.
_SAYS_NOTHING: Final = frozenset(
    "a an as at available below card check custom description details directory "
    "file files folder for found given here in info information is it licence "
    "licences license licenses link model n/a null of on page please provided "
    "readme refer repo repository root see specified stated tba tbd terms text the "
    "this to todo undefined unknown unspecified unstated website".split()
)
_NOT_TOLD: Final = re.compile(
    r"(?i)\bnot (?:available|found|given|known|provided|specified|stated|yet)\b"
)


def _says_nothing(text: str) -> bool:
    """Whether *text* says nothing of a licence: ``TBD``, ``-``, ``see LICENSE``."""
    if not text.strip() or len(text) > _NOTHING_CHARACTERS:
        return False
    text = _NOT_TOLD.sub("unknown", text)
    words = (word.strip(".!?*-_#") for word in _WORD.findall(text))
    return all(
        not word or word.casefold() in _SAYS_NOTHING or _FILE_NAME.fullmatch(word)
        for word in words
    )


def names_no_licence_value(text: str) -> bool:
    """Whether *text*, a value, is a placeholder (``unknown``, ``other``, ``TBD``,
    ``see LICENSE``): no claim."""
    is_word = is_vague_license_value(text) or is_weak_licence(text)
    return is_word or _says_nothing(text)


def read_value(text: str) -> LicenseStatement:
    """*text*, a licence value, as it is read beside another."""
    # a text, as opposed to no text, always has a statement
    source = StatementSource("license")
    return cast(LicenseStatement, read_statement(text, source, beside_stated=True))


_LAST_WORD = re.compile(r"(?<=[^\w+])licen[cs]e$")
#: What two spellings of one name may differ in: all but a letter, a digit,
#: a ``+`` and the point inside a version.
_FILLER = re.compile(r"[^\w+.]|_|(?<!\d)\.|\.(?!\d)")


def spelling(text: str) -> str:
    """The name *text* with no spaces, signs, case and last word *License*:
    ``CreativeML Open RAIL-M`` is the card's ``creativeml-openrail-m``."""
    words = same_words(text).casefold()
    end = len(words)
    while end and not (words[end - 1].isalnum() or words[end - 1] == "_"):
        end -= 1
    last = _LAST_WORD.search(words[:end])
    return _FILLER.sub("", words[: last.start()] if last else words) or words


def licence_key(value: str) -> tuple[str, str] | None:
    """The ``(kind, value)`` the licence *value* is one element by; ``None``
    when it states no licence."""
    found = classify_license(empty_blank_lines(value).strip(), warn=False)
    return None if found is None else (found.kind, found.value)


def read_name(text: str) -> LicenseStatement:
    """*text* as :func:`read_value` reads it, a GNU name in full by its words too
    (:func:`~pitloom.extract._license_gnu_names.respelled`)."""
    read = read_value(text)
    return read if read.expression else respelled(read) or read


def licences_agree(left: str, right: str) -> bool:
    """Whether the licence texts *left* and *right* state one licence, in any
    spelling, or one a more exact form, or a term, of the other."""
    if licence_key(left) == licence_key(right):
        return True
    if spelling(left) == spelling(right):
        return True
    first, second = read_name(left), read_name(right)
    if not relate(first, second).conflict:
        return True
    return any(
        one.expression is None
        and is_name_of(one.written or "", other)
        and not is_variant_unread([one], other.expression or "")
        for one, other in ((first, second), (second, first))
    )


def _says_terms(comment: str) -> bool:
    """Whether *comment*, after a value, may hold a term or name a licence."""
    return (
        holds_condition(comment)
        or not _COMMENT_TERMS.isdisjoint(re.findall(r"[a-z]+", comment.casefold()))
        or is_unread_script(comment)
        or bool(naming_words(comment))
    )


def is_whole_name(text: str) -> bool:
    """Whether *text*, a value, is one of the names :data:`_WHOLE_NAMES`."""
    return _name_in(_plain(text)).casefold() in _WHOLE_NAMES


def _plain(text: str) -> str:
    """*text*, a value, without what adds nothing to the licence that it names: a
    comment after ``#``, what
    is released under it (``Charm is released under``), when that is no part of a
    work, and a copyright notice after it, when that holds no condition and no
    licence (:func:`~pitloom.extract._license_notice.is_plain_notice`)."""
    if len(text) >= _NAME_CHARACTERS:
        return text
    text = with_creative_commons_ids(text)
    for pattern, spelled in _SPELLINGS:
        text = pattern.sub(spelled, text)
    value, mark, comment = text.partition("#")
    if mark and value[-1:].isspace() and not _says_terms(comment):
        text = value
    under = _UNDER.match(text)
    if under is not None:
        name = under[1] or ""
        is_whole = not name or is_plain_notice(f"Copyright 2020 {name.upper()}")
        if is_whole and name.casefold() not in _PARTS:
            text = text[under.end() :]
    notice = _COPYRIGHT.search(text)
    after = "" if notice is None else text[notice.start() :].lstrip(" ,;.")
    if notice is not None and is_plain_notice(_ONWARDS.sub("", after)):
        text = text[: notice.start()] or text
    return text


def _name_in(text: str) -> str:
    """The words of *text* that may name a licence; none in ``see LICENSE``, nor
    in a version alone (``v3``)."""
    words = [word.strip(".!?*-_#") for word in _WORD.findall(text)]
    name = " ".join(
        word
        for word in words
        if word.strip("+")
        and word.casefold() not in _NAMING_NONE
        and _FILE_NAME.fullmatch(word) is None
    )
    return name if _LETTERS.search(name) else ""


def _parts_of_name(name: str) -> tuple[str, str]:
    """The words of *name*, a licence's in words, as one string with none that
    all may leave out, and its version (``3`` for ``v3.0``), empty where it has
    none. The words after the version are kept."""
    text = _DATE.sub("", name).casefold().removeprefix(_CREATIVE_COMMONS)
    words, version = [], ""
    for part in _NAME_PART.findall(text):
        if part[0].isdigit() and not version:
            version = part.removesuffix(".0")
        elif part != "v" and part not in _LEFT_OUT:
            words.append(_OTHER_NAMES.get(part, part))
    return "".join("".join(words).split()), version


def _has_listed_name(text: str, licence: str) -> bool:
    """Whether *text* is the name that the SPDX licence list gives *licence*, an
    id, with its version, that of another spelling, or none."""
    listed = listed_name(licence)
    if listed is None:
        return False
    (name, version), (words, stated) = _parts_of_name(listed), _parts_of_name(text)
    return bool(words) and words == name and stated in ("", version)


def starts_by_page(text: str) -> set[str]:
    """The ids, or their starts (``BSD-``), of the licences that *text*, a URL, is a
    page of, by the SPDX licence list, which may give one page to several, or by
    :data:`_OTHER_PAGES`; a page in one language is the page."""

    def listed(detector: LicenseDetector) -> set[str]:
        key = url_key(_LANGUAGE.sub("", text.strip()))
        pages = detector.db.get_ids_by_url(url_key) if key else {}
        return {str(one["id"]) for one in pages.get(key or "", ())}

    found = {s for page, s in _OTHER_PAGES.items() if url_key(page) == url_key(text)}
    return found | (ask_detector(listed, declared=True) or set())


def _is_page_of(text: str, licence: str) -> bool:
    return any(
        licence == one or (one in _OTHER_PAGES.values() and licence.startswith(one))
        for one in starts_by_page(text)
    )


def without_version(name: str) -> str:
    """*name* less its version or count of clauses (``BSD 3-Clause``)."""
    return _COUNT_OR_VERSION.sub("", name)


def _is_named_by(name: str, found: str) -> bool:
    """Whether *name*, words of a value, is a name of the licence *found*, its
    version stated or not, with a ``v`` or none, apart or not (``LGPLv2``)."""
    forms = {_LAST_VERSION.sub(rf"{mark}\1", name) for mark in (" v", " ")}
    return any(_is_name_of_one(form, found) for form in (name, *sorted(forms)))


def _is_name_of_one(name: str, found: str) -> bool:
    if "://" in name:
        return licences_agree(name, found) or _is_page_of(name, found)
    name = _VERSION_WORD.sub(" v", name)
    if found in _WHOLE_NAMES.get(name.casefold(), ()):
        return True
    plain = re.sub(r"^gnu\s+", "", name, flags=re.IGNORECASE)
    return (
        licences_agree(name, found)
        or licences_agree(plain, found)
        # the 0 of MIT-0 is no version: MIT is another licence
        or (found != "MIT-0" and spelling(name) == spelling(_VERSION.sub("", found)))
        or _has_listed_name(name, found)
    )


def _is_beyond(text: str, found: Sequence[str]) -> bool:
    """Whether *text* names none of the licences *found*, ids, whatever its words
    are: it is longer than a name, or for some only, or denies one (``not MIT``), or
    it states the later versions too, or one version *only*, which *found* does not."""
    if len(text) >= _NAME_CHARACTERS or _LIMITED.search(text):
        return True
    if _DENIES.search(text) and _name_in(text):
        return True
    is_later = any(one.endswith(("-or-later", "+")) for one in found)
    if is_later:
        return _ONLY.search(text) is not None
    if names_gnu_licence(text):
        return says_later(text)
    return _LATER.search(text) is not None


def _gnu_licence(text: str) -> str | None:
    """The GNU licence that *text*, a value, names, with its variant, by the rules
    of a project (:func:`~pitloom.extract._license_gnu_names.respelled`)."""
    read = respelled(read_value(text)) if len(text) < _NAME_CHARACTERS else None
    return None if read is None else read.expression


def names_one_of(text: str, found: Sequence[str]) -> bool:
    """Whether *text*, a value or a line, is a name of one of the licences
    *found*, or the URL of its page, with words that name none beside it or not
    (``MIT License (see LICENSE)``)."""
    text = _plain(with_own_names(text, found))
    gnu = _gnu_licence(text)
    if gnu is not None:
        return any(licences_agree(gnu, one) for one in found)
    if _is_beyond(text, found):
        return False
    both = _IN_BRACKETS.fullmatch(text)
    if both is not None and all(map(_name_in, both.groups())):
        if all(names_one_of(name, found) for name in both.groups()):
            return True
    names = {text} if "://" in text else {text, _name_in(text)} - {""}
    return any(_is_named_by(name, one) for name in names for one in found)


def states_another_licence(
    text: str,
    found: Sequence[str],
    file_names: Sequence[str],
    is_known: Callable[[str], bool] = lambda _: False,
) -> bool:
    """Whether *text*, the licence a model states, is no SPDX id and names a
    licence (``llama3``) that is none of those *found* in its licence files, whose
    names are *file_names*. One of several that it joins (``MIT and Acme``, ``MIT
    or Acme``) is enough: the one found is not what the model states; so are more
    terms (``MIT, other terms``). Not a value that names none (``other``, ``Dual``,
    ``Custom Terms``, ``see LICENSE``, a link to one of the files), nor one that
    names one found (``Apache``, ``MIT/X11``). A URL in *text* is a link to one of
    the files, or a page of a licence found, else it is of another. Of several names,
    one that *is_known*, a family declared with no id, is no other either."""
    if not found or names_no_licence_value(text) or read_value(text).expression:
        return False
    text = _plain(with_own_names(text, found))
    if _gnu_licence(text) is not None:
        return not names_one_of(text, found)
    if _is_beyond(text, found):
        return True
    for link in _URL.findall(text):
        last = link.rstrip("/.,;").rpartition("/")[2]
        if last not in file_names and not names_one_of(link.rstrip(".,;"), found):
            return True
    text = _URL.sub(" ", text)
    if _MORE_TERMS.search(text) and _name_in(_MORE_TERMS.sub(" ", text)):
        return True
    # the version after a comma is that of the name before it
    parts = _CHOICE.split(_VERSION_WORD.sub(" v", text))
    names = [name for part in parts if (name := _name_in(part))]
    return not (
        names_one_of(text, found)
        or all(names_one_of(name, found) or is_known(name) for name in names)
    )
