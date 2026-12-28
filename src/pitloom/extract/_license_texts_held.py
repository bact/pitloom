# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence texts LicenseID finds whole in a text, searched for once.

:meth:`licenseid.LicenseDetector.texts` searches a text again on each call,
unlike its ``detect``, which keeps its answers
(:func:`~pitloom.extract._license_text_match._get_detector`): an archive may
link to one text many times. :func:`whole_texts` keeps the answer by the
text's digest and the state of the database file, so a database updated in a
long-lived process is asked again.
"""

from __future__ import annotations

import hashlib
import os
from collections import OrderedDict
from typing import Final

from licenseid import LicenseDetector

from pitloom.core.internal_error import reraise_internal
from pitloom.extract._licenseid_relay import relay_licenseid_warnings

__all__ = ["KEPT_ANSWERS", "whole_texts"]

#: How many answers are kept, the one used longest ago dropped first: more
#: than the licence files read of any one package.
KEPT_ANSWERS: Final = 256

_Key = tuple[bytes, str, int, int, int]
_kept: OrderedDict[_Key, tuple[str, ...] | None] = OrderedDict()


def _key(detector: LicenseDetector, text: str) -> _Key | None:
    """What the answer for *text* depends on; ``None``, so it is not kept,
    when *detector* has no database file to name."""
    path = getattr(getattr(detector, "db", None), "db_path", None)
    if not isinstance(path, (str, os.PathLike)):
        return None
    try:
        found = os.stat(path)
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        return None
    digest = hashlib.sha256(text.encode("utf-8", "surrogatepass")).digest()
    return digest, str(path), found.st_ino, found.st_size, found.st_mtime_ns


def whole_texts(detector: LicenseDetector, text: str) -> list[str] | None:
    """The SPDX License List texts *text* holds whole, in file order, or
    ``None`` when *detector* finds none. Raises what LicenseID raises; a
    failure is not kept."""
    key = _key(detector, text)
    if key is not None and key in _kept:
        _kept.move_to_end(key)
        answer = _kept[key]
        return None if answer is None else list(answer)
    with relay_licenseid_warnings(guesses=False):
        held: object = detector.texts(text)
    found = held if isinstance(held, list) else None
    if key is not None:
        _kept[key] = None if found is None else tuple(found)
        while len(_kept) > KEPT_ANSWERS:
            _kept.popitem(last=False)
    return found
