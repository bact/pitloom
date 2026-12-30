# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether the words of a licence text differ from the licence's, term by term.

LicenseID's :meth:`licenseid.LicenseDetector.compare` gives every difference
between a text and the List text of one licence, with no verdict
(:class:`licenseid.comparetypes.TextRun`). :func:`is_changed_run` is the
verdict on one: a word inside the terms that is added, missing or another
counts, unless it is one of a few harmless kinds or a matter of form.
:func:`word_check` asks for the differences and names the first that counts.

What it does not find: a term beside the licence's text, and one in other
words where a name may stand (``Neither the name of Acme (Germans excluded)
nor``).

See also: :mod:`pitloom.extract._license_statement` (the reading that asks) and
:mod:`pitloom.extract._license_texts_held` (the answers kept).
"""

from __future__ import annotations

import logging
import re
from typing import Final, NamedTuple

from licenseid import LicenseDetector
from licenseid.comparetypes import TextRun
from licenseid.errors import InvalidInputError

from pitloom.core.unkept_params import mask_spaced_beside
from pitloom.log_masking import masked_text

_logger = logging.getLogger(__name__)

__all__ = ["WordCheck", "is_changed_run", "word_check"]

#: Words that carry no term. Not ``or``, ``and`` nor ``to``: ``with or without
#: fee`` is another term without its first two.
_SMALL: Final = frozenset({"a", "an", "the", "this"})

#: Phrases that a licence text is often given with, added.
_HARMLESS_ADDED: Final = frozenset(
    {
        "including the next paragraph",
        "and associated documentation",
        "and documentation",
        "of the software as well as documentation",
    }
)

#: Words of negation, fee, permission or limit: one of them where a name may
#: stand is no part of a name.
_TERM_WORDS: Final = frozenset(
    "charge charges commercial commercially cost except fee fees forbidden must "
    "never no noncommercial nor only paid pay permission permit permitted price "
    "prohibit prohibited restricted sale sell shall sold unless".split()
)
#: The same, which a template's own words around a name may hold (``may not``
#: of a BSD clause), or a company's (``limited``): they count only where the
#: template does not take the words.
_TERM_WORDS_NOT_TAKEN: Final = _TERM_WORDS | {"limited", "may", "non", "not"}
#: Those of a copyright notice, where a company and a month (``May 2024``) stand.
_TERM_WORDS_OF_NOTICE: Final = _TERM_WORDS | {"non", "not"}
#: Those of them a holder may be named by (``Agent Paid Ltd``).
_NAME_WORDS: Final = frozenset(
    "charge commercial cost fee paid pay permit price sale sell".split()
)
#: How many more words than the licence's a name may have, where the template
#: does not take it.
_LONGEST_NAME: Final = 12

#: The words of the FSF's addresses, old and new, as LicenseID normalises them.
_ADDRESS_WORDS: Final = frozenset(
    "02110 02111 02139 1301 1307 1335 31 330 500 51 59 60 675 789 02196 960789 ave "
    "avenue boston cambridge fifth floor franklin ma mass massachusetts milk "
    "place st street suite temple usa".split()
)
#: Those that tell an address: the others are words of a term too.
_ADDRESS_ONLY: Final = frozenset(
    "02110 02111 02139 1301 1307 1335 02196 960789 avenue ave boston cambridge "
    "franklin st street suite temple".split()
)
#: A copyright notice, which other lines that speak of copyright are not.
_NOTICE: Final = re.compile(r"(?:copyright\s+)?(?:\(c\)|\xa9|(?:19|20)[0-9]{2})", re.I)
_ISE: Final = re.compile(r"is(e|ed|es|ing|ation)$")
_YEAR: Final = re.compile(r"(?:19|20)[0-9]{2}")
#: A link that is all there is, as written and as LicenseID normalises it.
_LINK: Final = re.compile(r"(?:https?://|www\.|[\w-]+(?:\.[\w-]+)+/)\S+", re.IGNORECASE)
_LINK_WORDS: Final = re.compile(
    r"https? (?:www )?(?:[\w-]+ ){1,2}(?:org|com|net)(?: [\w-]+)*"
)
_LINK_MARKS: Final = "<>()[].,"


_LAYOUT: Final = re.compile(r"\s{2,}")
#: What starts a line of a comment.
_COMMENT_SIGNS: Final = " \t#/*;%!>|-'\""
#: How many characters are shown on each side of a word of limit.
_SHOWN_BESIDE: Final = 20


class WordCheck(NamedTuple):
    """What comparing a text with its licence word by word gave: *licence* and
    *file*, the two sides of the first difference that counts (one of them
    ``None`` when it has no words there); or *problem*, why the two were not
    compared (LicenseID's status: ``too long``, ``not located``). None of
    the three: no difference counts. *file* is empty when the words cannot be
    shown as they are written (an HTML file has no places in its text; the text
    holds a credential). For a word of limit where a name may stand, *licence* is
    ``None``: the word is added to the name."""

    licence: str | None = None
    file: str | None = None
    problem: str | None = None

    @property
    def is_changed(self) -> bool:
        """Whether a difference counts."""
        return self.licence is not None or self.file is not None


def _words(side: str | None) -> list[str]:
    """The words of one *side* of a run, as LicenseID normalises them, without
    the ``_`` that marks a word in Markdown."""
    return [word for given in (side or "").split() if (word := given.strip("_"))]


def _spelt(word: str) -> str:
    """*word* in the American spelling, for the two kinds of ending that
    LicenseID does not fold in every word (``sublicence``, ``recognised``)."""
    return _ISE.sub(r"iz\1", word.replace("licenc", "licens"))


def _is_same_word(one: str, other: str) -> bool:
    """Whether two words are one but for its spelling (:func:`_spelt`) or a
    plural ``s``; never a number."""
    one, other = _spelt(one), _spelt(other)
    return one == other or (
        not one.isdigit() and other in (one + "s", one.removesuffix("s"))
    )


def _is_harmless(licence: list[str], file: list[str]) -> bool:
    """Whether the words *file* for *licence* change no term: the same letters
    parted otherwise, a phrase often added, an article or a plural; numbers
    alone missing, for LicenseID takes one that starts a line for the mark of a
    list (``section`` / ``2.``)."""
    if "".join(file) == "".join(licence):
        return True
    if not licence and " ".join(file) in _HARMLESS_ADDED:
        return True
    if not file and all(map(str.isdigit, licence)):
        return True
    kept = [word for word in licence if word not in _SMALL]
    given = [word for word in file if word not in _SMALL]
    return len(kept) == len(given) and all(map(_is_same_word, kept, given))


def _is_address(words: list[str]) -> bool:
    """Whether *words* are (part of) an address of the FSF, or none."""
    return _ADDRESS_WORDS.issuperset(words)


def _is_file_link(run: TextRun) -> bool:
    """Whether the file's side of *run* is one link and nothing else."""
    written = (run["file_text"] or "").strip().strip(_LINK_MARKS)
    return _LINK.fullmatch(written) is not None


def _is_form(run: TextRun, licence: list[str], file: list[str]) -> bool:
    """Whether *run* differs in form only: an address of the FSF or a link, on
    either side; one letter (the mark of a list); years added."""
    both = licence + file
    if len(both) == 1 and len(both[0]) == 1 and both[0].isalpha():
        return True
    if file and not licence and all(map(_YEAR.fullmatch, file)):
        return True
    file_link = bool(file) and _is_file_link(run)
    licence_link = _LINK_WORDS.fullmatch(run["license_text"] or "") is not None
    if not (file_link or _is_address(file)):
        return False
    if not (licence_link or _is_address(licence)):
        return False
    if not licence and not file_link:
        return any(map(str.isdigit, file)) and _tells_address(file)
    return file_link or licence_link or both == ["usa"] or _tells_address(both)


def _tells_address(words: list[str]) -> bool:
    """Whether one of *words* is found in an address only."""
    return not _ADDRESS_ONLY.isdisjoint(words)


def _is_name(run: TextRun, word: str) -> bool:
    """Whether *word*, of the copyright notice that *run* is, is part of a name
    each time it stands there: capitalised, right after a capitalised word, and
    not before ``use`` or ``licence``."""
    text = run["file_text"] or ""
    named = re.findall(
        rf"(?<![\w&'-])[A-Z](?:\.|[\w&'-]*)[ \t]+{word.capitalize()}\b"
        r"(?![ \t]+(?i:use|licen[cs]e))",
        text,
    )
    everywhere = re.findall(rf"\b{word}\b", text, re.IGNORECASE)
    return bool(named) and len(named) == len(everywhere)


def _limits(run: TextRun) -> set[str]:
    """The words of limit the file has, and the licence has not, where a name
    or a copyright notice may stand; none for one that is part of a name."""
    # LicenseID marks no notice that shares its place with the licence's title
    is_notice = run["copyright"] or {"copyright", "year"} <= set(
        _words(run["license_text"])
    )
    new = set(_words(run["file_words"])) - set(_words(run["license_text"]))
    if is_notice:
        limits = new & _TERM_WORDS_OF_NOTICE
        if run["kind"] != "filled":  # above the terms, of other files
            limits -= {"except", "unless"}
    else:
        taken = run["accepted"] is True
        limits = new & (_TERM_WORDS if taken else _TERM_WORDS_NOT_TAKEN)
    if is_notice and len(limits) == 1 and limits <= _NAME_WORDS:
        limits = {word for word in limits if not _is_name(run, word)}
    return limits


def _is_too_long(run: TextRun) -> bool:
    """Whether the file has more words than a name has, where the template does
    not take them."""
    if run["accepted"] is True or run["copyright"]:
        return False
    more = len(_words(run["file_words"])) - len(_words(run["license_text"]))
    return more > _LONGEST_NAME


def _is_of_name(run: TextRun) -> bool:
    """Whether a name may stand where *run* is: a place the template lets be
    filled in with more than its own few words (``Software`` or ``Materials``),
    or a copyright notice above the terms, which LicenseID gives apart."""
    if run["kind"] == "filled":
        return run["copyright"] or run["accepted"] is True or run["open"] is True
    is_above = run["copyright"] and run["place"] == "before"
    return is_above and _NOTICE.match(run["file_text"] or "") is not None


def is_changed_run(run: TextRun) -> bool:
    """Whether the difference *run* changes what the licence says."""
    if _is_of_name(run):
        return bool(_limits(run)) or _is_too_long(run)
    if run["kind"] != "filled" and (
        run["kind"] == "omitted" or run["place"] != "inside"
    ):
        return False
    licence, file = _words(run["license_text"]), _words(run["file_words"])
    return not _is_harmless(licence, file) and not _is_form(run, licence, file)


def _holds_secret(text: str) -> bool:
    """Whether what looks like a credential is masked anywhere in *text*, as it
    is, or on one line without the comment signs, the lines joined with a space or
    with none. Its two halves may stand in two differences, or its name outside
    them, so none of the words can be shown."""
    lines = [line.strip().lstrip(_COMMENT_SIGNS) for line in text.splitlines()]
    one_line, joined = (" ".join(by.join(lines).split()) for by in (" ", ""))
    # with a line break: a text of one line is masked as a log line, which leaves
    # a URL with a space before its password
    return any(
        mask_spaced_beside(masked_text(form)) != form
        for form in (f"{text}\n", f"{one_line}\n", f"{joined}\n")
    )


def _written(text: str, run: TextRun) -> str | None:
    """The words of *text* that *run* is, as written, on one line, the first and
    the last whole, with no mark at either end. Of words where a name may stand,
    those about the first word of limit. ``None`` with no words; empty when their
    place is not known, or *text* holds a credential."""
    start, end = run["start"], run["end"]
    if not run["file_words"]:
        return None
    if start is None or end is None or _holds_secret(text):
        return ""
    limits = "|".join(sorted(_limits(run))) if _is_of_name(run) else ""
    limit = re.compile(rf"\b(?:{limits})\b", re.IGNORECASE).search(text, start, end)
    if limits and limit is not None:
        start = max(start, limit.start() - _SHOWN_BESIDE)
        end = min(end, limit.end() + _SHOWN_BESIDE)
    while start > 0 and not text[start - 1].isspace():
        start -= 1
    while end < len(text) and not text[end].isspace():
        end += 1
    return " ".join(text[start:end].split()).strip(",;.")


def _one_space(space: re.Match[str]) -> str:
    """The *space* between two words, or lines, as short as it goes; an empty
    line stays one."""
    lines = min(space[0].count("\n"), 2)
    return "\n" * lines or " "


def _uncompared(problem: str, licence: str) -> WordCheck:
    """The check that did not take place. No line tells it: a text of more words
    than LicenseID compares matches no licence, and one of more characters, but
    for its spaces, is a rare one."""
    _logger.debug("words not compared with those of %s: %s", licence, problem)
    return WordCheck(problem=problem)


def word_check(detector: LicenseDetector, text: str, licence: str) -> WordCheck:
    """Compare *text* with the List text of *licence*, an id LicenseID matched
    it with. Raises what LicenseID raises but for an expression, which has no
    one text (``Apache-2.0 WITH LLVM-exception``)."""
    try:
        found = detector.compare(text, licence)
        if found["status"] == "too long":  # so many characters, perhaps spaces
            text = _LAYOUT.sub(_one_space, text)
            found = detector.compare(text, licence)
    except InvalidInputError:
        return _uncompared("no text", licence)
    runs = found["runs"]
    if runs is None:
        return _uncompared(str(found["status"]), licence)
    changed = next(filter(is_changed_run, runs), None)
    if changed is None:
        return WordCheck()
    is_name = _is_of_name(changed) and bool(_limits(changed))
    return WordCheck(
        None if is_name else changed["license_text"], _written(text, changed)
    )
