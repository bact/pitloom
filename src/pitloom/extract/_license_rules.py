# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules that decide a licence read from a project's licence files:
one stable kebab-case id each, recorded as the provenance key ``Rule``
of the licence they decide (``rule`` in a provenance Annotation).

:data:`LICENSE_RULES` maps each id to what it means in brief: the
"Licence rules" table of ``docs/metadata-provenance-licences.md`` lists
these, and the rule table of ``docs/licence-decision-rules.md`` defines
each one, both in the same order (``tests/extract/test_license_rules.py``
checks them).

See also: :mod:`pitloom.extract._license_text_match` (which rule a text's
reading takes) and :mod:`pitloom.extract._license` (a licence file that
states an id).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

#: A licence file whose whole text is one line that looks like an SPDX id
#: or expression (one token under 100 characters, or a line of up to 200
#: with ``AND``/``OR``/``WITH`` in any case), or a ``CITATION.cff`` or
#: ``codemeta.json`` ``license`` field that is one id: taken as written. A
#: value that names no licence is recorded as licence text.
STATED_IN_FILE: Final = "stated-in-file"
#: One whole licence text ranked first, a text no other List id shares.
SINGLE_TEXT: Final = "single-text"
#: One whole text two ids share (``GPL-2.0-only``, ``GPL-2.0-or-later``),
#: nothing stated picks either and the text states no variant: LicenseID's
#: first, its default variant.
VARIANT_DEFAULT: Final = "variant-default"
#: The text, whole or only a notice, states its variant (an "or (at your
#: option) any later version" notice): that variant, whatever the stated
#: licence says.
TEXT_VARIANT: Final = "text-variant"
#: One whole text two ids share; the stated licence names one of them.
STATED_TWIN: Final = "stated-twin"
#: Only a notice or fragment of the licence ranked first, concluded
#: because the stated licence is that licence or shares its text, and
#: the notice states no other variant.
STATED_AGREES: Final = "stated-agrees"
#: Two texts ranked first alike; the stated licence is one of them (or a
#: twin of one) and the input is more than a fragment of it.
STATED_TIE: Final = "stated-tie"

#: Each rule id and what it means, in the order the docs list them.
LICENSE_RULES: Final[Mapping[str, str]] = MappingProxyType(
    {
        STATED_IN_FILE: "a file states an SPDX id or expression",
        SINGLE_TEXT: "one whole licence text no other id shares",
        VARIANT_DEFAULT: "one whole text two ids share, LicenseID's default",
        TEXT_VARIANT: "the variant the text itself states",
        STATED_TWIN: "one whole text two ids share, the stated one",
        STATED_AGREES: "a notice or fragment of the stated licence",
        STATED_TIE: "two texts ranked first, the stated one",
    }
)

__all__ = [
    "LICENSE_RULES",
    "SINGLE_TEXT",
    "STATED_AGREES",
    "STATED_IN_FILE",
    "STATED_TIE",
    "STATED_TWIN",
    "TEXT_VARIANT",
    "VARIANT_DEFAULT",
]
