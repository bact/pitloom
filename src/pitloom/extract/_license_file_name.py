# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which files are licence files, by their names: one rule for a project's
root, a wheel's own ``.dist-info`` and an installed package's.

See also: :mod:`pitloom.extract._license_detect` (their reading).
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Sequence
from pathlib import PurePosixPath
from typing import Final

__all__ = [
    "first_license_names",
    "is_licence_file_name",
    "is_of_the_package",
    "pick_license_names",
]

# Candidate filenames in priority order (no-extension first, then common suffixes)
_LICENSE_STEMS = ("LICENSE", "LICENCE", "COPYING", "COPYRIGHT")
_LICENSE_SUFFIXES = ("", ".txt", ".rst", ".md")
#: The names of :func:`pick_license_names` that go first, in that order.
_PLAIN: Final = [
    stem + suffix for stem in _LICENSE_STEMS for suffix in _LICENSE_SUFFIXES
]

#: A licence file's name: a licence word alone or set off by ``-``, ``_``
#: or ``.``. ``NOTICE`` is none: it holds attribution, not terms.
_LICENCE_NAME: Final = re.compile(
    r"^(?:.*[-_.])?(?:licen[sc]es?|copying|copyright)(?:[-_.].*)?$",
    re.IGNORECASE,
)
_WORDS: Final = re.compile(r"licen[sc]es?|copying|copyright", re.IGNORECASE)
#: The suffixes of a text, which a licence file's name may end with.
_TEXT_SUFFIXES: Final = tuple(filter(None, _LICENSE_SUFFIXES))
#: What else may stand after the last ``.`` of a licence file's name: a
#: licence (``LICENSE.MIT``, ``LICENSE.APACHE2``, ``LICENSE.BSD-3-Clause``),
#: the GNU name of one (``COPYING.LESSER``), or a version (``LICENSE-2.0``).
_LICENCE_WORD: Final = re.compile(
    r"^(?:(?:apache|asl|[al]?gpl|gnu|mit|expat|x11|bsd|0bsd|isc|zlib|psf|python"
    r"|mpl|epl|cddl|eupl|cecill|artistic|perl|ofl|cc0?|unlicense|wtfpl|zpl"
    r"|boost|bsl|lesser|lib|runtime)(?:v?\d[\w.]*)?(?:[-_][\w+-]+(?:\.\d+)*)?|v?\d+)$",
    re.IGNORECASE,
)
#: The suffix of the file that states the licence of one other file, by the
#: REUSE specification (``logo.png.license``).
_SIDECAR: Final = re.compile(r"(?<=.)\.licen[sc]e$", re.IGNORECASE)
#: Words of a file that is about licences and holds none's terms: the header a
#: project puts on its files (``LICENSE-HEADER``), a report or a list of the
#: licences of others (``license_report.md``), a check.
_ABOUT: Final = re.compile(
    r"(?:^|[-_.])(?:headers?|reports?|list|check|checker|template)(?:[-_.]|$)",
    re.IGNORECASE,
)

#: What the name of a listed file starts with when it speaks of others, or
#: of no licence: setuptools lists ``NOTICE*`` and ``AUTHORS*`` by default.
_SPEAKS_OF_OTHERS = (
    "ACKNOWLEDG",
    "AUTHORS",
    "CHANGELOG",
    "CHANGES",
    "CODE_OF_CONDUCT",
    "CONTRIBUTING",
    "CONTRIBUTORS",
    "CREDITS",
    "HISTORY",
    "NOTICE",
    "OPEN_SOURCE",
    "README",
    "THANKS",
)
#: A path of the licence of code a package bundles.
_BUNDLED = re.compile(
    r"(?<![a-z])((vendor(s|ed)?|bundled|dependenc(y|ies))(?![a-z])"
    r"|(third|3rd)[-_ .]?part(y|ies))",
    re.IGNORECASE,
)


#: What states the licence in a field of its own, beside others: no licence file.
CITATION_CFF = "CITATION.cff"
CODEMETA_JSON = "codemeta.json"


def holds_the_licence(name: str) -> bool:
    """Whether *name*, one of the licence sources read for a package, is a licence
    file: unread, it leaves the licence open."""
    return name.rsplit("/", 1)[-1] not in (CITATION_CFF, CODEMETA_JSON)


def _is_sidecar(name: str) -> bool:
    """Whether *name* is that of a file stating the licence of one other file
    (``logo.png.license``, ``LICENSE.license``), not one named after a licence
    (``mit.LICENSE``)."""
    stem = _SIDECAR.sub("", name)
    return stem != name and not _LICENCE_WORD.match(stem)


