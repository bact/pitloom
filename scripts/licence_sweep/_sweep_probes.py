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

_FSL_GRANT = (
    "Grant of Future License\n\nWe hereby irrevocably grant you an additional "
    "license to use the Software under the Apache License, Version 2.0 that "
    "is effective on the second anniversary of the date we make the Software "
    "available. On or after that date, you may use the Software under the "
    "Apache License, Version 2.0, in which case the following will apply:\n\n"
)
_FSL_OPENING = (
    "literal:# Functional Source License, Version 1.1, ALv2 Future License\n\n"
    "## Abbreviation\n\nFSL-1.1-ALv2\n\n## Notice\n\nCopyright 2024 Example "
    'Inc.\n\n## Terms and Conditions\n\n### Licensor ("We")\n\nThe party '
    "offering the Software under these Terms and Conditions.\n\n### The "
    'Software\n\nThe "Software" is each version of the software that we make '
    "available under these Terms and Conditions, as indicated by our "
    "inclusion of these Terms and Conditions with the Software.\n"
)
_FSL_POINTER = (
    "literal:This software is licensed under the Functional Source License, "
    "Version 1.1, ALv2 Future License. See LICENSE.md for the full terms and "
    "conditions.\n"
)
_MPL_HEADER = (
    "This Source Code Form is subject to the terms of the Mozilla Public\n"
    "License, v. 2.0. If a copy of the MPL was not distributed with this\n"
    "file, You can obtain one at http://mozilla.org/MPL/2.0/.\n"
)


def _gnu_header(name: str) -> str:
    """The notice the GPL 3 and the AGPL 3 give in "How to Apply These
    Terms", for the licence *name*."""
    return (
        "This program is free software: you can redistribute it and/or modify\n"
        f"it under the terms of the GNU {name} as published by\n"
        "the Free Software Foundation, either version 3 of the License, or\n"
        "(at your option) any later version.\n\n"
        "This program is distributed in the hope that it will be useful,\n"
        "but WITHOUT ANY WARRANTY; without even the implied warranty of\n"
        "MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the\n"
        f"GNU {name} for more details.\n\n"
        f"You should have received a copy of the GNU {name}\n"
        "along with this program.  If not, see <https://www.gnu.org/licenses/>.\n"
    )


_LGPL_HEADER = (
    "This library is free software; you can redistribute it and/or\n"
    "modify it under the terms of the GNU Lesser General Public\n"
    "License as published by the Free Software Foundation; either\n"
    "version 2.1 of the License, or (at your option) any later version.\n\n"
    "This library is distributed in the hope that it will be useful,\n"
    "but WITHOUT ANY WARRANTY; without even the implied warranty of\n"
    "MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU\n"
    "Lesser General Public License for more details.\n\n"
    "You should have received a copy of the GNU Lesser General Public\n"
    "License along with this library; if not, write to the Free Software\n"
    "Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  "
    "02110-1301  USA\n"
)
_GPL3 = _gnu_header("General Public License")

#: The tie-break of rule X: fragments of the text that holds the Apache
#: header (``FSL-1.1-ALv2``), which must not read as ``Apache-2.0``, and
#: the headers of other licences, some of which tie too.
_TIE_PROBES: dict[str, tuple[str, ...]] = {
    "fsl-grant+header": (f"literal:{_FSL_GRANT}{_HEADER}",),
    "fsl-opening": (_FSL_OPENING,),
    "fsl-pointer": (_FSL_POINTER,),
    "mpl-header": (f"literal:{_MPL_HEADER}",),
    "mpl-header+copyright": (f"literal:{_COPYRIGHT}\n{_MPL_HEADER}",),
    "gpl-3-header": (f"literal:{_GPL3}",),
    "gpl-3-header+copyright": (f"literal:{_COPYRIGHT}\n{_GPL3}",),
    "agpl-3-header": (f"literal:{_gnu_header('Affero General Public License')}",),
    "lgpl-2.1-header": (f"literal:{_LGPL_HEADER}",),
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
    **_TIE_PROBES,
}
