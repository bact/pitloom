# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Look for a made-up secret and for copies of it that a plain search does not
see: encoded (Base64, hexadecimal, percent signs), in another letter case, or
cut short.

See also: ``_mr_rules.py`` (where it must not be).
"""

from __future__ import annotations

import base64
import json
from collections.abc import Iterator
from typing import Any

__all__ = ["copies_in", "places"]

#: The shortest piece of a secret, and of its Base64 text, that counts.
_PIECE, _PIECE_64 = 6, 8


def _pieces(text: str, size: int) -> set[str]:
    return {text[at : at + size] for at in range(len(text) - size + 1)}


def _base64(raw: bytes) -> set[str]:
    """The Base64 text *raw* gives at each of the three offsets it can have
    in a longer text, without the ends its neighbours change."""
    made = set()
    for offset in range(3):
        whole = base64.b64encode(bytes(offset) + raw).decode().rstrip("=")
        made.add(whole[(offset * 8 + 5) // 6 : (offset + len(raw)) * 8 // 6])
    return made | {one.replace("+", "-").replace("/", "_") for one in made}


def copies_in(secret: str, text: str) -> list[str]:
    """How *text* holds *secret* or a part of it: any of ``plain`` (any piece
    of six characters, in any letter case), ``base64``, ``hex``, ``percent``."""
    raw, small = secret.encode(), text.lower()
    encoded = {piece for one in _base64(raw) for piece in _pieces(one, _PIECE_64)}
    percent = {"".join(f"%{b:02x}" for b in raw[at : at + 6]) for at in range(5)}
    wanted = {
        "plain": any(one in small for one in _pieces(secret.lower(), _PIECE)),
        "base64": any(one in text for one in encoded),
        "hex": any(one in small for one in _pieces(raw.hex(), _PIECE * 2)),
        "percent": any(one in small for one in percent),
    }
    return [name for name, held in wanted.items() if held]


def _leaves(place: str, value: Any) -> Iterator[tuple[str, str]]:
    if isinstance(value, dict):
        for key, inner in value.items():
            yield place, str(key)
            yield from _leaves(f"{place}.{key}", inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _leaves(place, inner)
    else:
        yield place, str(value)


def places(secret: str, sbom: str) -> set[str]:
    """Where the SBOM *sbom* holds *secret* or a copy of it: the element's
    type and the property (``software_Package.software_homePage``)."""
    document = json.loads(sbom)
    held = [("document", {k: v for k, v in document.items() if k != "@graph"})]
    held += [(str(one.get("type")), one) for one in document.get("@graph", [])]
    return {
        place
        for name, one in held
        for place, text in _leaves(name, one)
        if copies_in(secret, text)
    }
