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
from collections.abc import Iterable, Sequence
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
#: Suffixes of code, templates and data that carry a licence word in their name
#: (``licenses.json``, ``license.py``) and are no licence file.
_NOT_TEXT: Final = frozenset(
    ".py .pyc .pyi .json .toml .yaml .yml .html .js .css .cfg .ini .xml "
    ".csv .tsv .typed .png .svg .sh .bash .bat .ps1 .c .h .cc .cpp .hpp .go "
    ".java .rb .rs .ts .in .j2 .jinja .tmpl .tpl .template .lock "
    # what an editor or a patch leaves beside a file
    ".orig .rej .bak".split()
)
#: The header a project puts on its files, kept as a file of its own
#: (``LICENSE-HEADER``, ``license_header.txt``).
_HEADER: Final = re.compile(r"(?:^|[-_.])headers?(?:[-_.]|$)", re.IGNORECASE)

#: What the name of a listed file starts with when it speaks of others, or
#: of no licence: setuptools lists ``NOTICE*`` and ``AUTHORS*`` by default.
_SPEAKS_OF_OTHERS = (
    "ACKNOWLEDG",
    "AUTHORS",
    "CHANGELOG",
    "CHANGES",
    "CODE_OF_CONDUCT",
    "CONTRIBUTORS",
    "CREDITS",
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


def is_licence_file_name(path: str) -> bool:
    """Whether the last part of *path* is a licence file's name:
    ``LICENSE``, ``LICENCE``, ``COPYING`` or ``COPYRIGHT``, any case, alone
    or set off by ``-``, ``_`` or ``.`` (``LICENSE-MIT``, ``COPYING.txt``),
    and no code or data suffix. ``NOTICE`` and ``AUTHORS`` are none, nor is
    a copy an editor or a patch leaves (``LICENSE.orig``, ``LICENSE.txt~``) or
    the text of a file header (``LICENSE-HEADER``)."""
    name = PurePosixPath(path.replace("\\", "/")).name
    suffix = PurePosixPath(name).suffix.casefold()
    if suffix in _NOT_TEXT or name.endswith("~") or _HEADER.search(name):
        return False
    return bool(_LICENCE_NAME.match(name))


def is_of_the_package(listed: str) -> bool:
    """Whether the name of a file, as the package lists it, lets it be the
    package's own licence, not one of code it bundles nor a file that speaks
    of others."""
    name = listed.rsplit("/", 1)[-1].upper()
    return not (name.startswith(_SPEAKS_OF_OTHERS) or _BUNDLED.search(listed))


def _by_spelling(names: Iterable[str]) -> dict[str, list[str]]:
    """*names* by their lower-case form."""
    by_key: dict[str, list[str]] = {}
    for name in names:
        by_key.setdefault(name.lower(), []).append(name)
    return by_key


def pick_license_names(names: Iterable[str]) -> list[str]:
    """The licence-file names among the root-level *names*, one per name
    whatever its case: ``LICENSE``, ``LICENSE.txt`` and their like in
    priority order, then the other licence files' names
    (:func:`is_licence_file_name`: ``LICENSE-APACHE``, ``LICENSE-MIT``,
    ``COPYING.LESSER``), sorted, but for one that is not the package's own
    (:func:`is_of_the_package`). A nested name is none.

    When several names differ only in case (a case-sensitive file system or
    an archive), the candidate's own spelling wins, else the first in plain
    ``str`` order -- never the listing order."""
    by_key = _by_spelling(names)
    picked: list[str] = []
    for candidate in _PLAIN:
        matches = by_key.pop(candidate.lower(), None)
        if matches:
            picked.append(candidate if candidate in matches else min(matches))
    others = (min(by_key[key]) for key in sorted(by_key))
    return picked + [
        name
        for name in others
        if "/" not in name and is_licence_file_name(name) and is_of_the_package(name)
    ]


def first_license_names(names: Sequence[str], limit: int) -> list[str]:
    """At most *limit* of *names*, licence files' names, in their order: the
    plain ones (``LICENSE``, ``COPYING.txt``) are kept before the others."""
    if len(names) <= limit:
        return list(names)
    plain = {name.lower() for name in _PLAIN}
    kept = set(sorted(names, key=lambda name: name.lower() not in plain)[:limit])
    return [name for name in names if name in kept]
