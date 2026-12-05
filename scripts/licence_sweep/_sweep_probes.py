# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Built texts of the corpus: what the real files do not hold, and a
threshold has to be tried on.

The real corpus has whole-file notices and files that name a wrong
licence far under the gate, but no notice with a restriction added and
no licence text that was altered. Each probe is put together from
fixture texts and a few fixed sentences (``_sweep_corpus.build_text``),
so its bytes are the same on every run.

See also: ``_sweep_corpus.py`` (the rest of the corpus),
``_sweep_cases.py`` (the cases built as projects and wheels).
"""

from __future__ import annotations

from _sweep_cases import APACHE_NOTICE, BSD3, GPL2, MIT

_COMMONS = (
    'literal:\n"Commons Clause" License Condition v1.0\n\nThe Software is '
    "provided to you by the Licensor under the License, as defined below, "
    "subject to the following condition.\n\nWithout limiting other "
    "conditions in the License, the grant of rights under the License will "
    "not include, and the License does not grant to you, the right to Sell "
    "the Software.\n"
)
_PROPRIETARY = (
    "literal:\nThe remainder of this software is proprietary and may not be "
    "copied, modified or distributed without written permission.\n"
)
_NO_COMMERCE = (
    "literal:\nThe Software may not be used for commercial purposes without "
    "the prior written consent of the copyright holders.\n"
)
_SHORT_BAN = "literal:\nCommercial use is prohibited.\n"
_ADVERTISING = (
    "literal:\n4.  All advertising materials mentioning features or use of "
    "this software must display the following acknowledgement: This product "
    "includes software developed by the copyright holder.\n"
)
_OR_LATER = (
    "literal:This program is free software; you can redistribute it and/or "
    "modify\nit under the terms of the GNU General Public License as "
    "published by\nthe Free Software Foundation; either version 2 of the "
    "License, or\n(at your option) any later version.\n"
)
_PROSE = "tests/fixtures/license-texts/README.md"
#: The header the Apache License 2.0 gives in its appendix, with no
#: copyright line: the cleanest whole-file notice there is.
_HEADER = (
    'Licensed under the Apache License, Version 2.0 (the "License");\n'
    "you may not use this file except in compliance with the License.\n"
    "You may obtain a copy of the License at\n\n"
    "    http://www.apache.org/licenses/LICENSE-2.0\n\n"
    "Unless required by applicable law or agreed to in writing, software\n"
    'distributed under the License is distributed on an "AS IS" BASIS,\n'
    "WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or "
    "implied.\nSee the License for the specific language governing "
    "permissions and\nlimitations under the License.\n"
)
_COPYRIGHT = "Copyright 2024 Example Authors\n"
_TWO_COPYRIGHTS = "Copyright 2020 Jane Doe\n" + _COPYRIGHT


def _header(before: str = "", after: str = "") -> tuple[str, ...]:
    return (f"literal:{before}{_HEADER}{after}",)


#: Rule X of D8a, on the clean header: what a copyright line, a benign
#: line and a restriction each cost.
_HEADER_PROBES: dict[str, tuple[str, ...]] = {
    "header": _header(),
    "header+copyright": _header(_COPYRIGHT + "\n"),
    "header+two-copyrights+title": _header(
        "Example Project\n\n" + _TWO_COPYRIGHTS + "\n"
    ),
    "header+copyright-crlf": (
        "literal:" + (_COPYRIGHT + "\n" + _HEADER).replace("\n", "\r\n"),
    ),
    "header+trailing-blank": _header(after="\n\n   \n"),
    "header+title": _header("Example Project\n\n"),
    "header+project-name": _header(
        "This product includes software developed by the Example project.\n\n"
    ),
    "header+url": _header("https://example.org/project\n\n"),
    "header+all-rights-reserved": _header("All rights reserved.\n\n"),
    "header+copyright-all-rights-reserved": _header(
        _COPYRIGHT + "All rights reserved.\n\n"
    ),
    "header+ban-no-commercial-use": _header(after="\nNo commercial use.\n"),
    "header+ban-not-for-military-use": _header(after="\nNot for military use.\n"),
    "header+ban-commercial-use-is-prohibited": _header(
        after="\nCommercial use is prohibited.\n"
    ),
    "header+ban-one-word": _header(after="\nNon-commercial.\n"),
    "header+ban-two-letters": _header(after="\nNC\n"),
    "header+copyright+ban-no-commercial-use": _header(
        _COPYRIGHT + "\n", "\nNo commercial use.\n"
    ),
}

#: Name to the parts of its text.
PROBES: dict[str, tuple[str, ...]] = {
    # A notice with something added: must not declare the notice's id.
    "notice-apache+commons-clause": (*APACHE_NOTICE, _COMMONS),
    "notice-apache+proprietary": (*APACHE_NOTICE, _PROPRIETARY),
    "notice-apache+both": (*APACHE_NOTICE, _COMMONS, _PROPRIETARY),
    "notice-apache+no-commerce": (*APACHE_NOTICE, _NO_COMMERCE),
    "notice-apache+short-ban": (*APACHE_NOTICE, _SHORT_BAN),
    "notice-apache+mit-text": (*APACHE_NOTICE, "literal:\n", *MIT),
    # A notice that states its variant, alone and before the whole text.
    "notice-gpl-2-or-later": (_OR_LATER,),
    "notice-gpl-2-or-later+text": (_OR_LATER, "literal:\n", *GPL2),
    # A licence text altered: the near misses.
    "mit+no-commerce": (*MIT, _NO_COMMERCE),
    "mit-without-warranty": (f"lines:1:11:{MIT[0]}",),
    "mit-grant-only": (f"lines:1:8:{MIT[0]}",),
    "mit-warranty-only": (f"lines:13:18:{MIT[0]}",),
    "bsd-3+advertising": (
        f"lines:1:17:{BSD3[0]}",
        _ADVERTISING,
        f"lines:18:28:{BSD3[0]}",
    ),
    "bsd-3-without-disclaimer": (f"lines:1:16:{BSD3[0]}",),
    # A statement in one line: under the length Pitloom reads as a text.
    "id-line": ("literal:Apache-2.0\n",),
    "tag-line": ("literal:SPDX-License-Identifier: MIT\n",),
    "tag-over-other-text": ("literal:SPDX-License-Identifier: Apache-2.0\n\n", *MIT),
    # No licence at all.
    "prose": (f"lines:8:60:{_PROSE}",),
    **_HEADER_PROBES,
}
