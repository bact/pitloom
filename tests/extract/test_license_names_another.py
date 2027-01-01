# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a licence file in words of its own names another licence than those stated.

See also: test_license_named_in_text.py (whether it names one of them).
"""

from __future__ import annotations

import time

import pytest

from pitloom.extract._license_named_in_text import names_another_than

_ANOTHER = [
    ("Most is under the MIT License, part is under the GPL.", "MIT"),
    ("Most is Apache, part is GPL", "Apache-2.0"),
    ("Most is GPL, part is Apache licensed", "GPL-3.0-only"),
    ("GPL. The docs have the Apache Licence.", "GPL-3.0-only"),
    ("MIT License. The docs are under CC-BY-4.0.", "MIT"),
    ("MIT License. Docs: Creative Commons Attribution 4.0", "MIT"),
    ("MIT License. Data: CDLA-Permissive-2.0", "MIT"),
    ("Licensed under MIT or Apache-2.0.", "MIT"),
    ("CC BY 4.0 for text, CC BY-SA 4.0 for images", "CC-BY-4.0"),
    ("MIT, and the SSPL for the server", "MIT"),
    ("Copyright (c) 2020 Ann, license: GPL. Parts are MIT.", "MIT"),
    ("Copyright (c) 2020 Ann. Parts are GPL, parts are MIT.", "MIT"),
    ("LGPL v3, and the GPL", "GPL-3.0-only"),
]
_NONE = [
    ("", "MIT"),
    ("Ask Ann.", "MIT"),
    ("Licensed under MIT or Apache-2.0.", "MIT OR Apache-2.0"),
    ("MIT. This is not the GPL.", "MIT"),
    ("Copyright (c) 2020 MIT\nBSD License", "BSD-3-Clause"),
    ("MIT License, which is GPL-compatible", "MIT"),
    ("MIT License, which is compatible with the GPL", "MIT"),
    ("MIT/X11 license", "MIT"),
    ("zlib/libpng license", "Zlib"),
    ("The PSF license, or Python License", "PSF-2.0"),
    (
        "GNU Lesser General Public License v3. See the GNU General Public License.",
        "LGPL-3.0-only",
    ),
    ("CC BY license", "CC-BY-4.0"),
    ("A Python tool under the MIT license", "MIT"),
    ("MPL-2.0. Parts from Ruby. It is Artistic.", "MPL-2.0"),
    ("See LICENSES/GPL.txt and ./GPL, or LICENSE.BSD, or GPL.md. MIT", "MIT"),
    ("BSD Zero Clause License", "0BSD"),
]


@pytest.mark.parametrize(
    ("text", "licence", "expected"),
    [*((*one, True) for one in _ANOTHER), *((*one, False) for one in _NONE)],
)
def test_what_names_another_licence(text: str, licence: str, expected: bool) -> None:
    assert names_another_than(text, [licence]) is expected


def test_with_no_database_none_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "pitloom.extract._license_words.ask_detector", lambda *_, **__: None
    )
    assert not names_another_than("MIT, and the GPL", ["MIT"])


@pytest.mark.parametrize(
    "unit", ["gpl ", "GPL-2.0 ", "a.", "\n", "(c) ", "licenses/", "a-", "license "]
)
def test_a_long_text_takes_no_longer(unit: str) -> None:
    """A bound far above what it takes, and far below what a second scan from each
    of its places does."""
    start = time.monotonic()
    names_another_than(unit * (200_000 // len(unit)), ["MIT"])
    assert time.monotonic() - start < 10
