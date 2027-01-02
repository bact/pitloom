# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether the words of a licence text differ from the licence's, term by term.

LicenseID's :meth:`licenseid.LicenseDetector.compare` gives every difference
between a text and the List text of one licence, with no verdict
(:class:`licenseid.comparetypes.TextRun`). :func:`is_changed_run` is the
verdict on one: a word inside the terms that is added, missing or another
counts, unless it is one of a few harmless kinds or a matter of form. Where a name
may stand, and in a part the template marks optional, a word of limit counts.
:func:`word_check` asks for the differences and names the first that counts.

What it does not find: a term beside the licence's text; in an optional part, one
taken away or in other words (``makes representations``); and one in other words
where a name may stand (``Neither the name of Acme (Germans excluded) nor``,
``Academic Use``).

See also: :mod:`pitloom.extract._license_statement` (the reading that asks) and
:mod:`pitloom.extract._license_texts_held` (the answers kept)
and :mod:`pitloom.extract._license_shown_words` (whether its words may be shown).
"""

from __future__ import annotations

import logging
import re
from typing import Final, NamedTuple

from licenseid import LicenseDetector
from licenseid.comparetypes import TextRun
from licenseid.errors import InvalidInputError

from pitloom.extract._license_holder_name import without_holder_name
from pitloom.extract._license_html_text import parseable, plain_text
from pitloom.extract._license_optional_words import (
    with_appendix,
    without_harmless,
    without_links,
)
from pitloom.extract._license_shown_words import holds_secret
from pitloom.extract._license_version_words import without_versions

_logger = logging.getLogger(__name__)

__all__ = ["TERM_WORDS", "WordCheck", "is_changed_run", "word_check"]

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

#: Words of negation, fee, permission or limit: one of them where a name or a
#: copyright notice may stand is no part of a name.
TERM_WORDS: Final = frozenset(
    "charge charges commercial commercially cost except fee fees forbidden must "
    "never no noncommercial noncommercially nor only paid pay permission permit "
    "permitted price prohibit prohibited rental resale resell restricted sale sell "
    "shall sold unless".split()
)
#: Words of use, purpose and time: where a name may stand, one of them in small
#: letters, or in capitals, is no part of it (``academic use``, ``ACADEMIC USE``;
#: not ``Browser Use``, but in an HTML file, whose letters' case is not told).
_USE_WORDS: Final = frozenset("days purpose purposes use uses within".split())
#: The ``for use in`` of an acknowledgement that then names the product (mod_ssl's
#: ``for use in the mod_ssl project``), of up to six words before its kind: it limits
#: nothing. The words of the name are judged as the others are.
_FOR_A_PRODUCT: Final = re.compile(
    r"\bfor{gap}use{gap}(?:in|with)(?={gap}the(?:{gap}[^\W_]+){{1,6}}?{gap}"
    r"(?:framework|kernel|kit|library|module|package|project|server|software|system"
    r"|toolkit)(?![^\W_]))".format(
        # no end of a sentence: the full stop of ``X.org`` has a letter after it
        gap=r"(?:[^\w.;]|_|\.(?=\w))+"
    ),
    re.IGNORECASE,
)
#: :data:`TERM_WORDS`, and those that a template's own words around a name may
#: hold (``may not`` of a BSD clause), or a company's (``limited``): they count
#: only where the template does not take the words.
_TERM_WORDS_NOT_TAKEN: Final = TERM_WORDS | {"limited", "may", "non", "not"}
#: Those of a copyright notice, where a company and a month (``May 2024``) stand.
_TERM_WORDS_OF_NOTICE: Final = TERM_WORDS | {"non", "not"}
#: Those that a text may add where the template marks a part optional (the ``how to
#: apply`` of a GNU licence): not those that a company, a notice or the statement of
#: a holder has there (``Acme Limited``, ``does not waive``, ``unless required by``,
#: ``in no event shall``).
_TERM_WORDS_OPTIONAL: Final = (TERM_WORDS | {"purpose", "purposes", "use"}) - set(
    "except must no price shall unless".split()
)
#: A term of limit in two words, each of which says nothing alone.
_NOT_ALLOWED: Final = re.compile(r"\b(?:(?:may|must|shall) not|not for)\b")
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
#: The rest of a range of numbers after its first (``3.1`` in ``3.1-3.5``).
_RANGE: Final = re.compile(r"(?<=[0-9])[ \t]?[-\u2013][ \t]?[0-9]")
_LINK_MARKS: Final = "<>()[].,"
_LAYOUT: Final = re.compile(r"\s{2,}")
#: How many characters are shown on each side of a word of limit.
_SHOWN_BESIDE: Final = 20


class WordCheck(NamedTuple):
    """What comparing a text with its licence word by word gave: *licence* and
    *file*, the two sides of the first difference that counts (one of them
    ``None`` when it has no words there); or *problem*, why the two were not
    compared (LicenseID's status: ``too long``, ``not located``). None of
    the three: no difference counts. *file* is empty when the words cannot be
    shown as they are written (an HTML file has no places in its text; the text
    holds a credential, or is too long to look for one). For a word of limit
    where a name may stand, or in an optional part, *licence* is ``None``: the
    word is added. *place*: where in the text the licence was found, its start and
    end, if LicenseID tells it. *size*: how many words the differences that count
    have, on the longer side of each, which tells the closer of two licences."""

    licence: str | None = None
    file: str | None = None
    problem: str | None = None
    place: tuple[int, int] | None = None
    size: int = 0

    @property
    def is_changed(self) -> bool:
        """Whether a difference counts."""
        return self.licence is not None or self.file is not None

    @property
    def adds_none(self) -> bool:
        """Whether the text has no word that the licence has not: it is the licence's,
        or the first difference, all there is of them, is of words left out."""
        return self.file is None and self.size == len(_words(self.licence))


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
    parted otherwise, a phrase often added, an article or a plural; ``NPL`` for
    ``MPL``, which Mozilla's own MPL 1.1 has in one place; numbers alone missing, for
    LicenseID takes one that starts a line for the mark of a list (``section`` /
    ``2.``)."""
    if "".join(file) == "".join(licence):
        return True
    if not licence and " ".join(file) in _HARMLESS_ADDED:
        return True
    if (licence, file) == (["mpl"], ["npl"]):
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
        limits = new & (TERM_WORDS if taken else _TERM_WORDS_NOT_TAKEN)
        text = run["file_text"] or run["file_words"] or ""
        words = re.findall(r"[^\W_]+", _FOR_A_PRODUCT.sub(" ", text))
        limits |= new & _USE_WORDS & {w.lower() for w in words if not w.istitle()}
    return without_holder_name(limits, run) if is_notice else limits


def _limits_added(run: TextRun) -> set[str]:
    """The words of limit that the file adds in a part that the template marks
    optional; none for a copyright notice, nor for which versions may be used."""
    if run["place"] != "optional" or run["copyright"]:
        return set()
    given = without_versions(_words(run["file_words"]))
    licence = set(_words(run["license_text"]))
    denied = {"not"} if _NOT_ALLOWED.search(" ".join(given)) else set()
    limits = (set(given) - licence) & (_TERM_WORDS_OPTIONAL | denied)
    # ``<name of author>`` of a copyright line that is marked as no notice
    return without_holder_name(limits, run) if {"name", "author"} <= licence else limits


def _limits_of(run: TextRun) -> set[str]:
    """The words of limit for which alone *run* counts: where a name may stand
    (:func:`_limits`), or in an optional part (:func:`_limits_added`)."""
    return _limits(run) if _is_of_name(run) else _limits_added(run)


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
        return bool(_limits_added(run))
    licence, file = _words(run["license_text"]), _words(run["file_words"])
    return not _is_harmless(licence, file) and not _is_form(run, licence, file)


def _size(run: TextRun) -> int:
    """How many words the longer side of *run* has."""
    return max(len(_words(run["license_text"])), len(_words(run["file_words"])))


def _written(text: str, run: TextRun) -> str | None:
    """The words of *text* that *run* is, as written, on one line, the first and
    the last whole, with no mark at either end. Of words where a name may stand, or
    in an optional part, those about the first word of limit. ``None`` with no
    words; empty when their place is not known, or *text* holds a credential."""
    start, end = run["start"], run["end"]
    if not run["file_words"]:
        return None
    if start is None or end is None or holds_secret(text):
        return ""
    limits = "|".join(sorted(_limits_of(run)))
    word = re.compile(rf"\b(?:{limits})\b", re.IGNORECASE)
    limit = word.search(without_links(text), start, end) or word.search(
        text, start, end
    )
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


def _is_in_range(run: TextRun, text: str) -> bool:
    """Whether what *text* lacks in *run* is the numbers between the two ends of a
    range that it has there: ``3.1-3.5`` for ``3.1, 3.2, 3.3, 3.4 and 3.5``."""
    return (
        run["kind"] == "missing"
        and run["start"] is not None
        and all(word.isdigit() or word == "and" for word in _words(run["license_text"]))
        and _RANGE.match(text, run["start"]) is not None
    )


def _counted(runs: list[TextRun], text: str) -> list[TextRun]:
    """Those of *runs*, the differences of *text*, that count."""
    runs = [run for run in runs if not _is_in_range(run, text)]
    counted = list(filter(is_changed_run, runs))
    if any(run["place"] == "optional" for run in counted):
        counted = list(filter(is_changed_run, without_harmless(runs, text)))
    return counted


def _counted_of_page(
    detector: LicenseDetector, page: str, licence: str, counted: list[TextRun]
) -> list[TextRun]:
    """*counted*, the differences of the HTML *page* that count, or, when none stands
    in the terms, those of an optional part of its plain text. LicenseID tells no place
    of a page's words, and calls what is added in such a part "after" the licence."""
    if any(run["place"] != "optional" for run in counted):
        return counted
    text = plain_text(page)
    try:
        found = detector.compare(text, licence)
    except InvalidInputError:
        return counted
    if found["runs"] is None or found["end"] is None:
        return counted
    limits = _counted(with_appendix(found["runs"], found["end"]), text)
    # their places are those of the plain text, not of the page
    return [
        {**run, "start": None, "end": None}
        for run in limits
        if run["place"] == "optional"
    ]


def word_check(detector: LicenseDetector, text: str, licence: str) -> WordCheck:
    """Compare *text* with the List text of *licence*, an id LicenseID matched
    it with. Raises what LicenseID raises but for an expression, which has no
    one text (``Apache-2.0 WITH LLVM-exception``)."""
    given = text = parseable(text)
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
    start, end = found["start"], found["end"]
    counted = _counted(with_appendix(runs, end), text)
    if end is None and "<" in text:
        counted = _counted_of_page(detector, text, licence, counted)
    changed = counted[0] if counted else None
    # the places of a text laid out anew are not those of the one given
    place = None
    if text == given and start is not None and end is not None:
        place = (start, end)
    if changed is None:
        return WordCheck(place=place)
    return WordCheck(
        None if _limits_of(changed) else changed["license_text"],
        _written(text, changed),
        place=place,
        size=sum(map(_size, counted)),
    )
