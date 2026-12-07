# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a licence file is by its name, and a licence notice by its words.

Three tests the reading of one statement needs and LicenseID does not
give: the text of a file without its copyright notice lines (a notice
that is the whole file is judged on the rest), which of several licences
ranked first alike a text names, and whether a file's name is a licence
file's.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.extract._license_statement` (the reading that
uses these) and :mod:`pitloom.extract.copyright_notices` (the notice
lines).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import PurePosixPath
from typing import Final

from licenseid import Detection, LicenseDetector

from pitloom.extract.copyright_notices import find_copyright_notices

_BOM: Final = "\ufeff"
_WORDS: Final = re.compile(r"[a-z0-9]+")
#: Where the name of a licence ends and its version starts.
_VERSION: Final = re.compile(r"\s(?:v|version)?\s?\d")

#: A licence file's name: a licence word alone or set off by ``-``, ``_``
#: or ``.``. ``NOTICE`` is none: it holds attribution, not terms.
_LICENCE_NAME: Final = re.compile(
    r"^(?:.*[-_.])?(?:licen[sc]es?|copying|copyright)(?:[-_.].*)?$",
    re.IGNORECASE,
)
#: Suffixes of code and data that carry a licence word in their name
#: (``licenses.json``, ``license.py``) and are no licence file.
_NOT_TEXT: Final = frozenset(
    ".py .pyc .pyi .json .toml .yaml .yml .html .js .css .cfg .ini .xml "
    ".csv .tsv .typed .png .svg".split()
)


def without_copyright_lines(text: str) -> str:
    """*text* without the lines that are copyright notices
    (:func:`pitloom.extract.copyright_notices.find_copyright_notices`);
    *text* itself when it has none."""
    notices = set(find_copyright_notices(text))
    if not notices:
        return text
    lines = text.splitlines()
    kept = [line for line in lines if line.strip().lstrip(_BOM).strip() not in notices]
    return text if len(kept) == len(lines) else "\n".join(kept) + "\n"


def names_licence(detector: LicenseDetector, licence_id: str, text: str) -> bool:
    """Whether *text* names the licence *licence_id*: the words of its name
    in the licence list, up to its version (``apache license``, ``gnu
    lesser general public license``), stand in *text* in that order. A
    name of one word, and an id the list does not know, name nothing."""
    details = detector.db.get_license_details(licence_id)
    name = details.get("norm_name") if isinstance(details, dict) else None
    if not isinstance(name, str):
        return False
    stem = _VERSION.split(name, maxsplit=1)[0].strip()
    words = " ".join(_WORDS.findall(text.lower()))
    return " " in stem and f" {stem} " in f" {words} "


def named_among(
    detector: LicenseDetector, rows: Sequence[Detection], text: str
) -> Detection | None:
    """The one match of *rows*, licences ranked first alike, whose licence
    *text* names (:func:`names_licence`); ``None`` when it names none of
    them or several. Never by the order of *rows*."""
    named = [
        row for row in rows if names_licence(detector, str(row["expression"]), text)
    ]
    return named[0] if len(named) == 1 else None


def is_licence_file_name(path: str) -> bool:
    """Whether the last part of *path* is a licence file's name:
    ``LICENSE``, ``LICENCE``, ``COPYING`` or ``COPYRIGHT``, any case, alone
    or set off by ``-``, ``_`` or ``.`` (``LICENSE-MIT``, ``COPYING.txt``),
    and no code or data suffix. ``NOTICE`` and ``AUTHORS`` are none."""
    name = PurePosixPath(path.replace("\\", "/")).name
    suffix = PurePosixPath(name).suffix.casefold()
    return suffix not in _NOT_TEXT and bool(_LICENCE_NAME.match(name))


__all__ = [
    "is_licence_file_name",
    "named_among",
    "names_licence",
    "without_copyright_lines",
]
