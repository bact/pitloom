# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The notices that the licences themselves ask for, and the words that projects put
beside a name, each alone in a licence file: the licence is named."""

from __future__ import annotations

import pytest

from pitloom.extract._license_words_beside import tells_licence_beside

_GPL = (
    "This program is free software: you can redistribute it and/or modify it under the "
    "terms of the GNU General Public License as published by the Free Software "
    "Foundation, either version 3 of the License, or (at your option) any later "
    "version.\n\nIt is distributed in the hope that it will be useful, but WITHOUT ANY "
    "WARRANTY; without even the implied warranty of MERCHANTABILITY. If not, see "
    "<https://www.gnu.org/licenses/>."
)
_CC0 = (
    "To the extent possible under law, the author has dedicated all rights to the "
    "public domain. It is distributed without any warranty.\n\nYou should have "
    "received a copy of the CC0 Public Domain Dedication along with this software. "
    "If not, see <http://creativecommons.org/publicdomain/zero/1.0/>."
)
_WTFPL = (
    "You can redistribute it under the terms of the Do What The Fuck You Want To "
    "Public License, Version 2, as published by Sam Hocevar."
)
_EUPL = (
    "Licensed under the EUPL, Version 1.2 or - as soon they will be approved by the "
    'European Commission - subsequent versions of the EUPL (the "Licence"); '
    "You may not use this work except in compliance with the Licence."
)


@pytest.mark.parametrize(
    ("text", "licence", "expected"),
    [
        (_GPL, "GPL-3.0-or-later", True),
        (_GPL, "GPL-3.0-only", False),
        (_CC0, "CC0-1.0", True),
        (_CC0, "MIT", False),
        (_WTFPL, "WTFPL", True),
        (_EUPL, "EUPL-1.2", True),
        (_EUPL, "EUPL-1.1", False),
        # a warranty, or what is noted, is denied, and no licence
        ("Released under the MIT License with no warranty.", "MIT", True),
        ("Under the MIT license, without warranty of any kind.", "MIT", True),
        ("This is not MIT, and has no warranty.", "MIT", False),
        ("Except where otherwise noted, it is under CC BY 4.0.", "CC-BY-4.0", True),
        ("All is under MIT except the data.", "MIT", False),
        ("FSFAP-no-warranty-disclaimer: see it", "FSFAP-no-warranty-disclaimer", True),
        ("In no way affiliated with Acme, it is under MIT.", "MIT", True),
        # an abbreviation, with words beside it
        ("Acme is under GPL v3 or later and comes alone", "GPL-3.0-or-later", True),
        ("Acme is under GPL v3 and comes alone", "GPL-3.0-or-later", False),
        ("Acme is under GPL v3 or later and comes alone", "GPL-3.0-only", False),
        ("Acme is under Lesser GPL v3 and comes alone", "GPL-3.0-only", False),
        ("Acme is under Library GPL v2.1 and more", "GPL-2.1-only", False),
        ("Acme is under Affero GPL v3 and more", "GPL-3.0-only", False),
        ("Acme is under GPL v3.0 and more", "GPL-3.0-only", True),
        ("Acme is under EUPL v1.2.1 and more", "EUPL-1.2", False),
        ("Acme is under LGPL v2 and comes alone", "LGPL-2.1-only", False),
        ("Acme is under LGPL v2.1 and comes alone", "LGPL-2.1-only", True),
        # a limit that only the short name of another licence tells
        ("Code: Apache-2.0. Weights: CC-BY-NC-4.0.", "Apache-2.0", False),
        # another licence of a part
        ("Code: Apache-2.0. Weights: CC-BY-4.0.", "Apache-2.0", False),
    ],
)
def test_what_a_notice_names(text: str, licence: str, expected: bool) -> None:
    assert tells_licence_beside(text, [licence], []) is expected