def is_licence_file_name(path: str) -> bool:
    """Whether the last part of *path* is a licence file's name:
    ``LICENSE``, ``LICENCE``, ``COPYING`` or ``COPYRIGHT``, any case, alone
    or set off by ``-``, ``_`` or ``.`` (``LICENSE-MIT``, ``COPYING.txt``),
    with no suffix but ``.txt``, ``.rst``, ``.md``, or a licence or version
    (``LICENSE.MIT``, ``COPYING.LESSER``). So none of code, data, a signature
    or a copy an editor leaves (``LICENSE.old``) is one, nor a hidden file, nor
    the file that states the licence of one other file (``logo.png.license``),
    nor one about licences (``LICENSE-HEADER``, ``license_report.md``).
    ``NOTICE`` and ``AUTHORS`` are none."""
    name = PurePosixPath(path.replace("\\", "/")).name
    if name.startswith(".") or _ABOUT.search(name) or _is_sidecar(name):
        return False
    if not _LICENCE_NAME.match(name):
        return False
    if name.lower().endswith(_TEXT_SUFFIXES) or _SIDECAR.search(name):
        return True
    # what follows the licence word: ``MIT``, ``0`` of ``LICENSE-APACHE-2.0``
    _, dot, end = _WORDS.split(name)[-1].partition(".")
    ends = (end, end.rpartition(".")[2])
    return not dot or any(map(_LICENCE_WORD.match, ends))


def is_of_the_package(listed: str) -> bool:
    """Whether the name of a file, as the package lists it, lets it be the
    package's own licence, not one of code it bundles nor a file that speaks
    of others, of one other file (``logo.png.license``) or about licences
    (``LICENSE-HEADER``, ``license_report.md``; a name without a licence word,
    ``report.txt``, does not say so)."""
    name = listed.rsplit("/", 1)[-1]
    if name.upper().startswith(_SPEAKS_OF_OTHERS) or _is_sidecar(name):
        return False
    if _LICENCE_NAME.match(name) and _ABOUT.search(name):
        return False
    return not _BUNDLED.search(listed)


def _by_spelling(names: Iterable[str]) -> dict[str, list[str]]:
    """*names* by their lower-case form."""
    by_key: dict[str, list[str]] = {}
    for name in names:
        by_key.setdefault(name.lower(), []).append(name)
    return by_key


def pick_license_names(names: Iterable[str], listed: Collection[str] = ()) -> list[str]:
    """The licence-file names among the root-level *names*, one per name
    whatever its case: ``LICENSE``, ``LICENSE.txt`` and their like in
    priority order, then the other licence files' names
    (:func:`is_licence_file_name`: ``LICENSE-APACHE``, ``LICENSE-MIT``,
    ``COPYING.LESSER``), sorted, but for one that is not the package's own
    (:func:`is_of_the_package`). A nested name is none. One of *listed*, the
    names the metadata lists as its licence files, needs no licence file's name
    (``legal.txt``).

    When several names differ only in case (a case-sensitive file system or
    an archive), one *listed* wins, else the candidate's own spelling, else the
    first in plain ``str`` order -- never the listing order."""
    by_key = _by_spelling(names)
    picked: list[str] = []
    for candidate in _PLAIN:
        matches = by_key.pop(candidate.lower(), None)
        if matches:
            ours = [name for name in matches if name in listed] or matches
            picked.append(candidate if candidate in ours else min(ours))
    for key in sorted(by_key):
        ours = [name for name in by_key[key] if _is_picked(name, listed)]
        if ours:
            picked.append(min(ours, key=lambda name: (name not in listed, name)))
    return picked


def _is_picked(name: str, listed: Collection[str]) -> bool:
    """Whether *name* is that of a licence file of the package, or one of
    *listed* (:func:`pick_license_names`)."""
    if "/" in name or not (name in listed or is_licence_file_name(name)):
        return False
    return is_of_the_package(name)


def first_license_names(names: Sequence[str], limit: int) -> list[str]:
    """At most *limit* of *names*, licence files' names, in their order: the
    plain ones (``LICENSE``, ``COPYING.txt``) are kept before the others."""
    if len(names) <= limit:
        return list(names)
    plain = {name.lower() for name in _PLAIN}
    kept = set(sorted(names, key=lambda name: name.lower() not in plain)[:limit])
    return [name for name in names if name in kept]
