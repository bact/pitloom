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
``_sweep_probe_headers.py`` and ``_sweep_probe_texts.py`` (more probes),
``_sweep_cases.py`` (the cases built as projects and wheels).
"""

from __future__ import annotations

from _sweep_cases import APACHE_NOTICE, BSD3, GPL2, MIT
from _sweep_probe_headers import HEADER_PROBES, TIE_PROBES
from _sweep_probe_texts import TEXT_PROBES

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
    **HEADER_PROBES,
    **TIE_PROBES,
    **TEXT_PROBES,
}
